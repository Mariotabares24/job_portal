#!/usr/bin/env python3
"""CLI entry point: log all pending jobs to the blockchain."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from database.db import get_connection, init_db, get_pending_jobs, update_chain_status
from blockchain.logger import log_job, retry_failed


def run():
    init_db()
    conn = get_connection()

    # First retry previously failed
    print("Retrying previously failed chain writes...")
    retry_results = retry_failed(conn)
    if retry_results["retried"]:
        print(f"  Retried: {retry_results['retried']}, "
              f"Succeeded: {retry_results['succeeded']}, "
              f"Failed: {retry_results['failed']}")
    else:
        print("  No failed records to retry.")

    # Log pending jobs
    pending = get_pending_jobs(conn)
    print(f"\nLogging {len(pending)} pending jobs to blockchain...")

    logged = 0
    failed = 0
    skipped = 0

    for row in pending:
        job_id = row["id"]
        desc_hash = row["description_hash"]

        if not desc_hash:
            update_chain_status(conn, job_id, None, "skipped")
            skipped += 1
            continue

        flagged = row["validation_status"] == "flag"
        try:
            tx_hash = log_job(
                job_id,
                row["source"],
                row["title"],
                row["company"],
                desc_hash,
                flagged,
            )
            status = "logged_flagged" if flagged else "logged"
            update_chain_status(conn, job_id, tx_hash, status)
            logged += 1
        except Exception as e:
            print(f"  [FAIL] Job {job_id}: {e}")
            update_chain_status(conn, job_id, None, "failed")
            failed += 1

    conn.close()

    print(f"\nChain logging complete:")
    print(f"  Logged:  {logged}")
    print(f"  Failed:  {failed}")
    print(f"  Skipped: {skipped} (no description hash)")


if __name__ == "__main__":
    run()
