"""
Grant OPERATOR_ROLE on MonetaryLayerV2 to the korechain-api service wallet.

The korechain-api loads ETHEREUM-PRIVATE-KEY from Azure Key Vault at runtime.
Admin: KoreSafe wallet 0x794968DF4c9a9C13088D24A39F3b7050E62000f7
MonetaryLayerV2: 0x95401dc811bb5740090279Ba06cfA8fcF6113778
KoreChain RPC: http://127.0.0.1:18545 (port-forward active)
gasPrice: 7 (NEVER 0)

NOTE: Admin wallet holds DEFAULT_ADMIN_ROLE but starts with 0 ETH.
      Deployer wallet (deployer.key from korechain-besu-keys) has ~100M ETH.
      Step 1: Fund admin with 0.01 ETH from deployer.
      Step 2: Admin calls grantRole(OPERATOR_ROLE, service_wallet).
"""

from web3 import Web3
from eth_account import Account

# ── Config ──────────────────────────────────────────────────────────────────

RPC_URL             = "http://127.0.0.1:18545"
ADMIN_PRIVATE_KEY   = "0x69c7c7de58844b757a1176a78211f2e7db0e9f292fe5a08449884cda19c6eaf9"
ADMIN_ADDRESS       = "0x794968DF4c9a9C13088D24A39F3b7050E62000f7"
MONETARY_V2_ADDRESS = "0x95401dc811bb5740090279Ba06cfA8fcF6113778"
GAS_PRICE_WEI       = 7          # KoreChain min-gas-price = 7 wei
CHAIN_ID            = 7777

# Deployer wallet — has 100M ETH on KoreChain (deployer.key from korechain-besu-keys secret)
DEPLOYER_PRIVATE_KEY = "0x88838e233612f0f84aa35d210f25c4691ce09d92d622931e0a13d1d6461edd05"

# korechain-api service wallet private key (from ETHEREUM-PRIVATE-KEY in AKV)
SERVICE_PRIVATE_KEY = "0x8f1f9a3f094eb1960c15cc3c981f3764b17661ec8472972cf0ab389349ff46ef"

# ── Derive service wallet address ────────────────────────────────────────────

service_acct = Account.from_key(SERVICE_PRIVATE_KEY)
SERVICE_ADDRESS = service_acct.address
print(f"[INFO] korechain-api service wallet address: {SERVICE_ADDRESS}")

# ── Connect ───────────────────────────────────────────────────────────────────

w3 = Web3(Web3.HTTPProvider(RPC_URL))
if not w3.is_connected():
    raise RuntimeError(f"Cannot connect to KoreChain at {RPC_URL}")
print(f"[INFO] Connected to KoreChain — chainId={w3.eth.chain_id}")

# ── MinimalABI for AccessControl.grantRole / hasRole ────────────────────────

ABI = [
    {
        "inputs": [
            {"internalType": "bytes32", "name": "role",    "type": "bytes32"},
            {"internalType": "address", "name": "account", "type": "address"},
        ],
        "name": "grantRole",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function",
    },
    {
        "inputs": [
            {"internalType": "bytes32", "name": "role",    "type": "bytes32"},
            {"internalType": "address", "name": "account", "type": "address"},
        ],
        "name": "hasRole",
        "outputs": [{"internalType": "bool", "name": "", "type": "bool"}],
        "stateMutability": "view",
        "type": "function",
    },
]

contract = w3.eth.contract(
    address=Web3.to_checksum_address(MONETARY_V2_ADDRESS),
    abi=ABI,
)

# OPERATOR_ROLE = keccak256("OPERATOR_ROLE")
OPERATOR_ROLE = w3.keccak(text="OPERATOR_ROLE")
print(f"[INFO] OPERATOR_ROLE bytes32: 0x{OPERATOR_ROLE.hex()}")

# ── Accounts ──────────────────────────────────────────────────────────────────

admin_acct    = Account.from_key(ADMIN_PRIVATE_KEY)
deployer_acct = Account.from_key(DEPLOYER_PRIVATE_KEY)

assert admin_acct.address.lower() == ADMIN_ADDRESS.lower(), \
    f"Admin key mismatch: expected {ADMIN_ADDRESS}, got {admin_acct.address}"

print(f"[INFO] Admin wallet:    {admin_acct.address}")
print(f"[INFO] Deployer wallet: {deployer_acct.address}")

# ── Step 1: Fund admin wallet if needed ──────────────────────────────────────

MIN_ETH_WEI    = w3.to_wei(0.001, "ether")   # 0.001 ETH floor — plenty for gas
FUND_AMOUNT    = w3.to_wei(0.01,  "ether")    # send 0.01 ETH from deployer

admin_balance = w3.eth.get_balance(admin_acct.address)
print(f"[INFO] Admin balance: {w3.from_wei(admin_balance, 'ether')} ETH")

if admin_balance < MIN_ETH_WEI:
    print(f"[INFO] Admin needs ETH — funding {w3.from_wei(FUND_AMOUNT, 'ether')} ETH from deployer …")
    fund_nonce = w3.eth.get_transaction_count(deployer_acct.address)
    fund_tx = {
        "to":       admin_acct.address,
        "value":    FUND_AMOUNT,
        "gas":      21_000,
        "gasPrice": GAS_PRICE_WEI,
        "nonce":    fund_nonce,
        "chainId":  CHAIN_ID,
    }
    signed_fund = w3.eth.account.sign_transaction(fund_tx, private_key=DEPLOYER_PRIVATE_KEY)
    fund_hash   = w3.eth.send_raw_transaction(signed_fund.raw_transaction)
    fund_receipt = w3.eth.wait_for_transaction_receipt(fund_hash, timeout=60)
    if fund_receipt.status != 1:
        raise RuntimeError(f"Funding tx FAILED — receipt: {fund_receipt}")
    new_balance = w3.eth.get_balance(admin_acct.address)
    print(f"[OK] Admin funded — new balance: {w3.from_wei(new_balance, 'ether')} ETH (block {fund_receipt.blockNumber})")
else:
    print(f"[INFO] Admin has sufficient ETH — no funding needed")

# ── Check existing state ──────────────────────────────────────────────────────

already = contract.functions.hasRole(OPERATOR_ROLE, Web3.to_checksum_address(SERVICE_ADDRESS)).call()
print(f"[INFO] Service wallet {SERVICE_ADDRESS} already has OPERATOR_ROLE: {already}")

if already:
    print("[OK] OPERATOR_ROLE already granted — nothing to do.")
else:
    # ── Build and send grantRole tx ───────────────────────────────────────────
    nonce = w3.eth.get_transaction_count(admin_acct.address)
    tx = contract.functions.grantRole(
        OPERATOR_ROLE,
        Web3.to_checksum_address(SERVICE_ADDRESS),
    ).build_transaction({
        "chainId":  CHAIN_ID,
        "gas":      100_000,
        "gasPrice": GAS_PRICE_WEI,
        "nonce":    nonce,
    })

    signed = w3.eth.account.sign_transaction(tx, private_key=ADMIN_PRIVATE_KEY)
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    print(f"[TX] grantRole tx sent: 0x{tx_hash.hex()}")

    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=60)
    if receipt.status != 1:
        raise RuntimeError(f"grantRole tx FAILED — receipt: {receipt}")
    print(f"[OK] grantRole confirmed in block {receipt.blockNumber}")

    # ── Verify ────────────────────────────────────────────────────────────────
    confirmed = contract.functions.hasRole(OPERATOR_ROLE, Web3.to_checksum_address(SERVICE_ADDRESS)).call()
    if not confirmed:
        raise RuntimeError("hasRole returned False after grantRole — FATAL")
    print(f"[VERIFIED] {SERVICE_ADDRESS} now has OPERATOR_ROLE on MonetaryLayerV2 ✓")

print("\n[DONE] OPERATOR_ROLE grant complete.")
