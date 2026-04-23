"""Recommendation engine. Supports two methods:
- 'tfidf'      : TF-IDF + cosine similarity (default, lightweight, explainable)
- 'embeddings' : sentence-transformers (all-MiniLM-L6-v2) + cosine similarity
"""

import re

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from database.db import get_connection, get_all_jobs_with_descriptions

# Lazy-loaded embedding model (loading is slow and optional)
_EMBEDDING_MODEL = None
_EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"


def _get_embedding_model():
    global _EMBEDDING_MODEL
    if _EMBEDDING_MODEL is None:
        from sentence_transformers import SentenceTransformer
        _EMBEDDING_MODEL = SentenceTransformer(_EMBEDDING_MODEL_NAME)
    return _EMBEDDING_MODEL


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


def _load_jobs(conn=None):
    """Load job records. Returns (job_records, job_texts, job_ids)."""
    close_conn = False
    if conn is None:
        conn = get_connection()
        close_conn = True
    jobs = get_all_jobs_with_descriptions(conn)
    if close_conn:
        conn.close()

    if not jobs:
        return [], [], []

    job_ids = []
    job_texts = []
    job_records = []
    for job in jobs:
        desc = job["description"] or ""
        title = job["title"] or ""
        combined = f"{title} {desc}"
        job_ids.append(job["id"])
        job_texts.append(combined)
        job_records.append(dict(job))

    return job_records, job_texts, job_ids


def _recommend_tfidf(profile: dict, top_n: int, job_records: list,
                     job_texts: list) -> list[dict]:
    profile_text = _profile_to_text(profile)
    clean_job_texts = [_clean_text(t) for t in job_texts]
    clean_profile = _clean_text(profile_text)
    all_texts = clean_job_texts + [clean_profile]

    vectorizer = TfidfVectorizer(
        stop_words="english",
        max_features=5000,
        ngram_range=(1, 2),
    )
    tfidf_matrix = vectorizer.fit_transform(all_texts)

    user_vector = tfidf_matrix[-1:]
    job_matrix = tfidf_matrix[:-1]
    scores = cosine_similarity(user_vector, job_matrix).flatten()
    ranked_indices = scores.argsort()[::-1][:top_n]
    feature_names = vectorizer.get_feature_names_out()

    results = []
    user_vec = tfidf_matrix[-1].toarray().flatten()
    for idx in ranked_indices:
        score = float(scores[idx])
        if score <= 0:
            continue
        job = job_records[idx]
        job_vec = tfidf_matrix[idx].toarray().flatten()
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
            "method": "tfidf",
        })
    return results


def _recommend_embeddings(profile: dict, top_n: int, job_records: list,
                          job_texts: list) -> list[dict]:
    model = _get_embedding_model()
    profile_text = _profile_to_text(profile)

    # Encode everything in one batch for efficiency.
    all_embeddings = model.encode(
        job_texts + [profile_text],
        show_progress_bar=False,
        convert_to_numpy=True,
        normalize_embeddings=True,
    )
    job_embs = all_embeddings[:-1]
    user_emb = all_embeddings[-1:]

    scores = cosine_similarity(user_emb, job_embs).flatten()
    ranked_indices = scores.argsort()[::-1][:top_n]

    # For explainability on the embeddings path, surface top keyword overlap
    # between the profile and each job description using TF-IDF on the same corpus.
    # This gives consistent "top_terms" output across both methods.
    vectorizer = TfidfVectorizer(
        stop_words="english",
        max_features=5000,
        ngram_range=(1, 2),
    )
    clean_texts = [_clean_text(t) for t in job_texts] + [_clean_text(profile_text)]
    tfidf_matrix = vectorizer.fit_transform(clean_texts)
    feature_names = vectorizer.get_feature_names_out()
    user_vec = tfidf_matrix[-1].toarray().flatten()

    results = []
    for idx in ranked_indices:
        score = float(scores[idx])
        if score <= 0:
            continue
        job = job_records[idx]
        job_vec = tfidf_matrix[idx].toarray().flatten()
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
            "method": "embeddings",
        })
    return results


def recommend(profile: dict, top_n: int = 10, method: str = "tfidf",
              conn=None) -> list[dict]:
    """
    Recommend jobs for a user profile.

    method: 'tfidf' (default) or 'embeddings'
    """
    if method not in ("tfidf", "embeddings"):
        raise ValueError(f"Unknown method: {method!r}. Use 'tfidf' or 'embeddings'.")

    job_records, job_texts, _ = _load_jobs(conn)
    if not job_records:
        return [{"warning": "No jobs with descriptions in database."}]

    if len(job_records) < 10:
        print(f"  [WARN] Only {len(job_records)} jobs with descriptions (cold start).")

    if method == "tfidf":
        return _recommend_tfidf(profile, top_n, job_records, job_texts)
    return _recommend_embeddings(profile, top_n, job_records, job_texts)


def compare_methods(profile: dict, top_n: int = 10, conn=None) -> dict:
    """
    Run both methods and return results side by side.
    Used by Week 11 evaluation.
    """
    job_records, job_texts, _ = _load_jobs(conn)
    if not job_records:
        return {
            "tfidf": [],
            "embeddings": [],
            "warning": "No jobs with descriptions in database.",
        }

    tfidf_results = _recommend_tfidf(profile, top_n, job_records, job_texts)
    embeddings_results = _recommend_embeddings(profile, top_n, job_records, job_texts)
    return {
        "tfidf": tfidf_results,
        "embeddings": embeddings_results,
    }
