# System Architecture

```mermaid
flowchart LR
    subgraph Sources["External Sources"]
        R[Remotive API]
        A[Adzuna API]
        M[The Muse API]
    end

    subgraph Pipeline["Ingestion Pipeline"]
        ADAPT[Adapter Layer<br/>base_adapter.py]
        NORM[Normalization<br/>title / company / location]
        VAL[Link Validator<br/>pass / flag / fail]
    end

    DB[(SQLite<br/>job_portal.db)]

    subgraph Chain["Blockchain Layer"]
        LOG[Chain Logger<br/>logger.py]
        SC[JobRegistry.sol<br/>on Ganache]
    end

    subgraph Trust["Trust / Verification"]
        CERT[Integrity Certificate]
        AUDIT[Batch Audit]
        TAMPER[Tamper Simulation]
    end

    subgraph Rec["Recommendation"]
        TFIDF[TF-IDF + cosine]
        EMB[Embeddings<br/>all-MiniLM-L6-v2]
    end

    PROFILE[User Profile<br/>skills / interests / keywords]

    R --> ADAPT
    A --> ADAPT
    M --> ADAPT
    ADAPT --> NORM
    NORM --> VAL
    VAL --> DB
    DB --> LOG
    LOG --> SC
    SC --> CERT
    DB --> CERT
    DB --> AUDIT
    SC --> AUDIT
    DB --> TAMPER
    SC --> TAMPER
    DB --> TFIDF
    DB --> EMB
    PROFILE --> TFIDF
    PROFILE --> EMB
```

## Component summary

| Component | Role |
|---|---|
| Adapter layer | Pulls postings from Remotive / Adzuna / The Muse and maps them into one shared schema |
| Normalization | Cleans job titles, company names, and locations for consistent storage and dedup |
| Link validator | Classifies every posting URL as pass / flag / fail with a reason code |
| SQLite | Primary off-chain store for job metadata, descriptions, validation, and tx hashes |
| JobRegistry.sol | On-chain record: job id, source, title, company, description hash, timestamp, flagged |
| Chain logger | Writes records to Ganache and stores the transaction hash back in SQLite |
| Integrity certificate | Compares the on-chain hash against a freshly recomputed local hash |
| Batch audit | Samples N logged jobs and reports overall hash match rate |
| Tamper simulation | Temporarily modifies a description to verify the system detects the change |
| Recommender (TF-IDF) | Default method. Vectorizes descriptions with scikit-learn, cosine similarity against the user profile. Explainable via top-5 matching terms |
| Recommender (Embeddings) | Alternative method using sentence-transformers all-MiniLM-L6-v2 |
