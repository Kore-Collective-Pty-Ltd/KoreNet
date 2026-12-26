"""
Check balances and roles on MonetaryLayerV2.
"""

from eth_account import Account
from web3 import Web3

RPC_URL = "http://127.0.0.1:18545"
MONETARY_V2_ADDRESS = "0x95401dc811bb5740090279Ba06cfA8fcF6113778"

ADMIN_ADDRESS = "0x794968DF4c9a9C13088D24A39F3b7050E62000f7"
DEPLOYER_PRIVKEY = "<redacted:rotate>"
SERVICE_PRIVKEY = "<redacted:rotate>"

w3 = Web3(Web3.HTTPProvider(RPC_URL))
assert w3.is_connected(), "Not connected"
print(f"[INFO] chainId={w3.eth.chain_id}")

deployer_acct = Account.from_key(DEPLOYER_PRIVKEY)
service_acct = Account.from_key(SERVICE_PRIVKEY)

print(f"Deployer: {deployer_acct.address}")
print(f"Service:  {service_acct.address}")
print(f"Admin:    {ADMIN_ADDRESS}")

print(
    f"\nDeployer ETH: {w3.from_wei(w3.eth.get_balance(deployer_acct.address), 'ether')}"
)
print(f"Admin    ETH: {w3.from_wei(w3.eth.get_balance(ADMIN_ADDRESS), 'ether')}")
print(f"Service  ETH: {w3.from_wei(w3.eth.get_balance(service_acct.address), 'ether')}")

ABI = [
    {
        "inputs": [
            {"internalType": "bytes32", "name": "role", "type": "bytes32"},
            {"internalType": "address", "name": "account", "type": "address"},
        ],
        "name": "hasRole",
        "outputs": [{"internalType": "bool", "name": "", "type": "bool"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [{"internalType": "bytes32", "name": "role", "type": "bytes32"}],
        "name": "getRoleAdmin",
        "outputs": [{"internalType": "bytes32", "name": "", "type": "bytes32"}],
        "stateMutability": "view",
        "type": "function",
    },
]
contract = w3.eth.contract(
    address=Web3.to_checksum_address(MONETARY_V2_ADDRESS), abi=ABI
)

DEFAULT_ADMIN = b"\x00" * 32
OPERATOR_ROLE = w3.keccak(text="OPERATOR_ROLE")
CONTROLLER_ROLE = w3.keccak(text="CONTROLLER_ROLE")

for label, addr in [
    ("Deployer", deployer_acct.address),
    ("Admin", ADMIN_ADDRESS),
    ("Service", service_acct.address),
]:
    print(f"\n{label} ({addr}):")
    print(
        f"  DEFAULT_ADMIN_ROLE:  {contract.functions.hasRole(DEFAULT_ADMIN, Web3.to_checksum_address(addr)).call()}"
    )
    print(
        f"  OPERATOR_ROLE:       {contract.functions.hasRole(OPERATOR_ROLE, Web3.to_checksum_address(addr)).call()}"
    )
    print(
        f"  CONTROLLER_ROLE:     {contract.functions.hasRole(CONTROLLER_ROLE, Web3.to_checksum_address(addr)).call()}"
    )
