
import streamlit as st
import pandas as pd
from datetime import datetime

st.set_page_config(
    page_title="Raksha-AI Notifications",
    page_icon="🔔",
    layout="wide"
)

st.title("🔔 Raksha-AI Smart Notification Center")
st.subheader("AI Activity & Notification Updates")

st.info(
    "Prototype only: Notifications are displayed inside "
    "the app. They do not contact emergency services."
)

# SESSION STORAGE
if "notifications" not in st.session_state:
    st.session_state.notifications = []

# ADD NOTIFICATION
def add_notification(message, category):
    st.session_state.notifications.insert(0, {
        "Message": message,
        "Category": category,
        "Date & Time": datetime.now().strftime(
            "%d-%m-%Y %H:%M:%S"
        )
    })

# DEMO NOTIFICATIONS
st.header("➕ Create Test Notification")

col1, col2 = st.columns(2)

with col1:
    if st.button("📹 Camera Update"):
        add_notification(
            "Camera monitoring activity completed.",
            "Camera"
        )
        st.success("Camera notification added!")

with col2:
    if st.button("🎙️ Audio Update"):
        add_notification(
            "Audio analysis activity completed.",
            "Audio"
        )
        st.success("Audio notification added!")

if st.button("🛡️ System Update"):
    add_notification(
        "Raksha-AI system activity updated.",
        "System"
    )
    st.success("System notification added!")

# NOTIFICATION HISTORY
st.divider()
st.header("📋 Notification History")

notifications = st.session_state.notifications

col1, col2 = st.columns(2)

with col1:
    st.metric("Total Notifications", len(notifications))

with col2:
    st.metric(
        "Unread Notifications",
        len(notifications)
    )

if notifications:
    df = pd.DataFrame(notifications)

    st.dataframe(
        df,
        use_container_width=True,
        hide_index=True
    )

    csv = df.to_csv(index=False).encode("utf-8")

    st.download_button(
        "📥 Download Notification Report",
        data=csv,
        file_name="raksha_notifications.csv",
        mime="text/csv"
    )

    if st.button("🗑️ Clear Notifications"):
        st.session_state.notifications = []
        st.rerun()

else:
    st.info("No notifications yet. Create a test notification.")

st.divider()
st.caption("Raksha-AI | Smart Notification Center")
