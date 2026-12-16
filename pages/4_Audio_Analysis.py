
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
st.subheader("Edge-Acoustic Feature Analysis")

st.info(
    "Prototype only: This module extracts MFCC and "
    "Mel-Spectrogram features and predicts general sound "
    "categories using YAMNet. It does not confirm emergencies."
)

# =====================================
# YAMNET MODEL
# =====================================

@st.cache_resource(show_spinner=False)
def load_yamnet():
    import tensorflow_hub as hub

    model = hub.load("https://tfhub.dev/google/yamnet/1")

    class_map_path = model.class_map_path().numpy().decode("utf-8")
    class_names = pd.read_csv(class_map_path)

    return model, class_names


# =====================================
# OPTIONAL SUPABASE CONNECTION
# =====================================

supabase = None
user_id = None

try:
    secrets = st.secrets.get("supabase", {})
    supabase_url = secrets.get("url")
    supabase_key = secrets.get("key")

    user = st.session_state.get("user")
    access_token = st.session_state.get("access_token")
    refresh_token = st.session_state.get("refresh_token")

    if supabase_url and supabase_key and user and access_token and refresh_token:
        supabase = create_client(supabase_url, supabase_key)
        supabase.auth.set_session(access_token, refresh_token)

        if isinstance(user, dict):
            user_id = user.get("id")
        else:
            user_id = user.id

except Exception:
    supabase = None
    user_id = None

if not supabase or not user_id:
    st.warning(
        "Login unavailable. Audio analysis will still work, "
        "but permanent history saving is disabled."
    )


# =====================================
# AUDIO HISTORY
# =====================================

st.subheader("📚 Audio Analysis History")

if supabase and user_id:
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
else:
    st.info("Login to view permanently saved history.")


# =====================================
# AUDIO UPLOAD
# =====================================

audio_file = st.file_uploader(
    "Upload an audio sample",
    type=["wav", "mp3", "ogg"]
)

if audio_file is not None:

    st.audio(audio_file)

    if st.button("Run Audio Feature Analysis"):

        temp_path = None
        top_category = "Classification unavailable"
        top_score = None
        result_df = None

        try:
            with st.spinner("Analyzing audio..."):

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
                    raise ValueError("Audio file is empty.")

                duration = librosa.get_duration(
                    y=y,
                    sr=sr
                )

                # =====================================
                # MFCC EXTRACTION
                # =====================================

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

                # =====================================
                # MEL SPECTROGRAM
                # =====================================

                mel_spec = librosa.feature.melspectrogram(
                    y=y,
                    sr=sr,
                    n_mels=128
                )

                mel_db = librosa.power_to_db(
                    mel_spec,
                    ref=np.max
                )

                st.success("Audio feature extraction completed!")

                col1, col2 = st.columns(2)

                with col1:
                    st.metric(
                        "Audio Duration",
                        f"{duration:.2f} seconds"
                    )

                with col2:
                    st.metric(
                        "Sample Rate",
                        f"{sr} Hz"
                    )

                # =====================================
                # MFCC TABLE
                # =====================================

                st.divider()
                st.subheader("1. MFCC Feature Values")

                st.dataframe(
                    feature_data,
                    use_container_width=True
                )

                # =====================================
                # MFCC VISUALIZATION
                # =====================================

                st.subheader("2. MFCC Visualization")

                fig1, ax1 = plt.subplots(figsize=(12, 4))

                librosa.display.specshow(
                    mfcc,
                    sr=sr,
                    x_axis="time",
                    ax=ax1
                )

                ax1.set_title("MFCC Features")
                ax1.set_ylabel("MFCC Coefficients")

                st.pyplot(fig1)
                plt.close(fig1)

                # =====================================
                # MEL SPECTROGRAM VISUALIZATION
                # =====================================

                st.divider()
                st.subheader("3. Mel-Spectrogram Visualization")

                fig2, ax2 = plt.subplots(figsize=(12, 5))

                image = librosa.display.specshow(
                    mel_db,
                    sr=sr,
                    x_axis="time",
                    y_axis="mel",
                    ax=ax2
                )

                ax2.set_title("Mel-Spectrogram")

                fig2.colorbar(
                    image,
                    ax=ax2,
                    format="%+2.0f dB"
                )

                st.pyplot(fig2)
                plt.close(fig2)

                # =====================================
                # YAMNET SOUND CLASSIFICATION
                # =====================================

                st.divider()
                st.subheader("4. 🤖 YAMNet AI Sound Classification")

                try:
                    with st.spinner(
                        "Loading YAMNet model and classifying audio..."
                    ):

                        yamnet_model, class_names = load_yamnet()

                        audio_16k = librosa.resample(
                            y,
                            orig_sr=sr,
                            target_sr=16000
                        ).astype(np.float32)

                        scores, embeddings, spectrogram = yamnet_model(
                            audio_16k
                        )

                        mean_scores = np.mean(
                            scores.numpy(),
                            axis=0
                        )

                        top_indices = np.argsort(
                            mean_scores
                        )[-5:][::-1]

                        results = []

                        for index in top_indices:

                            label = class_names.iloc[index]["display_name"]
                            confidence = float(mean_scores[index])

                            results.append({
                                "Sound Category": label,
                                "Confidence (%)": round(
                                    confidence * 100, 2
                                )
                            })

                        result_df = pd.DataFrame(results)

                        top_category = results[0]["Sound Category"]
                        top_score = results[0]["Confidence (%)"]

                        st.success(
                            "YAMNet classification completed!"
                        )

                        st.metric(
                            "Top Predicted Sound",
                            top_category
                        )

                        st.metric(
                            "Model Confidence",
                            f"{top_score:.2f}%"
                        )

                        # =====================================
                        # AUDIO CATEGORY INDICATOR
                        # =====================================

                        st.subheader("5. Audio Category Indicator")

                        category = top_category.lower()

                        if any(
                            word in category
                            for word in ["scream", "screaming", "shout"]
                        ):
                            st.warning(
                                "A shouting-related sound category "
                                "was predicted. Please review the audio."
                            )

                        elif any(
                            word in category
                            for word in ["speech", "conversation"]
                        ):
                            st.info(
                                "A speech-related sound category was predicted."
                            )

                        else:
                            st.info(
                                "No shouting-related category appeared "
                                "among the top predictions."
                            )

                        st.caption(
                            "This is an experimental sound-category "
                            "indicator, not a verified safety assessment."
                        )

                        # =====================================
                        # TOP 5 SOUND CATEGORIES
                        # =====================================

                        st.subheader(
                            "6. Top 5 Predicted Sound Categories"
                        )

                        st.dataframe(
                            result_df,
                            use_container_width=True,
                            hide_index=True
                        )

                        st.bar_chart(
                            result_df.set_index("Sound Category")
                        )

                        st.caption(
                            "Confidence scores are model outputs, "
                            "not probabilities of an emergency."
                        )

                        # =====================================
                        # DOWNLOAD YAMNET REPORT
                        # =====================================

                        yamnet_csv = result_df.to_csv(
                            index=False
                        ).encode("utf-8")

                        st.download_button(
                            "Download YAMNet Classification Report",
                            data=yamnet_csv,
                            file_name="raksha_yamnet_report.csv",
                            mime="text/csv"
                        )

                except Exception as model_error:

                    st.warning(
                        "YAMNet classification could not run: "
                        f"{model_error}"
                    )

                # =====================================
                # DOWNLOAD MFCC DATA
                # =====================================

                csv_data = feature_data.to_csv(
                    index=False
                ).encode("utf-8")

                st.download_button(
                    "Download MFCC Features CSV",
                    data=csv_data,
                    file_name="raksha_audio_features.csv",
                    mime="text/csv"
                )

                # =====================================
                # SAVE HISTORY
                # =====================================

                if supabase and user_id:

                    try:
                        supabase.table("audio_history").insert({
                            "user_id": user_id,
                            "file_name": audio_file.name,
                            "duration_seconds": float(duration),
                            "top_sound_category": top_category,
                            "model_score": top_score
                        }).execute()

                        st.success(
                            "Audio history saved to Supabase!"
                        )

                    except Exception as db_error:

                        st.warning(
                            f"History saving error: {db_error}"
                        )

                else:
                    st.info(
                        "Analysis completed. Login is required "
                        "to save this result permanently."
                    )

        except Exception as e:

            st.error(f"Audio Analysis Error: {e}")

        finally:

            if temp_path and os.path.exists(temp_path):
                os.remove(temp_path)

else:
    st.warning("Upload an audio sample to begin.")

st.divider()
st.caption("Raksha-AI | Edge-Acoustic Feature Analysis")
