# Job Sentinel GUI 🔍

A modern Streamlit-based web interface for managing job scraping and matching.

## Features

### 📋 Jobs Page
- Browse all scraped jobs in a searchable table
- Filter by company, tech stack, location, and remote policy
- Color-coded match scores (green = excellent, yellow = good, red = poor)
- Detailed job view with full description and tech stack
- One-click apply buttons
- Export to CSV

### 🏢 Companies Page
- View all companies with scraping status indicators
- Edit company URLs directly in the UI
- Test scraping for individual companies
- Add new companies
- See job counts and last scrape times
- Bulk export company list

### ⚙️ Scraping Page
- Run batch scraping across all companies
- Monitor real-time progress with live logs
- View scraping statistics (success/failure rates, jobs found)
- Configure scraping options (model selection, retry logic)
- Review historical scraping reports

### 👤 Profile Page
- Configure your skills and preferred technologies
- Set remote work preferences
- Define minimum match score thresholds
- Add exclusion keywords
- See how the matching algorithm works

## Installation

The required packages are already installed:
```bash
pip install streamlit pandas plotly
```

## Running the GUI

### Option 1: Simple Start
```bash
streamlit run app.py
```

The GUI will open in your browser at `http://localhost:8501`

### Option 2: Custom Port
```bash
streamlit run app.py --server.port 8502
```

### Option 3: Network Access
To access from other devices on your network:
```bash
streamlit run app.py --server.address 0.0.0.0
```

## Navigation

The GUI has 5 main sections accessible from the sidebar:

1. **🏠 Home** - Dashboard with quick stats and overview
2. **📋 Jobs** - Browse and filter job listings
3. **🏢 Companies** - Manage company URLs and test scraping
4. **⚙️ Scraping** - Run scraping jobs and monitor progress
5. **👤 Profile** - Configure your skills for job matching

## Usage Tips

### First Time Setup
1. Go to **Profile** page and add your skills/preferences
2. Visit **Companies** page to verify company URLs
3. Go to **Scraping** page and start a scraping job
4. Check **Jobs** page to see results and match scores

### Testing Individual Companies
1. Go to **Companies** page
2. Select a company from the dropdown
3. Click "🧪 Test Scrape" to test the URL
4. Fix the URL if needed and test again

### Monitoring Long-Running Scrapes
1. Start scraping from **Scraping** page
2. The page will auto-refresh to show progress
3. Live logs update every 5 seconds
4. You can stop the scraping at any time

### Filtering Jobs
1. Go to **Jobs** page
2. Use sidebar filters for:
   - Company names
   - Remote policy (remote/hybrid/onsite)
   - Tech stack
   - Locations
3. Click on a job to see full details

## Architecture

```
app.py                          # Main entry point and home page
├── pages/
│   ├── 1_📋_Jobs.py            # Job browsing and filtering
│   ├── 2_🏢_Companies.py       # Company management
│   ├── 3_⚙️_Scraping.py        # Scraping control and monitoring
│   └── 4_👤_Profile.py         # User profile configuration
├── data/
│   ├── jobs.db                 # SQLite database
│   ├── profile.json            # User profile
│   └── logs/                   # Scraping logs
└── src/
    ├── database/               # Database models
    ├── scrapers/               # Scraper implementations
    └── ...
```

## Keyboard Shortcuts

- `R` - Refresh current page
- `C` - Clear Streamlit cache
- `S` - Open settings sidebar

## Configuration

### Database
The GUI automatically connects to `data/jobs.db`. No configuration needed.

### Profile
Your profile is saved to `data/profile.json` and persists between sessions.

### Logs
Scraping logs are saved to `data/logs/` with timestamps.

## Troubleshooting

### GUI won't start
```bash
# Check if Streamlit is installed
pip show streamlit

# Reinstall if needed
pip install --upgrade streamlit
```

### Database errors
```bash
# Check if database exists
ls -la data/jobs.db

# Run migrations if needed
python -m src.database.init_db
```

### Port already in use
```bash
# Use a different port
streamlit run app.py --server.port 8502
```

## Performance Tips

- **Scraping**: LLM scraping takes 5-30s per company
- **Filtering**: Filters apply instantly to all jobs
- **Auto-refresh**: Scraping page refreshes every 5s when active
- **Cache**: Streamlit caches database queries for faster loading

## Advanced Usage

### Custom Themes
Create `.streamlit/config.toml`:
```toml
[theme]
primaryColor = "#FF4B4B"
backgroundColor = "#0E1117"
secondaryBackgroundColor = "#262730"
textColor = "#FAFAFA"
font = "sans serif"
```

### Environment Variables
```bash
# Set custom database path
export DATABASE_URL="sqlite:///path/to/custom.db"

# Set Ollama URL
export OLLAMA_BASE_URL="http://localhost:11434"
```

## Development

To modify the GUI:

1. Edit the page files in `pages/`
2. Streamlit auto-reloads on file changes
3. Use `st.rerun()` to force a refresh
4. Test changes by refreshing the browser

## Support

For issues or questions:
1. Check the logs in `data/logs/`
2. Review database with SQLite browser
3. Test scrapers individually from Companies page

---

**Built with:**
- [Streamlit](https://streamlit.io/) - Web framework
- [Pandas](https://pandas.pydata.org/) - Data manipulation
- [Plotly](https://plotly.com/) - Visualizations
- [SQLAlchemy](https://www.sqlalchemy.org/) - Database ORM
