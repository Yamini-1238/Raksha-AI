
import streamlit as st
import librosa
import librosa.display
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import tempfile
import os
from supabase import create_client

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

# --------------------------------
# SUPABASE CONNECTION
# --------------------------------

try:
    supabase = create_client(
        st.secrets["supabase"]["url"],
        st.secrets["supabase"]["key"]
    )

    user = st.session_state.get("user")
    access_token = st.session_state.get("access_token")
    refresh_token = st.session_state.get("refresh_token")

    if not user or not access_token or not refresh_token:
        st.error("Please login to Raksha-AI first.")
        st.stop()

    supabase.auth.set_session(access_token, refresh_token)

    if isinstance(user, dict):
        user_id = user.get("id")
    else:
        user_id = user.id

    if not user_id:
        st.error("User ID not found. Please login again.")
        st.stop()

except Exception as e:
    st.error(f"Supabase connection error: {e}")
    st.stop()


# --------------------------------
# SHOW SAVED HISTORY
# --------------------------------

st.subheader("📚 Audio Analysis History")

try:
    history = (
        supabase.table("audio_history")
        .select("*")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
    )

    if history.data:
        st.dataframe(
            pd.DataFrame(history.data),
            use_container_width=True
        )
    else:
        st.info("No saved audio history yet.")

except Exception as e:
    st.error(f"History loading error: {e}")


# --------------------------------
# AUDIO UPLOAD
# --------------------------------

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
                    st.stop()

                duration = librosa.get_duration(
                    y=y,
                    sr=sr
                )

                mfcc = librosa.feature.mfcc(
                    y=y,
                    sr=sr,
                    n_mfcc=13
                )

                mfcc_mean = np.mean(mfcc, axis=1)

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

                csv_data = feature_data.to_csv(
                    index=False
                ).encode("utf-8")

                st.download_button(
                    "Download MFCC Features (CSV)",
                    data=csv_data,
                    file_name="raksha_audio_features.csv",
                    mime="text/csv"
                )

                # --------------------------------
                # SAVE HISTORY TO SUPABASE
                # --------------------------------

                try:
                    supabase.table("audio_history").insert({
                        "user_id": user_id,
                        "file_name": audio_file.name,
                        "duration_seconds": float(duration),
                        "top_sound_category": "MFCC Features Extracted",
                        "model_score": None
                    }).execute()

                    st.success(
                        "Audio history saved permanently to Supabase!"
                    )

                    st.info(
                        "Refresh the page to see the saved history."
                    )

                except Exception as db_error:
                    st.error(
                        f"History saving error: {db_error}"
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
