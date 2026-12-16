
import pandas as pd
import streamlit as st
from supabase import create_client

# =====================================
# PAGE CONFIGURATION
# =====================================

st.set_page_config(
    page_title="Raksha-AI Dashboard",
    page_icon="🛡️",
    layout="wide"
)

APP_URL = "https://raksha-ai-demo.streamlit.app/"

# =====================================
# SESSION STATE
# =====================================

defaults = {
    "user": None,
    "access_token": None,
    "refresh_token": None,
    "password_recovery": False,
    "recovery_access_token": None,
    "recovery_refresh_token": None,
    "recovery_error": None
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

# =====================================
# SUPABASE CONNECTION
# =====================================

try:
    supabase = create_client(
        st.secrets["supabase"]["url"],
        st.secrets["supabase"]["key"]
    )

except Exception as e:
    st.error("Supabase Connection Error")
    st.code(str(e))
    st.stop()


# =====================================
# SESSION FUNCTIONS
# =====================================

def save_session(response):

    if response.session is None:
        return False

    st.session_state.user = response.user
    st.session_state.access_token = (
        response.session.access_token
    )
    st.session_state.refresh_token = (
        response.session.refresh_token
    )

    return True


def clear_session():

    st.session_state.user = None
    st.session_state.access_token = None
    st.session_state.refresh_token = None

    st.session_state.password_recovery = False
    st.session_state.recovery_access_token = None
    st.session_state.recovery_refresh_token = None


# =====================================
# HANDLE PASSWORD RESET LINK
# =====================================

token_hash = st.query_params.get("token_hash")
auth_type = st.query_params.get("type")
auth_code = st.query_params.get("code")

if not st.session_state.password_recovery:

    try:

        response = None

        if token_hash and auth_type == "recovery":

            response = supabase.auth.verify_otp({
                "token_hash": token_hash,
                "type": "recovery"
            })

        elif auth_code:

            response = supabase.auth.exchange_code_for_session(
                auth_code
            )

        if response is not None and response.session is not None:

            save_session(response)

            st.session_state.recovery_access_token = (
                response.session.access_token
            )

            st.session_state.recovery_refresh_token = (
                response.session.refresh_token
            )

            st.session_state.password_recovery = True
            st.session_state.recovery_error = None

            st.query_params.clear()
            st.rerun()

    except Exception:

        st.session_state.recovery_error = (
            "Reset link invalid or expired. "
            "Please request a new link."
        )


# =====================================
# RESTORE EXISTING SESSION
# =====================================

if (
    st.session_state.access_token
    and st.session_state.refresh_token
):

    try:

        restored = supabase.auth.set_session(
            st.session_state.access_token,
            st.session_state.refresh_token
        )

        if restored.session is not None:

            st.session_state.access_token = (
                restored.session.access_token
            )

            st.session_state.refresh_token = (
                restored.session.refresh_token
            )

            if restored.user is not None:
                st.session_state.user = restored.user

    except Exception:

        clear_session()


# =====================================
# RESTORE RECOVERY SESSION
# =====================================

if (
    st.session_state.password_recovery
    and st.session_state.recovery_access_token
    and st.session_state.recovery_refresh_token
):

    try:

        restored = supabase.auth.set_session(
            st.session_state.recovery_access_token,
            st.session_state.recovery_refresh_token
        )

        if restored.session is not None:

            st.session_state.recovery_access_token = (
                restored.session.access_token
            )

            st.session_state.recovery_refresh_token = (
                restored.session.refresh_token
            )

            st.session_state.access_token = (
                restored.session.access_token
            )

            st.session_state.refresh_token = (
                restored.session.refresh_token
            )

    except Exception:

        st.session_state.password_recovery = False

        st.session_state.recovery_error = (
            "Reset session expired. "
            "Please request a new reset link."
        )


# =====================================
# HEADER
# =====================================

st.title("🛡️ Raksha-AI")
st.caption("Your Smart Safety Companion")
st.divider()


# =====================================
# PASSWORD RECOVERY SCREEN
# =====================================

if st.session_state.recovery_error:
    st.error(st.session_state.recovery_error)


if st.session_state.password_recovery:

    st.header("🔑 Create a New Password")

    st.info("Enter your new password below.")

    new_password = st.text_input(
        "New Password",
        type="password",
        key="new_password"
    )

    confirm_password = st.text_input(
        "Confirm New Password",
        type="password",
        key="confirm_new_password"
    )

    if st.button(
        "Update Password",
        use_container_width=True
    ):

        if not new_password or not confirm_password:

            st.warning("Please fill both password fields.")

        elif len(new_password) < 8:

            st.warning(
                "Password must be at least 8 characters."
            )

        elif new_password != confirm_password:

            st.error("Passwords do not match.")

        else:

            try:

                supabase.auth.update_user({
                    "password": new_password
                })

                clear_session()

                st.success(
                    "Password updated successfully! "
                    "Please login again."
                )

                st.rerun()

            except Exception:

                st.error(
                    "Could not update password. "
                    "Please request a new reset link."
                )


# =====================================
# USER AUTHENTICATION
# =====================================

elif st.session_state.user is None:

    st.header("🔐 User Account")

    tab1, tab2 = st.tabs([
        "Login",
        "Sign Up"
    ])

    # ---------------------------------
    # LOGIN
    # ---------------------------------

    with tab1:

        st.subheader("Welcome Back!")

        login_email = st.text_input(
            "Email",
            key="login_email"
        )

        login_password = st.text_input(
            "Password",
            type="password",
            key="login_password"
        )

        if st.button(
            "Login",
            use_container_width=True
        ):

            if not login_email or not login_password:

                st.warning(
                    "Please enter email and password."
                )

            else:

                try:

                    response = supabase.auth.sign_in_with_password({
                        "email": login_email.strip(),
                        "password": login_password
                    })

                    if save_session(response):

                        st.success("Login successful!")
                        st.rerun()

                    else:

                        st.error(
                            "Login session could not be created."
                        )

                except Exception:

                    st.error(
                        "Login failed. "
                        "Please check your email and password."
                    )

        st.divider()

        st.subheader("Forgot Password?")

        reset_email = st.text_input(
            "Enter your registered email",
            key="reset_email"
        )

        if st.button(
            "Send Reset Link",
            use_container_width=True
        ):

            if not reset_email:

                st.warning(
                    "Please enter your registered email."
                )

            else:

                try:

                    supabase.auth.reset_password_for_email(
                        reset_email.strip(),
                        {
                            "redirect_to": APP_URL
                        }
                    )

                    st.success(
                        "If your account exists, "
                        "a reset email has been sent. "
                        "Please check your inbox."
                    )

                except Exception:

                    st.error(
                        "Unable to send reset email."
                    )

    # ---------------------------------
    # SIGN UP
    # ---------------------------------

    with tab2:

        st.subheader("Create Your Account")

        full_name = st.text_input(
            "Full Name",
            key="signup_name"
        )

        signup_email = st.text_input(
            "Email",
            key="signup_email"
        )

        signup_password = st.text_input(
            "Password (minimum 8 characters)",
            type="password",
            key="signup_password"
        )

        if st.button(
            "Create Account",
            use_container_width=True
        ):

            if (
                not full_name
                or not signup_email
                or not signup_password
            ):

                st.warning("Please fill all fields.")

            elif len(signup_password) < 8:

                st.warning(
                    "Password must be at least 8 characters."
                )

            else:

                try:

                    response = supabase.auth.sign_up({
                        "email": signup_email.strip(),
                        "password": signup_password,
                        "options": {
                            "data": {
                                "full_name": full_name.strip()
                            }
                        }
                    })

                    if response.session is not None:

                        save_session(response)

                        st.success(
                            "Account created successfully!"
                        )

                        st.rerun()

                    else:

                        st.success(
                            "Account created! "
                            "Please check your email and "
                            "confirm your account before logging in."
                        )

                except Exception:

                    st.error(
                        "Signup failed. "
                        "Please check your details."
                    )


# =====================================
# LOGGED-IN USER
# =====================================

else:

    st.success("You are logged in!")

    st.write(
        "Registered email:",
        st.session_state.user.email
    )

    if st.button("Logout"):

        try:
            supabase.auth.sign_out()
        except Exception:
            pass

        clear_session()
        st.rerun()


# =====================================
# PROTECT DASHBOARD
# =====================================

if st.session_state.user is None:

    st.info(
        "Please login to access the Raksha-AI dashboard."
    )

    st.stop()


# =====================================
# MAIN DASHBOARD
# =====================================

st.divider()

st.title("🛡️ Raksha-AI Dashboard")

st.subheader("Your Smart Safety Companion")

st.markdown("""
Raksha-AI is an AI-powered safety prototype combining
route exploration, audio classification and computer vision.
""")

st.info(
    "Prototype notice: AI outputs are experimental. "
    "They do not guarantee personal safety or confirm emergencies."
)

st.divider()


# =====================================
# AI MODULES
# =====================================

st.header("🤖 AI Intelligence Modules")

col1, col2 = st.columns(2)

with col1:

    with st.container(border=True):

        st.subheader("🗺️ SafeRoute")

        st.write(
            "Explore walking routes using mapped road infrastructure."
        )

        st.caption(
            "Technology: OSMnx • NetworkX • Folium"
        )

        st.page_link(
            "pages/1_SafeRoute.py",
            label="Explore SafeRoute",
            icon="🗺️"
        )

    with st.container(border=True):

        st.subheader("🎙️ Audio Intelligence")

        st.write(
            "Analyze uploaded audio using YAMNet and MFCC features."
        )

        st.caption(
            "Technology: YAMNet • TensorFlow • Librosa"
        )

        st.page_link(
            "pages/4_Audio_Analysis.py",
            label="Open Audio Analysis",
            icon="🎙️"
        )


with col2:

    with st.container(border=True):

        st.subheader("📹 Computer Vision")

        st.write(
            "Detect people in test images using YOLO."
        )

        st.caption(
            "Technology: YOLOv8 • OpenCV"
        )

        st.page_link(
            "pages/5_Camera_Monitoring.py",
            label="Open Camera Monitoring",
            icon="📹"
        )

    with st.container(border=True):

        st.subheader("📞 Emergency Contacts")

        st.write(
            "Manage your trusted emergency contacts."
        )

        st.page_link(
            "pages/2_Emergency_Contacts.py",
            label="Manage Contacts",
            icon="📞"
        )


st.divider()


# =====================================
# EMERGENCY FEATURE
# =====================================

st.header("🚨 Emergency Alert")

st.write(
    "Open the demonstration alert module. "
    "It does not send real emergency notifications."
)

st.page_link(
    "pages/3_Emergency_Alert.py",
    label="Open Emergency Alert",
    icon="🚨"
)

st.divider()


# =====================================
# AI RISK ANALYSIS
# =====================================

st.header("🧠 AI Risk Analysis Center")

st.write(
    "Review the outputs of Raksha-AI's experimental AI modules."
)

col1, col2, col3 = st.columns(3)

with col1:
    st.metric("AI Modules", "3")

with col2:
    st.metric("Audio Model", "YAMNet")

with col3:
    st.metric("Vision Model", "YOLOv8")


with st.expander("🗺️ SafeRoute Analysis"):

    st.write(
        "Uses mapped road infrastructure information."
    )

    st.info(
        "Lighting and sidewalk tags may be incomplete."
    )


with st.expander("🎙️ Audio Analysis"):

    st.write(
        "Uses YAMNet to classify uploaded audio."
    )

    st.info(
        "Predictions do not confirm distress or an emergency."
    )


with st.expander("📹 Computer Vision"):

    st.write(
        "Uses YOLO to detect people in uploaded images."
    )

    st.info(
        "Person detection does not determine a person's intentions."
    )


# =====================================
# CENTRAL AI INTELLIGENCE DASHBOARD
# =====================================

st.divider()

st.header("🧠 Central AI Intelligence Dashboard")

st.caption(
    "Unified overview of Raksha-AI modules and their recorded activity."
)

user_id = st.session_state.user.id

audio_records = []
camera_records = []

# -------------------------------------
# FETCH AUDIO HISTORY
# -------------------------------------

try:

    audio_response = (
        supabase.table("audio_history")
        .select("*")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
    )

    audio_records = audio_response.data or []

except Exception as e:

    st.warning(f"Audio history unavailable: {e}")


# -------------------------------------
# FETCH CAMERA HISTORY
# -------------------------------------

try:

    camera_response = (
        supabase.table("camera_history")
        .select("*")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
    )

    camera_records = camera_response.data or []

except Exception as e:

    st.warning(f"Camera history unavailable: {e}")


# -------------------------------------
# KPI METRICS
# -------------------------------------

total_audio = len(audio_records)
total_camera = len(camera_records)

total_people = sum(
    int(record.get("people_detected") or 0)
    for record in camera_records
)

total_activities = total_audio + total_camera

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric("Total AI Activities", total_activities)

with col2:
    st.metric("🎙️ Audio Analyses", total_audio)

with col3:
    st.metric("📹 Camera Analyses", total_camera)

with col4:
    st.metric("People Detected", total_people)


# -------------------------------------
# MODULE STATUS
# -------------------------------------

st.divider()

st.subheader("⚙️ AI Module Status")

status1, status2, status3 = st.columns(3)

with status1:
    st.success("🗺️ SafeRoute\n\nPrototype available")

with status2:
    st.success("🎙️ Audio AI\n\nYAMNet integrated")

with status3:
    st.success("📹 Camera AI\n\nYOLO integrated")


# -------------------------------------
# AUDIO ANALYTICS
# -------------------------------------

st.divider()

st.subheader("🎙️ Audio Intelligence Analytics")

if audio_records:

    audio_df = pd.DataFrame(audio_records)

    if "top_sound_category" in audio_df.columns:

        category_data = (
            audio_df["top_sound_category"]
            .fillna("Unknown")
            .value_counts()
        )

        st.write("**Sound Category Distribution**")
        st.bar_chart(category_data)

    if "model_score" in audio_df.columns:

        scores = pd.to_numeric(
            audio_df["model_score"],
            errors="coerce"
        ).dropna()

        if not scores.empty:

            average_score = scores.mean()

            if average_score <= 1:
                average_score *= 100

            st.metric(
                "Average Model Score",
                f"{average_score:.2f}%"
            )

    st.write("**Recent Audio Records**")

    st.dataframe(
        audio_df.head(5),
        use_container_width=True,
        hide_index=True
    )

else:

    st.info("No permanently saved audio records found.")


# -------------------------------------
# CAMERA ANALYTICS
# -------------------------------------

st.divider()

st.subheader("📹 Camera Intelligence Analytics")

if camera_records:

    camera_df = pd.DataFrame(camera_records)

    if "people_detected" in camera_df.columns:

        camera_df["people_detected"] = pd.to_numeric(
            camera_df["people_detected"],
            errors="coerce"
        ).fillna(0)

        st.write("**People Detection History**")

        if "created_at" in camera_df.columns:

            st.bar_chart(
                camera_df.set_index("created_at")[
                    "people_detected"
                ]
            )

        else:

            st.bar_chart(
                camera_df["people_detected"]
            )

    st.write("**Recent Camera Records**")

    st.dataframe(
        camera_df.head(5),
        use_container_width=True,
        hide_index=True
    )

else:

    st.info("No permanently saved camera records found.")


# -------------------------------------
# COMBINED AI ACTIVITY TIMELINE
# -------------------------------------

st.divider()

st.subheader("📊 Combined AI Activity Timeline")

timeline = []

for record in audio_records:

    timeline.append({
        "Module": "Audio AI",
        "File": record.get("file_name", "Unknown"),
        "Activity": record.get(
            "top_sound_category",
            "Audio analyzed"
        ),
        "Date": record.get("created_at", "")
    })

for record in camera_records:

    timeline.append({
        "Module": "Camera AI",
        "File": record.get("file_name", "Unknown"),
        "Activity": (
            str(record.get("people_detected", 0))
            + " people detected"
        ),
        "Date": record.get("created_at", "")
    })


if timeline:

    timeline_df = pd.DataFrame(timeline)

    timeline_df = timeline_df.sort_values(
        "Date",
        ascending=False
    )

    st.dataframe(
        timeline_df,
        use_container_width=True,
        hide_index=True
    )

else:

    st.info("No AI activity is available yet.")


# -------------------------------------
# DOWNLOAD REPORT
# -------------------------------------

if timeline:

    report_csv = timeline_df.to_csv(
        index=False
    ).encode("utf-8")

    st.download_button(
        "📥 Download Central AI Report",
        data=report_csv,
        file_name="raksha_ai_central_report.csv",
        mime="text/csv"
    )


# -------------------------------------
# IMPORTANT NOTICE
# -------------------------------------

st.info(
    "AI scores are model outputs, not verified emergency probabilities. "
    "SafeRoute does not guarantee a safe journey. "
    "This dashboard does not contact emergency services."
)


# =====================================
# PROJECT STATUS
# =====================================

st.divider()

st.header("📊 Project Development")

status_data = {
    "SafeRoute": "Implemented prototype",
    "Audio Classification": "YAMNet integration",
    "Person Detection": "YOLO integration",
    "Emergency Contacts": "Prototype",
    "Emergency Alert": "Demo only",
    "Central AI Dashboard": "Analytics integration"
}

for feature, status in status_data.items():

    st.write(
        f"**{feature}:** {status}"
    )


st.caption(
    "These statuses describe implemented prototype features, "
    "not independent validation or real-world readiness."
)

st.divider()

st.caption(
    "Raksha-AI | Student Innovation Project | Prototype"
)
