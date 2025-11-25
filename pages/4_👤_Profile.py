"""Profile page - Configure skills and preferences for job matching."""

import streamlit as st
import json
from pathlib import Path

st.set_page_config(page_title="Profile", page_icon="👤", layout="wide")

st.title("👤 Your Profile")
st.markdown("Configure your skills, preferences, and criteria for job matching")

# Profile file location
profile_file = Path("data/profile.json")

# Load existing profile or create default
if profile_file.exists():
    with open(profile_file, 'r') as f:
        profile = json.load(f)
else:
    profile = {
        "name": "",
        "skills": [],
        "preferred_tech": [],
        "remote_preference": "remote",
        "locations": [],
        "experience_level": "mid",
        "min_match_score": 60,
        "exclude_keywords": []
    }

st.markdown("---")

# Personal Information
st.subheader("📋 Basic Information")

col1, col2 = st.columns(2)

with col1:
    name = st.text_input("Your Name", value=profile.get("name", ""), placeholder="John Doe")

with col2:
    experience_level = st.selectbox(
        "Experience Level",
        options=["junior", "mid", "senior", "lead", "principal"],
        index=["junior", "mid", "senior", "lead", "principal"].index(profile.get("experience_level", "mid"))
    )

# Skills & Technologies
st.markdown("---")
st.subheader("💻 Skills & Technologies")

col1, col2 = st.columns(2)

with col1:
    st.markdown("**Your Skills**")
    st.markdown("*Add the technologies and skills you're proficient in*")

    skills_input = st.text_area(
        "Enter skills (one per line)",
        value="\n".join(profile.get("skills", [])),
        placeholder="Python\nReact\nDocker\nAWS",
        height=200
    )
    skills = [s.strip() for s in skills_input.split("\n") if s.strip()]

    if skills:
        st.info(f"✓ {len(skills)} skills configured")

with col2:
    st.markdown("**Preferred Technologies**")
    st.markdown("*Technologies you'd like to work with (prioritized in matching)*")

    preferred_tech_input = st.text_area(
        "Enter preferred tech (one per line)",
        value="\n".join(profile.get("preferred_tech", [])),
        placeholder="Kubernetes\nGraphQL\nPostgreSQL",
        height=200
    )
    preferred_tech = [t.strip() for t in preferred_tech_input.split("\n") if t.strip()]

    if preferred_tech:
        st.success(f"✓ {len(preferred_tech)} preferred technologies")

# Work Preferences
st.markdown("---")
st.subheader("🎯 Work Preferences")

col1, col2, col3 = st.columns(3)

with col1:
    remote_preference = st.selectbox(
        "Remote Work Preference",
        options=["remote", "hybrid", "onsite", "any"],
        index=["remote", "hybrid", "onsite", "any"].index(profile.get("remote_preference", "remote"))
    )

with col2:
    min_match_score = st.slider(
        "Minimum Match Score (%)",
        min_value=0,
        max_value=100,
        value=profile.get("min_match_score", 60),
        step=5,
        help="Only show jobs with match score above this threshold"
    )

with col3:
    st.markdown("**Preferred Locations**")
    locations_input = st.text_area(
        "Enter locations (one per line)",
        value="\n".join(profile.get("locations", [])),
        placeholder="Remote\nSan Francisco, CA\nNew York, NY",
        height=100
    )
    locations = [loc.strip() for loc in locations_input.split("\n") if loc.strip()]

# Exclusions
st.markdown("---")
st.subheader("🚫 Exclusions")

st.markdown("**Keywords to Exclude**")
st.markdown("*Jobs containing these keywords will be filtered out or scored lower*")

exclude_input = st.text_area(
    "Enter keywords to exclude (one per line)",
    value="\n".join(profile.get("exclude_keywords", [])),
    placeholder="Java\nPHP\nWindows Server\nOnsite only",
    height=100
)
exclude_keywords = [k.strip() for k in exclude_input.split("\n") if k.strip()]

# Matching Algorithm
st.markdown("---")
st.subheader("🔬 Matching Algorithm")

with st.expander("ℹ️ How Job Matching Works"):
    st.markdown("""
    Job matching scores are calculated based on:

    1. **Skills Match (40%)**: Overlap between job tech stack and your skills
    2. **Preferred Tech (30%)**: Presence of your preferred technologies
    3. **Remote Policy (15%)**: Match with your remote work preference
    4. **Location (10%)**: Match with your preferred locations
    5. **Experience Level (5%)**: Indicated seniority level in job title

    **Score Interpretation:**
    - 🟢 **80-100%**: Excellent match - highly recommended
    - 🟡 **60-79%**: Good match - worth reviewing
    - 🟠 **40-59%**: Fair match - some relevant aspects
    - 🔴 **0-39%**: Poor match - low relevance

    Jobs with excluded keywords get a 20% penalty to their score.
    """)

# Save Profile
st.markdown("---")

col1, col2, col3 = st.columns([2, 1, 1])

with col1:
    if st.button("💾 Save Profile", use_container_width=True, type="primary"):
        # Update profile
        profile["name"] = name
        profile["skills"] = skills
        profile["preferred_tech"] = preferred_tech
        profile["remote_preference"] = remote_preference
        profile["locations"] = locations
        profile["experience_level"] = experience_level
        profile["min_match_score"] = min_match_score
        profile["exclude_keywords"] = exclude_keywords

        # Ensure data directory exists
        profile_file.parent.mkdir(parents=True, exist_ok=True)

        # Save to file
        with open(profile_file, 'w') as f:
            json.dump(profile, f, indent=2)

        st.success("✓ Profile saved successfully!")

with col2:
    if st.button("🔄 Reset to Defaults", use_container_width=True):
        if profile_file.exists():
            profile_file.unlink()
        st.info("Profile reset to defaults. Refresh the page.")
        st.rerun()

with col3:
    if st.button("🧪 Test Matching", use_container_width=True):
        st.info("Go to Jobs page to see match scores for all jobs")

# Profile Summary
st.markdown("---")
st.subheader("📊 Profile Summary")

col1, col2, col3 = st.columns(3)

with col1:
    st.metric("Total Skills", len(skills))
    st.metric("Preferred Tech", len(preferred_tech))

with col2:
    st.metric("Experience Level", experience_level.capitalize())
    st.metric("Remote Preference", remote_preference.capitalize())

with col3:
    st.metric("Min Score Threshold", f"{min_match_score}%")
    st.metric("Excluded Keywords", len(exclude_keywords))

# Quick Tips
st.markdown("---")
st.info("""
💡 **Tips for Better Matching:**
- Be specific with your skills (e.g., "React" instead of "Frontend")
- List your most important preferred technologies first
- Set realistic minimum match scores (60-70% is a good starting point)
- Update your profile regularly as you learn new skills
- Use exclude keywords to filter out jobs you're definitely not interested in
""")
