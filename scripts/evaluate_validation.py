#!/usr/bin/env python3
"""Week 11.1: Evaluate the link validator.

Two-part evaluation:
  1. Consistency check — re-run validate_url() on 30 DB records and flag any
     records whose outcome changed since original ingestion.
  2. Labeled accuracy — run a fixed set of hand-labeled URLs through the
     validator and compute accuracy, FP, and FN.

Saves outputs/validation_eval_{timestamp}.json.
"""

import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from database.db import get_connection
from validation.link_validator import validate_url


LABELED_TEST_CASES = [
    {"url": "https://www.google.com/about/careers/",   "expected": "pass"},
    {"url": "https://bit.ly/somejob",                  "expected": "flag"},
    {"url": "not-a-url",                               "expected": "fail"},
    {"url": "http://jobs.example.xyz/apply",           "expected": "flag"},
    {"url": "",                                        "expected": "fail"},
    {"url": "https://boards.greenhouse.io/acme/123",   "expected": "flag"},
    {"url": "ftp://files.company.com/job.pdf",         "expected": "fail"},
    {"url": "https://careers.microsoft.com/job/123",   "expected": "pass"},
    {"url": "https://tinyurl.com/apply123",            "expected": "flag"},
    {"url": "https://jobs.lever.co/company/abc",       "expected": "flag"},
]

OUTPUTS_DIR = Path(__file__).resolve().parent.parent / "outputs"


def consistency_check():
    """Re-run validate_url on 30 stored records and compare to stored status."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, posting_url, company, validation_status "
        "FROM jobs WHERE validation_status IS NOT NULL LIMIT 30"
    ).fetchall()
    conn.close()

    results = []
    changed = 0
    for r in rows:
        status, reason = validate_url(r["posting_url"] or "", r["company"])
        match = status == r["validation_status"]
        if not match:
            changed += 1
        results.append({
            "job_id": r["id"],
            "url": r["posting_url"],
            "stored_status": r["validation_status"],
            "recomputed_status": status,
            "recomputed_reason": reason,
            "consistent": match,
        })

    return {
        "total_rechecked": len(results),
        "consistent": len(results) - changed,
        "changed": changed,
        "consistency_rate": round((len(results) - changed) / len(results), 4) if results else 0.0,
        "per_case": results,
    }


def labeled_accuracy():
    """Run the hardcoded labeled set through the validator."""
    per_case = []
    correct = 0
    fp = 0   # expected pass, got flag/fail
    fn = 0   # expected flag/fail, got pass

    for case in LABELED_TEST_CASES:
        status, reason = validate_url(case["url"])
        is_correct = status == case["expected"]
        if is_correct:
            correct += 1
        else:
            if case["expected"] == "pass" and status != "pass":
                fp += 1
            elif case["expected"] != "pass" and status == "pass":
                fn += 1

        per_case.append({
            "url": case["url"],
            "expected": case["expected"],
            "actual": status,
            "reason": reason,
            "correct": is_correct,
        })

    total = len(LABELED_TEST_CASES)
    return {
        "total_labeled": total,
        "correct": correct,
        "incorrect": total - correct,
        "accuracy": round(correct / total, 4),
        "false_positives": fp,
        "false_negatives": fn,
        "per_case_results": per_case,
    }


def main():
    print("=" * 60)
    print("Validation Evaluation")
    print("=" * 60)

    print("\n--- Consistency check (30 DB records) ---")
    consistency = consistency_check()
    print(f"  Consistent: {consistency['consistent']} / {consistency['total_rechecked']}")
    print(f"  Consistency rate: {consistency['consistency_rate']:.1%}")

    print("\n--- Labeled accuracy (10 hand-labeled URLs) ---")
    labeled = labeled_accuracy()
    print(f"  Accuracy: {labeled['accuracy']:.1%} ({labeled['correct']}/{labeled['total_labeled']})")
    print(f"  False positives: {labeled['false_positives']}")
    print(f"  False negatives: {labeled['false_negatives']}")

    print("\n  Per case:")
    for c in labeled["per_case_results"]:
        mark = "OK  " if c["correct"] else "FAIL"
        print(f"    [{mark}] expected={c['expected']:>4}  got={c['actual']:>4}  url={c['url'][:50]}")

    # Save output
    OUTPUTS_DIR.mkdir(exist_ok=True)
    ts = datetime.utcnow().strftime("%Y%m%dT%H%M%S")
    out_path = OUTPUTS_DIR / f"validation_eval_{ts}.json"
    out_path.write_text(json.dumps({
        "timestamp": datetime.utcnow().isoformat(),
        "consistency_check": consistency,
        "labeled_accuracy": labeled,
    }, indent=2))
    print(f"\nSaved: {out_path}")


if __name__ == "__main__":
    main()
