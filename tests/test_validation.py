"""Tests for link validation and content heuristics."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from validation.link_validator import validate_url, validate_content


class TestValidateUrl:
    def test_empty_url(self):
        status, reason = validate_url("")
        assert status == "fail"
        assert reason == "empty_url"

    def test_none_url(self):
        status, reason = validate_url(None)
        assert status == "fail"
        assert reason == "empty_url"

    def test_missing_scheme(self):
        status, reason = validate_url("www.example.com/job")
        assert status == "fail"
        assert reason == "missing_scheme"

    def test_non_http_scheme(self):
        status, reason = validate_url("ftp://files.example.com/job")
        assert status == "fail"
        assert reason == "non_http_scheme"

    def test_suspicious_tld_xyz(self):
        status, reason = validate_url("https://fake-jobs.xyz/apply")
        assert status == "fail"
        assert "suspicious_tld" in reason

    def test_suspicious_tld_ru(self):
        status, reason = validate_url("https://work.ru/job/123")
        assert status == "fail"
        assert "suspicious_tld" in reason

    def test_missing_domain(self):
        status, reason = validate_url("https://")
        assert status == "fail"
        assert reason == "missing_domain"

    def test_shortened_url_bitly(self):
        status, reason = validate_url("https://bit.ly/abc123")
        assert status == "flag"
        assert "shortened_url" in reason

    def test_http_without_s(self):
        status, reason = validate_url("http://example.com/jobs")
        assert status == "flag"
        assert "http_not_https" in reason


class TestValidateContent:
    def test_clean_content(self):
        flags = validate_content("This is a legitimate job description with enough text to pass.", "Software Engineer")
        assert flags == []

    def test_short_description(self):
        flags = validate_content("Apply now!", "Engineer")
        assert "description_too_short" in flags

    def test_spam_earn_pattern(self):
        flags = validate_content(
            "Work from home and earn $5000 per week with no experience needed!",
            "Remote Worker"
        )
        assert "spam_earn_pattern" in flags

    def test_repeated_title_word(self):
        flags = validate_content("A valid job description with enough content here.", "Engineer Engineer")
        assert "repeated_word_in_title" in flags

    def test_none_description(self):
        flags = validate_content(None, "Engineer")
        assert flags == []

    def test_none_title(self):
        flags = validate_content("A valid long enough description for the test that exceeds fifty characters.", None)
        assert flags == []
