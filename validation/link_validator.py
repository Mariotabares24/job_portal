import re
from urllib.parse import urlparse

import requests

from config import REQUEST_TIMEOUT, SUSPICIOUS_TLDS, SHORTENED_DOMAINS

# Known ATS / job board domains that legitimately host jobs for other companies.
# A URL on one of these domains is NOT suspicious even if it doesn't match the company name.
KNOWN_ATS_DOMAINS = {
    "workday.com", "myworkdayjobs.com",
    "greenhouse.io", "boards.greenhouse.io",
    "lever.co", "jobs.lever.co",
    "smartrecruiters.com",
    "icims.com",
    "taleo.net", "oracle.com",
    "jobvite.com",
    "ultipro.com",
    "paycom.com", "paycomonline.net",
    "bamboohr.com",
    "jazz.co", "applytojob.com",
    "recruitee.com",
    "breezy.hr",
    "ashbyhq.com",
    "rippling.com",
    "adzuna.com",
    "indeed.com",
    "linkedin.com",
    "glassdoor.com",
    "ziprecruiter.com",
    "themuse.com",
    "monster.com",
    "careerbuilder.com",
    "simplyhired.com",
    "dice.com",
    "angel.co", "wellfound.com",
    "hired.com",
    "builtin.com",
    "google.com",
    "facebook.com", "metacareers.com",
    "amazon.jobs",
    "apple.com",
    "microsoft.com",
    "jobs.ashbyhq.com",
    "app.trinethire.com",
    "careers-page.com",
    "dover.com",
}


def _is_known_ats(domain: str) -> bool:
    """Check if a domain belongs to a known ATS or job board."""
    for ats in KNOWN_ATS_DOMAINS:
        if domain == ats or domain.endswith("." + ats):
            return True
    return False


def validate_url(url: str, company: str | None = None) -> tuple[str, str]:
    """
    Validate a posting URL.
    Returns (status, reason) where status is 'pass', 'flag', or 'fail'.
    """
    if not url or not url.strip():
        return "fail", "empty_url"

    try:
        parsed = urlparse(url)
    except Exception:
        return "fail", "malformed_url"

    if not parsed.scheme:
        return "fail", "missing_scheme"

    if parsed.scheme not in ("http", "https"):
        return "fail", "non_http_scheme"

    if not parsed.netloc:
        return "fail", "missing_domain"

    domain = parsed.netloc.lower()
    # Strip port
    if ":" in domain:
        domain = domain.split(":")[0]

    # Check suspicious TLDs
    for tld in SUSPICIOUS_TLDS:
        if domain.endswith(tld):
            return "fail", f"suspicious_tld:{tld}"

    reasons = []

    # HTTP without S
    if parsed.scheme == "http":
        reasons.append("http_not_https")

    # Shortened URL
    base_domain = domain
    if base_domain.startswith("www."):
        base_domain = base_domain[4:]
    if base_domain in SHORTENED_DOMAINS:
        reasons.append("shortened_url")

    # HEAD request to check reachability and redirects
    redirect_detected = False
    try:
        resp = requests.head(url, timeout=REQUEST_TIMEOUT, allow_redirects=False)
        if 300 <= resp.status_code < 400:
            redirect_detected = True
            reasons.append("redirect_detected")
    except requests.ConnectionError:
        reasons.append("url_unreachable")
    except requests.Timeout:
        reasons.append("url_unreachable")
    except requests.RequestException:
        reasons.append("url_unreachable")

    # ATS domain vs company name mismatch
    # Skip this check if the domain is a known ATS/job board platform
    if company and not _is_known_ats(base_domain):
        if not redirect_detected and "url_unreachable" not in reasons:
            company_lower = company.lower()
            # Strip common suffixes for matching
            company_clean = re.sub(r'\b(inc|llc|corp|ltd|co)\b', '', company_lower).strip()
            company_words = [w for w in company_clean.split() if len(w) > 2]
            if company_words and not any(w in domain for w in company_words):
                reasons.append("ats_domain_mismatch")

    if reasons:
        return "flag", "; ".join(reasons)

    return "pass", "clean"


def validate_content(description: str | None, title: str | None) -> list[str]:
    """
    Week 9 spam/scam heuristics on the content itself.
    Returns a list of reason strings (empty if clean).
    """
    flags = []

    if description is not None:
        if len(description.strip()) < 50:
            flags.append("description_too_short")

        # "work from home earn $X/hour" with high amounts
        if re.search(r"(work from home|earn|make)\s.*\$\d{3,}", description, re.IGNORECASE):
            flags.append("spam_earn_pattern")

    if title:
        words = title.lower().split()
        for i in range(len(words) - 1):
            if words[i] == words[i + 1]:
                flags.append("repeated_word_in_title")
                break

    return flags
