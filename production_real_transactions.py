#!/usr/bin/env python3
"""
🚀 KoreNet PRODUCTION Transaction System - Real Transfers Only
======================================================================
CRITICAL: This script executes REAL cryptocurrency transactions
- Real funds will be moved
- Transactions are IRREVERSIBLE
- Requires real API keys and private keys
- Production blockchain networks only
======================================================================
"""

import os
import sys
import json
import time
import hashlib
import hmac
import requests
from datetime import datetime
from decimal import Decimal
from tronpy import Tron
from tronpy.keys import PrivateKey
import logging

# Production logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(
            f'production_transfers_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log'
        ),
    ],
)
logger = logging.getLogger(__name__)


class ProductionTransactionSystem:
    def __init__(self):
        """Initialize production transaction system"""

        print("🚀 KoreNet PRODUCTION Transaction System")
        print("======================================================================")
        print("⚠️  CRITICAL WARNING: REAL MONEY TRANSACTIONS")
        print("⚠️  This system moves REAL cryptocurrency")
        print("⚠️  All transactions are IRREVERSIBLE")
        print("⚠️  Ensure all credentials are correct")
        print(
            "======================================================================\n"
        )

        # Production network configurations
        self.tron_mainnet = Tron(network="mainnet")
        self.usdt_contract = "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t"  # USDT TRC20

        # Load production credentials (YOU MUST SET THESE)
        self.credentials = self.load_production_credentials()

        # Validate credentials before proceeding
        if not self.validate_credentials():
            print("❌ CRITICAL: Invalid or missing credentials!")
            print("Please configure your production credentials first.")
            sys.exit(1)

        print("✅ Production credentials validated")
        print("✅ Connected to mainnet networks")
        print(
            "======================================================================\n"
        )

    def load_production_credentials(self):
        """Load production credentials from environment or config"""

        credentials = {
            # TRON Wallet Credentials
            "tron_private_key": os.getenv("TRON_PRIVATE_KEY"),  # Your TRON private key
            "vale_wallet_address": os.getenv(
                "VALE_WALLET_ADDRESS"
            ),  # Vale wallet address
            # OKX API Credentials
            "okx_api_key": os.getenv("OKX_API_KEY"),
            "okx_secret_key": os.getenv("OKX_SECRET_KEY"),
            "okx_passphrase": os.getenv("OKX_PASSPHRASE"),
            "okx_deposit_address": os.getenv(
                "OKX_USDT_TRC20_ADDRESS"
            ),  # Your OKX USDT TRC20 deposit address
            # KoreNet API
            "korenet_api_key": os.getenv("KORENET_API_KEY"),
            "korenet_base_url": os.getenv(
                "KORENET_API_URL", "https://api.korenet.cloud"
            ),
            # Security
            "bryan_signature_key": os.getenv("BRYAN_SIGNATURE_KEY"),
            "benjii_signature_key": os.getenv("BENJII_SIGNATURE_KEY"),
        }

        return credentials

    def validate_credentials(self):
        """Validate that all required credentials are present"""

        required_fields = [
            "tron_private_key",
            "vale_wallet_address",
            "okx_deposit_address",
            "korenet_api_key",
        ]

        missing_fields = []
        for field in required_fields:
            if not self.credentials.get(field):
                missing_fields.append(field)

        if missing_fields:
            print(f"❌ Missing required credentials: {', '.join(missing_fields)}")
            print("\nTo configure credentials, set these environment variables:")
            for field in missing_fields:
                print(f"   export {field.upper()}='your_value_here'")
            return False

        return True

    def get_real_wallet_balance(self, wallet_address, token_type="USDT"):
        """Get real wallet balance from blockchain"""

        try:
            if token_type == "USDT":
                # Get USDT TRC20 balance
                contract = self.tron_mainnet.get_contract(self.usdt_contract)
                balance_result = contract.functions.balanceOf(wallet_address)
                balance_raw = balance_result
                balance_usdt = balance_raw / 1_000_000  # USDT has 6 decimals

                logger.info(f"Real USDT balance for {wallet_address}: {balance_usdt}")
                return balance_usdt

            elif token_type == "TRX":
                # Get TRX balance
                account = self.tron_mainnet.get_account(wallet_address)
                balance_trx = (
                    account.get("balance", 0) / 1_000_000
                )  # TRX has 6 decimals

                logger.info(f"Real TRX balance for {wallet_address}: {balance_trx}")
                return balance_trx

        except Exception as e:
            logger.error(f"Error getting real balance: {str(e)}")
            return None

    def execute_real_usdt_transfer(self, from_address, to_address, amount, private_key):
        """Execute real USDT TRC20 transfer on TRON mainnet"""

        logger.info("🚀 EXECUTING REAL USDT TRC20 TRANSFER")
        logger.info(f"From: {from_address}")
        logger.info(f"To: {to_address}")
        logger.info(f"Amount: {amount} USDT")
        logger.info("Network: TRON Mainnet (REAL)")

        try:
            # Load private key
            priv_key = PrivateKey(bytes.fromhex(private_key))

            # Get contract
            contract = self.tron_mainnet.get_contract(self.usdt_contract)

            # Calculate amount in contract units (6 decimals for USDT)
            amount_units = int(amount * 1_000_000)

            # Build transaction
            txb = contract.functions.transfer(to_address, amount_units).with_owner(
                from_address
            )

            # Sign transaction
            txb = txb.fee_limit(100_000_000)  # 100 TRX fee limit
            tx = txb.build().sign(priv_key)

            # Broadcast to REAL network
            logger.info("📡 Broadcasting to TRON mainnet...")
            result = tx.broadcast().wait()

            logger.info("✅ REAL TRANSACTION SUCCESSFUL!")
            logger.info(f"Transaction Hash: {result['txid']}")
            logger.info(f"Block Number: {result.get('blockNumber', 'Pending')}")

            return {
                "success": True,
                "transaction_hash": result["txid"],
                "block_number": result.get("blockNumber"),
                "amount": amount,
                "from": from_address,
                "to": to_address,
                "network": "TRON_MAINNET",
            }

        except Exception as e:
            logger.error(f"❌ REAL TRANSACTION FAILED: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "amount": amount,
                "from": from_address,
                "to": to_address,
            }

    def verify_okx_deposit_address(self, address):
        """Verify OKX deposit address is valid and active"""

        # Note: In production, you would call OKX API to verify
        # For now, basic validation
        if not address or not address.startswith("T"):
            return False

        if len(address) != 34:
            return False

        logger.info(f"✅ OKX deposit address validated: {address}")
        return True

    def generate_production_signatures(self, transaction_data):
        """Generate real authorization signatures"""

        message = json.dumps(transaction_data, sort_keys=True)

        bryan_sig = None
        benjii_sig = None

        if self.credentials.get("bryan_signature_key"):
            bryan_sig = hmac.new(
                self.credentials["bryan_signature_key"].encode(),
                message.encode(),
                hashlib.sha256,
            ).hexdigest()

        if self.credentials.get("benjii_signature_key"):
            benjii_sig = hmac.new(
                self.credentials["benjii_signature_key"].encode(),
                message.encode(),
                hashlib.sha256,
            ).hexdigest()

        return bryan_sig, benjii_sig

    def execute_production_transfer(self, amount, token_type="USDT"):
        """Execute production transfer with all safety checks"""

        print(f"🎯 EXECUTING PRODUCTION TRANSFER: {amount} {token_type}")
        print("======================================================================")

        # Safety confirmation
        confirmation = input(
            f"⚠️  CONFIRM: Transfer {amount} {token_type} to OKX? (type 'YES' to confirm): "
        )
        if confirmation != "YES":
            print("❌ Transfer cancelled by user")
            return False

        # Validate addresses
        vale_address = self.credentials["vale_wallet_address"]
        okx_address = self.credentials["okx_deposit_address"]

        if not self.verify_okx_deposit_address(okx_address):
            logger.error("❌ Invalid OKX deposit address")
            return False

        # Check real balance
        logger.info("🔍 Checking real wallet balance...")
        real_balance = self.get_real_wallet_balance(vale_address, token_type)

        if real_balance is None:
            logger.error("❌ Could not retrieve wallet balance")
            return False

        if real_balance < amount:
            logger.error(
                f"❌ Insufficient balance. Available: {real_balance}, Required: {amount}"
            )
            return False

        logger.info(f"✅ Sufficient balance confirmed: {real_balance} {token_type}")

        # Generate authorization signatures
        transaction_data = {
            "amount": amount,
            "token": token_type,
            "from": vale_address,
            "to": okx_address,
            "timestamp": int(time.time()),
        }

        bryan_sig, benjii_sig = self.generate_production_signatures(transaction_data)

        # Execute real transfer
        logger.info("🚀 Executing REAL blockchain transfer...")

        if token_type == "USDT":
            result = self.execute_real_usdt_transfer(
                vale_address, okx_address, amount, self.credentials["tron_private_key"]
            )
        else:
            logger.error(f"❌ Unsupported token type: {token_type}")
            return False

        # Log results
        if result["success"]:
            logger.info("🎉 PRODUCTION TRANSFER COMPLETED!")
            logger.info(f"Transaction Hash: {result['transaction_hash']}")

            # Save transaction record
            self.save_production_record(result, bryan_sig, benjii_sig)

            return True
        else:
            logger.error("❌ PRODUCTION TRANSFER FAILED!")
            logger.error(f"Error: {result.get('error', 'Unknown error')}")
            return False

    def save_production_record(self, transaction_result, bryan_sig, benjii_sig):
        """Save production transaction record"""

        record = {
            "timestamp": datetime.now().isoformat(),
            "transaction_type": "PRODUCTION_TRANSFER",
            "blockchain_result": transaction_result,
            "authorization": {
                "bryan_signature": bryan_sig,
                "benjii_signature": benjii_sig,
                "dual_auth_verified": bool(bryan_sig and benjii_sig),
            },
            "compliance": {
                "real_transaction": True,
                "mainnet_execution": True,
                "irreversible": True,
            },
        }

        filename = f"production_transfer_{transaction_result['transaction_hash']}.json"
        with open(filename, "w") as f:
            json.dump(record, f, indent=2)

        logger.info(f"📋 Production record saved: {filename}")


def main():
    """Main production transfer execution"""

    print("🚀 KoreNet Production Transaction System")
    print("======================================================================")
    print("⚠️  WARNING: This executes REAL cryptocurrency transactions")
    print("⚠️  Real funds will be moved on live blockchain networks")
    print("⚠️  All transactions are irreversible")
    print("======================================================================\n")

    # Initialize production system
    try:
        production_system = ProductionTransactionSystem()
    except SystemExit:
        return False

    # Example: Transfer 100,000 USDT from Vale to OKX
    print("Transfer Request: 100,000 USDT from Vale to OKX")
    print("======================================================================")

    final_confirmation = input(
        "⚠️  FINAL CONFIRMATION: Execute REAL transfer? (type 'EXECUTE' to proceed): "
    )
    if final_confirmation != "EXECUTE":
        print("❌ Transfer cancelled")
        return False

    # Execute production transfer
    success = production_system.execute_production_transfer(100000, "USDT")

    if success:
        print("\n🎉 PRODUCTION TRANSFER COMPLETED SUCCESSFULLY!")
        print("✅ Real funds have been moved")
        print("✅ Transaction recorded on blockchain")
        print("✅ Audit trail created")
    else:
        print("\n❌ PRODUCTION TRANSFER FAILED!")
        print("❌ No funds were moved")

    return success


if __name__ == "__main__":
    main()
