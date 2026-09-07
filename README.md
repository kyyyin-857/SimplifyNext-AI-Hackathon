# SimplifyNext AI Hackathon
# Pantrypal
PantryPal is an interactive Streamlit application that manages kitchen pantry inventories, plans meals based on available ingredients, and automates supermarket cart checkouts. Its core Agentic AI component uses Amazon Bedrock (Claude 3.5 Sonnet) and Strands to reason over dietary preferences, select appropriate tools for inventory and grocery operations, and autonomously execute fulfillment tasks.

# Instructions to Run Code
How to Run (Prerequisites)
- Python 3.9+
- AWS credentials configured for Amazon Bedrock and DynamoDB

Setup & Launch Steps
Step 1: Navigate to the project folder

cd project-folder-name

Step 2: Create and activate a virtual environment (optional)

macOS / Linux:

python -m venv venv
source venv/bin/activate

Windows:

python -m venv venv
venv\Scripts\activate

Step 3: Install dependencies

pip install -r requirements.txt

Step 4: Configure environment variables

Create a .env file in the root directory:

AWS_ACCESS_KEY_ID = "ASIARQGYTN333ST65QBX"

AWS_SECRET_ACCESS_KEY = "zi4AsH19dqI1RIXZIHnjuhDkCFdX2GYUo9Qe0eSC"

AWS_SESSION_TOKEN = "IQoJb3JpZ2luX2vJEF4aDmFwLXNvDXRoR2FzdC0xIKgwRgIHA...pdqQU9K6DFFV/Ddohvs6PNsNumnL+3IrN+1u403J2SCfjtWvZvjy7/gzY44PAURZcF9mqahUcZ+k93nAWUXLToydyO+zF9ax91G3Qkc1DBX94/YLmtsE"

AWS_REGION = "us-east-1"

Step 5: Start the app

streamlit run app.py

# Code Overview and Purpose of Each Script/File
agent_v2.py (AI Orchestration & Tool Engine): Configures the reasoning agent powered by Amazon Bedrock (Claude 3.5 Sonnet) and Strands. Registers tool functions for inventory querying, meal planning, DynamoDB state management, user dietary memory, and autonomous grocery cart fulfillment.

app.py (Interactive Streamlit Dashboard): Serves as the primary user interface. Implements a responsive 3-column dashboard that provides real-time pantry inventory visibility, an interactive chat interface with the AI assistant, and a live cart preview with one-click supermarket checkout.

grocery_api.py (Supermarket Fulfillment Client): Simulates an online grocery store integration (FairPrice / RedMart). Implements catalog search, budget-aware cart staging, checkout processing, and persistence of confirmed orders to AWS DynamoDB.

monitoring_api.py (Telemetry & Observability): Tracks agent performance, system latency, and interaction telemetry across prompt turns, logging operational metrics for debugging and system evaluation.
