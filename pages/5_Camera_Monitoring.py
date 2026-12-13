
import streamlit as st
import cv2
import numpy as np
from PIL import Image

st.set_page_config(
    page_title="Raksha-AI Camera Monitoring",
    page_icon="📹",
    layout="wide"
)

st.title("📹 Raksha-AI Camera Monitoring")
st.subheader("Image Processing Prototype")

st.info(
    "Prototype only: This module processes uploaded test images. "
    "It does not identify people or determine suspicious behaviour."
)

uploaded_image = st.file_uploader(
    "Upload a sample image",
    type=["jpg", "jpeg", "png"]
)

if uploaded_image is not None:

    image = Image.open(uploaded_image).convert("RGB")

    image_array = np.array(image)

    st.subheader("Original Image")
    st.image(image, use_container_width=True)

    if st.button("Process Image"):

        # Convert RGB to grayscale
        gray_image = cv2.cvtColor(
            image_array,
            cv2.COLOR_RGB2GRAY
        )

        # Apply Gaussian Blur
        blurred_image = cv2.GaussianBlur(
            gray_image,
            (5, 5),
            0
        )

        # Apply edge detection
        edges = cv2.Canny(
            blurred_image,
            100,
            200
        )

        col1, col2 = st.columns(2)

        with col1:
            st.subheader("Grayscale Image")
            st.image(
                gray_image,
                use_container_width=True
            )

        with col2:
            st.subheader("Edge Detection")
            st.image(
                edges,
                use_container_width=True
            )

        st.success("Image processing completed!")

        st.caption(
            "Image processing results are not evidence of danger "
            "or suspicious activity."
        )

else:
    st.warning("Please upload a test image.")
