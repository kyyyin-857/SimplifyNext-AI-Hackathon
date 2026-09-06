# NOTE: this doesn't run in VS Code, after you get into the virtual environment of this project folder, type this command: streamlit run app.py

import time
import streamlit as st
import pandas as pd
import boto3
from agent_v2 import pantry_agent
from monitoring import log_agent_turn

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
        df = pd.DataFrame(items)
        cols = [c for c in ["name", "quantity", "unit", "expiry"] if c in df.columns]
        st.dataframe(df[cols] if cols else df, use_container_width=True)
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
            start_time = time.time()
            
            # Execute agent call
            response = pantry_agent(user_input)
            response_text = str(response)
            
            latency = time.time() - start_time
            
            # Record observability metrics
            try:
                log_agent_turn(prompt=user_input, response=response_text, latency=latency)
            except Exception as e:
                print(f"[Monitoring Warning]: Failed to log metrics: {e}")

            st.session_state.messages.append({"role": "assistant", "content": response_text})
            st.chat_message("assistant").write(response_text)
