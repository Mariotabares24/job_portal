CREATE TABLE IF NOT EXISTS jobs (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    source                TEXT NOT NULL,
    source_job_id         TEXT,
    title                 TEXT,
    company               TEXT,
    location              TEXT,
    posting_url           TEXT,
    date_posted           TEXT,
    description           TEXT,
    description_hash      TEXT,
    normalized_title      TEXT,
    normalized_company    TEXT,
    normalized_location   TEXT,
    ingestion_timestamp   TEXT NOT NULL,
    validation_status     TEXT,
    validation_reason     TEXT,
    tx_hash               TEXT,
    chain_log_status      TEXT DEFAULT 'pending'
);

CREATE INDEX IF NOT EXISTS idx_source_job ON jobs(source, source_job_id);
CREATE INDEX IF NOT EXISTS idx_dedup_hash ON jobs(description_hash);
CREATE INDEX IF NOT EXISTS idx_chain_status ON jobs(chain_log_status);
CREATE INDEX IF NOT EXISTS idx_validation ON jobs(validation_status);
