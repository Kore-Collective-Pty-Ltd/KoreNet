from web3 import Web3

rpc='https://rpc.korenet.cloud'
kore='0x82e01223d51Eb87e16A03E24687EDF0F294da6f1'
executor='0x438372206cE93F3D7A7E7eF9Eb1B635D14B43524'
admin_pk='0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80'

w3=Web3(Web3.HTTPProvider(rpc))
admin=w3.eth.account.from_key(admin_pk)
abi=[
 {"inputs":[],"name":"MINTER_ROLE","outputs":[{"type":"bytes32"}],"stateMutability":"view","type":"function"},
 {"inputs":[{"type":"bytes32"},{"type":"address"}],"name":"hasRole","outputs":[{"type":"bool"}],"stateMutability":"view","type":"function"},
 {"inputs":[{"type":"bytes32"}],"name":"getRoleAdmin","outputs":[{"type":"bytes32"}],"stateMutability":"view","type":"function"},
 {"inputs":[{"type":"bytes32"},{"type":"address"}],"name":"grantRole","outputs":[],"stateMutability":"nonpayable","type":"function"}
]
c=w3.eth.contract(address=Web3.to_checksum_address(kore), abi=abi)
minter=c.functions.MINTER_ROLE().call()
admin_role=c.functions.getRoleAdmin(minter).call()
print('admin_addr', admin.address)
print('minter_role', minter.hex())
print('admin_role', admin_role.hex())
print('admin_has_admin_role', c.functions.hasRole(admin_role, admin.address).call())
print('executor_has_minter_role_before', c.functions.hasRole(minter, Web3.to_checksum_address(executor)).call())

if not c.functions.hasRole(minter, Web3.to_checksum_address(executor)).call():
    if not c.functions.hasRole(admin_role, admin.address).call():
        print('cannot_grant: admin key lacks admin role')
    else:
        nonce=w3.eth.get_transaction_count(admin.address)
        tx=c.functions.grantRole(minter, Web3.to_checksum_address(executor)).build_transaction({
            'from': admin.address,
            'nonce': nonce,
            'chainId': w3.eth.chain_id,
            'gas': 200000,
            'gasPrice': w3.eth.gas_price,
        })
        signed=w3.eth.account.sign_transaction(tx, admin_pk)
        txh=w3.eth.send_raw_transaction(signed.raw_transaction)
        rcpt=w3.eth.wait_for_transaction_receipt(txh, timeout=180)
        print('grant_tx_hash', txh.hex())
        print('grant_status', rcpt.status)

print('executor_has_minter_role_after', c.functions.hasRole(minter, Web3.to_checksum_address(executor)).call())
