import requests
from bs4 import BeautifulSoup

from config import REQUEST_TIMEOUT
from ingestion.base_adapter import BaseAdapter

# Remotive category slugs — must match their API exactly.
# Use None to fetch all categories (for queries that don't map cleanly).
_CATEGORY_MAP = {
    "software engineer": "software-dev",
    "backend developer": "software-dev",
    "frontend developer": "software-dev",
    "data analyst": None,  # no "data" category — fetch all and let dedup handle overlap
    "data scientist": None,
    "devops": "devops-sysadmin",
    "product manager": "product",
    "designer": "design",
    "marketing": "marketing",
}


class RemotiveAdapter(BaseAdapter):
    source_name = "remotive"
    BASE_URL = "https://remotive.com/api/remote-jobs"

    def fetch(self, query: str, location: str) -> list[dict]:
        category = _CATEGORY_MAP.get(query.lower(), "software-dev")

        params = {"limit": 100}
        if category:
            params["category"] = category

        label = f"category={category!r}" if category else "all categories"
        print(f"  [Remotive] Fetching: {label}")
        try:
            resp = requests.get(self.BASE_URL, params=params, timeout=REQUEST_TIMEOUT + 5)
            resp.raise_for_status()
            data = resp.json()
            jobs = data.get("jobs", [])
            print(f"  [Remotive] Got {len(jobs)} results")
            return jobs
        except requests.RequestException as e:
            print(f"  [Remotive] Request failed: {e}")
            return []

    def normalize(self, raw: dict) -> dict:
        description_html = raw.get("description", "")
        description = BeautifulSoup(description_html, "html.parser").get_text(separator=" ").strip()

        location = raw.get("candidate_required_location", None)
        if not location or location.strip().lower() in ("", "anywhere"):
            location = "Remote"

        return {
            "source_job_id": str(raw.get("id", "")),
            "title": raw.get("title"),
            "company": raw.get("company_name"),
            "location": location,
            "posting_url": raw.get("url"),
            "date_posted": raw.get("publication_date"),
            "description": description or None,
        }
