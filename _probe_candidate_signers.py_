import base64, json, subprocess
from web3 import Web3

CANDIDATES = [
    ('default','smartcontract-secrets','PRIVATE_KEY'),
    ('default','korenet-secrets','ETHEREUM_PRIVATE_KEY'),
    ('korenet','korenet-secrets','ETHEREUM_PRIVATE_KEY'),
    ('korenet','koreconfigsa','ETHEREUM_PRIVATE_KEY'),
    ('korenetprod','koreconfigsa','ETHEREUM_PRIVATE_KEY'),
    ('korenetprod','korechain-besu-keys','deployer.key'),
    ('korenetprod','korechain-besu-keys','signer.key'),
    ('korenet','korechain-besu-keys','deployer.key'),
    ('korenet','korechain-besu-keys','signer.key'),
]

w3 = Web3(Web3.HTTPProvider('https://rpc.korenet.cloud'))
print('connected', w3.is_connected(), 'chainId', w3.eth.chain_id if w3.is_connected() else 'n/a')
seen = set()
for ns,name,key in CANDIDATES:
    try:
        jp = '{.data.' + key.replace('.', '\\.') + '}'
        out = subprocess.check_output(['kubectl','get','secret',name,'-n',ns,'-o',f'jsonpath={jp}'], stderr=subprocess.DEVNULL).decode().strip()
        if not out:
            print(f'[{ns}/{name}:{key}] missing')
            continue
        raw = base64.b64decode(out)
        val = raw.decode(errors='ignore').strip().strip('"').strip("'")
        if val.startswith('0x'):
            pk = val
        elif all(c in '0123456789abcdefABCDEF' for c in val) and len(val) >= 64:
            pk = '0x'+val[:64]
        else:
            print(f'[{ns}/{name}:{key}] unparsable')
            continue
        try:
            acct = w3.eth.account.from_key(pk)
        except Exception:
            print(f'[{ns}/{name}:{key}] invalid_key_material')
            continue
        addr = acct.address
        if addr in seen:
            print(f'[{ns}/{name}:{key}] {addr} (duplicate)')
            continue
        seen.add(addr)
        bal = w3.eth.get_balance(addr)
        print(f'[{ns}/{name}:{key}] {addr} balance_wei={bal}')
    except subprocess.CalledProcessError:
        print(f'[{ns}/{name}:{key}] secret_or_key_not_found')
