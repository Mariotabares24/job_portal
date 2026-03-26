#!/usr/bin/env python3
"""CLI entry point: ingest jobs from all sources with Week 9 query diversity."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import QUERY_TERMS, LOCATIONS
from database.db import get_connection, init_db, insert_job
from ingestion.remotive_adapter import RemotiveAdapter
from ingestion.adzuna_adapter import AdzunaAdapter
from ingestion.themuse_adapter import TheMuseAdapter
from validation.link_validator import validate_url, validate_content
from metrics.report import print_ingestion_report


def run():
    init_db()
    conn = get_connection()

    adapters = [RemotiveAdapter(), AdzunaAdapter(), TheMuseAdapter()]

    # Track per-source stats for the report
    stats = {}
    for adapter in adapters:
        stats[adapter.source_name] = {
            "fetched": 0, "deduped": 0, "new": 0, "failed": 0,
        }

    all_new_jobs = []

    for adapter in adapters:
        source = adapter.source_name
        print(f"\n{'='*50}")
        print(f"Source: {source}")
        print(f"{'='*50}")

        for query in QUERY_TERMS:
            for location in LOCATIONS:
                try:
                    jobs = adapter.run(query, location)
                except Exception as e:
                    print(f"  [ERROR] {source} failed for {query!r}/{location!r}: {e}")
                    stats[source]["failed"] += 1
                    continue

                stats[source]["fetched"] += len(jobs)

                for job in jobs:
                    # Link validation (non-blocking)
                    try:
                        status, reason = validate_url(
                            job.get("posting_url", ""),
                            job.get("company"),
                        )
                    except Exception:
                        status, reason = "flag", "validation_error"

                    # Content-level spam checks (Week 9)
                    content_flags = validate_content(
                        job.get("description"),
                        job.get("title"),
                    )
                    if content_flags:
                        if status != "fail":
                            status = "flag"
                        reason = "; ".join(filter(None, [reason] + content_flags))

                    job["validation_status"] = status
                    job["validation_reason"] = reason

                    # Insert (dedup handled inside)
                    row_id = insert_job(conn, job)
                    if row_id is None:
                        stats[source]["deduped"] += 1
                    else:
                        stats[source]["new"] += 1
                        all_new_jobs.append(job)

    conn.close()

    # Print report
    print_ingestion_report(stats, all_new_jobs)
    print(f"\nDone. Total new records: {sum(s['new'] for s in stats.values())}")


if __name__ == "__main__":
    run()
