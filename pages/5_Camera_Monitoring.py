
import streamlit as st
import cv2
import numpy as np
import pandas as pd
from PIL import Image
from ultralytics import YOLO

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

# Load YOLO model
@st.cache_resource
def load_model():
    return YOLO("yolov8n.pt")

uploaded_image = st.file_uploader(
    "Upload a test image",
    type=["jpg", "jpeg", "png"]
)

confidence = st.slider(
    "Detection Confidence",
    min_value=0.10,
    max_value=0.95,
    value=0.40,
    step=0.05
)

if uploaded_image is not None:

    image = Image.open(uploaded_image).convert("RGB")
    image_array = np.array(image)

    st.subheader("Original Image")
    st.image(image, use_container_width=True)

    if st.button("Run AI Person Detection"):

        try:
            with st.spinner("AI model is analyzing the image..."):

                model = load_model()

                results = model.predict(
                    source=image_array,
                    conf=confidence,
                    classes=[0],
                    verbose=False
                )

                result = results[0]

                detected_image = result.plot()
                detected_image = cv2.cvtColor(
                    detected_image,
                    cv2.COLOR_BGR2RGB
                )

                boxes = result.boxes
                people_count = len(boxes)

                col1, col2 = st.columns(2)

                with col1:
                    st.subheader("AI Detection Result")
                    st.image(
                        detected_image,
                        use_container_width=True
                    )

                with col2:
                    st.subheader("Detection Summary")

                    st.metric(
                        "People Detected",
                        people_count
                    )

                    st.metric(
                        "Detection Confidence",
                        f"{confidence * 100:.0f}%"
                    )

                # Prepare detection details
                detection_data = []

                for box in boxes:
                    detection_data.append({
                        "Class": "Person",
                        "Confidence": round(
                            float(box.conf[0]), 3
                        )
                    })

                if detection_data:
                    st.subheader("Detection Details")
                    st.dataframe(
                        pd.DataFrame(detection_data),
                        use_container_width=True
                    )
                else:
                    st.warning(
                        "No people detected in this image."
                    )

                st.success("AI image analysis completed!")

                st.caption(
                    "Detection results may be inaccurate. "
                    "They do not establish suspicious behaviour "
                    "or indicate an emergency."
                )

                # Download result
                result_image = Image.fromarray(detected_image)

                import io
                output = io.BytesIO()
                result_image.save(output, format="PNG")

                st.download_button(
                    "Download Detection Image",
                    data=output.getvalue(),
                    file_name="raksha_detection_result.png",
                    mime="image/png"
                )

        except Exception as e:
            st.error(f"Camera Analysis Error: {e}")

else:
    st.warning("Please upload a test image.")
