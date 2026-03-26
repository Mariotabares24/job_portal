"""Blockchain logging: write job records to chain and verify integrity."""

import json
import hashlib
from pathlib import Path

from web3 import Web3

from config import GANACHE_URL

CONTRACT_DIR = Path(__file__).parent / "contract"
ABI_FILE = CONTRACT_DIR / "JobRegistry_abi.json"
ADDRESS_FILE = CONTRACT_DIR / "contract_address.txt"


def _get_contract():
    w3 = Web3(Web3.HTTPProvider(GANACHE_URL))
    if not w3.is_connected():
        raise ConnectionError(f"Cannot connect to Ganache at {GANACHE_URL}")

    abi = json.loads(ABI_FILE.read_text())
    address = ADDRESS_FILE.read_text().strip()
    contract = w3.eth.contract(address=address, abi=abi)
    return w3, contract


def log_job(job_id: int, source: str, title: str, company: str,
            description_hash: str, flagged: bool) -> str:
    """
    Log a job record to the blockchain.
    Returns the transaction hash as a hex string.
    """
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
    """
    Verify a job's description integrity against the on-chain record.
    Returns a dict with match status and both hash values.
    """
    w3, contract = _get_contract()

    # Get on-chain record
    record = contract.functions.getJob(job_id).call()
    on_chain_hash = record[4]  # descriptionHash field

    # Recompute from local description
    local_hash = hashlib.sha256(description.encode("utf-8")).hexdigest() if description else ""

    match = on_chain_hash == local_hash
    return {
        "job_id": job_id,
        "status": "MATCH" if match else "MISMATCH",
        "on_chain_hash": on_chain_hash,
        "local_hash": local_hash,
    }


def retry_failed(conn) -> dict:
    """
    Retry blockchain logging for all jobs with chain_log_status = 'failed'.
    Returns counts of successes and failures.
    """
    from database.db import get_pending_jobs, update_chain_status

    # Get failed jobs specifically
    rows = conn.execute(
        "SELECT * FROM jobs WHERE chain_log_status = 'failed' AND validation_status != 'fail'"
    ).fetchall()

    results = {"retried": 0, "succeeded": 0, "failed": 0}
    for row in rows:
        results["retried"] += 1
        try:
            tx_hash = log_job(
                row["id"],
                row["source"],
                row["title"],
                row["company"],
                row["description_hash"] or "",
                row["validation_status"] == "flag",
            )
            update_chain_status(conn, row["id"], tx_hash, "logged")
            results["succeeded"] += 1
        except Exception as e:
            print(f"  [RETRY FAIL] Job {row['id']}: {e}")
            results["failed"] += 1

    return results
