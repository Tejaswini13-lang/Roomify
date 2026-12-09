
import streamlit as st
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from pymongo.errors import DuplicateKeyError
from email_validator import validate_email, EmailNotValidError
from datetime import datetime, timezone
import re

from database import MongoDB

db = MongoDB()
auth_collection = db.db["auth_users"]

auth_collection.create_index("username", unique=True)
auth_collection.create_index("email", unique=True)

ph = PasswordHasher()


def register_user(name, username, email, password):
    name = name.strip()
    username = username.strip().lower()

    if not name or not username or not email or not password:
        return False, "Please fill in all fields."

    if not re.fullmatch(r"[a-z0-9_]{3,30}", username):
        return False, "Use 3-30 letters, numbers or underscores for username."

    if len(password) < 8 or len(password) > 128:
        return False, "Password must contain 8-128 characters."

    try:
        email = validate_email(
            email, check_deliverability=False
        ).normalized.lower()
    except EmailNotValidError:
        return False, "Enter a valid email address."

    if db.get_user(username):
        return False, "Username is already reserved."

    try:
        auth_collection.insert_one({
            "name": name,
            "username": username,
            "email": email,
            "password_hash": ph.hash(password),
            "created_at": datetime.now(timezone.utc)
        })
    except DuplicateKeyError:
        return False, "Username or email already exists."

    return True, "Registration successful. Please log in."


def login_user(username, password):
    username = username.strip().lower()

    if not username or not password or len(password) > 128:
        return False

    user = auth_collection.find_one({
        "username": username
    })

    if not user:
        return False

    try:
        ph.verify(user["password_hash"], password)
    except VerificationError:
        return False

    st.session_state["logged_in"] = True
    st.session_state["username"] = username
    return True


def logout_user():
    st.session_state.clear()
    st.rerun()


def build_login_ui():

    if st.session_state.get("logged_in", False):
        if st.sidebar.button("Logout"):
            logout_user()
        return True

    st.title("Welcome to Roomify")

    login_tab, register_tab = st.tabs(
        ["Login", "Register"]
    )

    with login_tab:
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input(
                "Password", type="password"
            )

            if st.form_submit_button("Login"):
                if login_user(username, password):
                    st.rerun()
                else:
                    st.error("Invalid username or password.")

    with register_tab:
        with st.form("register_form"):
            name = st.text_input("Full Name")
            username = st.text_input("Username")
            email = st.text_input("Email")
            password = st.text_input(
                "Password", type="password"
            )
            confirm = st.text_input(
                "Confirm Password", type="password"
            )

            if st.form_submit_button("Register"):
                if password != confirm:
                    st.error("Passwords do not match.")
                else:
                    success, message = register_user(
                        name, username, email, password
                    )

                    if success:
                        st.success(message)
                    else:
                        st.error(message)

    return False
