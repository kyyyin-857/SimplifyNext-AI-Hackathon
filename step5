#STEP5 add database DynamoDB

import boto3
from botocore.exceptions import ClientError

dynamodb = boto3.resource("dynamodb", region_name="us-east-1")

def create_table(table_name: str, key_name: str):
    try:
        table = dynamodb.create_table(
            TableName=table_name,
            KeySchema=[{"AttributeName": key_name, "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": key_name, "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST"
        )
        print(f"Creating '{table_name}'...")
        table.wait_until_exists()
        print(f"✅ '{table_name}' ready!")
    except ClientError as e:
        if e.response["Error"]["Code"] == "ResourceInUseException":
            print(f"ℹ️ '{table_name}' exists.")
        else:
            raise e

if __name__ == "__main__":
    create_table("Pantry", "item_id")
    create_table("UserPreferences", "user_id")
    create_table("MealPlans", "plan_id")

python setup_db.py #how to run in vsc terminal

#STEP6 deploy agent 

import boto3
from strands import Agent, tool

dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
pantry_table = dynamodb.Table("Pantry")

@tool
def get_pantry_items() -> str:
    """Read stored ingredients from DynamoDB."""
    items = pantry_table.scan().get("Items", [])
    return str(items) if items else "Pantry is empty."

@tool
def update_pantry(item_id: str, name: str, quantity: str) -> str:
    """Add or update an item in the Pantry table."""
    pantry_table.put_item(Item={"item_id": item_id, "name": name, "quantity": quantity})
    return f"Updated {name} to {quantity}."

pantry_agent = Agent(
    tools=[get_pantry_items, update_pantry],
    system_prompt="You are PantryPal, a household meal planning AI assistant."
)

#deployment command on vsc 
pip install bedrock-agentcore-starter-toolkit
agentcore deploy --entrypoint agent.py --name pantrypal-agent --region us-east-1

#STEP7 add memory 
import boto3
from agent import pantry_agent

# Initialize Bedrock AgentCore Memory Client
agentcore_client = boto3.client("bedrock-agentcore", region_name="us-east-1")

def get_or_create_memory_resource():
    """Create a managed AgentCore memory store with User Preferences extraction strategy."""
    response = agentcore_client.create_memory(
        name="PantryPalUserMemory",
        description="Stores dietary restrictions and meal habits",
        eventExpiryDuration=30,
        memoryStrategies=[
            {"userPreferenceMemoryStrategy": {}}
        ]
    )
    return response["memoryArn"]

# Memory instance ARN attached to the agent session
MEMORY_ARN = get_or_create_memory_resource()

def run_agent_with_memory(user_id: str, session_id: str, prompt: str):
    return pantry_agent(
        prompt,
        memory_arn=MEMORY_ARN,
        session_id=session_id,
        user_id=user_id
    )

#STEP8 Add MCP, connect external tool integrations via MCP using agenticcore gateway
from bedrock_agentcore import AgentCoreGateway

# Initialize AgentCore Gateway for external tool connectivity
gateway = AgentCoreGateway(region_name="us-east-1")

# Register an external MCP server (e.g., Receipt Parser MCP) to Gateway
receipt_mcp_tool = gateway.register_mcp_target(
    name="ReceiptScannerMCP",
    mcp_endpoint_url="https://mcp.pantrypal.internal/extract-receipt",
    description="Parses paper receipt images into structured ingredient data"
)

# Connect Gateway tools directly into your Agent
pantry_agent.add_tools([receipt_mcp_tool])

#STEP9 build frontend (Streamlit / AG-UI)
import streamlit as st
import pandas as pd
import boto3
from agent import pantry_agent

st.set_page_config(page_title="PantryPal", layout="wide")
st.title("🍳 PantryPal — Household AI Agent")

dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
pantry_table = dynamodb.Table("Pantry")

col1, col2 = st.columns([1, 1])

with col1:
    st.header("📦 Current Pantry State")
    if st.button("Refresh Table"):
        items = pantry_table.scan().get("Items", [])
        st.dataframe(pd.DataFrame(items) if items else "Pantry is empty.")

with col2:
    st.header("💬 Assistant")
    user_input = st.chat_input("Ask PantryPal...")
    if user_input:
        st.chat_message("user").write(user_input)
        response = pantry_agent(user_input)
        st.chat_message("assistant").write(str(response))

#run in vsc
streamlit run app.py

#STEP10 add monitoring -> trace LLM execution, tool calls and latency using OpenTelemetry instrumentation connected to AgentCore Observability
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter

# Configure OpenTelemetry tracer for AgentCore Observability
trace.set_tracer_provider(TracerProvider())
tracer = trace.get_tracer("pantrypal-agent")

otlp_exporter = OTLPSpanExporter(endpoint="agentcore-observability.us-east-1.amazonaws.com:443")
trace.get_tracer_provider().add_span_processor(BatchSpanProcessor(otlp_exporter))

def trace_agent_execution(prompt: str):
    with tracer.start_as_current_span("pantrypal_query_execution") as span:
        span.set_attribute("user.prompt", prompt)
        # Execution logic logged automatically

#STEP11 -> polish demo
from agent import pantry_agent, update_pantry

def execute_demo():
    print("=== SCENARIO 1: Generate Initial Meal Plan ===")
    update_pantry("chicken", "Chicken Breast", "500g")
    update_pantry("rice", "Jasmine Rice", "1kg")
    print("Pantry initialized with Chicken and Rice.\n")

    print("=== SCENARIO 2: User Eats Out (Unplanned Event) ===")
    user_event = "I ate out at a restaurant tonight, so skip the planned chicken dinner."
    print(f"User Action: {user_event}")
    
    response_1 = pantry_agent(user_event)
    print(f"Agent Adaptation:\n{response_1}\n")

    print("=== SCENARIO 3: Grocery List Auto-Updates ===")
    query_2 = "What do I need to buy for tomorrow's revised meals?"
    response_2 = pantry_agent(query_2)
    print(f"Agent Grocery List:\n{response_2}\n")

if __name__ == "__main__":
    execute_demo()

#run in vsc 
python demo_story.py

#STEP12 -> future vision
# 1. Install Dependencies
pip install boto3 strands-agents streamlit pandas bedrock-agentcore-starter-toolkit

# 2. Authenticate AWS
aws configure

# 3. Provision Database (Step 5)
python setup_db.py

# 4. Run Closed-Loop Story Demo (Step 11)
python demo_story.py

# 5. Launch UI Dashboard (Step 9)
streamlit run app.py
