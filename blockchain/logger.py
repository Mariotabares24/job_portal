"""Blockchain logging, verification, and integrity reporting."""

import json
import hashlib
import random
from datetime import datetime
from pathlib import Path

from web3 import Web3

from config import GANACHE_URL

CONTRACT_DIR = Path(__file__).parent / "contract"
ABI_FILE = CONTRACT_DIR / "JobRegistry_abi.json"
ADDRESS_FILE = CONTRACT_DIR / "contract_address.txt"

OUTPUTS_DIR = Path(__file__).parent.parent / "outputs"


def _get_contract():
    w3 = Web3(Web3.HTTPProvider(GANACHE_URL))
    if not w3.is_connected():
        raise ConnectionError(f"Cannot connect to Ganache at {GANACHE_URL}")

    abi = json.loads(ABI_FILE.read_text())
    address = ADDRESS_FILE.read_text().strip()
    contract = w3.eth.contract(address=address, abi=abi)
    return w3, contract


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Core chain write + verify
# ---------------------------------------------------------------------------

def log_job(job_id: int, source: str, title: str, company: str,
            description_hash: str, flagged: bool) -> str:
    """Log a job record to the blockchain. Returns the transaction hash as hex."""
    w3, contract = _get_contract()
    account = w3.eth.accounts[0]

    tx_hash = contract.functions.logJob(
        job_id,
        source or "",
        title or "",
        company or "",
        description_hash or "",
        flagged,
    ).transact({"from": account})

    receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
    return receipt.transactionHash.hex()


def verify_job(job_id: int, description: str) -> dict:
    """Verify a job's description integrity against the on-chain record."""
    _, contract = _get_contract()
    record = contract.functions.getJob(job_id).call()
    on_chain_hash = record[4]  # descriptionHash field
    local_hash = _sha256(description) if description else ""
    return {
        "job_id": job_id,
        "status": "MATCH" if on_chain_hash == local_hash else "MISMATCH",
        "on_chain_hash": on_chain_hash,
        "local_hash": local_hash,
    }


def retry_failed(conn) -> dict:
    """Retry blockchain logging for all jobs with chain_log_status = 'failed'."""
    from database.db import update_chain_status

    rows = conn.execute(
        "SELECT * FROM jobs WHERE chain_log_status = 'failed' AND validation_status != 'fail'"
    ).fetchall()

    results = {"retried": 0, "succeeded": 0, "failed": 0}
    for row in rows:
        results["retried"] += 1
        flagged = row["validation_status"] == "flag"
        try:
            tx_hash = log_job(
                row["id"], row["source"], row["title"], row["company"],
                row["description_hash"] or "", flagged,
            )
            status = "logged_flagged" if flagged else "logged"
            update_chain_status(conn, row["id"], tx_hash, status)
            results["succeeded"] += 1
        except Exception as e:
            print(f"  [RETRY FAIL] Job {row['id']}: {e}")
            results["failed"] += 1

    return results


# ---------------------------------------------------------------------------
# Week 10B: Integrity reporting
# ---------------------------------------------------------------------------

def generate_integrity_report(job_id: int, conn=None) -> dict:
    """
    Build a per-job integrity certificate.

    integrity_status values:
      - 'verified'            : both hashes exist and match
      - 'tampered'            : both hashes exist but do not match
      - 'unlogged'            : no tx_hash in DB
      - 'missing_description' : no description to hash
    """
    from database.db import get_connection, get_job_by_id

    close_conn = False
    if conn is None:
        conn = get_connection()
        close_conn = True

    row = get_job_by_id(conn, job_id)
    if close_conn:
        conn.close()

    if row is None:
        return {"error": f"job_id {job_id} not found"}

    description = row["description"]
    tx_hash = row["tx_hash"]

    local_hash = _sha256(description) if description else ""
    on_chain_hash = ""
    hash_match = False

    if not description:
        integrity_status = "missing_description"
    elif not tx_hash:
        integrity_status = "unlogged"
    else:
        try:
            _, contract = _get_contract()
            record = contract.functions.getJob(job_id).call()
            on_chain_hash = record[4]
            hash_match = (on_chain_hash == local_hash) and bool(on_chain_hash)
            if hash_match:
                integrity_status = "verified"
            elif not on_chain_hash:
                integrity_status = "unlogged"
            else:
                integrity_status = "tampered"
        except Exception as e:
            return {
                "job_id": job_id,
                "error": f"chain read failed: {e}",
                "integrity_status": "unlogged",
            }

    return {
        "job_id": job_id,
        "title": row["title"],
        "company": row["company"],
        "source": row["source"],
        "ingestion_timestamp": row["ingestion_timestamp"],
        "validation_status": row["validation_status"],
        "validation_reason": row["validation_reason"],
        "description_hash_local": local_hash,
        "description_hash_onchain": on_chain_hash,
        "hash_match": hash_match,
        "tx_hash": tx_hash,
        "chain_log_status": row["chain_log_status"],
        "integrity_status": integrity_status,
    }


def run_integrity_audit(sample_size: int = 50, conn=None,
                        save_to_file: bool = True) -> dict:
    """Randomly sample N logged jobs and produce a consolidated integrity audit."""
    from database.db import get_connection

    close_conn = False
    if conn is None:
        conn = get_connection()
        close_conn = True

    rows = conn.execute(
        "SELECT id FROM jobs WHERE tx_hash IS NOT NULL"
    ).fetchall()
    ids = [r["id"] for r in rows]

    if not ids:
        if close_conn:
            conn.close()
        return {
            "total_sampled": 0,
            "verified": 0, "tampered": 0, "unlogged": 0, "missing_description": 0,
            "hash_match_rate": 0.0,
            "reports": [],
        }

    sample = random.sample(ids, min(sample_size, len(ids)))
    reports = [generate_integrity_report(jid, conn) for jid in sample]

    if close_conn:
        conn.close()

    counts = {"verified": 0, "tampered": 0, "unlogged": 0, "missing_description": 0}
    for r in reports:
        status = r.get("integrity_status", "unlogged")
        counts[status] = counts.get(status, 0) + 1

    total = len(reports)
    summary = {
        "total_sampled": total,
        "verified": counts["verified"],
        "tampered": counts["tampered"],
        "unlogged": counts["unlogged"],
        "missing_description": counts["missing_description"],
        "hash_match_rate": round(counts["verified"] / total, 4) if total else 0.0,
        "reports": reports,
    }

    if save_to_file:
        OUTPUTS_DIR.mkdir(exist_ok=True)
        ts = datetime.utcnow().strftime("%Y%m%dT%H%M%S")
        out_path = OUTPUTS_DIR / f"integrity_audit_{ts}.json"
        out_path.write_text(json.dumps(summary, indent=2, default=str))
        summary["_saved_to"] = str(out_path)

    return summary


def simulate_tamper(job_id: int, tampered_text: str = None, conn=None) -> dict:
    """
    Temporarily modify a job's description, run the integrity report,
    and restore the original. Evaluation-only tool.
    """
    from database.db import get_connection

    close_conn = False
    if conn is None:
        conn = get_connection()
        close_conn = True

    row = conn.execute(
        "SELECT description FROM jobs WHERE id = ?", (job_id,)
    ).fetchone()
    if row is None:
        if close_conn:
            conn.close()
        return {"error": f"job_id {job_id} not found"}

    original = row["description"]
    if tampered_text is None:
        tampered_text = (original or "") + " [TAMPERED: injected attacker text]"

    try:
        # Apply tamper
        conn.execute(
            "UPDATE jobs SET description = ? WHERE id = ?",
            (tampered_text, job_id),
        )
        conn.commit()

        report = generate_integrity_report(job_id, conn)
        report["tampered_description"] = tampered_text[:200]
    finally:
        # Always restore
        conn.execute(
            "UPDATE jobs SET description = ? WHERE id = ?",
            (original, job_id),
        )
        conn.commit()
        if close_conn:
            conn.close()

    return report
