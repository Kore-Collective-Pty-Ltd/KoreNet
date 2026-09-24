from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

w3 = Web3(Web3.HTTPProvider("http://localhost:18545"))
w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)

signer_key = "0xcf5659f220c535092cf2bcbe96e560068b6e275e84f253ed220fa364cd370699"
signer = w3.eth.account.from_key(signer_key)
to_addr = w3.to_checksum_address("0x189e68461cde198755291c35933a2191ac7915d0")

print(f"Signer: {signer.address}")
bal = w3.from_wei(w3.eth.get_balance(signer.address), "ether")
print(f"Signer balance: {bal} ETH")

nonce = w3.eth.get_transaction_count(signer.address)
tx = {
    "nonce": nonce,
    "to": to_addr,
    "value": w3.to_wei(10000, "ether"),
    "gas": 21000,
    "gasPrice": w3.to_wei("1", "gwei"),
    "chainId": 7777,
}
signed = signer.sign_transaction(tx)
txhash = w3.eth.send_raw_transaction(signed.raw_transaction)
print(f"TX sent: {txhash.hex()}")

receipt = w3.eth.wait_for_transaction_receipt(txhash, timeout=60)
status = "SUCCESS" if receipt.status == 1 else "FAILED"
print(f"Status: {status} (block {receipt.blockNumber})")

new_bal = w3.from_wei(w3.eth.get_balance(to_addr), "ether")
print(f"Recipient {to_addr} balance: {new_bal} ETH")
