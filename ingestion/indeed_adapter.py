import re
from urllib.parse import quote_plus

import feedparser
import requests
from bs4 import BeautifulSoup

from config import REQUEST_TIMEOUT
from ingestion.base_adapter import BaseAdapter

_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)


class IndeedAdapter(BaseAdapter):
    source_name = "indeed"
    BASE_URL = "https://www.indeed.com/rss"

    def fetch(self, query: str, location: str) -> list[dict]:
        url = f"{self.BASE_URL}?q={quote_plus(query)}&l={quote_plus(location)}"
        print(f"  [Indeed] Fetching: {url}")

        # Fetch with a browser User-Agent — Indeed blocks default Python UA
        try:
            resp = requests.get(url, headers={"User-Agent": _USER_AGENT}, timeout=REQUEST_TIMEOUT + 5)
            resp.raise_for_status()
            raw_xml = resp.text
        except requests.RequestException as e:
            print(f"  [Indeed] HTTP error: {e}")
            return []

        feed = feedparser.parse(raw_xml)
        if feed.bozo and not feed.entries:
            print(f"  [Indeed] Feed parse error: {feed.bozo_exception}")
            # Try to salvage by cleaning the XML
            cleaned = re.sub(r"&(?!amp;|lt;|gt;|quot;|apos;)", "&amp;", raw_xml)
            feed = feedparser.parse(cleaned)
            if feed.bozo and not feed.entries:
                print(f"  [Indeed] Still failed after cleanup: {feed.bozo_exception}")
                return []

        print(f"  [Indeed] Got {len(feed.entries)} entries")
        return feed.entries

    def normalize(self, raw: dict) -> dict:
        description_html = raw.get("summary", "") or raw.get("description", "")
        description = BeautifulSoup(description_html, "html.parser").get_text(separator=" ").strip()

        # Indeed RSS sometimes embeds company in the title as "Title - Company"
        title = raw.get("title", "")
        company = None
        if " - " in title:
            parts = title.rsplit(" - ", 1)
            title = parts[0].strip()
            company = parts[1].strip()

        # Try to extract source_job_id from the link
        link = raw.get("link", "")
        source_job_id = None
        jk_match = re.search(r"jk=([a-f0-9]+)", link)
        if jk_match:
            source_job_id = jk_match.group(1)

        published = raw.get("published", None)

        return {
            "source_job_id": source_job_id,
            "title": title or None,
            "company": company,
            "location": None,  # Indeed RSS does not reliably include location
            "posting_url": link or None,
            "date_posted": published,
            "description": description or None,
        }
