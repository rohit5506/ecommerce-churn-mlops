import os

import pandas as pd
import requests
import streamlit as st

ORDER_API_URL = os.getenv("ORDER_API_URL", "http://order-api:8000").rstrip("/")

st.set_page_config(page_title="E-Commerce Storefront", layout="wide")
st.title("E-Commerce Storefront & Order Management")

tab_orders, tab_new_order, tab_customers = st.tabs(
    ["Orders", "Submit New Order", "Customer Spend Summary"]
)

with tab_orders:
    st.subheader("Recent Orders")
    if st.button("Refresh Orders"):
        st.rerun()
    try:
        resp = requests.get(f"{ORDER_API_URL}/orders", timeout=5)
        resp.raise_for_status()
        orders = resp.json()
        if orders:
            df = pd.DataFrame(orders)
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.info("No orders found.")
    except requests.RequestException as exc:
        st.error(f"Failed to load orders from {ORDER_API_URL}: {exc}")

with tab_new_order:
    st.subheader("Create Order")
    with st.form("create_order_form", clear_on_submit=True):
        customer_name = st.text_input("Customer Name", placeholder="Jane Doe")
        customer_email = st.text_input("Customer Email", placeholder="jane@example.com")
        order_total = st.number_input("Order Total ($)", min_value=0.01, value=49.99, step=1.0)
        status = st.selectbox("Status", ["pending", "completed", "shipped", "cancelled"])
        is_churn_risk = st.checkbox("Flag as Churn Risk", value=False)
        submitted = st.form_submit_button("Submit Order")

    if submitted:
        if not customer_name.strip() or not customer_email.strip():
            st.warning("Customer name and email are required.")
        else:
            payload = {
                "customer_name": customer_name.strip(),
                "customer_email": customer_email.strip(),
                "order_total": float(order_total),
                "status": status,
                "is_churn_risk": is_churn_risk,
            }
            try:
                resp = requests.post(f"{ORDER_API_URL}/orders", json=payload, timeout=5)
                resp.raise_for_status()
                created = resp.json()
                st.success(f"Order #{created['id']} created for {created['customer_name']} (${created['order_total']:.2f}).")
            except requests.RequestException as exc:
                st.error(f"Failed to submit order: {exc}")

with tab_customers:
    st.subheader("Customer Spend Summaries")
    try:
        resp = requests.get(f"{ORDER_API_URL}/customers/summary", timeout=5)
        resp.raise_for_status()
        summaries = resp.json()
        if summaries:
            df_summary = pd.DataFrame(summaries)
            col1, col2, col3 = st.columns(3)
            col1.metric("Total Customers", len(df_summary))
            col2.metric("Churn-Risk Customers", int(df_summary["is_churn_risk"].sum()))
            col3.metric("Total Revenue", f"${df_summary['total_spend'].sum():,.2f}")
            st.dataframe(df_summary, use_container_width=True, hide_index=True)

            st.divider()
            st.subheader("Live ML Churn Scoring")
            options = {
                f"#{row['customer_id']} - {row['name']} ({row['email']})": int(row["customer_id"])
                for _, row in df_summary.iterrows()
            }
            selected_label = st.selectbox("Select Customer to Score", list(options.keys()))
            if st.button("Score Churn Risk"):
                cid = options[selected_label]
                try:
                    score_resp = requests.post(f"{ORDER_API_URL}/customers/{cid}/score", timeout=5)
                    score_resp.raise_for_status()
                    res = score_resp.json()
                    m1, m2, m3 = st.columns(3)
                    m1.metric("Churn Probability", f"{res['churn_probability'] * 100:.1f}%")
                    m2.metric("Churn Risk", "HIGH RISK" if res["is_churn_risk"] else "LOW RISK")
                    m3.metric("Model Source", "MLflow @champion" if res["model_loaded"] else "Heuristic Fallback")
                except requests.RequestException as exc:
                    st.error(f"Failed to score customer: {exc}")
        else:
            st.info("No customer summaries available.")
    except requests.RequestException as exc:
        st.error(f"Failed to load customer summaries: {exc}")
