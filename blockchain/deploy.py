#!/usr/bin/env python3
"""Deploy JobRegistry contract to Ganache and save ABI + address."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from solcx import compile_standard, install_solc
from web3 import Web3

from config import GANACHE_URL

CONTRACT_DIR = Path(__file__).parent / "contract"
SOL_FILE = CONTRACT_DIR / "JobRegistry.sol"
ABI_FILE = CONTRACT_DIR / "JobRegistry_abi.json"
ADDRESS_FILE = CONTRACT_DIR / "contract_address.txt"


def deploy():
    # Install solc if needed
    print("Installing solc 0.8.19...")
    install_solc("0.8.19")

    # Read the contract source
    source = SOL_FILE.read_text()

    # Compile
    print("Compiling JobRegistry.sol...")
    compiled = compile_standard(
        {
            "language": "Solidity",
            "sources": {"JobRegistry.sol": {"content": source}},
            "settings": {
                "outputSelection": {
                    "*": {"*": ["abi", "evm.bytecode"]}
                }
            },
        },
        solc_version="0.8.19",
    )

    contract_data = compiled["contracts"]["JobRegistry.sol"]["JobRegistry"]
    abi = contract_data["abi"]
    bytecode = contract_data["evm"]["bytecode"]["object"]

    # Save ABI
    ABI_FILE.write_text(json.dumps(abi, indent=2))
    print(f"ABI saved to {ABI_FILE}")

    # Connect to Ganache
    w3 = Web3(Web3.HTTPProvider(GANACHE_URL))
    if not w3.is_connected():
        print(f"ERROR: Cannot connect to Ganache at {GANACHE_URL}")
        print("Make sure Ganache is running: npx ganache --port 8545")
        sys.exit(1)

    account = w3.eth.accounts[0]
    print(f"Deploying from account: {account}")

    # Deploy
    Contract = w3.eth.contract(abi=abi, bytecode=bytecode)
    tx_hash = Contract.constructor().transact({"from": account})
    tx_receipt = w3.eth.wait_for_transaction_receipt(tx_hash)

    contract_address = tx_receipt.contractAddress
    ADDRESS_FILE.write_text(contract_address)
    print(f"Contract deployed at: {contract_address}")
    print(f"Address saved to {ADDRESS_FILE}")

    return contract_address


if __name__ == "__main__":
    deploy()
