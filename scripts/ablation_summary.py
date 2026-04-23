#!/usr/bin/env python3
"""Week 11.4: Read the three evaluation output files and print one consolidated
ablation table suitable for inclusion in the final report.
"""

import json
import sys
from pathlib import Path

OUTPUTS_DIR = Path(__file__).resolve().parent.parent / "outputs"


def find_latest(prefix: str) -> Path | None:
    matches = sorted(OUTPUTS_DIR.glob(f"{prefix}_*.json"))
    return matches[-1] if matches else None


def load_json(path: Path) -> dict:
    return json.loads(path.read_text())


def main():
    validation_path = find_latest("validation_eval")
    recommender_path = find_latest("recommender_eval")
    integrity_path = find_latest("integrity_eval")

    missing = []
    if not validation_path:
        missing.append("validation_eval_*.json")
    if not recommender_path:
        missing.append("recommender_eval_*.json")
    if not integrity_path:
        missing.append("integrity_eval_*.json")

    if missing:
        print("ERROR: Missing output files:")
        for m in missing:
            print(f"  - {m}")
        print("\nRun these first:")
        print("  python scripts/evaluate_validation.py")
        print("  python scripts/evaluate_recommender.py")
        print("  python scripts/evaluate_integrity.py")
        sys.exit(1)

    validation = load_json(validation_path)
    recommender = load_json(recommender_path)
    integrity = load_json(integrity_path)

    v_labeled = validation["labeled_accuracy"]
    v_consistency = validation["consistency_check"]
    r_agg = recommender["aggregates"]
    i_audit = integrity["audit_summary"]
    i_tamper = integrity["tamper_detection_rate"]

    rows = [
        ("Link Validation",         "Consistency (re-check)",      f"{v_consistency['consistency_rate']:.1%}"),
        ("Link Validation",         "Labeled accuracy",            f"{v_labeled['accuracy']:.1%} ({v_labeled['correct']}/{v_labeled['total_labeled']})"),
        ("Link Validation",         "False positives",             f"{v_labeled['false_positives']}"),
        ("Link Validation",         "False negatives",             f"{v_labeled['false_negatives']}"),
        ("Recommender (TF-IDF)",    "Avg company diversity",       f"{r_agg['avg_tfidf_diversity']:.1f}"),
        ("Recommender (Embeddings)","Avg company diversity",       f"{r_agg['avg_embeddings_diversity']:.1f}"),
        ("Recommender overlap",     "Avg tfidf AND embeddings",    f"{r_agg['avg_overlap']:.1f}/10"),
        ("Integrity audit",         "Hash match rate",             f"{i_audit['hash_match_rate']:.1%} ({i_audit['verified']}/{i_audit['total_sampled']})"),
        ("Tamper detection",        "Detection accuracy",          f"{i_tamper:.0%}"),
    ]

    col1 = max(len(r[0]) for r in rows)
    col2 = max(len(r[1]) for r in rows)
    col3 = max(len(r[2]) for r in rows)

    print("=== Ablation Summary ===\n")
    header = f"{'Component':<{col1}} | {'Metric':<{col2}} | Result"
    print(header)
    print("-" * (col1 + col2 + col3 + 6))
    for comp, metric, result in rows:
        print(f"{comp:<{col1}} | {metric:<{col2}} | {result}")

    print(f"\nSource files:")
    print(f"  {validation_path.name}")
    print(f"  {recommender_path.name}")
    print(f"  {integrity_path.name}")


if __name__ == "__main__":
    main()
