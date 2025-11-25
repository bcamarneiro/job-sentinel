#!/usr/bin/env python3
"""Debug script to see what the LLM is actually seeing and returning."""

import json
import httpx
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup

# Test URL
company_name = "Stripe"
careers_url = "https://stripe.com/jobs/search"

print(f"Fetching {careers_url}...")

# Get the page with Playwright
playwright = sync_playwright().start()
browser = playwright.chromium.launch(headless=True)
context = browser.new_context(
    viewport={"width": 1920, "height": 1080},
    user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
)
page = context.new_page()
page.goto(careers_url, wait_until="networkidle", timeout=30000)
page.wait_for_timeout(2000)
html_content = page.content()
page.close()
context.close()
browser.close()
playwright.stop()

print(f"Got HTML: {len(html_content)} chars")

# Clean HTML
soup = BeautifulSoup(html_content, "html.parser")
for tag in soup(["script", "style", "noscript", "meta", "link", "svg", "path"]):
    tag.decompose()

main_content = soup.find("main") or soup.body or soup
cleaned_html = str(main_content)[:50000]  # Limit to 50k chars

print(f"Cleaned HTML: {len(cleaned_html)} chars")

# Save cleaned HTML for inspection
with open("debug_html.txt", "w") as f:
    f.write(cleaned_html)
print("Saved to debug_html.txt")

# Create prompt
prompt = f"""You are a job posting extraction system. Analyze the HTML from {company_name}'s careers page and extract ALL job postings.

TASK: Extract each job posting into a JSON object with these fields:
- title: The job title (string, required)
- url: The URL path to the job details page (string, required - must be a link to view the full job, not the careers page)
- location: Job location or "Remote" (string or null)
- description: Brief summary of the role (string or null, max 2 sentences)
- remote_policy: "remote" if remote/WFH, "hybrid" if partial remote, "onsite" if office-based, "unknown" if unclear (string)
- tech_stack: List of technologies/skills mentioned (array of strings, can be empty)

RULES:
1. ONLY extract actual job listings - ignore navigation, footers, headers
2. Each job MUST have both a title AND a specific URL
3. Return ONLY a JSON array - NO markdown, NO explanations, NO extra text
4. If no jobs found, return: []

EXAMPLE OUTPUT:
[{{"title":"Software Engineer","url":"/jobs/123","location":"Remote","description":"Build scalable systems","remote_policy":"remote","tech_stack":["Python","AWS"]}}]

HTML:
{cleaned_html}

JSON OUTPUT:"""

# Call Ollama
print("\nCalling Ollama (qwen2.5-coder:14b)...")
client = httpx.Client(base_url="http://localhost:11434", timeout=120.0)
response = client.post(
    "/api/generate",
    json={
        "model": "qwen2.5-coder:14b",
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.1,
            "num_predict": 4096,
        }
    }
)

response_data = response.json()
response_text = response_data.get("response", "").strip()

print(f"\nLLM Response ({len(response_text)} chars):")
print("="*60)
print(response_text[:2000])
print("="*60)

# Save response
with open("debug_llm_response.txt", "w") as f:
    f.write(response_text)
print("\nSaved full response to debug_llm_response.txt")

# Try to parse as JSON
try:
    # Remove markdown if present
    if response_text.startswith("```"):
        lines = response_text.split("\n")
        for i, line in enumerate(lines):
            if line.strip().startswith("["):
                response_text = "\n".join(lines[i:])
                break

    jobs = json.loads(response_text)
    print(f"\n✓ Valid JSON! Found {len(jobs)} jobs")
    if jobs:
        print("\nFirst job:")
        print(json.dumps(jobs[0], indent=2))
except json.JSONDecodeError as e:
    print(f"\n✗ JSON parse error: {e}")

client.close()
