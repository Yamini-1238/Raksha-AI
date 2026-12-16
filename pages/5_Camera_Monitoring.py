
import streamlit as st
import cv2
import numpy as np
import pandas as pd
from PIL import Image
from ultralytics import YOLO
from datetime import datetime
import io

st.set_page_config(
    page_title="Raksha-AI Camera Monitoring",
    page_icon="📹",
    layout="wide"
)

st.title("📹 Raksha-AI Camera Monitoring")
st.subheader("AI-Based Person Detection")

st.info(
    "Prototype only: Detects people in uploaded images. "
    "It does not identify individuals or determine danger."
)

# SESSION HISTORY
if "camera_history" not in st.session_state:
    st.session_state.camera_history = []

# STORE LATEST RESULT
if "latest_camera_result" not in st.session_state:
    st.session_state.latest_camera_result = None

# LOAD MODEL
@st.cache_resource
def load_model():
    return YOLO("yolov8n.pt")

uploaded_image = st.file_uploader(
    "Upload a test image",
    type=["jpg", "jpeg", "png"]
)

confidence = st.slider(
    "Detection Confidence",
    0.10, 0.95, 0.40, 0.05
)

if uploaded_image is not None:

    image = Image.open(uploaded_image).convert("RGB")
    image_array = np.array(image)

    st.subheader("Original Image")
    st.image(image, use_container_width=True)

    if st.button("Run AI Person Detection"):

        try:
            with st.spinner("AI model is analyzing..."):

                model = load_model()

                results = model.predict(
                    source=image_array,
                    conf=confidence,
                    classes=[0],
                    verbose=False
                )

                result = results[0]
                detected_image = cv2.cvtColor(
                    result.plot(),
                    cv2.COLOR_BGR2RGB
                )

                people_count = len(result.boxes)

                # SAVE HISTORY
                history_entry = {
                    "File Name": uploaded_image.name,
                    "People Detected": people_count,
                    "Confidence": f"{confidence * 100:.0f}%",
                    "Model": "YOLOv8n",
                    "Date & Time": datetime.now().strftime(
                        "%d-%m-%Y %H:%M:%S"
                    )
                }

                st.session_state.camera_history.append(
                    history_entry
                )

                st.session_state.latest_camera_result = {
                    "image": detected_image,
                    "count": people_count
                }

        except Exception as e:
            st.error(f"Camera Analysis Error: {e}")

# SHOW LATEST RESULT
if st.session_state.latest_camera_result is not None:

    latest = st.session_state.latest_camera_result

    st.success("AI image analysis completed!")

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("AI Detection Result")
        st.image(
            latest["image"],
            use_container_width=True
        )

    with col2:
        st.subheader("Detection Summary")
        st.metric("People Detected", latest["count"])
        st.metric("Model", "YOLOv8n")

    output = io.BytesIO()
    Image.fromarray(latest["image"]).save(output, format="PNG")

    st.download_button(
        "Download Detection Image",
        data=output.getvalue(),
        file_name="raksha_detection_result.png",
        mime="image/png"
    )

# CAMERA HISTORY
st.divider()
st.header("📈 Camera Monitoring History")

history = st.session_state.camera_history

if history:

    history_df = pd.DataFrame(history)

    col1, col2 = st.columns(2)

    with col1:
        st.metric("Total Images Analyzed", len(history_df))

    with col2:
        st.metric(
            "Total People Detected",
            int(history_df["People Detected"].sum())
        )

    st.dataframe(
        history_df,
        use_container_width=True,
        hide_index=True
    )

    csv_data = history_df.to_csv(index=False).encode("utf-8")

    st.download_button(
        "📥 Download Camera History",
        data=csv_data,
        file_name="raksha_camera_history.csv",
        mime="text/csv"
    )

    if st.button("Clear Camera History"):
        st.session_state.camera_history = []
        st.session_state.latest_camera_result = None
        st.rerun()

else:
    st.info(
        "No history yet. Upload an image and run AI Person Detection."
    )

st.divider()

st.caption(
    "Raksha-AI | Camera Monitoring | YOLOv8"
)
# =====================================
# CAMERA DETECTION ANALYTICS
# =====================================

st.divider()
st.header("📊 Detection Analytics")

history = st.session_state.camera_history

if history:
    history_df = pd.DataFrame(history)

    st.subheader("People Detected Per Image")

    chart_data = history_df[
        ["File Name", "People Detected"]
    ].set_index("File Name")

    st.bar_chart(chart_data)

    st.subheader("Detection Report")

    st.write(
        "This report summarizes the person detection "
        "results from analyzed images."
    )

    st.dataframe(
        history_df,
        use_container_width=True,
        hide_index=True
    )

else:
    st.info("Run image detection to generate analytics.")
