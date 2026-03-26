"""TF-IDF + cosine similarity recommendation engine with explainability."""

import re

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from database.db import get_connection, get_all_jobs_with_descriptions


def _clean_text(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _profile_to_text(profile: dict) -> str:
    parts = []
    for key in ("skills", "interests", "keywords"):
        val = profile.get(key, [])
        if isinstance(val, list):
            parts.extend(val)
        elif isinstance(val, str):
            parts.append(val)
    loc = profile.get("location", "")
    if loc:
        parts.append(loc)
    return " ".join(parts)


def recommend(profile: dict, top_n: int = 10, conn=None) -> list[dict]:
    """
    Recommend jobs for a user profile.
    Returns list of dicts with job info, score, and top matching terms.
    """
    close_conn = False
    if conn is None:
        conn = get_connection()
        close_conn = True
    jobs = get_all_jobs_with_descriptions(conn)
    if close_conn:
        conn.close()

    if not jobs:
        return [{"warning": "No jobs with descriptions in database."}]

    if len(jobs) < 10:
        print(f"  [WARN] Only {len(jobs)} jobs with descriptions (cold start).")

    # Build corpus
    job_ids = []
    job_texts = []
    job_records = []
    for job in jobs:
        desc = job["description"] or ""
        title = job["title"] or ""
        combined = f"{title} {desc}"
        job_ids.append(job["id"])
        job_texts.append(_clean_text(combined))
        job_records.append(dict(job))

    # Add user profile as the last document
    profile_text = _clean_text(_profile_to_text(profile))
    all_texts = job_texts + [profile_text]

    # Vectorize
    vectorizer = TfidfVectorizer(
        stop_words="english",
        max_features=5000,
        ngram_range=(1, 2),
    )
    tfidf_matrix = vectorizer.fit_transform(all_texts)

    # User vector is the last row
    user_vector = tfidf_matrix[-1:]
    job_matrix = tfidf_matrix[:-1]

    # Compute similarities
    scores = cosine_similarity(user_vector, job_matrix).flatten()

    # Rank
    ranked_indices = scores.argsort()[::-1][:top_n]

    # Get feature names for explainability
    feature_names = vectorizer.get_feature_names_out()

    results = []
    for idx in ranked_indices:
        score = float(scores[idx])
        if score <= 0:
            continue

        job = job_records[idx]

        # Top matching terms: find features with highest TF-IDF in both user and job vectors
        job_vec = tfidf_matrix[idx].toarray().flatten()
        user_vec = tfidf_matrix[-1].toarray().flatten()
        # Element-wise product captures terms important in both
        overlap = job_vec * user_vec
        top_term_indices = overlap.argsort()[::-1][:5]
        top_terms = [feature_names[i] for i in top_term_indices if overlap[i] > 0]

        results.append({
            "job_id": job["id"],
            "title": job["title"],
            "company": job["company"],
            "location": job["location"],
            "score": round(score, 4),
            "top_terms": top_terms,
            "posting_url": job["posting_url"],
            "validation_status": job["validation_status"],
        })

    return results
