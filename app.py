
import streamlit as st
from datetime import datetime
from supabase import create_client

# PAGE CONFIGURATION
st.set_page_config(
    page_title="Raksha-AI Dashboard",
    page_icon="🛡️",
    layout="wide"
)

APP_URL = "https://raksha-ai-demo.streamlit.app/"

# SESSION STATE
defaults = {
    "user": None,
    "password_recovery": False,
    "recovery_access_token": None,
    "recovery_refresh_token": None,
    "recovery_error": None
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

# SUPABASE CONNECTION
try:
    supabase = create_client(
        st.secrets["supabase"]["url"],
        st.secrets["supabase"]["key"]
    )
except Exception as e:
    st.error("Supabase Connection Error")
    st.code(str(e))
    st.stop()

# HANDLE PASSWORD RESET LINK
token_hash = st.query_params.get("token_hash")
auth_type = st.query_params.get("type")

if (
    token_hash
    and auth_type == "recovery"
    and not st.session_state.password_recovery
):
    try:
        response = supabase.auth.verify_otp({
            "token_hash": token_hash,
            "type": "recovery"
        })

        if response.session is None:
            raise Exception("Recovery session not created")

        st.session_state.recovery_access_token = (
            response.session.access_token
        )
        st.session_state.recovery_refresh_token = (
            response.session.refresh_token
        )
        st.session_state.password_recovery = True
        st.session_state.user = response.user

    except Exception:
        st.session_state.recovery_error = (
            "Reset link invalid or expired. Please request a new link."
        )

    st.query_params.clear()

# RESTORE RECOVERY SESSION
if (
    st.session_state.password_recovery
    and st.session_state.recovery_access_token
    and st.session_state.recovery_refresh_token
):
    try:
        supabase.auth.set_session(
            st.session_state.recovery_access_token,
            st.session_state.recovery_refresh_token
        )
    except Exception:
        st.session_state.password_recovery = False
        st.session_state.recovery_error = (
            "Reset session expired. Please request a new link."
        )

# HEADER
st.title("🛡️ Raksha-AI")
st.caption("Your Smart Safety Companion")
st.divider()

# PASSWORD RECOVERY SCREEN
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

    if st.button("Update Password", use_container_width=True):

        if not new_password or not confirm_password:
            st.warning("Please fill both password fields.")

        elif len(new_password) < 8:
            st.warning("Password must be at least 8 characters.")

        elif new_password != confirm_password:
            st.error("Passwords do not match.")

        else:
            try:
                supabase.auth.update_user({
                    "password": new_password
                })

                st.session_state.password_recovery = False
                st.session_state.recovery_access_token = None
                st.session_state.recovery_refresh_token = None
                st.session_state.user = None

                st.success(
                    "Password updated successfully! "
                    "Please login with your new password."
                )

                st.rerun()

            except Exception:
                st.error(
                    "Could not update password. "
                    "Please request a new reset link."
                )

# USER AUTHENTICATION
elif st.session_state.user is None:

    st.header("🔐 User Account")

    tab1, tab2 = st.tabs(["Login", "Sign Up"])

    # LOGIN TAB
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

        if st.button("Login", use_container_width=True):

            if not login_email or not login_password:
                st.warning("Please enter email and password.")

            else:
                try:
                    response = supabase.auth.sign_in_with_password({
                        "email": login_email.strip(),
                        "password": login_password
                    })

                    st.session_state.user = response.user

                    st.success("Login successful!")
                    st.rerun()

                except Exception:
                    st.error(
                        "Login failed. Please check your email and password."
                    )

        # FORGOT PASSWORD
        st.divider()
        st.subheader("Forgot Password?")

        reset_email = st.text_input(
            "Enter your registered email",
            key="reset_email"
        )

        if st.button("Send Reset Link", use_container_width=True):

            if not reset_email:
                st.warning("Please enter your registered email.")

            else:
                try:
                    supabase.auth.reset_password_for_email(
                        reset_email.strip(),
                        {"redirect_to": APP_URL}
                    )

                    st.success(
                        "If your account exists, a reset email "
                        "has been sent. Please check your inbox."
                    )

                except Exception:
                    st.error("Unable to send reset email.")

    # SIGN UP TAB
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

        if st.button("Create Account", use_container_width=True):

            if not full_name or not signup_email or not signup_password:
                st.warning("Please fill all fields.")

            elif len(signup_password) < 8:
                st.warning("Password must be at least 8 characters.")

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

                        st.session_state.user = response.user

                        st.success("Account created successfully!")
                        st.rerun()

                    else:
                        st.success(
                            "Account created! Please check your email "
                            "and confirm your account."
                        )

                except Exception:
                    st.error("Signup failed. Please check your details.")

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

        st.session_state.user = None
        st.rerun()

# DASHBOARD
st.divider()

st.header("Welcome to Raksha-AI")

st.write(
    "An integrated prototype for route exploration, "
    "trusted contacts, demo alerts and audio/image analysis."
)

st.caption(
    "Dashboard opened: "
    + datetime.now().strftime("%d %B %Y, %I:%M %p")
)

st.divider()

# FEATURE CARDS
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

# PROJECT STATUS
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
