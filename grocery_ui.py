"""
Add this block into app.py to wire in Grocery Store API + Add to Cart).

1. Add near your other imports at the top of app.py:

    from grocery_api import (
        MockGroceryStoreClient,
        build_cart_within_budget,
        log_order_to_dynamodb,
    )

2. Add this as a new section, e.g. below your existing col1/col2 layout
   (or as a third column: col1, col2, col3 = st.columns([1, 1, 1])).
"""

import streamlit as st
from grocery_api import (
    MockGroceryStoreClient,
    build_cart_within_budget,
    log_order_to_dynamodb,
)


def render_grocery_section(low_stock_items):
    """
    low_stock_items: list of {"name": str, "quantity": int} that pantry_agent has flagged as low/expiring.
    Call this with items derived from the pantry_table scan already in app.py.
    """
    st.header("🛒 Auto-Restock")
    st.caption("Simulated FairPrice/RedMart integration")

    budget = st.number_input("Weekly grocery budget (SGD)", min_value=0.0, value=30.0, step=5.0)

    if not low_stock_items:
        st.info("Nothing low on stock right now.")
        return

    st.write("Items suggested for restock:")
    for item in low_stock_items:
        st.write(f"- {item['name']} (need {item['quantity']})")

    if st.button("🧮 Build cart within budget"):
        client = MockGroceryStoreClient(store_name="FairPrice (mock)")
        result = build_cart_within_budget(client, low_stock_items, budget)
        st.session_state["grocery_cart_result"] = result

    result = st.session_state.get("grocery_cart_result")
    if result:
        if result["cart"]:
            st.subheader("Cart preview")
            for ci in result["cart"]:
                st.write(f"- {ci.product.name} x{ci.quantity} — ${ci.line_total:.2f}")
            st.write(f"**Subtotal: ${result['subtotal']:.2f} / ${result['budget']:.2f} budget**")
        if result["skipped"]:
            st.warning("Skipped: " + ", ".join(result["skipped"]))

        if result["cart"] and st.button("Add to Cart / Checkout"):
            client = MockGroceryStoreClient(store_name="FairPrice (mock)")
            checkout_result = client.checkout(result["cart"])
            try:
                log_order_to_dynamodb(checkout_result)
            except Exception as e:
                st.warning(f"Order placed, but logging to DynamoDB failed: {e}")
            st.success(f"{checkout_result.message} Order ID: {checkout_result.order_id}")
            del st.session_state["grocery_cart_result"]
