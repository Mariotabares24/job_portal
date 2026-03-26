import sqlite3
import hashlib
from pathlib import Path
import config

SCHEMA_PATH = Path(__file__).parent / "schema.sql"


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(config.DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    conn = get_connection()
    with open(SCHEMA_PATH) as f:
        conn.executescript(f.read())
    conn.close()


def dedup_hash(title: str, company: str, posting_url: str) -> str:
    raw = f"{title or ''}{company or ''}{posting_url or ''}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def job_exists(conn: sqlite3.Connection, source: str, source_job_id: str | None,
               title: str | None, company: str | None, posting_url: str | None) -> bool:
    # Primary dedup: (source, source_job_id)
    if source_job_id:
        row = conn.execute(
            "SELECT 1 FROM jobs WHERE source = ? AND source_job_id = ?",
            (source, source_job_id)
        ).fetchone()
        if row:
            return True

    # Fallback dedup: hash of (title + company + url)
    h = dedup_hash(title, company, posting_url)
    row = conn.execute(
        "SELECT 1 FROM jobs WHERE description_hash IS NOT NULL AND "
        "EXISTS (SELECT 1 FROM jobs WHERE source = ? AND "
        "? = (SELECT description_hash FROM jobs j2 WHERE j2.id = jobs.id))",
        (source, h)
    ).fetchone()
    # Simpler fallback: check the composite hash directly
    # We store a dedup_hash as a separate concept from description_hash
    # Use a direct title+company+url match instead
    row = conn.execute(
        "SELECT 1 FROM jobs WHERE title = ? AND company = ? AND posting_url = ?",
        (title, company, posting_url)
    ).fetchone()
    return row is not None


def insert_job(conn: sqlite3.Connection, job: dict) -> int | None:
    """Insert a job record. Returns the row id if inserted, None if duplicate."""
    if job_exists(conn, job["source"], job.get("source_job_id"),
                  job.get("title"), job.get("company"), job.get("posting_url")):
        return None

    cursor = conn.execute("""
        INSERT INTO jobs (
            source, source_job_id, title, company, location, posting_url,
            date_posted, description, description_hash,
            normalized_title, normalized_company, normalized_location,
            ingestion_timestamp, validation_status, validation_reason,
            tx_hash, chain_log_status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        job["source"],
        job.get("source_job_id"),
        job.get("title"),
        job.get("company"),
        job.get("location"),
        job.get("posting_url"),
        job.get("date_posted"),
        job.get("description"),
        job.get("description_hash"),
        job.get("normalized_title"),
        job.get("normalized_company"),
        job.get("normalized_location"),
        job["ingestion_timestamp"],
        job.get("validation_status"),
        job.get("validation_reason"),
        job.get("tx_hash"),
        job.get("chain_log_status", "pending"),
    ))
    conn.commit()
    return cursor.lastrowid


def get_pending_jobs(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM jobs WHERE chain_log_status = 'pending' AND validation_status != 'fail'"
    ).fetchall()


def update_chain_status(conn: sqlite3.Connection, job_id: int, tx_hash: str | None, status: str):
    conn.execute(
        "UPDATE jobs SET tx_hash = ?, chain_log_status = ? WHERE id = ?",
        (tx_hash, status, job_id)
    )
    conn.commit()


def get_job_by_id(conn: sqlite3.Connection, job_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()


def get_all_jobs_with_descriptions(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM jobs WHERE description IS NOT NULL AND description != ''"
    ).fetchall()


def get_job_counts(conn: sqlite3.Connection) -> dict:
    """Return summary counts for the metrics report."""
    rows = conn.execute("""
        SELECT
            source,
            COUNT(*) as total,
            SUM(CASE WHEN validation_status = 'pass' THEN 1 ELSE 0 END) as pass_count,
            SUM(CASE WHEN validation_status = 'flag' THEN 1 ELSE 0 END) as flag_count,
            SUM(CASE WHEN validation_status = 'fail' THEN 1 ELSE 0 END) as fail_count,
            SUM(CASE WHEN description IS NOT NULL AND description != '' THEN 1 ELSE 0 END) as with_desc,
            SUM(CASE WHEN chain_log_status = 'logged' THEN 1 ELSE 0 END) as logged,
            SUM(CASE WHEN chain_log_status = 'failed' THEN 1 ELSE 0 END) as chain_failed
        FROM jobs
        GROUP BY source
    """).fetchall()
    return [dict(r) for r in rows]
