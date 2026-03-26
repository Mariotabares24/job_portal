import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

# Database
DATABASE_PATH = os.getenv("DATABASE_PATH", "job_portal.db")
if not os.path.isabs(DATABASE_PATH):
    DATABASE_PATH = str(BASE_DIR / DATABASE_PATH)

# Adzuna
ADZUNA_APP_ID = os.getenv("ADZUNA_APP_ID", "")
ADZUNA_APP_KEY = os.getenv("ADZUNA_APP_KEY", "")

# Blockchain
GANACHE_URL = os.getenv("GANACHE_URL", "http://127.0.0.1:8545")

# Ingestion queries (Week 9: 3 queries x 2 locations)
QUERY_TERMS = ["software engineer", "data analyst", "backend developer"]
LOCATIONS = ["Chicago, IL", "Remote"]

# Validation
REQUEST_TIMEOUT = 5  # seconds
SUSPICIOUS_TLDS = {".xyz", ".ru", ".tk", ".ml", ".ga", ".cf", ".gq"}
SHORTENED_DOMAINS = {"bit.ly", "tinyurl.com", "t.co", "goo.gl", "ow.ly", "is.gd", "buff.ly"}
