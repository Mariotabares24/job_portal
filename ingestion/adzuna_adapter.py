import requests
from bs4 import BeautifulSoup

from config import ADZUNA_APP_ID, ADZUNA_APP_KEY, REQUEST_TIMEOUT
from ingestion.base_adapter import BaseAdapter


class AdzunaAdapter(BaseAdapter):
    source_name = "adzuna"
    BASE_URL = "https://api.adzuna.com/v1/api/jobs/us/search/1"

    def fetch(self, query: str, location: str) -> list[dict]:
        if not ADZUNA_APP_ID or not ADZUNA_APP_KEY:
            print("  [Adzuna] Skipping — ADZUNA_APP_ID or ADZUNA_APP_KEY not set")
            return []

        params = {
            "app_id": ADZUNA_APP_ID,
            "app_key": ADZUNA_APP_KEY,
            "what": query,
            "where": location,
            "results_per_page": 50,
            "content-type": "application/json",
        }
        print(f"  [Adzuna] Fetching: query={query!r}, location={location!r}")
        try:
            resp = requests.get(self.BASE_URL, params=params, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
            data = resp.json()
            results = data.get("results", [])
            print(f"  [Adzuna] Got {len(results)} results")
            return results
        except requests.RequestException as e:
            print(f"  [Adzuna] Request failed: {e}")
            return []

    def normalize(self, raw: dict) -> dict:
        description_html = raw.get("description", "")
        description = BeautifulSoup(description_html, "html.parser").get_text(separator=" ").strip()

        location_parts = []
        loc = raw.get("location", {})
        if isinstance(loc, dict):
            area = loc.get("area", [])
            if area:
                location_parts = [a for a in area if a]
        location_str = ", ".join(location_parts) if location_parts else None

        return {
            "source_job_id": str(raw.get("id", "")),
            "title": raw.get("title"),
            "company": raw.get("company", {}).get("display_name") if isinstance(raw.get("company"), dict) else None,
            "location": location_str,
            "posting_url": raw.get("redirect_url"),
            "date_posted": raw.get("created"),
            "description": description or None,
        }
