
import streamlit as st
from datetime import datetime

st.set_page_config(
    page_title="Emergency Alert",
    page_icon="🚨",
    layout="centered"
)

st.title("🚨 Raksha-AI Emergency Alert")
st.subheader("Emergency Alert Demo")

st.warning(
    "DEMO ONLY: This page does not contact emergency services "
    "or send messages to anyone."
)

# Session state
if "alert_history" not in st.session_state:
    st.session_state.alert_history = []

st.subheader("Create Demo Alert")

name = st.text_input(
    "Your Name",
    placeholder="Enter test name"
)

location = st.text_input(
    "Test Location",
    placeholder="Example: India Gate, New Delhi"
)

emergency_type = st.selectbox(
    "Select Demo Alert Type",
    [
        "General Emergency",
        "Need Assistance",
        "Medical Assistance",
        "Feeling Unsafe"
    ]
)

confirm = st.checkbox(
    "I understand this is only a demonstration."
)

if st.button("Generate Demo Alert", type="primary"):

    if not name.strip() or not location.strip():
        st.warning("Please enter your name and test location.")

    elif not confirm:
        st.warning("Please confirm that you understand this is a demo.")

    else:
        alert = {
            "name": name.strip(),
            "location": location.strip(),
            "type": emergency_type,
            "time": datetime.now().strftime("%d-%m-%Y %I:%M:%S %p")
        }

        st.session_state.alert_history.insert(0, alert)

        st.success("Demo alert generated successfully!")

# Display alert history
st.divider()
st.subheader("Demo Alert History")

if st.session_state.alert_history:

    for index, alert in enumerate(
        st.session_state.alert_history,
        start=1
    ):

        with st.container(border=True):

            st.write(f"**Demo Alert #{index}**")
            st.write(f"Name: {alert['name']}")
            st.write(f"Location: {alert['location']}")
            st.write(f"Alert Type: {alert['type']}")
            st.write(f"Time: {alert['time']}")

else:
    st.info("No demo alerts generated yet.")

st.caption(
    "This is a software prototype, not a real emergency service."
)
