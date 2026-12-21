"""Verify the Ethereum-mainnet estate on Etherscan via API v2.

Requires ETHERSCAN_API_KEY env var (Etherscan account -> API Keys).
Uses the same stdJsonInput proven against Sourcify (exact bytecode match).

Run:  set ETHERSCAN_API_KEY=... && python verify_etherscan.py
"""
import json, os, sys, time, glob, urllib.request, urllib.parse, urllib.error
sys.path.insert(0, os.path.dirname(__file__))
from verify_all import CONTRACTS, BI_INPUTS, resolve

API = 'https://api.etherscan.io/v2/api'
KEY = os.environ.get('ETHERSCAN_API_KEY', '')
if not KEY:
    sys.exit('ETHERSCAN_API_KEY env var required')

constructed_cache = {}

def api_post(params, data):
    params = dict(params); params['apikey'] = KEY
    url = API + '?' + urllib.parse.urlencode(params)
    r = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode(),
                               headers={'Content-Type': 'application/x-www-form-urlencoded'})
    return json.loads(urllib.request.urlopen(r, timeout=60).read())

def api_get(params):
    params = dict(params); params['apikey'] = KEY
    url = API + '?' + urllib.parse.urlencode(params)
    return json.loads(urllib.request.urlopen(url, timeout=60).read())

def verified_source(addr):
    for _ in range(4):
        st = api_get({'chainid': '1', 'module': 'contract', 'action': 'getsourcecode', 'address': addr})
        if isinstance(st.get('result'), list):
            return st['result']
        time.sleep(2)  # rate limit / transient
    return st.get('result') if isinstance(st.get('result'), list) else []

results = {}
for label, cname, spath, addr, tx in CONTRACTS:
    try:
        # already verified on etherscan?
        src = verified_source(addr)
        if src and src[0].get('SourceCode'):
            results[label] = {'status': 'already_verified', 'name': src[0].get('ContractName')}
            print(label, 'ALREADY VERIFIED', flush=True)
            continue

        key = (spath, cname)
        if key in BI_INPUTS:
            inp, solc_long = BI_INPUTS[key]
        else:
            if spath not in constructed_cache:
                sources = {}
                resolve(spath, sources)
                constructed_cache[spath] = {'language': 'Solidity', 'sources': sources,
                    'settings': {'optimizer': {'enabled': True, 'runs': 200}, 'viaIR': True,
                                 'evmVersion': 'london', 'outputSelection': {'*': {'*': ['*']}}}}
            inp = constructed_cache[spath]
            solc_long = 'v0.8.24+commit.e11b9ed9'

        time.sleep(1.2)  # free-tier ~3 calls/sec
        res = api_post({'chainid': '1', 'module': 'contract', 'action': 'verifysourcecode',
                        'codeformat': 'solidity-standard-json-input'},
                       {'contractaddress': addr, 'sourceCode': json.dumps(inp),
                        'contractname': f'{spath}:{cname}',
                        'compilerversion': solc_long if solc_long.startswith('v') else 'v' + solc_long})
        guid = (res.get('result') or '') if res.get('status') == '1' else None
        print(label, 'submit ->', res.get('status'), res.get('result', '')[:100], flush=True)
        if not guid:
            results[label] = {'address': addr, 'status': 'submit_failed', 'response': res}
            continue

        verdict = 'pending'
        for _ in range(30):
            time.sleep(5)
            chk = api_get({'chainid': '1', 'module': 'contract', 'action': 'checkverifystatus', 'guid': guid})
            msg = chk.get('result', '')
            if 'Pending' not in msg:
                verdict = msg
                break
        results[label] = {'address': addr, 'guid': guid, 'status': 'done', 'verdict': verdict}
        print(label, '->', verdict, flush=True)
    except Exception as e:
        results[label] = {'address': addr, 'status': 'error', 'error': str(e)[:300]}
        print(label, 'ERROR', str(e)[:200], flush=True)

out = 'evidence/ethereum-estate/etherscan-verification.json'
json.dump({'generatedAt': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
           'chainId': 1, 'verifier': 'etherscan', 'results': results},
          open(out, 'w'), indent=2)
print('wrote', out)
