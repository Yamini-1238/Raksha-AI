
import streamlit as st
from datetime import datetime

st.set_page_config(
    page_title="Raksha-AI Dashboard",
    page_icon="🛡️",
    layout="wide"
)

# Custom CSS
st.markdown("""
<style>
.main-title {
    font-size: 38px;
    font-weight: bold;
    color: #2563EB;
}
.subtitle {
    font-size: 17px;
    color: gray;
}
.feature-card {
    padding: 20px;
    border-radius: 12px;
    border: 1px solid #dddddd;
    margin-bottom: 10px;
}
</style>
""", unsafe_allow_html=True)

# Header
st.markdown(
    '<div class="main-title">🛡️ Raksha-AI</div>',
    unsafe_allow_html=True
)

st.markdown(
    '<div class="subtitle">Your Smart Safety Companion</div>',
    unsafe_allow_html=True
)

st.divider()

# Welcome section
st.header("Welcome to Raksha-AI")

st.write(
    "An integrated prototype for route exploration, "
    "trusted contacts, demo alerts and audio/image analysis."
)

# Date and time
st.caption(
    "Dashboard opened: "
    + datetime.now().strftime("%d %B %Y, %I:%M %p")
)

st.divider()

# Feature cards
st.subheader("Explore Your Features")

col1, col2 = st.columns(2)

with col1:
    with st.container(border=True):
        st.subheader("🗺️ SafeRoute")
        st.write("Explore shortest walking routes.")
        st.page_link(
            "pages/1_SafeRoute.py",
            label="Open SafeRoute",
            icon="🗺️"
        )

    with st.container(border=True):
        st.subheader("📞 Emergency Contacts")
        st.write("Manage your trusted contacts.")
        st.page_link(
            "pages/2_Emergency_Contacts.py",
            label="Open Contacts",
            icon="📞"
        )

    with st.container(border=True):
        st.subheader("🚨 Emergency Alert")
        st.write("Generate a demonstration alert.")
        st.page_link(
            "pages/3_Emergency_Alert.py",
            label="Open Emergency Alert",
            icon="🚨"
        )

with col2:
    with st.container(border=True):
        st.subheader("🎙️ Audio Analysis")
        st.write("Explore audio features and visualizations.")
        st.page_link(
            "pages/4_Audio_Analysis.py",
            label="Open Audio Analysis",
            icon="🎙️"
        )

    with st.container(border=True):
        st.subheader("📹 Camera Monitoring")
        st.write("Process sample images.")
        st.page_link(
            "pages/5_Camera_Monitoring.py",
            label="Open Camera Monitoring",
            icon="📹"
        )

st.divider()

# Project status
st.subheader("Project Development Status")

st.write("Current version: Prototype 0.1")

st.progress(0.65)

st.caption(
    "Development is ongoing. Features are prototypes and "
    "have not been validated for real-world emergency use."
)

st.divider()

st.caption(
    "Raksha-AI | Student Innovation Project | Prototype"
)
