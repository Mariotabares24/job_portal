#!/usr/bin/env python3
"""Week 11.2: Compare TF-IDF and embeddings recommenders on 3 test profiles.

For each profile, computes:
  - Top-10 results for both methods
  - Coverage    : unique jobs in top-10 across both methods
  - Overlap     : |tfidf top-10 AND embeddings top-10|
  - Diversity   : unique companies per method

Saves outputs/recommender_eval_{timestamp}.json.
"""

import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from recommendation.recommender import compare_methods


TEST_PROFILES = [
    {
        "name": "Software Engineer",
        "skills": ["Python", "REST APIs", "SQL", "Docker"],
        "interests": ["backend development", "cloud infrastructure"],
        "location": "Chicago, IL",
        "keywords": ["software engineer", "developer", "engineer"],
    },
    {
        "name": "Data Analyst",
        "skills": ["Excel", "SQL", "Tableau", "data visualization"],
        "interests": ["business intelligence", "reporting", "analytics"],
        "location": "Remote",
        "keywords": ["analyst", "data", "reporting"],
    },
    {
        "name": "Entry Level Researcher",
        "skills": ["Python", "research", "literature review", "writing"],
        "interests": ["machine learning", "NLP", "academic research"],
        "location": "Remote",
        "keywords": ["research", "intern", "entry level", "graduate"],
    },
]

OUTPUTS_DIR = Path(__file__).resolve().parent.parent / "outputs"


def evaluate_profile(profile: dict, top_n: int = 10) -> dict:
    results = compare_methods(profile, top_n=top_n)
    tfidf = results.get("tfidf", [])
    embs = results.get("embeddings", [])

    tfidf_ids = {r["job_id"] for r in tfidf}
    emb_ids = {r["job_id"] for r in embs}

    tfidf_companies = {r["company"] for r in tfidf if r.get("company")}
    emb_companies = {r["company"] for r in embs if r.get("company")}

    return {
        "profile_name": profile["name"],
        "tfidf_top_n": tfidf,
        "embeddings_top_n": embs,
        "coverage_unique_jobs": len(tfidf_ids | emb_ids),
        "overlap": len(tfidf_ids & emb_ids),
        "overlap_rate": round(len(tfidf_ids & emb_ids) / max(1, top_n), 4),
        "tfidf_diversity": len(tfidf_companies),
        "embeddings_diversity": len(emb_companies),
    }


def print_profile_table(eval_result: dict):
    print(f"\nProfile: {eval_result['profile_name']}")
    print(f"  Overlap (tfidf AND embeddings): {eval_result['overlap']}/10 "
          f"({eval_result['overlap_rate']:.0%})")
    print(f"  Company diversity  tfidf: {eval_result['tfidf_diversity']}   "
          f"embeddings: {eval_result['embeddings_diversity']}")

    print("  TF-IDF top-5:")
    for r in eval_result["tfidf_top_n"][:5]:
        title = (r.get("title") or "")[:40]
        company = r.get("company") or "?"
        print(f"    {r['score']:.3f}  {title:<40}  @ {company}")

    print("  Embeddings top-5:")
    for r in eval_result["embeddings_top_n"][:5]:
        title = (r.get("title") or "")[:40]
        company = r.get("company") or "?"
        print(f"    {r['score']:.3f}  {title:<40}  @ {company}")


def main():
    print("=" * 60)
    print("Recommender Evaluation")
    print("=" * 60)

    all_results = []
    for profile in TEST_PROFILES:
        eval_result = evaluate_profile(profile)
        all_results.append(eval_result)
        print_profile_table(eval_result)

    # Aggregates
    avg_overlap = sum(r["overlap"] for r in all_results) / len(all_results)
    avg_tfidf_div = sum(r["tfidf_diversity"] for r in all_results) / len(all_results)
    avg_emb_div = sum(r["embeddings_diversity"] for r in all_results) / len(all_results)

    print("\n" + "-" * 60)
    print("Aggregates across 3 profiles:")
    print(f"  Avg overlap (tfidf AND embeddings): {avg_overlap:.1f}/10")
    print(f"  Avg company diversity (tfidf):       {avg_tfidf_div:.1f}")
    print(f"  Avg company diversity (embeddings):  {avg_emb_div:.1f}")

    OUTPUTS_DIR.mkdir(exist_ok=True)
    ts = datetime.now().strftime("%Y%m%dT%H%M%S")
    out_path = OUTPUTS_DIR / f"recommender_eval_{ts}.json"
    out_path.write_text(json.dumps({
        "timestamp": datetime.now().isoformat(),
        "per_profile": all_results,
        "aggregates": {
            "avg_overlap": round(avg_overlap, 2),
            "avg_tfidf_diversity": round(avg_tfidf_div, 2),
            "avg_embeddings_diversity": round(avg_emb_div, 2),
        },
    }, indent=2))
    print(f"\nSaved: {out_path}")


if __name__ == "__main__":
    main()
