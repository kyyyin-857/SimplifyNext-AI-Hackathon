# NOTE: this doesn't run in VS Code, after you get into the virtual environment of this project folder, type this command: streamlit run app.py

import streamlit as st
import pandas as pd
import boto3
from agent_v2 import pantry_agent

st.set_page_config(page_title="PantryPal", layout="wide")
st.title("🍳 PantryPal — Household AI Agent")

dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
pantry_table = dynamodb.Table("Pantry")

col1, col2 = st.columns([1, 1])

with col1:
    st.header("📦 Pantry Inventory")
    if st.button("🔄 Refresh Pantry"):
        st.rerun()
        
    items = pantry_table.scan().get("Items", [])
    if items:
        df = pd.DataFrame(items)[["name", "quantity", "unit", "expiry"]]
        st.dataframe(df, use_container_width=True)
    else:
        st.info("Pantry is empty.")

with col2:
    st.header("💬 PantryPal Assistant")
    
    if "messages" not in st.session_state:
        st.session_state.messages = []

    for msg in st.session_state.messages:
        st.chat_message(msg["role"]).write(msg["content"])

    user_input = st.chat_input("Ask what to cook or log what you bought...")
    if user_input:
        st.session_state.messages.append({"role": "user", "content": user_input})
        st.chat_message("user").write(user_input)
        
        with st.spinner("Thinking..."):
            response = pantry_agent(user_input)
            response_text = str(response)
            st.session_state.messages.append({"role": "assistant", "content": response_text})
            st.chat_message("assistant").write(response_text)

import time
from monitoring import log_agent_turn

# Inside your message sending / chat input handler:
if user_prompt:
    start_time = time.time()
    
    # 1. Call your AWS Bedrock / Strands agent logic
    agent_response = agent.run(user_prompt) 
    
    end_time = time.time()
    latency = end_time - start_time
    
    # 2. Log observability metrics
    log_agent_turn(prompt=user_prompt, response=agent_response, latency=latency)
