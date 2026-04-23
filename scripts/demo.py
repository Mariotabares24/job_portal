#!/usr/bin/env python3
"""Week 12.2: End-to-end demo script.

Runs one complete pipeline cycle suitable for a live presentation:
  1. Ingest one small batch from all 3 sources
  2. Show the validation distribution
  3. Show stored records
  4. Log the new batch to the blockchain
  5. Verify integrity on one job
  6. Generate recommendations for a test profile

Target runtime: under 2 minutes. Single command to run.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from database.db import (
    get_connection, init_db, insert_job, get_pending_jobs, update_chain_status
)
from ingestion.remotive_adapter import RemotiveAdapter
from ingestion.adzuna_adapter import AdzunaAdapter
from ingestion.themuse_adapter import TheMuseAdapter
from validation.link_validator import validate_url, validate_content
from blockchain.logger import log_job, generate_integrity_report
from recommendation.recommender import recommend


DEMO_QUERY = "software engineer"
DEMO_LOCATION = "Chicago, IL"

DEMO_PROFILE = {
    "skills": ["Python", "REST APIs", "SQL", "Docker"],
    "interests": ["backend development", "cloud infrastructure"],
    "location": "Chicago, IL",
    "keywords": ["software engineer", "developer", "engineer"],
}


def banner(title: str):
    bar = "=" * 50
    print(f"\n{bar}\n {title}\n{bar}")


def step_1_ingest(conn):
    banner("STEP 1 - INGEST")
    adapters = [RemotiveAdapter(), AdzunaAdapter(), TheMuseAdapter()]
    new_jobs = []

    for adapter in adapters:
        print(f"\n  Running {adapter.source_name}...")
        try:
            jobs = adapter.run(DEMO_QUERY, DEMO_LOCATION)
        except Exception as e:
            print(f"    [skip] {adapter.source_name} failed: {e}")
            continue

        for job in jobs[:5]:  # cap per source for demo speed
            status, reason = validate_url(job.get("posting_url", ""), job.get("company"))
            content_flags = validate_content(job.get("description"), job.get("title"))
            if content_flags and status != "fail":
                status = "flag"
                reason = "; ".join(filter(None, [reason] + content_flags))
            job["validation_status"] = status
            job["validation_reason"] = reason

            row_id = insert_job(conn, job)
            if row_id:
                job["id"] = row_id
                new_jobs.append(job)

    print(f"\n  New records inserted: {len(new_jobs)}")
    return new_jobs


def step_2_validate(new_jobs):
    banner("STEP 2 - VALIDATE")
    counts = {"pass": 0, "flag": 0, "fail": 0}
    for j in new_jobs:
        s = j.get("validation_status", "")
        if s in counts:
            counts[s] += 1

    total = max(1, len(new_jobs))
    print(f"\n  {'pass':<6} {counts['pass']:>3}  ({counts['pass']/total:>5.1%})")
    print(f"  {'flag':<6} {counts['flag']:>3}  ({counts['flag']/total:>5.1%})")
    print(f"  {'fail':<6} {counts['fail']:>3}  ({counts['fail']/total:>5.1%})")


def step_3_store(conn, new_jobs):
    banner("STEP 3 - STORE")
    if not new_jobs:
        print("\n  No new records to display.")
        return

    print("\n  First 3 new records:")
    print(f"  {'ID':<5} {'Source':<10} {'Title':<45} {'Company':<25}")
    print(f"  {'-'*5} {'-'*10} {'-'*45} {'-'*25}")
    for j in new_jobs[:3]:
        title = (j.get("title") or "")[:45]
        company = (j.get("company") or "")[:25]
        print(f"  {j['id']:<5} {j['source']:<10} {title:<45} {company:<25}")


def step_4_chain_log(conn, new_jobs):
    banner("STEP 4 - CHAIN LOG")
    if not new_jobs:
        print("\n  No new records to log.")
        return

    logged = 0
    failed = 0
    tx_samples = []
    for j in new_jobs:
        if not j.get("description_hash"):
            continue
        flagged = j.get("validation_status") == "flag"
        try:
            tx_hash = log_job(
                j["id"], j["source"], j.get("title") or "",
                j.get("company") or "", j["description_hash"], flagged,
            )
            status = "logged_flagged" if flagged else "logged"
            update_chain_status(conn, j["id"], tx_hash, status)
            logged += 1
            if len(tx_samples) < 3:
                tx_samples.append((j["id"], tx_hash))
        except Exception as e:
            print(f"  [FAIL] Job {j['id']}: {e}")
            update_chain_status(conn, j["id"], None, "failed")
            failed += 1

    print(f"\n  Logged: {logged}")
    print(f"  Failed: {failed}")
    if tx_samples:
        print("\n  Sample transaction hashes:")
        for jid, tx in tx_samples:
            print(f"    Job {jid}: {tx}")


def step_5_verify(conn, new_jobs):
    banner("STEP 5 - VERIFY")

    target_id = None
    if new_jobs:
        target = next((j for j in new_jobs if j.get("description_hash")), None)
        if target:
            target_id = target["id"]

    if target_id is None:
        # Fall back to a previously logged job so the demo always shows verification
        row = conn.execute(
            "SELECT id FROM jobs WHERE tx_hash IS NOT NULL AND description IS NOT NULL "
            "ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if row is None:
            print("\n  No eligible job to verify.")
            return
        target_id = row["id"]
        print(f"\n  (no new records this run, verifying existing job {target_id})")

    report = generate_integrity_report(target_id)
    print(f"\n  Job {report['job_id']}: {report['title']}")
    print(f"  Integrity status : {report['integrity_status']}")
    print(f"  Hash match       : {report['hash_match']}")
    print(f"  Local hash       : {report['description_hash_local'][:16]}...")
    print(f"  On-chain hash    : {report['description_hash_onchain'][:16]}...")
    print(f"  TX hash          : {report['tx_hash']}")


def step_6_recommend():
    banner("STEP 6 - RECOMMEND")
    print(f"\n  Profile: Software Engineer")
    print(f"  Skills: {', '.join(DEMO_PROFILE['skills'])}")
    results = recommend(DEMO_PROFILE, top_n=5, method="tfidf")
    print("\n  Top 5 (TF-IDF):")
    print(f"  {'Score':<7} {'Title':<45} {'Company':<25}")
    print(f"  {'-'*7} {'-'*45} {'-'*25}")
    for r in results:
        title = (r.get("title") or "")[:45]
        company = (r.get("company") or "")[:25]
        print(f"  {r['score']:<7.3f} {title:<45} {company:<25}")
        if r.get("top_terms"):
            print(f"          terms: {', '.join(r['top_terms'][:4])}")


def main():
    init_db()
    conn = get_connection()
    try:
        new_jobs = step_1_ingest(conn)
        step_2_validate(new_jobs)
        step_3_store(conn, new_jobs)
        step_4_chain_log(conn, new_jobs)
        step_5_verify(conn, new_jobs)
        step_6_recommend()
        banner("DEMO COMPLETE")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
