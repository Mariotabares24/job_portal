import hashlib
import re
from abc import ABC, abstractmethod
from datetime import datetime, timezone

# Week 9 normalization patterns
_TITLE_SUFFIX = re.compile(
    r"\s*[-–|/]\s*(remote|contract|full[- ]?time|part[- ]?time|hybrid|intern(?:ship)?|temporary|freelance)\.?\s*$",
    re.IGNORECASE,
)
_TITLE_PARENS = re.compile(r"\s*\((?:remote|contract|full[- ]?time|part[- ]?time|hybrid)\)\s*$", re.IGNORECASE)

_COMPANY_SUFFIX = re.compile(
    r",?\s*\b(Inc\.?|LLC\.?|Corp\.?|Corporation|Ltd\.?|Limited|Co\.?|L\.?P\.?|PLC)\s*$",
    re.IGNORECASE,
)

_STATE_ABBREVS = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas",
    "CA": "California", "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware",
    "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho",
    "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas",
    "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland",
    "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi",
    "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
    "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma",
    "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina",
    "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah",
    "VT": "Vermont", "VA": "Virginia", "WA": "Washington", "WV": "West Virginia",
    "WI": "Wisconsin", "WY": "Wyoming", "DC": "District of Columbia",
}

_REMOTE_VARIANTS = re.compile(
    r"^(remote|work from home|wfh|anywhere|fully remote|100% remote|remote/anywhere)$",
    re.IGNORECASE,
)


def normalize_title(title: str | None) -> str | None:
    if not title:
        return None
    t = _TITLE_PARENS.sub("", title)
    t = _TITLE_SUFFIX.sub("", t)
    return t.strip()


def normalize_company(company: str | None) -> str | None:
    if not company:
        return None
    return _COMPANY_SUFFIX.sub("", company).strip()


def normalize_location(location: str | None) -> str | None:
    if not location:
        return None
    loc = location.strip()
    if _REMOTE_VARIANTS.match(loc):
        return "Remote"
    # Expand state abbreviations: "Chicago, IL" -> "Chicago, Illinois"
    parts = [p.strip() for p in loc.split(",")]
    if len(parts) >= 2:
        state = parts[-1].strip().upper()
        if state in _STATE_ABBREVS:
            parts[-1] = _STATE_ABBREVS[state]
    return ", ".join(parts)


def compute_description_hash(description: str | None) -> str | None:
    if not description:
        return None
    return hashlib.sha256(description.encode("utf-8")).hexdigest()


class BaseAdapter(ABC):
    source_name: str = ""

    @abstractmethod
    def fetch(self, query: str, location: str) -> list[dict]:
        """Fetch raw job data from the source. Returns list of raw dicts."""
        ...

    def normalize(self, raw: dict) -> dict:
        """Map a raw dict to the normalized schema. Subclasses override field extraction."""
        raise NotImplementedError

    def run(self, query: str, location: str) -> list[dict]:
        """Fetch + normalize. Returns list of normalized job dicts ready for insert."""
        raw_jobs = self.fetch(query, location)
        normalized = []
        for raw in raw_jobs:
            try:
                job = self.normalize(raw)
                job["source"] = self.source_name
                job["ingestion_timestamp"] = datetime.now(timezone.utc).isoformat()
                job["description_hash"] = compute_description_hash(job.get("description"))
                job["normalized_title"] = normalize_title(job.get("title"))
                job["normalized_company"] = normalize_company(job.get("company"))
                job["normalized_location"] = normalize_location(job.get("location"))
                job.setdefault("chain_log_status", "pending")
                normalized.append(job)
            except Exception as e:
                print(f"  [WARN] Failed to normalize record from {self.source_name}: {e}")
        return normalized
