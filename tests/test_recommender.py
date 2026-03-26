"""Tests for the recommendation engine."""

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config

from database.db import get_connection, insert_job
from recommendation.recommender import recommend, _clean_text, _profile_to_text


class TestHelpers:
    def test_clean_text(self):
        result = _clean_text("Hello, World! Python 3.11")
        assert result == "hello world python 3 11"

    def test_profile_to_text(self):
        profile = {
            "skills": ["Python", "SQL"],
            "interests": ["backend"],
            "location": "Chicago",
            "keywords": ["intern"],
        }
        text = _profile_to_text(profile)
        assert "Python" in text
        assert "SQL" in text
        assert "backend" in text
        assert "Chicago" in text


class TestRecommend:
    def setup_method(self):
        self._tmpfile = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmpfile.close()
        config.DATABASE_PATH = self._tmpfile.name

        conn = get_connection()
        schema_path = Path(__file__).resolve().parent.parent / "database" / "schema.sql"
        with open(schema_path) as f:
            conn.executescript(f.read())

        jobs = [
            {"source": "test", "source_job_id": "1", "title": "Python Backend Developer",
             "company": "TechCo", "location": "Chicago", "posting_url": "https://a.com/1",
             "description": "Python backend developer needed. Experience with Django, REST APIs, and SQL databases.",
             "description_hash": "h1", "normalized_title": "Python Backend Developer",
             "normalized_company": "TechCo", "normalized_location": "Chicago",
             "ingestion_timestamp": "2026-01-01T00:00:00", "validation_status": "pass",
             "validation_reason": "clean"},
            {"source": "test", "source_job_id": "2", "title": "Marketing Manager",
             "company": "AdCo", "location": "New York", "posting_url": "https://b.com/2",
             "description": "Marketing manager for digital campaigns. SEO, social media, content strategy.",
             "description_hash": "h2", "normalized_title": "Marketing Manager",
             "normalized_company": "AdCo", "normalized_location": "New York",
             "ingestion_timestamp": "2026-01-01T00:00:00", "validation_status": "pass",
             "validation_reason": "clean"},
            {"source": "test", "source_job_id": "3", "title": "Data Analyst",
             "company": "DataCo", "location": "Chicago", "posting_url": "https://c.com/3",
             "description": "Data analyst role. Python, SQL, machine learning, data visualization.",
             "description_hash": "h3", "normalized_title": "Data Analyst",
             "normalized_company": "DataCo", "normalized_location": "Chicago",
             "ingestion_timestamp": "2026-01-01T00:00:00", "validation_status": "pass",
             "validation_reason": "clean"},
        ]
        for job in jobs:
            insert_job(conn, job)
        conn.close()

    def teardown_method(self):
        try:
            os.unlink(self._tmpfile.name)
        except OSError:
            pass

    def test_recommend_returns_results(self):
        profile = {
            "skills": ["Python", "SQL", "machine learning"],
            "interests": ["data analysis", "backend"],
            "location": "Chicago",
            "keywords": ["analyst"],
        }
        results = recommend(profile, top_n=3)
        assert len(results) > 0
        assert "score" in results[0]
        assert "top_terms" in results[0]

    def test_relevant_jobs_ranked_higher(self):
        profile = {
            "skills": ["Python", "SQL", "machine learning"],
            "interests": ["data analysis"],
            "location": "Chicago",
            "keywords": ["data"],
        }
        results = recommend(profile, top_n=3)
        titles = [r["title"] for r in results]
        marketing_idx = next((i for i, t in enumerate(titles) if "Marketing" in t), len(titles))
        data_idx = next((i for i, t in enumerate(titles) if "Data" in t), len(titles))
        assert data_idx < marketing_idx

    def test_empty_database(self):
        tmpfile = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        tmpfile.close()
        config.DATABASE_PATH = tmpfile.name

        conn = get_connection()
        schema_path = Path(__file__).resolve().parent.parent / "database" / "schema.sql"
        with open(schema_path) as f:
            conn.executescript(f.read())
        conn.close()

        results = recommend({"skills": ["Python"]}, top_n=5)
        assert len(results) == 1
        assert "warning" in results[0]

        try:
            os.unlink(tmpfile.name)
        except OSError:
            pass
