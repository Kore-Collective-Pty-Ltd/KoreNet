from web3 import Web3

rpc='https://rpc.korenet.cloud'
user='0x438372206cE93F3D7A7E7eF9Eb1B635D14B43524'
admin='0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266'
TOKENS=[
('KORE','0x82e01223d51Eb87e16A03E24687EDF0F294da6f1'),
('KBOND','0x809d550fca64d94Bd9F66E60752A544199cfAC3D'),
('KSOV','0xc351628EB244ec633d5f21fBD6621e1a683B1181'),
]
w3=Web3(Web3.HTTPProvider(rpc))
abi=[
 {"inputs":[],"name":"owner","outputs":[{"type":"address"}],"stateMutability":"view","type":"function"},
 {"inputs":[{"type":"address"},{"type":"uint256"}],"name":"mint","outputs":[],"stateMutability":"nonpayable","type":"function"},
]
for s,a in TOKENS:
    c=w3.eth.contract(address=Web3.to_checksum_address(a),abi=abi)
    try:
        o=c.functions.owner().call()
    except Exception as e:
        o=f'ERR:{e}'
    print(f'[{s}] owner={o}')
    for label,frm in [('user',user),('admin',admin)]:
        try:
            g=c.functions.mint(Web3.to_checksum_address(user),1).estimate_gas({'from':Web3.to_checksum_address(frm)})
            print(f'  mint_estimate_{label}=OK gas={g}')
        except Exception as e:
            print(f'  mint_estimate_{label}=ERR:{str(e)[:160]}')
