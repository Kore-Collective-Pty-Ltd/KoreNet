import base64
import json
import os
import time
import urllib.request

from eth_account import Account
from eth_account.signers.local import LocalAccount
from eth_utils import keccak, to_checksum_address

RPC = "http://korechain-rpc.korechain-mainnet.svc.cluster.local:8545"
CHAIN_ID = 7777
acct: LocalAccount = Account.from_key(os.environ["KORECHAIN_DEPLOYER_KEY"])
print("deployer:", acct.address)


def rpc(method, params):
    req = urllib.request.Request(
        RPC,
        data=json.dumps(
            {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
        ).encode(),
        headers={"Content-Type": "application/json"},
    )
    return json.loads(urllib.request.urlopen(req, timeout=60).read()).get("result")


def enc_uint(v):
    return v.to_bytes(32, "big")


def enc_addr(a):
    return bytes(12) + bytes.fromhex(a.lower().replace("0x", ""))


def enc_str(s):
    b = s.encode()
    pad = (32 - len(b) % 32) % 32
    return enc_uint(len(b)) + b + bytes(pad)


art = json.loads(base64.b64decode(open("/tmp/korestable_b64.txt").read()).decode())
bytecode = bytes.fromhex(art["bytecode"].replace("0x", ""))

NAME, SYM, DEC, INIT, MAXS = (
    "KoreRand",
    "KZAR",
    6,
    4_000_000 * 10**6,
    1_000_000_000_000 * 10**6,
)
head = enc_uint(0xA0) + enc_uint(0xE0) + enc_uint(DEC) + enc_uint(INIT) + enc_uint(MAXS)
data = bytecode + head + enc_str(NAME) + enc_str(SYM)

nonce = int(rpc("eth_getTransactionCount", [acct.address, "pending"]), 16)
gas_price = int(rpc("eth_gasPrice", []), 16)
tx = {
    "chainId": CHAIN_ID,
    "nonce": nonce,
    "gas": 4_000_000,
    "gasPrice": gas_price,
    "to": b"",
    "value": 0,
    "data": data,
}
signed = acct.sign_transaction(tx)
txh = rpc("eth_sendRawTransaction", ["0x" + signed.raw_transaction.hex()])
print("deploy tx:", txh)
for _ in range(30):
    r = rpc("eth_getTransactionReceipt", [txh])
    if r:
        break
    time.sleep(2)
ca = r["contractAddress"]
print(
    "KZAR deployed at:", ca, "block:", int(r["blockNumber"], 16), "status:", r["status"]
)

escrow = "0x1184De2FC325813e2DeeE1Cf0FEb5B403Ea467aa"
sel = keccak(text="transfer(address,uint256)")[:4]
calldata = sel + enc_addr(escrow) + enc_uint(4_000_000 * 10**6)
nonce += 1
tx2 = {
    "chainId": CHAIN_ID,
    "nonce": nonce,
    "gas": 200_000,
    "gasPrice": gas_price,
    "to": to_checksum_address(ca),
    "value": 0,
    "data": calldata,
}
s2 = acct.sign_transaction(tx2)
txh2 = rpc("eth_sendRawTransaction", ["0x" + s2.raw_transaction.hex()])
print("escrow transfer tx:", txh2)
for _ in range(30):
    r2 = rpc("eth_getTransactionReceipt", [txh2])
    if r2:
        break
    time.sleep(2)
print("transfer block:", int(r2["blockNumber"], 16), "status:", r2["status"])


def call(to, data_):
    res = rpc(
        "eth_call",
        [{"to": to_checksum_address(to), "data": "0x" + data_.hex()}, "latest"],
    )
    return int(res, 16) if res and res != "0x" else 0


bal_sel = keccak(text="balanceOf(address)")[:4]
print("escrow KZAR balance:", call(ca, bal_sel + enc_addr(escrow)) / 10**6)
print("deployer KZAR balance:", call(ca, bal_sel + enc_addr(acct.address)) / 10**6)
json.dump(
    {
        "kzar_contract": ca,
        "deploy_tx": txh,
        "escrow_transfer_tx": txh2,
        "escrow_balance": 4_000_000,
    },
    open("/tmp/kzar_result.json", "w"),
    indent=2,
)
