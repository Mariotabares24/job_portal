# Blockchain-Based Integrated Job Portal with Smart Recommendations

REU Research Project — A prototype system that aggregates job postings from multiple sources, validates their URLs for legitimacy, logs metadata and description hashes to an Ethereum blockchain for tamper evidence, and recommends jobs using TF-IDF similarity.

## Setup

```bash
# Create and activate a virtual environment
python -m venv venv
source venv/bin/activate  # or venv\Scripts\activate on Windows

# Install dependencies
pip install -r requirements.txt

# Copy environment file and fill in your Adzuna API credentials
cp .env.example .env
```

### Blockchain (optional — requires Node.js)

```bash
npm install -g ganache
ganache --port 8545 &
python blockchain/deploy.py
```

## Usage

### 1. Ingest jobs from all sources

```bash
python scripts/run_ingestion.py
```

Pulls from Indeed RSS, Adzuna API, and The Muse API with multiple queries and locations. Validates URLs, deduplicates, and stores in SQLite.

### 2. Log jobs to blockchain

```bash
python scripts/run_chain_logging.py
```

Logs all pending jobs (with description hashes) to the local Ganache testnet.

### 3. Verify a job's integrity

```bash
python scripts/run_verification.py <job_id>
python scripts/run_verification.py all
```

Compares the on-chain description hash with the locally stored description.

### 4. Get job recommendations

```bash
python scripts/run_recommendations.py                    # uses default profile
python scripts/run_recommendations.py profile.json       # uses custom profile
python scripts/run_recommendations.py profile.json 20    # top 20 results
```

### 5. Run tests

```bash
pytest tests/ -v
```

## Project Structure

```
job_portal/
├── config.py                  # Environment vars and constants
├── database/                  # SQLite schema and helpers
├── ingestion/                 # Source adapters (Indeed, Adzuna, The Muse)
├── validation/                # URL and content validation
├── blockchain/                # Smart contract, deploy, and logging
├── recommendation/            # TF-IDF recommender with explainability
├── metrics/                   # Ingestion run reports
├── scripts/                   # CLI entry points
└── tests/                     # pytest test suite
```

## Data Sources

| Source | Type | Auth Required |
|--------|------|---------------|
| Indeed | RSS feed | No |
| Adzuna | REST API | Yes (free registration) |
| The Muse | REST API | No |
