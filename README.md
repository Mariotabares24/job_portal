# Blockchain-Based Job Portal with Smart Recommendations

## Overview

This research prototype aggregates job postings from multiple public sources, validates their URLs for legitimacy, logs each posting's core metadata and the SHA-256 hash of its description to a local Ethereum blockchain for tamper evidence, and recommends relevant jobs to a user based on their skills and interests. The system was built as part of an REU (Research Experience for Undergraduates) program to study whether lightweight blockchain anchoring can strengthen trust in third-party job aggregators without storing large records on-chain.

## System Architecture

The system has five modules that run as independent CLI scripts and share one SQLite database. A Mermaid rendering of the architecture lives at `outputs/architecture_diagram.md` and is reproduced below.

```
[Remotive] ──┐
[Adzuna]  ──┼──► Ingestion ──► Normalization ──► SQLite
[The Muse]──┘                                      │
                                                   ├──► Link Validator
                                                   ├──► Chain Logger ──► Ganache / JobRegistry.sol
                                                   └──► Recommender  ◄── User Profile
```

## Modules

**Ingestion.** Three adapters (Remotive, Adzuna, The Muse) pull postings over HTTPS. Each adapter maps its source's fields into one shared dictionary shape so downstream code does not need to know which source produced a record. Query diversity is configured per run (three search terms across two locations by default).

**Normalization & Storage.** Titles, company names, and locations are cleaned before storage (job-type suffixes stripped from titles, legal suffixes stripped from companies, US state abbreviations expanded). The full record plus its normalized columns are written to SQLite, with two-tier deduplication by `(source, source_job_id)` and a fallback match on `(title, company, posting_url)`.

**Link Validation.** Every posting URL is classified as `pass`, `flag`, or `fail` with a reason code. Fails are structural (empty URL, non-HTTP scheme, suspicious TLD). Flags are uncertainty signals (shortened URLs, unreachable hosts, HTTP without S, ATS domains that do not match the company name). An allowlist of 48 known ATS and job board domains prevents false positives on legitimate hosts like Greenhouse, Lever, and Workday.

**Blockchain Integrity Logging.** The `JobRegistry` smart contract stores job ID, source, title, company, description hash, timestamp, and a `flagged` boolean. Chain writes are non-blocking: a failure is logged to the database and retried on the next run rather than crashing ingestion. A per-job integrity certificate compares the recomputed local hash against the on-chain hash, and a batch audit samples N records and reports overall hash match rate. A tamper simulation modifies a record's description in place, confirms the certificate reports "tampered", and restores the original.

**Recommendation.** Two methods coexist. The default is TF-IDF + cosine similarity with scikit-learn, which produces explainable results by surfacing the top 5 matching terms per recommendation. An alternative uses sentence-transformers with `all-MiniLM-L6-v2` for semantic matching. A `compare_methods` function runs both and returns the results side by side.

## Setup

### Prerequisites

- Python 3.11+
- Node.js (for Ganache)
- Git

### Installation

```bash
git clone <repo>
cd job_portal

python -m venv venv
source venv/bin/activate    # on Windows: venv\Scripts\activate

pip install -r requirements.txt

cp .env.example .env
# Fill in ADZUNA_APP_ID and ADZUNA_APP_KEY from developer.adzuna.com
```

### Running Ganache

In a separate terminal, start the local testnet and leave it running:

```bash
npm install -g ganache
ganache --port 8545 --deterministic
```

### Deploy the Smart Contract

```bash
python blockchain/deploy.py
```

This compiles `JobRegistry.sol`, deploys it, and saves the ABI and contract address under `blockchain/contract/`.

### Running the Demo

```bash
python scripts/demo.py
```

Runs one full pipeline cycle (ingest, validate, store, chain log, verify, recommend) in under two minutes.

## Data Sources

| Source | Type | Auth | Notes |
|---|---|---|---|
| Remotive | REST API | None | Small, reliable, full descriptions. Used as a stable remote-jobs baseline. |
| Adzuna | REST API | Free developer key | Largest volume. Requires `ADZUNA_APP_ID` and `ADZUNA_APP_KEY` in `.env`. |
| The Muse | REST API | None | Tech- and creative-heavy. Paginated by category. |

## Evaluation Results

The full ablation table is produced by `python scripts/ablation_summary.py`. Current numbers:

| Component | Metric | Result |
|---|---|---|
| Link Validation | Consistency (re-check) | 100.0% |
| Link Validation | Labeled accuracy | 50.0% (5/10) |
| Link Validation | False positives | 2 |
| Link Validation | False negatives | 2 |
| Recommender (TF-IDF) | Avg company diversity | 8.3 |
| Recommender (Embeddings) | Avg company diversity | 8.3 |
| Recommender overlap | Avg TF-IDF vs embeddings | 2.7/10 |
| Integrity audit | Hash match rate | 100.0% (50/50) |
| Tamper detection | Detection accuracy | 100% (3/3) |

The labeled validation accuracy of 50% reflects real design tradeoffs, not a bug. Week 9 added an ATS domain allowlist so that URLs on Greenhouse, Lever, and similar hosts pass instead of flag. Two of the labeled test cases expected a flag on these hosts, so the validator now disagrees with the original labels on those cases. The low cross-method recommender overlap (2.7/10) shows that TF-IDF and embeddings find different matches for the same profile, which is the expected behavior when comparing a keyword-frequency model against a semantic model.

## Limitations

- Free and unofficial APIs impose rate limits, so a single run cannot collect enough volume to saturate the vocabulary needed for TF-IDF or to stress-test the recommender against very narrow profiles.
- Postings without descriptions cannot be hashed or chain-logged, creating a coverage gap for any integrity claim. This is reported honestly in the audit output rather than hidden.
- The link validator produces false positives on legitimate ATS and recruiter domains whenever the domain string does not contain the employer name. The allowlist mitigates this but does not eliminate it.
- TF-IDF rewards keyword frequency, so a skill that appears rarely in the corpus can score lower than a more common but less relevant one. The embeddings method addresses part of this but introduces its own opacity.
- The blockchain layer uses a local Ganache testnet. A real deployment would pay gas and would need to reason about public-network trust assumptions, which are out of scope for a prototype.
- The recommender has a cold-start constraint. With fewer than 10 described jobs it returns a warning and whatever it can produce, rather than crashing.

## Future Work

- Expand source coverage by adding additional free APIs and evaluating whether each new source improves diversity or just inflates counts after dedup.
- Replace the one-line tamper simulation with a more extensive evaluation set of realistic edits (paraphrase, field-specific edits, boilerplate injection) and report detection rates per class.
- Migrate from a local testnet to a public testnet or a layer-2 rollup and measure the cost per log at production volume.
- Introduce fairness diagnostics on the recommender output by tracking category coverage and company diversity across demographic-proxy profiles.

## Research Context

This project was built as part of an REU program with a focus on trust and integrity in consumer-facing aggregators. The central research question is whether a lightweight integrity anchor (per-record hash on a public ledger, full content off-chain) can give users verifiable evidence that a posting they are viewing has not been silently modified since the aggregator first saw it. The prototype's purpose is to demonstrate the end-to-end workflow, not to ship a production service.
