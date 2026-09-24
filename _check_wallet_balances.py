import os
from eth_account import Account
from web3 import Web3

infura = os.environ.get("INFURA", "")
w3 = Web3(Web3.HTTPProvider(f"https://mainnet.infura.io/v3/{infura}"))
usdt_addr = "0xdAC17F958D2ee523a2206206994597C13D831ec7"

for name, pk in [("ETHEREUM-PRIVATE-KEY", os.environ.get("K1", "")), ("KORENET-HOT-WALLET-KEY", os.environ.get("K2", ""))]:
    if not pk or len(pk) < 20:
        print(f"{name}: EMPTY")
        continue
    try:
        acct = Account.from_key(pk)
        addr = acct.address
        eth_bal = w3.eth.get_balance(addr) / 10**18
        data = "0x70a08231" + addr[2:].lower().zfill(64)
        result = w3.eth.call({"to": usdt_addr, "data": data})
        usdt_bal = int(result.hex(), 16) / 1e6
        print(f"{name}:")
        print(f"  Address: {addr}")
        print(f"  ETH:  {eth_bal:.6f}")
        print(f"  USDT: {usdt_bal:,.2f}")
    except Exception as e:
        print(f"{name}: ERROR - {e}")
