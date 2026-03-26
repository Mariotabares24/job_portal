#!/usr/bin/env python3
"""CLI entry point: verify a job's integrity by comparing on-chain and local hashes."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from database.db import get_connection, init_db, get_job_by_id
from blockchain.logger import verify_job


def run():
    if len(sys.argv) < 2:
        print("Usage: python run_verification.py <job_id>")
        print("       python run_verification.py all  (verify all logged jobs)")
        sys.exit(1)

    init_db()
    conn = get_connection()

    target = sys.argv[1]

    if target.lower() == "all":
        rows = conn.execute(
            "SELECT * FROM jobs WHERE chain_log_status = 'logged' AND description IS NOT NULL"
        ).fetchall()
        print(f"Verifying {len(rows)} logged jobs...\n")

        match_count = 0
        mismatch_count = 0
        error_count = 0

        for row in rows:
            try:
                result = verify_job(row["id"], row["description"])
                status = result["status"]
                if status == "MATCH":
                    match_count += 1
                else:
                    mismatch_count += 1
                print(f"  Job {row['id']:>5}: {status}  "
                      f"(on-chain: {result['on_chain_hash'][:16]}..., "
                      f"local: {result['local_hash'][:16]}...)")
            except Exception as e:
                error_count += 1
                print(f"  Job {row['id']:>5}: ERROR — {e}")

        print(f"\nSummary: {match_count} match, {mismatch_count} mismatch, {error_count} errors")

    else:
        job_id = int(target)
        job = get_job_by_id(conn, job_id)
        if not job:
            print(f"Job {job_id} not found in database.")
            sys.exit(1)

        if job["chain_log_status"] != "logged":
            print(f"Job {job_id} has not been logged to blockchain (status: {job['chain_log_status']})")
            sys.exit(1)

        if not job["description"]:
            print(f"Job {job_id} has no description to verify.")
            sys.exit(1)

        try:
            result = verify_job(job_id, job["description"])
            print(f"Job ID:        {result['job_id']}")
            print(f"Status:        {result['status']}")
            print(f"On-chain hash: {result['on_chain_hash']}")
            print(f"Local hash:    {result['local_hash']}")
        except Exception as e:
            print(f"Verification failed: {e}")
            sys.exit(1)

    conn.close()


if __name__ == "__main__":
    run()
