import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from _resolve_eth_private_key import normalize_private_key

from eth_account import Account
from web3 import Web3

KKUSD = "0x144319b2c2c150DC1702086ec591c171Bcd487bB"
ABI = [
    {
        "constant": True,
        "inputs": [{"name": "_owner", "type": "address"}],
        "name": "balanceOf",
        "outputs": [{"name": "balance", "type": "uint256"}],
        "type": "function",
    }
]

w3 = Web3(Web3.HTTPProvider(f"https://mainnet.infura.io/v3/{os.environ['INFURA_API_KEY']}"))
token = w3.eth.contract(address=Web3.to_checksum_address(KKUSD), abi=ABI)

for label, env in [("ETH-PK", "K1"), ("HOT-WALLET", "K2")]:
    pk = normalize_private_key(os.environ.get(env, ""))
    try:
        acct = Account.from_key(pk)
        bal = token.functions.balanceOf(acct.address).call()
        eth = w3.eth.get_balance(acct.address)
        print(f"{label}: addr={acct.address} kKUSD={bal/1e6:,.2f} ETH={eth/1e18:.6f}")
    except Exception as exc:
        print(f"{label}: FAIL {type(exc).__name__}: {exc}")
