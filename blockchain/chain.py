"""
Ethereum + IPFS integration for the MCS project.

This module connects Django to the bundled Truffle artifact, a local Ethereum
node (Ganache / Truffle Develop), and the bundled ipfs.exe binary.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    from web3 import Web3
except ImportError:  # pragma: no cover - handled at runtime in environments without web3
    Web3 = None


BASE_DIR = Path(__file__).resolve().parent.parent
ARTIFACT_PATHS = [
    BASE_DIR / "hello-eth" / "build" / "contracts" / "SmartContract.json",
    BASE_DIR / "SmartContract.json",
]
IPFS_BINARY = BASE_DIR / "ipfs.exe"
ETH_RPC_URLS = [
    os.environ.get("ETH_RPC_URL"),
    "http://127.0.0.1:7545",
    "http://127.0.0.1:8545",
    "http://127.0.0.1:9545",
]


class EthereumBlockchain:
    """
    Real blockchain adapter backed by a locally deployed Solidity contract.
    """

    TRUSTED_NODES = ["ethereum", "ganache", "truffle", "ipfs"]

    def __init__(self) -> None:
        self._artifact = self._load_artifact()
        self._web3 = self._connect_web3()
        self._contract = self._build_contract()
        self._status = self._compute_status()

    def _load_artifact(self) -> dict[str, Any]:
        for artifact_path in ARTIFACT_PATHS:
            if artifact_path.exists():
                return json.loads(artifact_path.read_text(encoding="utf-8"))
        raise FileNotFoundError("SmartContract artifact not found.")

    def _connect_web3(self):
        if Web3 is None:
            return None

        for url in ETH_RPC_URLS:
            if not url:
                continue
            web3 = Web3(Web3.HTTPProvider(url, request_kwargs={"timeout": 3}))
            try:
                if web3.is_connected():
                    return web3
            except Exception:
                continue
        return None

    def _build_contract(self):
        if not self._web3:
            return None

        network_entry = None
        networks = self._artifact.get("networks", {})
        net_version = None
        try:
            net_version = str(self._web3.net.version)
        except Exception:
            net_version = None

        if net_version and net_version in networks:
            network_entry = networks[net_version]
        elif networks:
            # Fallback to the first deployed network in the artifact.
            first_network_key = next(iter(networks.keys()))
            network_entry = networks[first_network_key]

        if not network_entry or not network_entry.get("address"):
            return None

        return self._web3.eth.contract(
            address=Web3.to_checksum_address(network_entry["address"]),
            abi=self._artifact["abi"],
        )

    def _compute_status(self) -> dict[str, Any]:
        ipfs_available = IPFS_BINARY.exists()
        ipfs_in_path = shutil.which("ipfs") is not None

        status = {
            "enabled": self._web3 is not None and self._contract is not None,
            "rpc_url": getattr(getattr(self._web3, "provider", None), "endpoint_uri", None),
            "contract_address": getattr(self._contract, "address", None),
            "network_id": None,
            "latest_block": None,
            "account": None,
            "ipfs_binary": str(IPFS_BINARY) if ipfs_available else (shutil.which("ipfs") or None),
            "ipfs_ready": ipfs_available or ipfs_in_path,
            "error": None,
        }

        if self._web3:
            try:
                status["network_id"] = self._web3.net.version
                status["latest_block"] = self._web3.eth.block_number
                accounts = self._web3.eth.accounts
                status["account"] = accounts[0] if accounts else None
            except Exception as exc:
                status["error"] = str(exc)
        elif Web3 is None:
            status["error"] = "web3.py is not installed. Run pip install -r requirements.txt."
        elif not status["error"]:
            status["error"] = (
                "No Ethereum RPC endpoint found. Start Ganache/Truffle Develop on "
                "127.0.0.1:7545, 8545, or 9545."
            )

        if self._web3 and not self._contract:
            status["enabled"] = False
            status["error"] = "SmartContract is not deployed on the connected network."

        if not status["ipfs_ready"]:
            status["error"] = (status["error"] + " " if status["error"] else "") + (
                "ipfs.exe was not found."
            )

        return status

    @property
    def status(self) -> dict[str, Any]:
        return self._status

    def is_chain_valid(self) -> bool:
        return bool(self._status["enabled"])

    def _default_account(self) -> str:
        if not self._web3:
            raise RuntimeError("Ethereum RPC is unavailable.")
        accounts = self._web3.eth.accounts
        if not accounts:
            raise RuntimeError("No unlocked Ethereum accounts were found.")
        return accounts[0]

    def _send_contract_transaction(self, fn_name: str, *args: Any) -> tuple[Any, Any]:
        if not self._contract or not self._web3:
            raise RuntimeError(self._status["error"] or "Blockchain is unavailable.")

        tx_fn = getattr(self._contract.functions, fn_name)(*args)
        tx_hash = tx_fn.transact({"from": self._default_account()})
        receipt = self._web3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
        tx_hash_hex = tx_hash.hex() if hasattr(tx_hash, "hex") else str(tx_hash)
        return tx_hash_hex, receipt

    def _run_ipfs_command(self, args: list[str]) -> subprocess.CompletedProcess[str]:
        binary = str(IPFS_BINARY) if IPFS_BINARY.exists() else shutil.which("ipfs")
        if not binary:
            raise RuntimeError("ipfs.exe was not found.")

        return subprocess.run(
            [binary, *args],
            cwd=str(BASE_DIR),
            check=True,
            capture_output=True,
            text=True,
        )

    def add_content_to_ipfs(self, content: str, suffix: str = ".json") -> str:
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                suffix=suffix,
                delete=False,
                encoding="utf-8",
            ) as handle:
                handle.write(content)
                temp_path = handle.name

            result = self._run_ipfs_command(["add", "-Q", temp_path])
            cid = result.stdout.strip().splitlines()[-1]
            if not cid:
                raise RuntimeError("IPFS did not return a CID.")
            return cid
        except subprocess.CalledProcessError as exc:
            stderr = (exc.stderr or exc.stdout or "").strip()
            raise RuntimeError(stderr or "Failed to add content to IPFS.") from exc
        finally:
            try:
                os.unlink(temp_path)
            except Exception:
                pass

    def log_access_request(
        self,
        requester_id: str,
        data_id: str,
        status: str,
        validator: str = "ethereum",
        purpose: str = "",
    ) -> tuple[bool, str, dict[str, Any]]:
        payload = {
            "type": "ACCESS_REQUEST",
            "requester_id": requester_id,
            "data_id": data_id,
            "status": status,
            "validator": validator,
            "purpose": purpose,
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }
        return self._log_event(payload)

    def log_decision(
        self,
        requester_id: str,
        data_id: str,
        decision: str,
        validator: str = "ethereum",
    ) -> tuple[bool, str, dict[str, Any]]:
        payload = {
            "type": decision,
            "requester_id": requester_id,
            "data_id": data_id,
            "validator": validator,
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }
        return self._log_event(payload)

    def log_data_upload(
        self,
        uploader_id: str,
        data_id: str,
        data_hash: str,
        encrypted_content: str,
        title: str = "",
        data_type: str = "",
        validator: str = "ipfs",
    ) -> tuple[bool, str, dict[str, Any]]:
        metadata = {
            "type": "DATA_UPLOAD",
            "uploader_id": uploader_id,
            "data_id": data_id,
            "title": title,
            "data_type": data_type,
            "data_hash": data_hash,
            "validator": validator,
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }
        ipfs_payload = json.dumps(
            {
                "metadata": metadata,
                "encrypted_content": encrypted_content,
            },
            sort_keys=True,
        )

        try:
            ipfs_cid = self.add_content_to_ipfs(ipfs_payload)
            metadata["ipfs_cid"] = ipfs_cid
            dataset_tx_hash, dataset_receipt = self._send_contract_transaction("setDatasetHash", data_hash)
            tx_hash, receipt = self._send_contract_transaction("setIoTData", json.dumps(metadata, sort_keys=True))
        except Exception as exc:
            return False, "", {"error": str(exc)}

        return True, tx_hash, {
            "ipfs_cid": ipfs_cid,
            "dataset_tx_hash": dataset_tx_hash,
            "dataset_block_number": dataset_receipt.blockNumber,
            "block_number": receipt.blockNumber,
            "contract_address": self._contract.address if self._contract else None,
            "event_payload": metadata,
        }

    def _log_event(self, payload: dict[str, Any]) -> tuple[bool, str, dict[str, Any]]:
        try:
            tx_hash, receipt = self._send_contract_transaction("setIoTData", json.dumps(payload, sort_keys=True))
        except Exception as exc:
            return False, "", {"error": str(exc)}

        return True, tx_hash, {
            "block_number": receipt.blockNumber,
            "contract_address": self._contract.address if self._contract else None,
            "event_payload": payload,
        }

    def get_contract_snapshot(self) -> dict[str, Any]:
        snapshot = {
            "iot_data": None,
            "dataset_hash": None,
            "owner": None,
        }
        if not self._contract:
            return snapshot

        try:
            snapshot["iot_data"] = self._contract.functions.getIoTData().call()
            snapshot["dataset_hash"] = self._contract.functions.getDatasetHash().call()
            snapshot["owner"] = self._contract.functions.owner().call()
        except Exception:
            return snapshot
        return snapshot

    def get_chain_as_list(self, max_blocks: int = 25) -> list[dict[str, Any]]:
        if not self._web3:
            return []

        latest = self._web3.eth.block_number
        start = max(0, latest - max_blocks + 1)
        rows: list[dict[str, Any]] = []

        for block_number in range(latest, start - 1, -1):
            block = self._web3.eth.get_block(block_number, full_transactions=True)
            contract_txs = []
            for tx in block.transactions:
                tx_to = tx["to"]
                if self._contract and tx_to and tx_to.lower() == self._contract.address.lower():
                    contract_txs.append(
                        {
                            "hash": tx["hash"].hex(),
                            "from": tx["from"],
                            "to": tx_to,
                            "value": str(tx["value"]),
                            "input": tx["input"][:18] + "..." if tx["input"] else "",
                        }
                    )

            rows.append(
                {
                    "index": block.number,
                    "timestamp": datetime.fromtimestamp(block.timestamp).strftime("%Y-%m-%d %H:%M:%S"),
                    "hash": block.hash.hex(),
                    "previous_hash": block.parentHash.hex(),
                    "validator": block.get("miner") or "ethereum",
                    "tx_count": len(block.transactions),
                    "contract_transactions": contract_txs,
                }
            )

        return rows


_blockchain_instance: EthereumBlockchain | None = None


def get_blockchain() -> EthereumBlockchain:
    global _blockchain_instance
    if _blockchain_instance is None:
        _blockchain_instance = EthereumBlockchain()
    return _blockchain_instance
