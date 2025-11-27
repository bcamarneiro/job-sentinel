"""ATS Platform Statistics Page - View supported and unsupported ATS platforms."""

import streamlit as st
from collections import Counter
import re
from sqlalchemy import func

from src.infrastructure.database import Company, get_db


st.set_page_config(page_title="ATS Statistics", page_icon="📊", layout="wide")

st.title("📊 ATS Platform Statistics")
st.markdown("View statistics on detected ATS platforms (both supported and unsupported)")

# Initialize services
db = next(get_db())

# Get unsupported platform detections from last_error field
companies_with_detection = (
    db.query(Company)
    .filter(Company.last_error.isnot(None), Company.last_error.contains("[UNSUPPORTED_ATS:"))
    .all()
)

# Count platforms
platform_counts = Counter()
company_examples = {}
detection_dates = {}

for company in companies_with_detection:
    # Extract platform name from last_error using regex
    match = re.search(r"\[UNSUPPORTED_ATS:(\w+)\]", company.last_error)
    if match:
        platform_name = match.group(1)
        platform_counts[platform_name] += 1

        # Store first example company for each platform
        if platform_name not in company_examples:
            company_examples[platform_name] = company.name
            detection_dates[platform_name] = company.updated_at or company.created_at

# Get supported platforms in use
supported_platforms = (
    db.query(Company.board_type, func.count(Company.id))
    .filter(Company.board_type.isnot(None), Company.board_type != "generic")
    .group_by(Company.board_type)
    .all()
)

# Get generic/LLM scraper usage
generic_count = (
    db.query(func.count(Company.id)).filter(Company.board_type == "generic").scalar()
)

# Display metrics
col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric("Supported Platforms", len(supported_platforms))

with col2:
    total_companies = sum(count for _, count in supported_platforms)
    st.metric("Companies Using Supported", total_companies)

with col3:
    st.metric("Unsupported Platforms Detected", len(platform_counts))

with col4:
    st.metric("Companies Using LLM Scraper", generic_count or 0)

st.markdown("---")

# Supported Platforms Section
st.subheader("✓ Supported Platforms")
if supported_platforms:
    # Sort by count descending
    sorted_platforms = sorted(supported_platforms, key=lambda x: x[1], reverse=True)

    # Create columns for better layout
    cols = st.columns(3)
    for idx, (platform, count) in enumerate(sorted_platforms):
        with cols[idx % 3]:
            st.metric(platform.upper(), count, delta=None)
else:
    st.info("No companies using supported platforms")

st.markdown("---")

# Unsupported Platforms Section
st.subheader("⚠️ Unsupported Platforms Detected")
st.caption("These companies are automatically using the LLM scraper as fallback")

if platform_counts:
    # Create a dataframe for better display
    import pandas as pd

    data = []
    for platform, count in platform_counts.most_common():
        data.append(
            {
                "Platform": platform.title(),
                "Detections": count,
                "Example Company": company_examples.get(platform, ""),
                "First Detected": detection_dates.get(platform, "").strftime("%Y-%m-%d")
                if detection_dates.get(platform)
                else "",
            }
        )

    df = pd.DataFrame(data)

    # Display as table
    st.dataframe(
        df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Platform": st.column_config.TextColumn("Platform", width="medium"),
            "Detections": st.column_config.NumberColumn(
                "Detections",
                width="small",
                help="Number of times this platform was detected",
            ),
            "Example Company": st.column_config.TextColumn(
                "Example Company", width="medium"
            ),
            "First Detected": st.column_config.TextColumn(
                "First Detected", width="small"
            ),
        },
    )

    # Summary stats
    total_unsupported = sum(platform_counts.values())
    unique_platforms = len(platform_counts)

    col1, col2 = st.columns(2)
    with col1:
        st.metric("Total Unsupported Detections", total_unsupported)
    with col2:
        st.metric("Unique Unsupported Platforms", unique_platforms)

    # Recommendation
    if platform_counts:
        top_platform = platform_counts.most_common(1)[0]
        st.info(
            f"💡 **Recommendation:** Consider adding a dedicated scraper for '{top_platform[0].title()}' "
            f"({top_platform[1]} detections)"
        )

    # Visualization
    st.subheader("Platform Distribution")
    chart_data = pd.DataFrame(
        {
            "Platform": [p.title() for p in platform_counts.keys()],
            "Count": list(platform_counts.values()),
        }
    )
    st.bar_chart(chart_data.set_index("Platform"))

else:
    st.success("✅ No unsupported platforms detected in the selected time range")
    st.info("All companies are using supported scrapers")

st.markdown("---")

# LLM Scraper Details
if generic_count and generic_count > 0:
    st.subheader("🤖 Companies Using LLM Scraper")

    # Get companies using generic scraper
    generic_companies = (
        db.query(Company)
        .filter(Company.board_type == "generic")
        .order_by(Company.name)
        .all()
    )

    if generic_companies:
        import pandas as pd

        company_data = []
        for company in generic_companies:
            company_data.append(
                {
                    "Company": company.name,
                    "Website": company.website or company.domain,
                    "Status": company.status or "unknown",
                }
            )

        df = pd.DataFrame(company_data)
        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Company": st.column_config.TextColumn("Company", width="medium"),
                "Website": st.column_config.LinkColumn("Website", width="large"),
                "Status": st.column_config.TextColumn("Status", width="small"),
            },
        )

# Refresh button
st.markdown("---")
if st.button("🔄 Refresh Statistics", type="primary"):
    st.rerun()
