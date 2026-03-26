import requests
from bs4 import BeautifulSoup

from config import REQUEST_TIMEOUT
from ingestion.base_adapter import BaseAdapter


# The Muse uses specific category strings — these must match their API exactly.
# "Engineering" does NOT work; "Software Engineering" does.
_CATEGORY_MAP = {
    "software engineer": "Software Engineering",
    "backend developer": "Software Engineering",
    "frontend developer": "Software Engineering",
    "data analyst": "Data and Analytics",
    "data scientist": "Data and Analytics",
    "product manager": "Product",
    "designer": "Design and UX",
    "marketing": "Marketing and PR",
    "devops": "IT",
}


class TheMuseAdapter(BaseAdapter):
    source_name = "themuse"
    BASE_URL = "https://www.themuse.com/api/public/jobs"

    def fetch(self, query: str, location: str) -> list[dict]:
        category = _CATEGORY_MAP.get(query.lower(), "Engineering")

        # Fetch multiple pages to get more results
        all_results = []
        for page_num in range(3):  # pages 0, 1, 2
            params = {
                "page": page_num,
                "category": category,
            }

            # The Muse API uses specific location strings.
            # Omit location to get all results — filter client-side if needed.
            # If "remote" is requested, don't add location filter.

            print(f"  [TheMuse] Fetching: category={category!r}, page={page_num}")
            try:
                resp = requests.get(self.BASE_URL, params=params, timeout=REQUEST_TIMEOUT + 5)
                resp.raise_for_status()
                data = resp.json()
                results = data.get("results", [])
                all_results.extend(results)
                print(f"  [TheMuse] Page {page_num}: {len(results)} results")

                # Stop if fewer results than a full page
                if len(results) < 20:
                    break
            except requests.RequestException as e:
                print(f"  [TheMuse] Request failed (page {page_num}): {e}")
                break

        print(f"  [TheMuse] Total: {len(all_results)} results for {category!r}")
        return all_results

    def normalize(self, raw: dict) -> dict:
        contents_html = raw.get("contents", "")
        description = BeautifulSoup(contents_html, "html.parser").get_text(separator=" ").strip()

        locations = raw.get("locations", [])
        location_str = None
        if locations:
            loc_names = [loc.get("name", "") for loc in locations if isinstance(loc, dict)]
            location_str = "; ".join(n for n in loc_names if n) or None

        company = None
        comp = raw.get("company", {})
        if isinstance(comp, dict):
            company = comp.get("name")

        refs = raw.get("refs", {})
        landing_page = refs.get("landing_page", "") if isinstance(refs, dict) else ""

        return {
            "source_job_id": str(raw.get("id", "")),
            "title": raw.get("name"),
            "company": company,
            "location": location_str,
            "posting_url": landing_page or None,
            "date_posted": raw.get("publication_date"),
            "description": description or None,
        }
