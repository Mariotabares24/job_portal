"""Flask frontend for the Job Portal."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from flask import Flask, render_template, request, jsonify

from config import DATABASE_PATH
from database.db import get_connection, init_db, get_job_counts
from recommendation.recommender import recommend
from blockchain.logger import generate_integrity_report

app = Flask(__name__)


@app.route("/")
def index():
    conn = get_connection()
    # Summary stats
    total = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
    pass_count = conn.execute("SELECT COUNT(*) FROM jobs WHERE validation_status = 'pass'").fetchone()[0]
    flag_count = conn.execute("SELECT COUNT(*) FROM jobs WHERE validation_status = 'flag'").fetchone()[0]
    fail_count = conn.execute("SELECT COUNT(*) FROM jobs WHERE validation_status = 'fail'").fetchone()[0]
    logged_count = conn.execute("SELECT COUNT(*) FROM jobs WHERE chain_log_status = 'logged'").fetchone()[0]
    source_counts = conn.execute(
        "SELECT source, COUNT(*) as cnt FROM jobs GROUP BY source ORDER BY cnt DESC"
    ).fetchall()
    conn.close()

    return render_template("index.html",
                           total=total,
                           pass_count=pass_count,
                           flag_count=flag_count,
                           fail_count=fail_count,
                           logged_count=logged_count,
                           source_counts=source_counts)


@app.route("/jobs")
def jobs_list():
    conn = get_connection()
    page = request.args.get("page", 1, type=int)
    per_page = 25
    status_filter = request.args.get("status", "")
    source_filter = request.args.get("source", "")
    search = request.args.get("q", "").strip()

    where_clauses = []
    params = []
    if status_filter:
        where_clauses.append("validation_status = ?")
        params.append(status_filter)
    if source_filter:
        where_clauses.append("source = ?")
        params.append(source_filter)
    if search:
        where_clauses.append("(title LIKE ? OR company LIKE ?)")
        params.extend([f"%{search}%", f"%{search}%"])

    where_sql = " WHERE " + " AND ".join(where_clauses) if where_clauses else ""

    total = conn.execute(f"SELECT COUNT(*) FROM jobs{where_sql}", params).fetchone()[0]
    offset = (page - 1) * per_page
    jobs = conn.execute(
        f"SELECT * FROM jobs{where_sql} ORDER BY ingestion_timestamp DESC LIMIT ? OFFSET ?",
        params + [per_page, offset]
    ).fetchall()
    conn.close()

    total_pages = max(1, (total + per_page - 1) // per_page)

    return render_template("jobs.html", jobs=jobs, page=page, total_pages=total_pages,
                           total=total, status_filter=status_filter, source_filter=source_filter,
                           search=search)


@app.route("/recommend", methods=["GET", "POST"])
def recommend_page():
    results = None
    profile = {
        "skills": "Python, machine learning, data analysis",
        "interests": "backend development, research",
        "location": "Chicago, IL",
        "keywords": "internship, entry level",
    }

    if request.method == "POST":
        profile = {
            "skills": request.form.get("skills", ""),
            "interests": request.form.get("interests", ""),
            "location": request.form.get("location", ""),
            "keywords": request.form.get("keywords", ""),
        }
        # Convert comma-separated strings to lists
        parsed = {
            "skills": [s.strip() for s in profile["skills"].split(",") if s.strip()],
            "interests": [s.strip() for s in profile["interests"].split(",") if s.strip()],
            "location": profile["location"],
            "keywords": [s.strip() for s in profile["keywords"].split(",") if s.strip()],
        }
        top_n = request.form.get("top_n", 10, type=int)
        results = recommend(parsed, top_n=top_n)
        if results and "warning" in results[0]:
            results = None

    return render_template("recommend.html", results=results, profile=profile)


@app.route("/job/<int:job_id>")
def job_detail(job_id):
    conn = get_connection()
    job = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    conn.close()
    if not job:
        return "Job not found", 404
    return render_template("job_detail.html", job=job)


@app.route("/job/<int:job_id>/integrity")
def job_integrity(job_id):
    conn = get_connection()
    job = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    conn.close()
    if not job:
        return "Job not found", 404

    try:
        report = generate_integrity_report(job_id)
    except Exception as e:
        report = {
            "job_id": job_id,
            "title": job["title"],
            "company": job["company"],
            "source": job["source"],
            "ingestion_timestamp": job["ingestion_timestamp"],
            "validation_status": job["validation_status"],
            "validation_reason": job["validation_reason"],
            "description_hash_local": "",
            "description_hash_onchain": "",
            "hash_match": False,
            "tx_hash": job["tx_hash"],
            "chain_log_status": job["chain_log_status"],
            "integrity_status": "unlogged",
            "error": f"Chain read failed: {e}",
        }

    return render_template("integrity.html", report=report, job=job)


if __name__ == "__main__":
    init_db()
    app.run(debug=True, port=5000)
