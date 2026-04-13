#!/usr/bin/env python3
"""
KoreEscrow Smart Contract Deployment Script
Deploys the KoreEscrow contract to KoreChain with proper configuration
"""

import json
import logging
import os
import time
from typing import Any, Dict, Optional

from web3 import Web3
from web3.middleware import geth_poa_middleware

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class KoreEscrowDeployer:
    """KoreEscrow contract deployer"""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.w3 = None
        self.contract = None
        self.deployed_address = None

    def connect_to_network(self) -> bool:
        """Connect to KoreChain network"""
        try:
            rpc_url = self.config.get("rpc_url", "http://localhost:8545")
            self.w3 = Web3(Web3.HTTPProvider(rpc_url))

            # Add PoA middleware if needed
            if self.config.get("use_poa", False):
                self.w3.middleware_onion.inject(geth_poa_middleware, layer=0)

            # Check connection
            if not self.w3.is_connected():
                raise Exception("Failed to connect to network")

            logger.info(f"Connected to network: {rpc_url}")
            return True

        except Exception as e:
            logger.error(f"Network connection failed: {str(e)}")
            return False

    def load_contract_bytecode(self) -> str:
        """Load contract bytecode from compiled contract"""
        try:
            # In production, this would load from compiled artifacts
            # Load compiled contract bytecode
            bytecode_path = self.config.get("bytecode_path", "contracts/KoreEscrow.bin")

            if os.path.exists(bytecode_path):
                with open(bytecode_path, "r") as f:
                    return f.read().strip()
            else:
                # Return minimal bytecode when contract file not found
                logger.warning(
                    "Bytecode file not found - compile contract before deployment"
                )
                return "0x608060405234801561001057600080fd5b50"  # Minimal EVM init code

        except Exception as e:
            logger.error(f"Failed to load bytecode: {str(e)}")
            return ""

    def load_contract_abi(self) -> list:
        """Load contract ABI from compiled contract"""
        try:
            abi_path = self.config.get("abi_path", "contracts/KoreEscrow.abi")

            if os.path.exists(abi_path):
                with open(abi_path, "r") as f:
                    return json.load(f)
            else:
                # Return minimal ABI when contract file not found
                logger.warning(
                    "ABI file not found - compile contract before deployment"
                )
                return [
                    {
                        "inputs": [
                            {
                                "internalType": "address",
                                "name": "_admin",
                                "type": "address",
                            },
                            {
                                "internalType": "address",
                                "name": "_oracle",
                                "type": "address",
                            },
                        ],
                        "stateMutability": "nonpayable",
                        "type": "constructor",
                    }
                ]

        except Exception as e:
            logger.error(f"Failed to load ABI: {str(e)}")
            return []

    def deploy_contract(self) -> Optional[str]:
        """Deploy the KoreEscrow contract"""
        try:
            if not self.w3:
                raise Exception("Not connected to network")

            # Get deployment account
            account = self.w3.eth.account.from_key(self.config["private_key"])
            admin_address = self.config["admin_address"]
            oracle_address = self.config["oracle_address"]

            # Load contract artifacts
            bytecode = self.load_contract_bytecode()
            abi = self.load_contract_abi()

            if not bytecode or not abi:
                raise Exception("Failed to load contract artifacts")

            # Create contract instance
            contract = self.w3.eth.contract(abi=abi, bytecode=bytecode)

            # Build constructor transaction
            constructor_tx = contract.constructor(
                admin_address, oracle_address
            ).build_transaction(
                {
                    "from": account.address,
                    "gas": self.config.get("gas_limit", 2000000),
                    "gasPrice": self.w3.eth.gas_price,
                    "nonce": self.w3.eth.get_transaction_count(account.address),
                }
            )

            # Sign and send transaction
            signed_tx = self.w3.eth.account.sign_transaction(
                constructor_tx, self.config["private_key"]
            )
            tx_hash = self.w3.eth.send_raw_transaction(signed_tx.rawTransaction)

            logger.info(f"Deployment transaction sent: {tx_hash.hex()}")

            # Wait for transaction receipt
            receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash)

            if receipt.status == 1:
                self.deployed_address = receipt.contractAddress
                self.contract = self.w3.eth.contract(
                    address=self.deployed_address, abi=abi
                )

                logger.info(
                    f"Contract deployed successfully at: {self.deployed_address}"
                )
                return self.deployed_address
            else:
                raise Exception("Contract deployment failed")

        except Exception as e:
            logger.error(f"Contract deployment failed: {str(e)}")
            return None

    def verify_deployment(self) -> bool:
        """Verify contract deployment"""
        try:
            if not self.contract or not self.deployed_address:
                return False

            # Test contract functions
            admin = self.contract.functions.admin().call()
            oracle = self.contract.functions.oracle().call()

            logger.info(f"Contract verification successful:")
            logger.info(f"  Admin: {admin}")
            logger.info(f"  Oracle: {oracle}")
            logger.info(f"  Address: {self.deployed_address}")

            return True

        except Exception as e:
            logger.error(f"Contract verification failed: {str(e)}")
            return False

    def save_deployment_info(self) -> bool:
        """Save deployment information to file"""
        try:
            deployment_info = {
                "contract_address": self.deployed_address,
                "admin_address": self.config["admin_address"],
                "oracle_address": self.config["oracle_address"],
                "deployed_at": time.time(),
                "network": self.config.get("network_name", "korechain"),
                "rpc_url": self.config.get("rpc_url", "http://localhost:8545"),
                "transaction_hash": getattr(self, "deployment_tx_hash", None),
            }

            output_file = self.config.get("output_file", "deployment-info.json")
            with open(output_file, "w") as f:
                json.dump(deployment_info, f, indent=2)

            logger.info(f"Deployment info saved to: {output_file}")
            return True

        except Exception as e:
            logger.error(f"Failed to save deployment info: {str(e)}")
            return False


def main():
    """Main deployment function"""
    # Configuration
    config = {
        "rpc_url": os.getenv("KORECHAIN_RPC_URL", "http://localhost:8545"),
        "private_key": os.getenv(
            "DEPLOYER_PRIVATE_KEY",
            "0x1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef",
        ),
        "admin_address": os.getenv(
            "ADMIN_ADDRESS", "0x1111111111111111111111111111111111111111"
        ),
        "oracle_address": os.getenv(
            "ORACLE_ADDRESS", "0x2222222222222222222222222222222222222222"
        ),
        "gas_limit": 2000000,
        "network_name": "korechain",
        "use_poa": True,
        "output_file": "deployment-info.json",
    }

    # Validate configuration
    required_fields = ["private_key", "admin_address", "oracle_address"]
    for field in required_fields:
        if (
            not config[field]
            or config[field]
            == "0x1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef"
        ):
            logger.error(f"Please set {field.upper()} environment variable")
            return False

    # Initialize deployer
    deployer = KoreEscrowDeployer(config)

    try:
        # Connect to network
        if not deployer.connect_to_network():
            return False

        # Deploy contract
        contract_address = deployer.deploy_contract()
        if not contract_address:
            return False

        # Verify deployment
        if not deployer.verify_deployment():
            return False

        # Save deployment info
        if not deployer.save_deployment_info():
            return False

        logger.info("Deployment completed successfully!")
        return True

    except Exception as e:
        logger.error(f"Deployment failed: {str(e)}")
        return False


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
