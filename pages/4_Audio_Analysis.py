
import streamlit as st
import librosa
import librosa.display
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import tempfile
import os

st.set_page_config(
    page_title="Raksha-AI Audio Analysis",
    page_icon="🎙️",
    layout="wide"
)

st.title("🎙️ Raksha-AI Audio Analysis")
st.subheader("Audio Feature Extraction")

st.info(
    "Prototype only: This module extracts audio features. "
    "It does not detect real emergencies or distress."
)

audio_file = st.file_uploader(
    "Upload an audio sample",
    type=["wav", "mp3", "ogg"]
)

if audio_file is not None:

    st.audio(audio_file)

    if st.button("Extract Audio Features"):

        temp_path = None

        try:
            with st.spinner("Extracting audio features..."):

                suffix = os.path.splitext(audio_file.name)[1]

                with tempfile.NamedTemporaryFile(
                    delete=False,
                    suffix=suffix
                ) as temp_file:

                    temp_file.write(audio_file.getvalue())
                    temp_path = temp_file.name

                y, sr = librosa.load(
                    temp_path,
                    sr=22050,
                    mono=True
                )

                if len(y) == 0:
                    st.error("Audio file is empty.")

                else:
                    duration = librosa.get_duration(
                        y=y,
                        sr=sr
                    )

                    # Extract MFCC features
                    mfcc = librosa.feature.mfcc(
                        y=y,
                        sr=sr,
                        n_mfcc=13
                    )

                    # Calculate average of each MFCC
                    mfcc_mean = np.mean(mfcc, axis=1)

                    # Prepare feature table
                    feature_data = pd.DataFrame({
                        "MFCC Feature": [
                            f"MFCC_{i+1}" for i in range(13)
                        ],
                        "Average Value": mfcc_mean
                    })

                    st.success("Feature extraction completed!")

                    st.metric(
                        "Audio Duration",
                        f"{duration:.2f} seconds"
                    )

                    st.subheader("MFCC Feature Values")

                    st.dataframe(
                        feature_data,
                        use_container_width=True
                    )

                    # MFCC visualization
                    st.subheader("MFCC Visualization")

                    fig, ax = plt.subplots(figsize=(12, 4))

                    librosa.display.specshow(
                        mfcc,
                        sr=sr,
                        x_axis="time",
                        ax=ax
                    )

                    ax.set_title("MFCC Features")
                    ax.set_ylabel("MFCC Coefficients")

                    st.pyplot(fig)
                    plt.close(fig)

                    # Download extracted features
                    csv_data = feature_data.to_csv(
                        index=False
                    ).encode("utf-8")

                    st.download_button(
                        "Download MFCC Features (CSV)",
                        data=csv_data,
                        file_name="raksha_audio_features.csv",
                        mime="text/csv"
                    )

                    st.info(
                        "These numerical features can be prepared "
                        "for future machine-learning experiments. "
                        "They are not an emergency classification."
                    )

        except Exception as e:
            st.error(f"Audio Error: {e}")

        finally:
            if temp_path and os.path.exists(temp_path):
                os.remove(temp_path)

else:
    st.warning("Upload an audio sample to begin.")
