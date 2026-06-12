from web3 import Web3

rpc='https://rpc.korenet.cloud'
from_pk='0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80'
to_addr='0x438372206cE93F3D7A7E7eF9Eb1B635D14B43524'
amount_eth=5

w3=Web3(Web3.HTTPProvider(rpc))
acct=w3.eth.account.from_key(from_pk)
nonce=w3.eth.get_transaction_count(acct.address)
gas_price=w3.eth.gas_price
tx={
  'from': acct.address,
  'to': Web3.to_checksum_address(to_addr),
  'value': w3.to_wei(amount_eth,'ether'),
  'gas': 21000,
  'gasPrice': gas_price,
  'nonce': nonce,
  'chainId': w3.eth.chain_id,
}
signed=w3.eth.account.sign_transaction(tx, from_pk)
tx_hash=w3.eth.send_raw_transaction(signed.raw_transaction)
receipt=w3.eth.wait_for_transaction_receipt(tx_hash, timeout=180)
print('faucet_tx_hash', tx_hash.hex())
print('status', receipt.status)
print('gas_used', receipt.gasUsed)
print('to_balance_wei', w3.eth.get_balance(Web3.to_checksum_address(to_addr)))
