#!/usr/bin/env python3
"""Week 11.3: Integrity audit + tamper detection test.

Runs run_integrity_audit() on a random sample and simulate_tamper() on 3 jobs
to prove tamper detection works. Combined result saved to
outputs/integrity_eval_{timestamp}.json.
"""

import json
import random
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from database.db import get_connection
from blockchain.logger import run_integrity_audit, simulate_tamper


OUTPUTS_DIR = Path(__file__).resolve().parent.parent / "outputs"


def pick_tamper_candidates(n: int = 3) -> list[int]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT id FROM jobs "
        "WHERE tx_hash IS NOT NULL AND description IS NOT NULL "
        "ORDER BY RANDOM() LIMIT ?",
        (n,)
    ).fetchall()
    conn.close()
    return [r["id"] for r in rows]


def main():
    print("=" * 60)
    print("Integrity Evaluation")
    print("=" * 60)

    print("\n--- Audit: 50 random logged jobs ---")
    # Save=False here so we can combine into one output file
    audit = run_integrity_audit(sample_size=50, save_to_file=False)
    print(f"  total_sampled       : {audit['total_sampled']}")
    print(f"  verified            : {audit['verified']}")
    print(f"  tampered            : {audit['tampered']}")
    print(f"  unlogged            : {audit['unlogged']}")
    print(f"  missing_description : {audit['missing_description']}")
    print(f"  hash_match_rate     : {audit['hash_match_rate']:.1%}")

    print("\n--- Tamper detection test (3 jobs) ---")
    tamper_results = []
    candidates = pick_tamper_candidates(3)
    for jid in candidates:
        result = simulate_tamper(jid)
        detected = result.get("integrity_status") == "tampered" and result.get("hash_match") is False
        tamper_results.append({
            "job_id": jid,
            "tampered_description": result.get("tampered_description", "")[:100],
            "integrity_status": result.get("integrity_status"),
            "hash_match": result.get("hash_match"),
            "detected": detected,
        })
        mark = "DETECTED" if detected else "MISSED"
        print(f"  Job {jid}: {mark} (status={result.get('integrity_status')}, hash_match={result.get('hash_match')})")

    detected_count = sum(1 for r in tamper_results if r["detected"])
    total_tamper = len(tamper_results)
    print(f"\n  Detection: {detected_count}/{total_tamper}")

    OUTPUTS_DIR.mkdir(exist_ok=True)
    ts = datetime.now().strftime("%Y%m%dT%H%M%S")
    out_path = OUTPUTS_DIR / f"integrity_eval_{ts}.json"
    out_path.write_text(json.dumps({
        "timestamp": datetime.now().isoformat(),
        "audit_summary": {k: v for k, v in audit.items() if k != "reports"},
        "audit_sample_size": audit["total_sampled"],
        "tamper_detection_test": tamper_results,
        "tamper_detection_rate": round(detected_count / total_tamper, 4) if total_tamper else 0.0,
    }, indent=2))
    print(f"\nSaved: {out_path}")


if __name__ == "__main__":
    main()
