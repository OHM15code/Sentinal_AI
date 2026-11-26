import streamlit as st
import requests
import pandas as pd
import json

# ── Page Configuration ────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Chicago Crime Predictor & LLM Intelligence",
    page_icon="🚔",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ── Custom Styling ────────────────────────────────────────────────────────────
st.markdown("""
<style>
    .metric-card {
        background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%);
        border: 1px solid #334155;
        border-radius: 12px;
        padding: 20px;
        color: white;
        margin-bottom: 20px;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.2);
    }
    .prediction-title {
        font-size: 0.9rem;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: #94a3b8;
        margin-bottom: 4px;
    }
    .prediction-value {
        font-size: 1.8rem;
        font-weight: 800;
        color: #38bdf8;
    }
    .badge {
        display: inline-block;
        padding: 4px 10px;
        border-radius: 9999px;
        font-size: 0.8rem;
        font-weight: 600;
        background: #0284c7;
        color: white;
    }
    .badge-domestic {
        background: #e11d48;
    }
    .badge-public {
        background: #059669;
    }
</style>
""", unsafe_allow_html=True)

# ── Sidebar Configuration ─────────────────────────────────────────────────────
st.sidebar.title("⚙️ Backend Settings")
backend_url = st.sidebar.text_input("FastAPI Endpoint", value="http://127.0.0.1:8000")

# Check Backend Connection
try:
    health_resp = requests.get(f"{backend_url}/health", timeout=3)
    if health_resp.status_code == 200:
        health_data = health_resp.json()
        st.sidebar.success("🟢 Backend Connected")
        st.sidebar.caption(f"**Device:** {health_data.get('device', 'cpu').upper()}")
        st.sidebar.caption(f"**Target Classes:** {health_data.get('total_classes', 29)}")
    else:
        st.sidebar.warning(f"🟡 Backend Status: {health_resp.status_code}")
except Exception:
    st.sidebar.error("🔴 Backend Offline")
    st.sidebar.caption("Run: `uvicorn backend.main:app --reload`")

st.sidebar.markdown("---")
st.sidebar.subheader("💡 Incident Presets")

PRESETS = {
    "Auto Theft (Street)": {
        "month": 7,
        "day_of_week": "Friday",
        "hour": 23,
        "latitude": 41.8818,
        "longitude": -87.6231,
        "location_description": "STREET",
        "domestic": False,
        "description": "AUTOMOBILE"
    },
    "Domestic Battery (Apartment)": {
        "month": 11,
        "day_of_week": "Sunday",
        "hour": 20,
        "latitude": 41.7512,
        "longitude": -87.6421,
        "location_description": "APARTMENT",
        "domestic": True,
        "description": "DOMESTIC BATTERY SIMPLE"
    },
    "Residential Burglary": {
        "month": 4,
        "day_of_week": "Tuesday",
        "hour": 14,
        "latitude": 41.9214,
        "longitude": -87.6712,
        "location_description": "RESIDENCE",
        "domestic": False,
        "description": "FORCIBLE ENTRY"
    },
    "Retail Shoplifting": {
        "month": 12,
        "day_of_week": "Saturday",
        "hour": 16,
        "latitude": 41.8950,
        "longitude": -87.6240,
        "location_description": "DEPARTMENT STORE",
        "domestic": False,
        "description": "OVER $500"
    }
}

selected_preset = st.sidebar.selectbox("Load Example Incident", list(PRESETS.keys()))
if st.sidebar.button("Apply Preset"):
    st.session_state.incident = PRESETS[selected_preset]
    st.rerun()

# Initialize session state for incident input
if "incident" not in st.session_state:
    st.session_state.incident = PRESETS["Auto Theft (Street)"]

# ── Main Header ───────────────────────────────────────────────────────────────
st.title("🚔 Chicago Crime Classification & LLM Intelligence")
st.markdown(
    "Predict the **single primary crime category** using a **Hybrid DistilBERT + Structured MLP** model, "
    "and generate structured criminological **keypoints & decision explanations** using LLMs."
)
st.markdown("---")

# ── Input Form ────────────────────────────────────────────────────────────────
col_left, col_right = st.columns([1, 1], gap="large")

with col_left:
    st.subheader("📍 Incident Details & Location")

    location_options = [
        "STREET", "SIDEWALK", "APARTMENT", "RESIDENCE", "PARKING LOT",
        "ALLEY", "CTA TRAIN", "DEPARTMENT STORE", "GAS STATION", "RESTAURANT",
        "RESIDENCE PORCH/HALLWAY", "BAR OR TAVERN", "GROCERY FOOD STORE"
    ]
    cur_loc = st.session_state.incident["location_description"]
    loc_idx = location_options.index(cur_loc) if cur_loc in location_options else 0
    location_desc = st.selectbox("Location Type", location_options, index=loc_idx)

    description_text = st.text_input(
        "Incident Subtype / Description",
        value=st.session_state.incident["description"],
        help="Specific details, e.g., AUTOMOBILE, SIMPLE, FORCIBLE ENTRY, OVER $500, ARMED: HANDGUN"
    )

    is_domestic = st.toggle(
        "Domestic Incident (Interpersonal / Family)",
        value=st.session_state.incident["domestic"]
    )

with col_right:
    st.subheader("🕒 Temporal & Geographic Information")

    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    cur_day = st.session_state.incident["day_of_week"]
    day_idx = days.index(cur_day) if cur_day in days else 4
    day_of_week = st.selectbox("Day of Week", days, index=day_idx)

    c_m, c_h = st.columns(2)
    with c_m:
        month = st.slider("Month (1 - 12)", min_value=1, max_value=12, value=int(st.session_state.incident["month"]))
    with c_h:
        hour = st.slider("Hour of Day (0 - 23)", min_value=0, max_value=23, value=int(st.session_state.incident["hour"]))

    c_lat, c_lon = st.columns(2)
    with c_lat:
        lat = st.number_input("Latitude", value=float(st.session_state.incident["latitude"]), format="%.6f")
    with c_lon:
        lon = st.number_input("Longitude", value=float(st.session_state.incident["longitude"]), format="%.6f")

# Construct payload
payload = {
    "month": month,
    "day_of_week": day_of_week,
    "hour": hour,
    "latitude": lat,
    "longitude": lon,
    "location_description": location_desc,
    "domestic": is_domestic,
    "description": description_text
}

st.markdown("---")

# ── Action Buttons ────────────────────────────────────────────────────────────
b1, b2, b3 = st.columns([2, 1, 1])
with b1:
    btn_full = st.button("🚀 Run Full Intelligence (Predict + Explain + Keypoints)", type="primary", use_container_width=True)
with b2:
    btn_predict = st.button("🎯 Predict Crime Type", use_container_width=True)
with b3:
    btn_keypoints = st.button("📋 Extract Keypoints", use_container_width=True)

# ── Handlers ──────────────────────────────────────────────────────────────────

if btn_predict:
    with st.spinner("Executing Hybrid DistilBERT model inference..."):
        try:
            res = requests.post(f"{backend_url}/predict", json=payload, timeout=15)
            if res.status_code == 200:
                data = res.json()
                st.success("Prediction complete!")
                st.markdown(f"""
                <div class="metric-card">
                    <div class="prediction-title">Predicted Primary Crime Category</div>
                    <div class="prediction-value">{data['predicted_primary_type']}</div>
                </div>
                """, unsafe_allow_html=True)
            else:
                st.error(f"Error {res.status_code}: {res.text}")
        except Exception as e:
            st.error(f"Failed to connect to backend: {e}")

if btn_keypoints:
    with st.spinner("Extracting incident keypoints via LLM..."):
        try:
            res = requests.post(f"{backend_url}/extract-keypoints", json=payload, timeout=25)
            if res.status_code == 200:
                data = res.json()
                st.success("Keypoints Extracted!")
                st.markdown(data.get("formatted_report", "No report generated."))
            else:
                st.error(f"Error {res.status_code}: {res.text}")
        except Exception as e:
            st.error(f"Failed to connect to backend: {e}")

if btn_full:
    with st.spinner("Running full intelligence pipeline (Inference + Explanation + Keypoints)..."):
        try:
            res = requests.post(f"{backend_url}/predict-and-explain", json=payload, timeout=30)
            if res.status_code == 200:
                data = res.json()
                pred = data.get("prediction", {})
                expl = data.get("explanation", {})
                kp = data.get("keypoints", {})

                st.success("Intelligence Analysis Complete!")

                # Top Row: Prediction Summary Cards
                c_pred, c_risk = st.columns(2)
                with c_pred:
                    st.metric("Predicted Primary Type", pred.get("predicted_primary_type", "Unknown"))
                with c_risk:
                    st.metric("Assessed Threat Risk", expl.get("risk_assessment", "Standard"))

                # Display Tabs for clean organization
                tab_report, tab_explanation, tab_keypoints, tab_raw = st.tabs([
                    "📄 Full Intelligence Report",
                    "🎯 Prediction Decision Rationale",
                    "📋 Incident Keypoints",
                    "🔍 Raw JSON Response"
                ])

                with tab_report:
                    st.markdown(data.get("formatted_report", ""))

                with tab_explanation:
                    st.subheader("Why was this category predicted?")
                    st.write(expl.get("decision_summary", ""))
                    st.markdown("#### Primary Drivers:")
                    for f in expl.get("primary_contributing_factors", []):
                        st.markdown(f"- **{f}**")

                with tab_keypoints:
                    st.subheader("Incident Keypoints Breakdown")
                    st.write(f"**Executive Summary:** {kp.get('incident_summary')}")
                    st.markdown("#### High-Level Takeaways:")
                    for t in kp.get("key_takeaways", []):
                        st.markdown(f"• {t}")

                    items = kp.get("keypoints", [])
                    if items:
                        df_items = pd.DataFrame(items)
                        df_items.columns = ["Category", "Incident Fact", "Prediction Influence"]
                        st.dataframe(df_items, use_container_width=True, hide_index=True)

                with tab_raw:
                    st.json(data)

            else:
                st.error(f"Backend Error ({res.status_code}): {res.text}")
        except Exception as e:
            st.error(f"Failed to communicate with backend: {e}")
