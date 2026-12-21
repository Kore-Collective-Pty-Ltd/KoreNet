from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware
import time

w3 = Web3(Web3.HTTPProvider('http://localhost:18545'))
w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)

signer_key = '0xcf5659f220c535092cf2bcbe96e560068b6e275e84f253ed220fa364cd370699'
signer = w3.eth.account.from_key(signer_key)
print(f'Signer: {signer.address}')

deployer = '0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266'

# Send 10000 ETH to deployer
nonce = w3.eth.get_transaction_count(signer.address)
tx = {
    'nonce': nonce,
    'to': deployer,
    'value': w3.to_wei(10000, 'ether'),
    'gas': 21000,
    'gasPrice': w3.to_wei('1', 'gwei'),
    'chainId': 7777,
}
signed = signer.sign_transaction(tx)
txhash = w3.eth.send_raw_transaction(signed.raw_transaction)
print(f'TX sent: {txhash.hex()}')

# Wait for receipt
for i in range(30):
    time.sleep(1)
    try:
        receipt = w3.eth.get_transaction_receipt(txhash)
        if receipt:
            print(f'Confirmed block: {receipt.blockNumber}, status: {receipt.status}')
            bal = w3.eth.get_balance(deployer)
            eth_bal = w3.from_wei(bal, 'ether')
            print(f'Deployer balance: {eth_bal} ETH')
            break
    except Exception as e:
        pass
else:
    print('Timed out waiting for confirmation')
