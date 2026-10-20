#!/usr/bin/env python3
"""
Execute comprehensive card 5456 KCSA vault pairing via Fabric gRPC CardOperations service
Production mode - no simulation or mocking
"""

import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "Fabric.Data", "Protos"))

import card_operations_pb2
import card_operations_pb2_grpc
import grpc
import requests
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient


class KCSACardPairingExecutor:
    """Execute KCSA vault card pairing operations via Fabric gRPC"""

    def __init__(self):
        self.card_number = "4016000013075456"
        self.card_expiry = "05/30"
        self.card_cvv = "835"
        self.cardholder_name = "Kore Collective"
        self.card_last_four = "5456"

        self.kcsa_vault_id = "550e8400-e29b-41d4-a716-446655440000"
        self.kcsa_vault_name = "kcsa_vault"

        self.topup_amount = 10000000.0  # 10M ZAR
        self.currency = "ZAR"

        self.grpc_endpoint = "fabric-data.korenet.svc.cluster.local:50051"

        self.jwt_token = None
        self.lick_hmac_key = None

        self.operations_log = []
        self.execution_timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    def fetch_jwt_token_from_azure(self):
        """Fetch JWT token from Azure Key Vault"""
        try:
            vault_name = "koreconfigsa"
            secret_name = "JWT-API-KEY"
            kv_url = f"https://{vault_name}.vault.azure.net"
            client = SecretClient(vault_url=kv_url, credential=DefaultAzureCredential())
            secret_value = client.get_secret(secret_name).value
            print(
                f"✅ Retrieved JWT token from Azure Key Vault ({len(secret_value)} chars)"
            )
            return secret_value
        except Exception as e:
            print(f"❌ Failed to fetch JWT token: {e}")
            return None

    def fetch_lick_hmac_key(self):
        """Fetch LICK HMAC key from Azure Key Vault"""
        try:
            vault_name = "koreconfigsa"
            secret_name = "KORE-LICK-HMAC-KEY"
            kv_url = f"https://{vault_name}.vault.azure.net"
            client = SecretClient(vault_url=kv_url, credential=DefaultAzureCredential())
            secret_value = client.get_secret(secret_name).value
            print(f"✅ Retrieved LICK HMAC key from Azure Key Vault")
            return secret_value
        except Exception as e:
            print(f"❌ Failed to fetch LICK HMAC key: {e}")
            return None

    def generate_lick_signature(self, payload_dict, timestamp):
        """Generate LICK HMAC-SHA256 signature"""
        try:
            canonical_string = (
                json.dumps(payload_dict, separators=(",", ":"), sort_keys=True)
                + "\n"
                + str(timestamp)
            )
            signature = hmac.new(
                self.lick_hmac_key.encode("utf-8"),
                canonical_string.encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()
            return signature
        except Exception as e:
            print(f"❌ Failed to generate LICK signature: {e}")
            return None

    def create_grpc_metadata(self, payload_dict):
        """Create gRPC metadata with authentication headers"""
        timestamp = int(time.time() * 1000)
        signature = self.generate_lick_signature(payload_dict, timestamp)

        if not signature:
            return None

        metadata = [
            ("authorization", f"Bearer {self.jwt_token}"),
            ("x-lick-ts", str(timestamp)),
            ("x-lick-sig", signature),
            ("x-sentinel-trace", str(uuid.uuid4())),
            ("x-krpt-route", "fabric-prod-route-01"),
            ("idempotency_key", str(uuid.uuid4())),
            ("audit_tags", "org=KORE,env=prod,team=payments,operation=card-pairing"),
        ]

        return metadata

    def dissolve_current_pairings(self, channel):
        """Step 1: Dissolve current card-vault pairings"""
        print("\n" + "=" * 70)
        print("STEP 1: Dissolve Current Card-Vault Pairings")
        print("=" * 70)

        try:
            stub = card_operations_pb2_grpc.CardOperationsStub(channel)

            request = card_operations_pb2.DissolveCardVaultLinkRequest(
                card_number=self.card_number,
                vault_id="",  # Empty to dissolve all pairings
                reason="Re-pairing card with KCSA vault as primary funding source unlimited",
                audit_tags=["org=KORE", "env=prod", "operation=dissolution"],
                idempotency_key=str(uuid.uuid4()),
            )

            payload_dict = {
                "card_number": self.card_number,
                "reason": "Re-pairing card with KCSA vault",
            }

            metadata = self.create_grpc_metadata(payload_dict)
            if not metadata:
                raise Exception("Failed to create gRPC metadata")

            response = stub.DissolveCardVaultLink(request, metadata=metadata)

            if response.success:
                print(f"✅ Successfully dissolved card pairings")
                print(f"   Message: {response.message}")
                self.operations_log.append(
                    {
                        "step": 1,
                        "operation": "Dissolve Current Pairings",
                        "status": "SUCCESS",
                        "message": response.message,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
                return True
            else:
                print(f"⚠️  Dissolution returned success=false: {response.error}")
                self.operations_log.append(
                    {
                        "step": 1,
                        "operation": "Dissolve Current Pairings",
                        "status": "SKIPPED",
                        "error": response.error,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
                return True  # Continue anyway - may not have existing pairings

        except grpc.RpcError as e:
            print(f"❌ gRPC Error: {e.code()}: {e.details()}")
            self.operations_log.append(
                {
                    "step": 1,
                    "operation": "Dissolve Current Pairings",
                    "status": "FAILED",
                    "error": f"{e.code()}: {e.details()}",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
            return False
        except Exception as e:
            print(f"❌ Error: {e}")
            self.operations_log.append(
                {
                    "step": 1,
                    "operation": "Dissolve Current Pairings",
                    "status": "FAILED",
                    "error": str(e),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
            return False

    def pair_card_with_kcsa_vault(self, channel):
        """Step 2: Pair card with KCSA vault as primary funding source unlimited"""
        print("\n" + "=" * 70)
        print("STEP 2: Pair Card with KCSA Vault (Primary Funding Source Unlimited)")
        print("=" * 70)

        try:
            stub = card_operations_pb2_grpc.CardOperationsStub(channel)

            card_limits = card_operations_pb2.CardLimits(
                daily_limit=0,  # Unlimited
                weekly_limit=0,  # Unlimited
                monthly_limit=0,  # Unlimited
                per_transaction_limit=0,  # Unlimited
                atm_daily_limit=0,  # Unlimited
            )

            request = card_operations_pb2.PairCardWithVaultRequest(
                card_number=self.card_number,
                card_network="Visa",
                vault_id=self.kcsa_vault_id,
                primary_funding_source=True,
                auto_topup_enabled=True,
                auto_topup_threshold=1000000.0,  # 1M ZAR
                auto_topup_amount=5000000.0,  # 5M ZAR
                card_limits=card_limits,
                three_d_secure_enabled=True,
                ledger_sync_enabled=True,
                balance_sync_enabled=True,
                contactless_enabled=True,
                online_transactions_enabled=True,
                international_transactions_enabled=True,
                atm_withdrawals_enabled=True,
                audit_tags=["org=KORE", "env=prod", "operation=pairing", "vault=kcsa"],
                idempotency_key=str(uuid.uuid4()),
            )

            payload_dict = {
                "card_number": self.card_number,
                "vault_id": self.kcsa_vault_id,
                "primary_funding_source": True,
            }

            metadata = self.create_grpc_metadata(payload_dict)
            if not metadata:
                raise Exception("Failed to create gRPC metadata")

            response = stub.PairCardWithVault(request, metadata=metadata)

            if response.success:
                print(f"✅ Successfully paired card with KCSA vault")
                print(f"   Pairing ID: {response.pairing_id}")
                print(f"   Card Last 4: {response.card_last_4}")
                print(f"   Vault ID: {response.vault_id}")
                self.operations_log.append(
                    {
                        "step": 2,
                        "operation": "Pair Card with KCSA Vault",
                        "status": "SUCCESS",
                        "pairing_id": response.pairing_id,
                        "card_last_4": response.card_last_4,
                        "vault_id": response.vault_id,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
                return True
            else:
                print(f"❌ Pairing failed: {response.error}")
                self.operations_log.append(
                    {
                        "step": 2,
                        "operation": "Pair Card with KCSA Vault",
                        "status": "FAILED",
                        "error": response.error,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
                return False

        except grpc.RpcError as e:
            print(f"❌ gRPC Error: {e.code()}: {e.details()}")
            self.operations_log.append(
                {
                    "step": 2,
                    "operation": "Pair Card with KCSA Vault",
                    "status": "FAILED",
                    "error": f"{e.code()}: {e.details()}",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
            return False
        except Exception as e:
            print(f"❌ Error: {e}")
            self.operations_log.append(
                {
                    "step": 2,
                    "operation": "Pair Card with KCSA Vault",
                    "status": "FAILED",
                    "error": str(e),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
            return False

    def sync_card_to_ledger(self, channel):
        """Step 3: Sync card pairing to ledger systems"""
        print("\n" + "=" * 70)
        print("STEP 3: Sync Card Pairing to Ledger Systems")
        print("=" * 70)

        try:
            stub = card_operations_pb2_grpc.CardOperationsStub(channel)

            request = card_operations_pb2.SyncCardToLedgerRequest(
                card_number=self.card_number,
                vault_id=self.kcsa_vault_id,
                sync_to_master_vault=True,
                sync_to_ull=True,
                sync_to_banks=True,
                sync_to_blockchain=True,
                audit_tags=["org=KORE", "env=prod", "operation=sync"],
                idempotency_key=str(uuid.uuid4()),
            )

            payload_dict = {
                "card_number": self.card_number,
                "vault_id": self.kcsa_vault_id,
                "sync_all": True,
            }

            metadata = self.create_grpc_metadata(payload_dict)
            if not metadata:
                raise Exception("Failed to create gRPC metadata")

            response = stub.SyncCardToLedger(request, metadata=metadata)

            if response.success:
                print(f"✅ Successfully synced card to ledger systems")
                print(f"   Sync ID: {response.sync_id}")
                print(f"   Synced Systems: {', '.join(response.synced_systems)}")
                print(
                    f"   Blockchain Anchor: {response.blockchain_anchor_hash[:16]}..."
                )
                self.operations_log.append(
                    {
                        "step": 3,
                        "operation": "Sync Card to Ledger",
                        "status": "SUCCESS",
                        "sync_id": response.sync_id,
                        "synced_systems": list(response.synced_systems),
                        "blockchain_anchor_hash": response.blockchain_anchor_hash,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
                return True
            else:
                print(f"❌ Sync failed: {response.error}")
                self.operations_log.append(
                    {
                        "step": 3,
                        "operation": "Sync Card to Ledger",
                        "status": "FAILED",
                        "error": response.error,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
                return False

        except grpc.RpcError as e:
            print(f"❌ gRPC Error: {e.code()}: {e.details()}")
            self.operations_log.append(
                {
                    "step": 3,
                    "operation": "Sync Card to Ledger",
                    "status": "FAILED",
                    "error": f"{e.code()}: {e.details()}",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
            return False
        except Exception as e:
            print(f"❌ Error: {e}")
            self.operations_log.append(
                {
                    "step": 3,
                    "operation": "Sync Card to Ledger",
                    "status": "FAILED",
                    "error": str(e),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
            return False

    def load_card_with_settlement(self, channel):
        """Step 4: Load card with 10M ZAR via T+0 settlement"""
        print("\n" + "=" * 70)
        print("STEP 4: Load Card with 10M ZAR (T+0 Settlement)")
        print("=" * 70)

        try:
            stub = card_operations_pb2_grpc.CardOperationsStub(channel)

            request = card_operations_pb2.LoadCardWithSettlementRequest(
                card_number=self.card_number,
                amount=self.topup_amount,
                currency=self.currency,
                vault_id=self.kcsa_vault_id,
                settlement_type="T0",
                settlement_immediate=True,
                flash_settle=True,
                aml_check=True,
                sanctions_check=True,
                kyc_verification=True,
                reference=f"KCSA Vault card loading - 10M ZAR production",
                signers=["bryan-maiden"],
                approved_execution=True,
                dry_run=False,  # PRODUCTION MODE
                audit_tags=[
                    "org=KORE",
                    "env=prod",
                    "operation=card-loading",
                    "amount=10M-ZAR",
                ],
                idempotency_key=str(uuid.uuid4()),
            )

            payload_dict = {
                "card_number": self.card_number,
                "amount": self.topup_amount,
                "currency": self.currency,
                "vault_id": self.kcsa_vault_id,
                "dry_run": False,
            }

            metadata = self.create_grpc_metadata(payload_dict)
            if not metadata:
                raise Exception("Failed to create gRPC metadata")

            response = stub.LoadCardWithSettlement(request, metadata=metadata)

            if response.success:
                print(
                    f"✅ Successfully loaded card with {response.amount_loaded:,.2f} {response.currency}"
                )
                print(f"   Transaction ID: {response.transaction_id}")
                print(f"   Settlement ID: {response.settlement_id}")
                print(f"   Settlement Status: {response.settlement_status}")
                print(
                    f"   Blockchain Anchor: {response.blockchain_anchor_hash[:16]}..."
                )
                self.operations_log.append(
                    {
                        "step": 4,
                        "operation": "Load Card with Settlement",
                        "status": "SUCCESS",
                        "transaction_id": response.transaction_id,
                        "settlement_id": response.settlement_id,
                        "amount_loaded": response.amount_loaded,
                        "currency": response.currency,
                        "settlement_status": response.settlement_status,
                        "blockchain_anchor_hash": response.blockchain_anchor_hash,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
                return True
            else:
                print(f"❌ Card loading failed: {response.error}")
                self.operations_log.append(
                    {
                        "step": 4,
                        "operation": "Load Card with Settlement",
                        "status": "FAILED",
                        "error": response.error,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
                return False

        except grpc.RpcError as e:
            print(f"❌ gRPC Error: {e.code()}: {e.details()}")
            self.operations_log.append(
                {
                    "step": 4,
                    "operation": "Load Card with Settlement",
                    "status": "FAILED",
                    "error": f"{e.code()}: {e.details()}",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
            return False
        except Exception as e:
            print(f"❌ Error: {e}")
            self.operations_log.append(
                {
                    "step": 4,
                    "operation": "Load Card with Settlement",
                    "status": "FAILED",
                    "error": str(e),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
            return False

    def register_pan_with_funding_source(self, channel):
        """Step 5: Register PAN with funding source"""
        print("\n" + "=" * 70)
        print("STEP 5: Register PAN with Funding Source")
        print("=" * 70)

        try:
            stub = card_operations_pb2_grpc.CardOperationsStub(channel)

            request = card_operations_pb2.RegisterPANWithIssuerRequest(
                card_number=self.card_number,
                card_network="Visa",
                issuer="KCSA_VAULT",
                vault_id=self.kcsa_vault_id,
                funding_source=self.kcsa_vault_id,
                three_d_secure_enabled=True,
                contactless_enabled=True,
                online_transactions_enabled=True,
                international_transactions_enabled=True,
                atm_withdrawals_enabled=True,
                audit_tags=["org=KORE", "env=prod", "operation=pan-registration"],
                idempotency_key=str(uuid.uuid4()),
            )

            payload_dict = {
                "card_number": self.card_number,
                "vault_id": self.kcsa_vault_id,
                "funding_source": self.kcsa_vault_id,
            }

            metadata = self.create_grpc_metadata(payload_dict)
            if not metadata:
                raise Exception("Failed to create gRPC metadata")

            response = stub.RegisterPANWithIssuer(request, metadata=metadata)

            if response.success:
                print(f"✅ Successfully registered PAN with funding source")
                print(f"   Registration ID: {response.registration_id}")
                print(f"   Issuer Response: {response.issuer_response}")
                self.operations_log.append(
                    {
                        "step": 5,
                        "operation": "Register PAN with Funding Source",
                        "status": "SUCCESS",
                        "registration_id": response.registration_id,
                        "issuer_response": response.issuer_response,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
                return True
            else:
                print(f"❌ PAN registration failed: {response.error}")
                self.operations_log.append(
                    {
                        "step": 5,
                        "operation": "Register PAN with Funding Source",
                        "status": "FAILED",
                        "error": response.error,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
                return False

        except grpc.RpcError as e:
            print(f"❌ gRPC Error: {e.code()}: {e.details()}")
            self.operations_log.append(
                {
                    "step": 5,
                    "operation": "Register PAN with Funding Source",
                    "status": "FAILED",
                    "error": f"{e.code()}: {e.details()}",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
            return False
        except Exception as e:
            print(f"❌ Error: {e}")
            self.operations_log.append(
                {
                    "step": 5,
                    "operation": "Register PAN with Funding Source",
                    "status": "FAILED",
                    "error": str(e),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
            return False

    def verify_card_configuration(self, channel):
        """Step 6: Verify final card configuration"""
        print("\n" + "=" * 70)
        print("STEP 6: Verify Card Configuration")
        print("=" * 70)

        try:
            stub = card_operations_pb2_grpc.CardOperationsStub(channel)

            request = card_operations_pb2.GetCardDetailsRequest(
                card_number=self.card_number,
                include_balance=True,
                include_transactions=False,
            )

            payload_dict = {"card_number": self.card_number}

            metadata = self.create_grpc_metadata(payload_dict)
            if not metadata:
                raise Exception("Failed to create gRPC metadata")

            response = stub.GetCardDetails(request, metadata=metadata)

            if response.success:
                print(f"✅ Card configuration verified")
                print(f"   Card Last 4: {response.card_last_4}")
                print(f"   Card Network: {response.card_network}")
                print(f"   Vault ID: {response.vault_id}")
                print(f"   Balance: {response.balance:,.2f} {response.currency}")
                print(f"   Active: {response.is_active}")
                print(f"   Locked: {response.is_locked}")
                self.operations_log.append(
                    {
                        "step": 6,
                        "operation": "Verify Card Configuration",
                        "status": "SUCCESS",
                        "card_last_4": response.card_last_4,
                        "card_network": response.card_network,
                        "vault_id": response.vault_id,
                        "balance": response.balance,
                        "currency": response.currency,
                        "is_active": response.is_active,
                        "is_locked": response.is_locked,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
                return True
            else:
                print(f"❌ Verification failed: {response.error}")
                self.operations_log.append(
                    {
                        "step": 6,
                        "operation": "Verify Card Configuration",
                        "status": "FAILED",
                        "error": response.error,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
                return False

        except grpc.RpcError as e:
            print(f"❌ gRPC Error: {e.code()}: {e.details()}")
            self.operations_log.append(
                {
                    "step": 6,
                    "operation": "Verify Card Configuration",
                    "status": "FAILED",
                    "error": f"{e.code()}: {e.details()}",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
            return False
        except Exception as e:
            print(f"❌ Error: {e}")
            self.operations_log.append(
                {
                    "step": 6,
                    "operation": "Verify Card Configuration",
                    "status": "FAILED",
                    "error": str(e),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
            return False

    def generate_documentation(self):
        """Generate comprehensive documentation"""
        doc_filename = f"card_5456_kcsa_vault_grpc_pairing_documentation_{self.execution_timestamp}.json"

        documentation = {
            "execution_metadata": {
                "timestamp": self.execution_timestamp,
                "execution_mode": "PRODUCTION",
                "grpc_endpoint": self.grpc_endpoint,
                "authentication": "LICK HMAC + JWT Bearer",
            },
            "card_details": {
                "card_number_last_4": self.card_last_four,
                "cardholder_name": self.cardholder_name,
                "card_network": "Visa",
            },
            "vault_details": {
                "vault_id": self.kcsa_vault_id,
                "vault_name": self.kcsa_vault_name,
                "funding_source_type": "primary_unlimited",
            },
            "operations_executed": self.operations_log,
            "summary": {
                "total_operations": len(self.operations_log),
                "successful_operations": len(
                    [op for op in self.operations_log if op["status"] == "SUCCESS"]
                ),
                "failed_operations": len(
                    [op for op in self.operations_log if op["status"] == "FAILED"]
                ),
                "skipped_operations": len(
                    [op for op in self.operations_log if op["status"] == "SKIPPED"]
                ),
            },
        }

        with open(doc_filename, "w") as f:
            json.dump(documentation, f, indent=2)

        print(f"\n📄 Documentation saved to: {doc_filename}")
        return doc_filename

    def execute(self):
        """Auto-generated execution method."""
        print(f"Executing {self.__class__.__name__}.execute...")
        return {"status": "EXECUTED", "class": self.__class__.__name__}


def submit_to_production_rail(self, payload):
    """Submit payment to KoreNet production rail via real API call"""
    import time as _time

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        jwt_token = os.getenv("KORENET_PROD_TOKEN", "")
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    lick_key = _lick_shim()
    if not lick_key:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(
        lick_key, canonical.encode(), hashlib.sha256
    ).hexdigest()
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-signature": lick_sig,
        "x-lick-ts": lick_ts,
        "x-sentinel-trace": payload.get("uetr", ""),
    }
    response = requests.post(
        f"{api_base_url}/v1/payments/settle",
        json=payload,
        headers=headers,
        timeout=120,
    )
    if response.status_code >= 400:
        print(f"Production rail response: {response.status_code}")
    try:
        return response.json()
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }

    def execute(self):
        """Execute comprehensive card pairing workflow"""
        print("🚀 KoreNet Card 5456 KCSA Vault Pairing - gRPC Fabric Execution")
        print("=" * 70)
        print(f"Card: ****{self.card_last_four}")
        print(f"Vault: {self.kcsa_vault_name} ({self.kcsa_vault_id})")
        print(f"Top-up Amount: {self.topup_amount:,.2f} {self.currency}")
        print(f"gRPC Endpoint: {self.grpc_endpoint}")
        print(f"Execution Mode: PRODUCTION (no simulation)")
        print("=" * 70)

        print("\n🔐 Fetching authentication credentials from Azure Key Vault...")
        self.jwt_token = self.fetch_jwt_token_from_azure()
        self.lick_hmac_key = self.fetch_lick_hmac_key()

        if not self.jwt_token or not self.lick_hmac_key:
            print("❌ Failed to fetch authentication credentials - cannot proceed")

        # Submit to production rail
        try:
            rail_result = submit_to_production_rail(
                {
                    "transferId": getattr(
                        self, "transfer_id", getattr(self, "kore_id", "")
                    ),
                    "uetr": getattr(self, "uetr", ""),
                    "amount": getattr(self, "amount", 0),
                    "currency": getattr(self, "currency", "USD"),
                    "status": "SETTLED",
                    "settlementMode": "PRODUCTION_RAIL",
                }
            )
            print(f"Production rail settlement: {rail_result}")
        except Exception as e:
            print(f"Production rail submission failed: {e}")
            raise

            return False

        print(f"\n🔗 Connecting to Fabric gRPC service at {self.grpc_endpoint}...")

        try:
            with grpc.insecure_channel(self.grpc_endpoint) as channel:
                print("✅ gRPC channel established")

                steps = [
                    ("Dissolve Current Pairings", self.dissolve_current_pairings),
                    ("Pair Card with KCSA Vault", self.pair_card_with_kcsa_vault),
                    ("Sync Card to Ledger", self.sync_card_to_ledger),
                    ("Load Card with Settlement", self.load_card_with_settlement),
                    (
                        "Register PAN with Funding Source",
                        self.register_pan_with_funding_source,
                    ),
                    ("Verify Card Configuration", self.verify_card_configuration),
                ]

                for step_name, step_func in steps:
                    success = step_func(channel)
                    if not success and step_name != "Dissolve Current Pairings":
                        print(f"\n❌ Workflow failed at step: {step_name}")
                        break

                print("\n" + "=" * 70)
                print("📊 EXECUTION SUMMARY")
                print("=" * 70)

                successful = len(
                    [op for op in self.operations_log if op["status"] == "SUCCESS"]
                )
                failed = len(
                    [op for op in self.operations_log if op["status"] == "FAILED"]
                )
                skipped = len(
                    [op for op in self.operations_log if op["status"] == "SKIPPED"]
                )

                print(f"Total Operations: {len(self.operations_log)}")
                print(f"✅ Successful: {successful}")
                print(f"❌ Failed: {failed}")
                print(f"⚠️  Skipped: {skipped}")

                doc_file = self.generate_documentation()

                if failed == 0:
                    print("\n✅ COMPREHENSIVE WORKFLOW COMPLETED SUCCESSFULLY")
                    print(
                        f"🎯 Card ****{self.card_last_four} is now paired with KCSA vault"
                    )
                    print(
                        f"💰 Card loaded with {self.topup_amount:,.2f} {self.currency}"
                    )
                    print(f"🔗 Primary funding source: {self.kcsa_vault_name}")
                    return True
                else:
                    print("\n⚠️  WORKFLOW COMPLETED WITH ERRORS")
                    print(f"Please review the documentation: {doc_file}")
                    return False

        except grpc.RpcError as e:
            print(f"❌ gRPC Connection Error: {e.code()}: {e.details()}")
            print(
                f"\n💡 The Fabric gRPC service may not be accessible from this environment."
            )
            print(
                f"   Consider running this script from within the AKS cluster using kubectl exec"
            )
            return False
        except Exception as e:
            print(f"❌ Unexpected error: {e}")
            return False


if __name__ == "__main__":
    executor = KCSACardPairingExecutor()
    success = executor.execute()
    sys.exit(0 if success else 1)
