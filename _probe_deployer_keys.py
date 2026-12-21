import base64, subprocess
from web3 import Web3

candidates = [
  ('default','korenet-secrets',['korechain-deployer-key','KORECHAIN_DEPLOYER_KEY','korechain-signer-key','KORECHAIN_SIGNER_KEY','ETHEREUM_PRIVATE_KEY']),
  ('default','kore-secrets',['korechain-deployer-key','KORECHAIN_DEPLOYER_KEY','korechain-signer-key','KORECHAIN_SIGNER_KEY']),
  ('korenet','korenet-secrets',['korechain-deployer-key','KORECHAIN_DEPLOYER_KEY','korechain-signer-key','KORECHAIN_SIGNER_KEY','ETHEREUM_PRIVATE_KEY']),
  ('korenetprod','korenet-secrets',['korechain-deployer-key','KORECHAIN_DEPLOYER_KEY','korechain-signer-key','KORECHAIN_SIGNER_KEY','ETHEREUM_PRIVATE_KEY']),
  ('korenetprod','korechain-besu-keys',['deployer.key','signer.key']),
  ('korenet','korechain-besu-keys',['deployer.key','signer.key']),
]

w3 = Web3(Web3.HTTPProvider('https://rpc.korenet.cloud'))
print('connected', w3.is_connected(), 'chainId', w3.eth.chain_id if w3.is_connected() else 'n/a')
seen = set()
for ns,name,keys in candidates:
  for key in keys:
    try:
      jp = '{.data.' + key.replace('.', '\\.') + '}'
      out = subprocess.check_output(['kubectl','get','secret',name,'-n',ns,'-o',f'jsonpath={jp}'], stderr=subprocess.DEVNULL).decode().strip()
      if not out:
        continue
      raw = base64.b64decode(out)
      val = raw.decode(errors='ignore').strip().strip('"').strip("'")
      if val.startswith('0x'):
        pk = val
      elif all(c in '0123456789abcdefABCDEF' for c in val) and len(val) >= 64:
        pk = '0x' + val[:64]
      else:
        continue
      try:
        addr = w3.eth.account.from_key(pk).address
      except Exception:
        continue
      if addr in seen:
        continue
      seen.add(addr)
      bal = w3.eth.get_balance(addr)
      print(f'[{ns}/{name}:{key}] {addr} balance_wei={bal}')
    except Exception:
      pass
