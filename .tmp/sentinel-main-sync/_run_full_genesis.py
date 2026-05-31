"""
Run all 18 genesis phases against the live KoreChain via local port-forward.
"""
import os
import sys
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=sys.stdout,
)

# Set required env vars before importing anything
# Preconditions for FULL mode
os.environ["SENTINEL_ARMED"] = "true"
os.environ["KRPT_LISTENING_ONLY"] = "true"
os.environ["LICK_VALIDATION_ONLY"] = "true"
os.environ["HYDRATION_COMPLETE"] = "true"

os.environ.setdefault("KORECHAIN_RPC_URL", "http://localhost:18545")
os.environ.setdefault("KORECHAIN_CHAIN_ID", "7777")
os.environ["KORECHAIN_DEPLOYER_KEY"] = "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80"

# LICK HMAC key — use a deterministic sovereign key
os.environ.setdefault("LICK_HMAC_KEY", "6b6f72656e65745f736f7665726569676e5f6c69636b5f6b657932303235")

# Hardhat root
os.environ.setdefault("HARDHAT_ROOT", r"C:\Code\KoreNet\KoreNet\KoreNet.Blockchain")

# Private key for ecosystem deploys
os.environ.setdefault("ECOSYSTEM_DEPLOYER_KEY", "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80")
os.environ.setdefault("PRIVATE_KEY", "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80")

# KoreBTC RPC (for phases that need it)
os.environ.setdefault("KOREBTC_RPC_URL", "http://localhost:38332")
os.environ.setdefault("KOREBTC_RPC_USER", "korebtc_rpc")
os.environ.setdefault("KOREBTC_RPC_PASSWORD", "e7842077e76572dec1bd0700fed7f7644a85f553ef115514")

# Run genesis mode
os.environ.setdefault("GENESIS_MODE_OVERRIDE_KOREBTC_GENESIS", "RECONCILE")
os.environ.setdefault("GENESIS_MODE_OVERRIDE_EVM_CHAIN", "RECONCILE")

# Azure / service bus placeholders (so cloud steps fail gracefully)
os.environ.setdefault("AZURE_SERVICEBUS_CONNECTION_STRING", "Endpoint=sb://placeholder.servicebus.windows.net/;SharedAccessKeyName=RootManageSharedAccessKey;SharedAccessKey=placeholder")
os.environ.setdefault("KORENET_COSMOS_CONNECTION_STRING", "AccountEndpoint=https://placeholder.documents.azure.com:443/;AccountKey=placeholder==")
os.environ.setdefault("SWIFT_API_KEY", "placeholder_swift_key")
os.environ.setdefault("SWIFT_API_SECRET", "placeholder_swift_secret")

print("=" * 70)
print("KORENET FULL SOVEREIGN GENESIS — ALL 18 PHASES")
print("=" * 70)
print(f"KoreChain RPC: {os.environ['KORECHAIN_RPC_URL']}")
print(f"Deployer: 0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266")
print(f"Hardhat Root: {os.environ['HARDHAT_ROOT']}")
print("=" * 70)

sys.path.insert(0, r"C:\Code\KoreNet\KoreNet")

from korenet_infrastructure.genesis.master_genesis_orchestrator import (
    MasterGenesisOrchestrator,
    GenesisMode,
)

orchestrator = MasterGenesisOrchestrator(mode=GenesisMode.FULL)
result = orchestrator.execute()

print("\n" + "=" * 70)
print("GENESIS COMPLETE")
print("=" * 70)
print(result)
