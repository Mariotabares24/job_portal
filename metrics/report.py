"""Weekly metrics report for ingestion runs."""

from collections import Counter
from datetime import datetime, timezone


def print_ingestion_report(stats: dict, new_jobs: list[dict]):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    print(f"\n{'='*60}")
    print(f"=== Ingestion Run: {now} ===")
    print(f"{'='*60}\n")

    # Per-source table
    print(f"{'Source':<16}| {'Fetched':>7} | {'Deduped':>7} | {'New':>4} | {'Failed':>6}")
    print(f"{'-'*16}|{'-'*9}|{'-'*9}|{'-'*6}|{'-'*8}")
    for source, s in stats.items():
        print(f"{source:<16}| {s['fetched']:>7} | {s['deduped']:>7} | {s['new']:>4} | {s['failed']:>6}")

    total_new = len(new_jobs)
    if total_new == 0:
        print("\nNo new records to report on.")
        return

    # Validation breakdown
    pass_count = sum(1 for j in new_jobs if j.get("validation_status") == "pass")
    flag_count = sum(1 for j in new_jobs if j.get("validation_status") == "flag")
    fail_count = sum(1 for j in new_jobs if j.get("validation_status") == "fail")

    print(f"\nValidation (new records only):")
    print(f"  pass:  {pass_count:>4}  ({100*pass_count/total_new:.1f}%)")
    print(f"  flag:  {flag_count:>4}  ({100*flag_count/total_new:.1f}%)")
    print(f"  fail:  {fail_count:>4}  ({100*fail_count/total_new:.1f}%)")

    # Top flag reasons
    reason_counter = Counter()
    for j in new_jobs:
        if j.get("validation_status") in ("flag", "fail"):
            reasons = j.get("validation_reason", "unknown")
            for r in reasons.split("; "):
                r = r.strip()
                if r:
                    reason_counter[r] += 1

    if reason_counter:
        print(f"\nTop flag/fail reasons:")
        for reason, count in reason_counter.most_common(10):
            print(f"  {reason:<30} {count}")

    # Hash coverage
    with_hash = sum(1 for j in new_jobs if j.get("description_hash"))
    print(f"\nHash coverage:  {with_hash} of {total_new} new records ({100*with_hash/total_new:.1f}%)")
