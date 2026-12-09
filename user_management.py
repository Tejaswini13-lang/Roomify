
import streamlit as st
from database import MongoDB
from PIL import Image, ImageOps
import io
import config
import logging
from datetime import date

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class UserManager:

    def __init__(self):
        self.db = MongoDB()

    def get_userdata_by_username(self, username):
        return self.db.get_user(username)

    def save_user_to_mongodb(self, username):

        if self.db.get_user(username):
            return True

        auth_user = self.db.db["auth_users"].find_one(
            {"username": username},
            {"password_hash": 0, "_id": 0}
        )

        if not auth_user:
            return False

        user_data = {
            "name": auth_user["name"],
            "username": auth_user["username"],
            "email": auth_user["email"],
            "profile_completed": False,
            "questionnaire_completed": False,
            "matched": False
        }

        return self.db.save_user(user_data)

    def create_profile_form(self, username):

        st.markdown(
            "<div class='section-header'>Complete Your Profile</div>",
            unsafe_allow_html=True
        )

        st.write(
            "Please fill in your personal details to help find a compatible roommate."
        )

        user_data = self.db.get_user(username) or {}
        profile = user_data.get("profile", {})

        saved_date = profile.get("move_in_date")

        try:
            saved_date = date.fromisoformat(saved_date) if saved_date else None
        except (ValueError, TypeError):
            saved_date = None

        with st.form("profile_form"):

            col1, col2 = st.columns(2)

            with col1:

                full_name = st.text_input(
                    "Full Name",
                    value=profile.get(
                        "full_name", user_data.get("name", "")
                    )
                )

                age = st.number_input(
                    "Age",
                    min_value=18,
                    max_value=100,
                    value=profile.get("age", 25)
                )

                gender_options = [
                    "Male",
                    "Female",
                    "Non-binary",
                    "Prefer not to say"
                ]

                saved_gender = profile.get(
                    "gender", "Prefer not to say"
                )

                gender = st.selectbox(
                    "Gender",
                    gender_options,
                    index=gender_options.index(saved_gender)
                    if saved_gender in gender_options else 3
                )

                occupation = st.text_input(
                    "Occupation",
                    value=profile.get("occupation", "")
                )

            with col2:

                contact_email = st.text_input(
                    "Contact Email",
                    value=profile.get(
                        "contact_email", user_data.get("email", "")
                    )
                )

                phone_number = st.text_input(
                    "Phone Number",
                    value=profile.get("phone_number", "")
                )

                max_budget = st.number_input(
                    "Maximum Monthly Budget ($)",
                    min_value=0,
                    value=profile.get("max_budget", 1000)
                )

                move_in_date = st.date_input(
                    "Preferred Move-in Date",
                    value=saved_date
                )

            bio = st.text_area(
                "Bio (Tell us about yourself)",
                value=profile.get("bio", ""),
                height=150
            )

            uploaded_file = st.file_uploader(
                "Upload Profile Picture",
                type=["jpg", "jpeg", "png"]
            )

            submit_btn = st.form_submit_button("Save Profile")

            if submit_btn:

                if not full_name.strip() or not contact_email.strip() or not bio.strip():
                    st.error("Please fill in all required fields.")
                    return False

                if not uploaded_file and not isinstance(
                    profile.get("profile_image"), bytes
                ):
                    st.error("Please upload a profile picture.")
                    return False

                profile_data = {
                    "full_name": full_name,
                    "age": age,
                    "gender": gender,
                    "occupation": occupation,
                    "contact_email": contact_email,
                    "phone_number": phone_number,
                    "max_budget": max_budget,
                    "bio": bio
                }

                if move_in_date:
                    profile_data["move_in_date"] = move_in_date.isoformat()

                # Store compressed image directly in MongoDB
                if uploaded_file:

                    if uploaded_file.size > 5 * 1024 * 1024:
                        st.error("Image must be smaller than 5 MB.")
                        return False

                    try:
                        image = Image.open(uploaded_file)

                        if image.width * image.height > 20000000:
                            st.error("Image resolution is too large.")
                            return False

                        image = ImageOps.exif_transpose(image)
                        image.thumbnail((500, 500))
                        image = image.convert("RGB")

                        buffer = io.BytesIO()

                        image.save(
                            buffer,
                            format="JPEG",
                            quality=85
                        )

                        profile_data["profile_image"] = buffer.getvalue()

                    except Exception:
                        st.error("Invalid image. Please upload another picture.")
                        return False

                elif profile.get("profile_image"):
                    profile_data["profile_image"] = profile["profile_image"]

                if self.db.update_user_profile(
                    username, profile_data
                ):
                    st.success("Profile saved successfully!")
                    return True

                else:
                    st.error("Failed to save profile.")
                    return False

        return False

    def create_questionnaire_form(self, username):

        st.markdown(
            "<div class='section-header'>Roommate Preferences Questionnaire</div>",
            unsafe_allow_html=True
        )

        st.write(
            "Please answer the following questions to help us find your ideal roommate match."
        )

        user_data = self.db.get_user(username) or {}

        existing_answers = user_data.get(
            "questionnaire_answers", []
        )

        with st.form("questionnaire_form"):

            answers = []

            for i, question in enumerate(config.ROOMMATE_QUESTIONS):

                existing_answer = (
                    existing_answers[i]
                    if i < len(existing_answers) else ""
                )

                answer = st.text_area(
                    f"{i+1}. {question}",
                    value=existing_answer,
                    height=100
                )

                answers.append(answer)

            submit_btn = st.form_submit_button("Submit Answers")

            if submit_btn:

                if all(answer.strip() for answer in answers):

                    if self.db.update_user_questionnaire(
                        username, answers
                    ):
                        st.success(
                            "Your answers have been saved successfully!"
                        )
                        return True

                    else:
                        st.error("Failed to save your answers.")
                        return False

                else:
                    st.error(
                        "Please answer all questions before submitting."
                    )
                    return False

        return False
