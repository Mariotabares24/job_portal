#!/usr/bin/env python3
"""CLI entry point: generate job recommendations for a user profile."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from recommendation.recommender import recommend

DEFAULT_PROFILE = {
    "skills": ["Python", "machine learning", "data analysis"],
    "interests": ["backend development", "research", "open source"],
    "location": "Chicago, IL",
    "keywords": ["REU", "internship", "entry level"],
}


def run():
    if len(sys.argv) > 1:
        profile_path = sys.argv[1]
        with open(profile_path) as f:
            profile = json.load(f)
    else:
        print("No profile JSON provided. Using default test profile.\n")
        profile = DEFAULT_PROFILE

    print(f"Profile: {json.dumps(profile, indent=2)}\n")

    top_n = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    results = recommend(profile, top_n=top_n)

    if not results:
        print("No recommendations found.")
        return

    if "warning" in results[0]:
        print(results[0]["warning"])
        return

    print(f"Top {len(results)} Recommendations:")
    print(f"{'-'*80}")

    for i, r in enumerate(results, 1):
        status_dot = {"pass": "●", "flag": "◐", "fail": "○"}.get(r["validation_status"], "?")
        print(f"\n{i}. {r['title']}")
        print(f"   Company:    {r['company'] or 'N/A'}")
        print(f"   Location:   {r['location'] or 'N/A'}")
        print(f"   Score:      {r['score']}")
        print(f"   Validation: {status_dot} {r['validation_status']}")
        print(f"   Top terms:  {', '.join(r['top_terms']) if r['top_terms'] else 'N/A'}")
        print(f"   URL:        {r['posting_url'] or 'N/A'}")


if __name__ == "__main__":
    run()
