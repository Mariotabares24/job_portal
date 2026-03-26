"""Tests for deduplication logic."""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Use an in-memory or temp database for tests
import config
config.DATABASE_PATH = ":memory:"

from database.db import get_connection, init_db, insert_job, dedup_hash


class TestDedupHash:
    def test_consistent_hash(self):
        h1 = dedup_hash("Engineer", "Acme", "https://acme.com/1")
        h2 = dedup_hash("Engineer", "Acme", "https://acme.com/1")
        assert h1 == h2

    def test_different_input_different_hash(self):
        h1 = dedup_hash("Engineer", "Acme", "https://acme.com/1")
        h2 = dedup_hash("Analyst", "Acme", "https://acme.com/2")
        assert h1 != h2

    def test_handles_none(self):
        h = dedup_hash(None, None, None)
        assert isinstance(h, str) and len(h) == 64


class TestInsertDedup:
    def setup_method(self):
        config.DATABASE_PATH = ":memory:"
        self.conn = get_connection()
        # Run schema manually for in-memory DB
        schema_path = Path(__file__).resolve().parent.parent / "database" / "schema.sql"
        with open(schema_path) as f:
            self.conn.executescript(f.read())

    def teardown_method(self):
        self.conn.close()

    def _make_job(self, **overrides):
        base = {
            "source": "indeed",
            "source_job_id": "abc123",
            "title": "Software Engineer",
            "company": "Acme Corp",
            "location": "Chicago, IL",
            "posting_url": "https://indeed.com/job/abc123",
            "date_posted": "2026-01-15",
            "description": "Build things.",
            "description_hash": "fakehash",
            "normalized_title": "Software Engineer",
            "normalized_company": "Acme",
            "normalized_location": "Chicago, Illinois",
            "ingestion_timestamp": "2026-01-15T00:00:00",
            "validation_status": "pass",
            "validation_reason": "clean",
            "tx_hash": None,
            "chain_log_status": "pending",
        }
        base.update(overrides)
        return base

    def test_first_insert_succeeds(self):
        job = self._make_job()
        row_id = insert_job(self.conn, job)
        assert row_id is not None

    def test_duplicate_source_job_id_skipped(self):
        job1 = self._make_job()
        job2 = self._make_job()  # same source + source_job_id
        insert_job(self.conn, job1)
        row_id = insert_job(self.conn, job2)
        assert row_id is None

    def test_different_source_job_id_inserts(self):
        job1 = self._make_job(source_job_id="abc123")
        job2 = self._make_job(source_job_id="def456", posting_url="https://indeed.com/job/def456")
        r1 = insert_job(self.conn, job1)
        r2 = insert_job(self.conn, job2)
        assert r1 is not None
        assert r2 is not None

    def test_fallback_dedup_by_title_company_url(self):
        job1 = self._make_job(source_job_id=None)
        job2 = self._make_job(source_job_id=None)  # same title+company+url
        insert_job(self.conn, job1)
        row_id = insert_job(self.conn, job2)
        assert row_id is None
