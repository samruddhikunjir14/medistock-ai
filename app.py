import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path
from medistock import (
    load_inventory, build_forecasts, build_expiry_alerts,
    build_redistribution, build_procurement, build_decisions
)

st.set_page_config(page_title="MediStock AI", page_icon="🏥", layout="wide")
st.title("🏥 MediStock AI")
st.caption("Medicine Supply Intelligence • Simulated data • Decision support prototype")

DATA_PATH = Path(__file__).parent / "data" / "inventory.csv"
inventory = load_inventory(DATA_PATH)
forecasts = build_forecasts(inventory)
expiry = build_expiry_alerts(inventory)
transfers = build_redistribution(inventory, forecasts)
procurement = build_procurement(inventory, forecasts)
decisions = build_decisions(forecasts, expiry, transfers, procurement)

with st.sidebar:
    st.header("Control panel")
    st.info("This demo uses synthetic hospital inventory records. It is not connected to real hospitals or patients.")
    facility_filter = st.multiselect(
        "Facilities", sorted(inventory["facility"].unique()),
        default=sorted(inventory["facility"].unique())
    )
    medicine_filter = st.multiselect(
        "Medicines", sorted(inventory["medicine"].unique()),
        default=sorted(inventory["medicine"].unique())
    )
    st.divider()
    st.caption("MediStock AI · Hack2Skill PromptWars X")

filtered = inventory[
    inventory["facility"].isin(facility_filter) &
    inventory["medicine"].isin(medicine_filter)
]
filtered_forecasts = forecasts[
    forecasts["facility"].isin(facility_filter) &
    forecasts["medicine"].isin(medicine_filter)
]
filtered_expiry = expiry[
    expiry["facility"].isin(facility_filter) &
    expiry["medicine"].isin(medicine_filter)
]
filtered_transfers = transfers[
    transfers["from_facility"].isin(facility_filter) &
    transfers["to_facility"].isin(facility_filter) &
    transfers["medicine"].isin(medicine_filter)
]
filtered_procurement = procurement[
    procurement["facility"].isin(facility_filter) &
    procurement["medicine"].isin(medicine_filter)
]

stockout_count = int((filtered_forecasts["risk_level"] == "High").sum())
expiry_count = int((filtered_expiry["expiry_status"] != "OK").sum())
transfer_count = len(filtered_transfers)
procure_count = int((filtered_procurement["recommended_order"] > 0).sum())

c1, c2, c3, c4 = st.columns(4)
c1.metric("High stockout risks", stockout_count)
c2.metric("Expiry alerts", expiry_count)
c3.metric("Transfer proposals", transfer_count)
c4.metric("Procurement actions", procure_count)

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "Overview", "Stockout forecast", "Expiry intelligence",
    "Redistribution", "Procurement & decisions"
])

with tab1:
    st.subheader("Inventory snapshot")
    total_units = int(filtered["current_stock"].sum())
    st.metric("Total units on hand", f"{total_units:,}")
    by_facility = filtered.groupby("facility", as_index=False)["current_stock"].sum()
    if not by_facility.empty:
        st.plotly_chart(px.bar(by_facility, x="facility", y="current_stock",
                               title="Current stock by facility", color="facility"),
                        use_container_width=True)
    st.dataframe(filtered, use_container_width=True, hide_index=True)

with tab2:
    st.subheader("Predictive stockout intelligence")
    st.write("Estimated days until stockout are calculated from recent average daily consumption and current stock.")
    st.dataframe(filtered_forecasts.sort_values("days_until_stockout"),
                 use_container_width=True, hide_index=True)
    if not filtered_forecasts.empty:
        chart = filtered_forecasts.copy()
        chart["days_until_stockout"] = chart["days_until_stockout"].clip(upper=60)
        st.plotly_chart(px.bar(chart, x="medicine", y="days_until_stockout",
                               color="risk_level", facet_col="facility",
                               facet_col_wrap=3, title="Estimated days of stock remaining"),
                        use_container_width=True)

with tab3:
    st.subheader("Medicine expiry intelligence")
    st.write("Alerts use the expiry date and current stock. Always verify batch records before taking action.")
    st.dataframe(filtered_expiry.sort_values("days_to_expiry"),
                 use_container_width=True, hide_index=True)

with tab4:
    st.subheader("Smart resource redistribution")
    st.write("Proposals preserve the donor's safety stock and exclude batches too close to expiry for the estimated transit time.")
    if filtered_transfers.empty:
        st.success("No transfer proposals for the selected filters.")
    else:
        st.dataframe(filtered_transfers, use_container_width=True, hide_index=True)
    st.caption("These are simulated proposals only. No transfer or order is placed.")

with tab5:
    st.subheader("Intelligent procurement planning")
    st.dataframe(filtered_procurement.sort_values("recommended_order", ascending=False),
                 use_container_width=True, hide_index=True)
    st.subheader("AI decision intelligence")
    if decisions.empty:
        st.info("No decision notes for the selected filters.")
    else:
        selected_decisions = decisions[
            decisions["facility"].isin(facility_filter) &
            decisions["medicine"].isin(medicine_filter)
        ]
        for row in selected_decisions.itertuples():
            st.warning(f"**{row.priority} · {row.facility} · {row.medicine}** — {row.explanation}")
            st.caption(f"Suggested next step: {row.recommendation}")

st.divider()
st.caption("Prototype only. Forecasts are heuristic estimates on synthetic data, not validated clinical or operational recommendations.")
