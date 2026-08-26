"""
First-Time Setup - Step 1: Your Profile
Creates user profile through guided form instead of YAML editing
"""

import streamlit as st

from src.infrastructure.database.models import UserProfile
from src.infrastructure.database.session import get_session

st.set_page_config(page_title="Profile Setup", page_icon="👤", layout="wide")

# Check if already completed and trying to access again
session = get_session()
existing_profile = session.query(UserProfile).first()

if existing_profile and st.session_state.get("setup_complete"):
    st.info("✅ Setup already completed. Go to Dashboard to start using Job Sentinel.")

    col1, col2, col3 = st.columns([1, 1, 1])
    with col2:
        if st.button("⬅️ Back to Dashboard", width="stretch"):
            st.switch_page("app.py")
    st.stop()

st.title("👤 Step 1: Your Profile")
st.markdown("Tell us about your skills and preferences so we can match you with the right jobs.")

# Progress indicator
st.progress(0.33, text="Step 1 of 3: Profile Setup")

st.divider()

# Create form
with st.form("profile_form"):
    st.subheader("💼 Skills & Technologies")
    st.caption("What technologies and skills do you have?")

    skills_text = st.text_area(
        "Your Skills",
        height=150,
        placeholder="Python\nReact\nPostgreSQL\nDocker\nAWS\nKubernetes",
        help="Enter each skill on a new line. These will be matched against job requirements.",
        key="skills_input",
    )

    st.markdown("---")

    st.subheader("🎯 Job Preferences")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("**Experience Level**")

        experience_years = st.number_input(
            "Years of Experience",
            min_value=0,
            max_value=50,
            value=3,
            step=1,
            help="Your total years of professional experience",
        )

        seniority = st.selectbox(
            "Seniority Level",
            ["Junior", "Mid-Level", "Senior", "Lead", "Staff", "Principal"],
            index=2,
            help="Target roles matching your experience level",
        )

    with col2:
        st.markdown("**Work Location**")

        remote_pref = st.selectbox(
            "Remote Work Preference",
            ["Remote Only", "Hybrid OK", "Any Location"],
            index=0,
            help="Filter jobs by location flexibility",
        )

        location = st.text_input(
            "Preferred Location (Optional)",
            placeholder="San Francisco, CA",
            help="For on-site or hybrid roles",
        )

    st.markdown("---")

    col3, col4 = st.columns(2)

    with col3:
        st.markdown("**Compensation**")

        min_salary = st.number_input(
            "Minimum Salary (USD)",
            min_value=0,
            max_value=1000000,
            value=100000,
            step=10000,
            help="We'll prioritize jobs above this salary range",
        )

        currency = st.selectbox(
            "Currency", ["USD", "EUR", "GBP", "CAD", "AUD"], index=0, help="Your preferred currency"
        )

    with col4:
        st.markdown("**Employment Type**")

        employment_types = st.multiselect(
            "Preferred Types",
            ["Full-time", "Part-time", "Contract", "Freelance"],
            default=["Full-time"],
            help="Types of employment you're interested in",
        )

    st.markdown("---")

    st.subheader("🚫 What to Avoid")

    exclude_keywords = st.text_area(
        "Exclude Keywords",
        height=100,
        placeholder="PHP\nWindows\nSalesforce\nLegacy",
        help="Jobs containing these keywords will score lower (one per line)",
    )

    st.markdown("---")

    st.subheader("🎯 Desired Roles")

    roles_text = st.text_area(
        "Target Job Titles",
        height=100,
        placeholder="Backend Engineer\nFull Stack Engineer\nPython Developer\nSoftware Engineer",
        help="We'll prioritize jobs with these titles (one per line)",
    )

    st.markdown("---")

    # Submit buttons
    col_btn1, col_btn2, col_btn3 = st.columns([1, 2, 1])

    with col_btn2:
        submitted = st.form_submit_button("➡️ Next: Add Companies", type="primary", width="stretch")

    if submitted:
        # Validate required fields
        skills = [s.strip() for s in skills_text.split("\n") if s.strip()]
        if not skills:
            st.error("⚠️ Please add at least one skill")
            st.stop()

        if not roles_text.strip():
            st.error("⚠️ Please add at least one desired role")
            st.stop()

        # Parse inputs
        exclude = [k.strip() for k in exclude_keywords.split("\n") if k.strip()]
        roles = [r.strip() for r in roles_text.split("\n") if r.strip()]

        # Create preferences dictionary
        preferences = {
            "remote_only": remote_pref == "Remote Only",
            "hybrid_ok": remote_pref in ["Hybrid OK", "Any Location"],
            "min_salary": min_salary if min_salary > 0 else None,
            "currency": currency,
            "location": location if location else None,
            "seniority_level": seniority,
            "employment_types": employment_types,
            "exclude_keywords": exclude,
        }

        # Check if profile exists
        if existing_profile:
            # Update existing profile
            existing_profile.skills = skills
            existing_profile.experience_years = experience_years
            existing_profile.desired_roles = roles
            existing_profile.preferences = preferences
            existing_profile.version += 1

            st.success("✅ Profile updated!")
        else:
            # Create new profile
            profile = UserProfile(
                skills=skills,
                experience_years=experience_years,
                desired_roles=roles,
                preferences=preferences,
                version=1,
            )
            session.add(profile)

        session.commit()

        st.success("✅ Profile saved!")
        st.session_state.setup_step = 2

        # Small delay for user to see success message
        import time

        time.sleep(0.5)

        st.switch_page("pages/setup/2_Companies_Setup.py")

# Optional: Skip button for users who want to set up later
st.divider()

st.caption("💡 **Tip:** You can always update your profile later in Settings")

session.close()
