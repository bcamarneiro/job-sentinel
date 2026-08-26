"""Profile page - Configure skills and preferences for job matching."""

import streamlit as st

from src.infrastructure.database.models import UserProfile
from src.infrastructure.database.session import get_session

st.set_page_config(page_title="Profile", page_icon="👤", layout="wide")

st.title("👤 Your Profile")
st.markdown("Configure your skills, preferences, and criteria for job matching")

# Experience level mapping
experience_map = {"junior": 2, "mid": 5, "senior": 8, "lead": 12, "principal": 15}

experience_reverse_map = {v: k for k, v in experience_map.items()}

# Load profile from database
with get_session() as db:
    profile = db.query(UserProfile).first()

    if not profile:
        st.warning("⚠️ No profile found. Creating a new one...")
        profile = UserProfile(
            version=1,
            experience_years=5,
            skills={"technical": [], "preferred": []},
            desired_roles={"primary": [], "secondary": []},
            preferences={
                "remote_preference": "remote",
                "locations": ["Remote"],
                "min_match_score": 60,
                "exclude_keywords": [],
            },
        )
        db.add(profile)
        db.commit()
        db.refresh(profile)

    # Extract values
    skills = profile.skills.get("technical", [])
    preferred_tech = profile.skills.get("preferred", [])
    experience_years = profile.experience_years
    experience_level = experience_reverse_map.get(experience_years, "mid")

    prefs = profile.preferences
    remote_preference = prefs.get("remote_preference", "remote")
    locations = prefs.get("locations", ["Remote"])
    min_match_score = prefs.get("min_match_score", 60)
    exclude_keywords = prefs.get("exclude_keywords", [])

    desired_roles = profile.desired_roles.get("primary", [])

st.markdown("---")

# Personal Information
st.subheader("📋 Basic Information")

col1, col2 = st.columns(2)

with col1:
    new_experience_level = st.selectbox(
        "Experience Level",
        options=["junior", "mid", "senior", "lead", "principal"],
        index=["junior", "mid", "senior", "lead", "principal"].index(experience_level),
        help="Your current experience level. This helps filter jobs by seniority: Junior (0-3 years), Mid (3-7 years), Senior (7-12 years), Lead (12-18 years), Principal (18+ years).",
    )

with col2:
    st.metric("Experience Years", experience_map[new_experience_level])

# Skills & Technologies
st.markdown("---")
st.subheader("💻 Skills & Technologies")

col1, col2 = st.columns(2)

with col1:
    st.markdown("**Your Skills**")
    st.markdown("*Add the technologies and skills you're proficient in*")

    skills_input = st.text_area(
        "Enter skills (one per line)",
        value="\n".join(skills),
        placeholder="Python\nReact\nDocker\nAWS\nTypeScript\nNode.js",
        height=200,
        help="List all technologies and skills you're proficient in. Be specific (e.g., 'React', 'PostgreSQL', 'AWS Lambda'). These are used to calculate match scores (40% weight).",
    )
    new_skills = [s.strip() for s in skills_input.split("\n") if s.strip()]

    if new_skills:
        st.info(f"✓ {len(new_skills)} skills configured")

with col2:
    st.markdown("**Preferred Technologies**")
    st.markdown("*Technologies you'd like to work with (prioritized in matching)*")

    preferred_tech_input = st.text_area(
        "Enter preferred tech (one per line)",
        value="\n".join(preferred_tech),
        placeholder="Kubernetes\nGraphQL\nPostgreSQL\nReact\nTypeScript",
        height=200,
        help="Technologies you'd love to work with next. Jobs featuring these get bonus points (30% weight). Example: If you know Python but want to learn Go, add Go here.",
    )
    new_preferred_tech = [t.strip() for t in preferred_tech_input.split("\n") if t.strip()]

    if new_preferred_tech:
        st.success(f"✓ {len(new_preferred_tech)} preferred technologies")

# Desired Roles
st.markdown("---")
st.subheader("🎯 Desired Roles")

st.markdown("*Job titles you're interested in*")

roles_input = st.text_area(
    "Enter desired roles (one per line)",
    value="\n".join(desired_roles) if desired_roles else "",
    placeholder="Senior Software Engineer\nFull Stack Developer\nTech Lead\nStaff Engineer",
    height=150,
    help="Job titles you're looking for. The matcher will prioritize jobs with similar titles. Example: 'Senior Backend Engineer', 'Full Stack Developer', 'DevOps Engineer'.",
)
new_desired_roles = [r.strip() for r in roles_input.split("\n") if r.strip()]

if new_desired_roles:
    st.success(f"✓ {len(new_desired_roles)} desired roles")

# Work Preferences
st.markdown("---")
st.subheader("🌍 Work Preferences")

col1, col2 = st.columns(2)

with col1:
    new_remote_preference = st.selectbox(
        "Remote Work Preference",
        options=["remote", "hybrid", "onsite", "any"],
        index=["remote", "hybrid", "onsite", "any"].index(remote_preference),
        help="Your preferred work arrangement. Jobs matching this get higher scores (15% weight). 'Any' = no preference, 'Remote' = 100% remote only, 'Hybrid' = flexible remote/office.",
    )

with col2:
    new_min_match_score = st.slider(
        "Minimum Match Score (%)",
        min_value=0,
        max_value=100,
        value=min_match_score,
        step=5,
        help="Only show jobs scoring above this threshold on the Jobs page. Recommended: 60-70% for good coverage, 80%+ for only excellent matches.",
    )

st.markdown("**Preferred Locations**")
locations_input = st.text_area(
    "Enter locations (one per line)",
    value="\n".join(locations),
    placeholder="Remote\nSan Francisco, CA\nNew York, NY\nLondon, UK",
    height=100,
    help="Locations you're willing to work from. Jobs in these locations get bonus points (10% weight). Add 'Remote' if you want remote jobs prioritized.",
)
new_locations = [loc.strip() for loc in locations_input.split("\n") if loc.strip()]

# Exclusions
st.markdown("---")
st.subheader("🚫 Exclusions")

st.markdown("**Keywords to Exclude**")
st.markdown("*Jobs containing these keywords will be filtered out or scored lower*")

exclude_input = st.text_area(
    "Enter keywords to exclude (one per line)",
    value="\n".join(exclude_keywords),
    placeholder="Java\nPHP\nWindows Server\nOnsite only",
    height=100,
    help="Keywords that indicate jobs you don't want. Jobs containing these get a 20% score penalty. Example: 'Java', 'Windows', 'On-site required'.",
)
new_exclude_keywords = [k.strip() for k in exclude_input.split("\n") if k.strip()]

# Matching Algorithm
st.markdown("---")
st.subheader("🔬 Matching Algorithm")

with st.expander("ℹ️ How Job Matching Works"):
    st.markdown(
        """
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
    """
    )

# Save Profile
st.markdown("---")

col1, col2 = st.columns([3, 1])

with col1:
    if st.button(
        "💾 Save Profile",
        width="stretch",
        type="primary",
        help="Save all profile changes to the database. Your updated preferences will be used for all future job matching.",
    ):
        with get_session() as db:
            profile = db.query(UserProfile).first()

            if not profile:
                profile = UserProfile(version=1)
                db.add(profile)

            # Update profile
            profile.experience_years = experience_map[new_experience_level]
            profile.skills = {"technical": new_skills, "preferred": new_preferred_tech}
            profile.desired_roles = {"primary": new_desired_roles, "secondary": []}
            profile.preferences = {
                "remote_preference": new_remote_preference,
                "locations": new_locations,
                "min_match_score": new_min_match_score,
                "exclude_keywords": new_exclude_keywords,
            }

            db.commit()
            st.success("✓ Profile saved successfully to database!")
            st.rerun()

with col2:
    if st.button(
        "🧪 Test Matching",
        width="stretch",
        help="Navigate to the Jobs page to see how your profile matches against scraped jobs. Run matching there to calculate scores.",
    ):
        st.switch_page("pages/1_📋_Jobs.py")

# Profile Summary
st.markdown("---")
st.subheader("📊 Profile Summary")

col1, col2, col3 = st.columns(3)

with col1:
    st.metric("Total Skills", len(new_skills))
    st.metric("Preferred Tech", len(new_preferred_tech))

with col2:
    st.metric("Experience Level", new_experience_level.capitalize())
    st.metric("Remote Preference", new_remote_preference.capitalize())

with col3:
    st.metric("Min Score Threshold", f"{new_min_match_score}%")
    st.metric("Excluded Keywords", len(new_exclude_keywords))

# Quick Tips
st.markdown("---")
st.info(
    """
💡 **Tips for Better Matching:**
- Be specific with your skills (e.g., "React" instead of "Frontend")
- List your most important preferred technologies
- Set realistic minimum match scores (60-70% is a good starting point)
- Update your profile regularly as you learn new skills
- Use exclude keywords to filter out jobs you're definitely not interested in
- After saving, go to the Jobs page and click "Match Unmatched Jobs"
"""
)
