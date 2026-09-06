# NOTE: this doesn't run in VS Code, after you get into the virtual environment of this project folder, type this command: streamlit run app.py

import time
import streamlit as st
import pandas as pd
import boto3

from agent_v2 import pantry_agent, active_cart
from monitoring import log_agent_turn
from grocery_api import (
    MockGroceryStoreClient,
    build_cart_within_budget,
    log_order_to_dynamodb,
)

# 1. Page Configuration
st.set_page_config(page_title="PantryPal", layout="wide")
st.title("🍳 PantryPal — Household AI Agent")

# 2. AWS DynamoDB Resource Setup
dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
pantry_table = dynamodb.Table("Pantry")

# 3. UI Layout
col1, col2, col3 = st.columns([1, 1, 1])

# --- Column 1: Inventory Management ---
with col1:
    st.header("📦 Pantry Inventory")
    if st.button("🔄 Refresh Pantry"):
        st.rerun()

    # Safely scan DynamoDB with fallback for offline/missing credentials
    try:
        items = pantry_table.scan().get("Items", [])
        if items:
            df = pd.DataFrame(items)
            cols = [c for c in ["name", "quantity", "unit", "expiry"] if c in df.columns]
            st.dataframe(df[cols] if cols else df, use_container_width=True)
        else:
            st.info("Pantry is empty.")
    except Exception as e:
        st.warning("AWS Credentials not detected. Running UI in offline mode.")
        st.error(f"AWS Error: {e}")

    # User Preferences
    st.divider()
    st.subheader("🧠 Stored Memory & Preferences")
    try:
        pref_table = dynamodb.Table("UserPreferences")
        pref_item = pref_table.get_item(Key={"user_id": "default_user"}).get("Item", {})
        
        # Filter out the internal partition key
        display_prefs = {k: v for k, v in pref_item.items() if k != "user_id"}
        
        if display_prefs:
            for k, v in display_prefs.items():
                st.write(f"- **{k.replace('_', ' ').title()}:** {v}")
            
            if st.button("🗑️ Clear Preferences"):
                pref_table.delete_item(Key={"user_id": "default_user"})
                st.success("Preferences wiped!")
                st.rerun()
        else:
            st.caption("No specific preferences recorded yet. Tell the assistant in chat (e.g., 'We don't eat beef').")
    except Exception as e:
        st.caption(f"Preferences table unavailable: {e}")

# --- Column 2: AI Assistant Chat & Monitoring ---
with col2:
    st.header("💬 PantryPal Assistant")

    if "messages" not in st.session_state:
        st.session_state.messages = []

    # Display previous chat history
    for msg in st.session_state.messages:
        st.chat_message(msg["role"]).write(msg["content"])

    # Chat Input Handler
    user_input = st.chat_input("Ask what to cook, log what you bought or edit items in your grocery cart...")
    if user_input:
        # Render user prompt
        st.session_state.messages.append({"role": "user", "content": user_input})
        st.chat_message("user").write(user_input)

        with st.spinner("Thinking..."):
            start_time = time.time()

            # Call AI Agent
            try:
                response = pantry_agent(user_input)
                response_text = str(response)
            except Exception as err:
                response_text = f"Error generating response: {err}"

            end_time = time.time()
            latency = end_time - start_time

            # Log Observability Metrics
            try:
                log_agent_turn(prompt=user_input, response=response_text, latency=latency)
            except Exception as log_err:
                st.caption(f"Telemetry logging bypassed: {log_err}")

            # Render assistant response
            st.session_state.messages.append({"role": "assistant", "content": response_text})
            st.chat_message("assistant").write(response_text)

            # Auto-refresh UI so Column 3 reflects any agent cart changes immediately
            st.rerun()

# --- Column 3: Active Cart & Store Fulfillment ---
with col3:
    st.header("🛒 Active Grocery Cart")
    st.caption("FairPrice Online (Simulated Integration)")

    # Show live items added by agent tool calls
    if active_cart:
        st.subheader("Items in Basket")
        total = 0.0
        for item in active_cart:
            st.write(f"- **{item.product.name}** x{item.quantity} — `${item.line_total:.2f}` SGD")
            total += item.line_total
        st.divider()
        st.write(f"### Total: `${total:.2f}` SGD")

        if st.button("🚀 One-Click Checkout"):
            client = MockGroceryStoreClient(store_name="FairPrice Online (Mock)")
            order_result = client.checkout(active_cart)
            try:
                log_order_to_dynamodb(order_result)
            except Exception as e:
                st.caption(f"DynamoDB log bypassed: {e}")

            st.success(f"✅ {order_result.message}")
            st.info(f"Order ID: #{order_result.order_id}")
            active_cart.clear()
            st.rerun()
    else:
        st.info("Your shopping cart is currently empty. Ask the assistant in chat to restock missing ingredients or add items!")

    # Display past orders from DynamoDB
    st.divider()
    st.subheader("📋 Order History")
    try:
        orders_table = dynamodb.Table("GroceryOrders")
        recent_orders = orders_table.scan().get("Items", [])
        if recent_orders:
            orders_df = pd.DataFrame(recent_orders)
            cols = [c for c in ["order_id", "store", "total", "status"] if c in orders_df.columns]
            st.dataframe(orders_df[cols] if cols else orders_df, use_container_width=True)

             # --- Clear Orders Button ---
            if st.button("🗑️ Clear Order History"):
                with orders_table.batch_writer() as batch:
                    for order in recent_orders:
                        batch.delete_item(Key={"order_id": order["order_id"]})
                st.success("Order history cleared!")
                st.rerun()
            
        else:
            st.caption("No confirmed orders logged yet.")
    except Exception:
        st.caption("Orders table not yet provisioned in DynamoDB.")
