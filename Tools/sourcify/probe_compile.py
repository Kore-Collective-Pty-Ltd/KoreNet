import json, re, os, subprocess, itertools, sys

ROOT = r'C:/Code/KoreNetFinal/KoreNet/KoreNet.Blockchain'
SOLC = r'C:/Users/BryanMaiden/AppData/Local/hardhat-nodejs/Cache/compilers-v2/windows-amd64/solc-windows-amd64-v0.8.24+commit.e11b9ed9.exe'
os.chdir(ROOT)

def read_source(key):
    path = key
    if key.startswith('@openzeppelin'):
        path = 'node_modules/' + key
    return open(path, encoding='utf-8').read()

def resolve(key, sources):
    if key in sources:
        return
    code = read_source(key)
    sources[key] = {'content': code}
    base = os.path.dirname(key)
    for m in re.finditer(r'import\s+(?:[^\'"]*?from\s+)?["\']([^"\']+)["\']', code):
        imp = m.group(1)
        if imp.startswith('.'):
            p = os.path.normpath(os.path.join(base, imp)).replace(os.sep, '/')
        else:
            p = imp
        resolve(p, sources)

target_contract = sys.argv[1] if len(sys.argv) > 1 else 'contracts_v2/AFRIToken.sol'
target_name = sys.argv[2] if len(sys.argv) > 2 else 'AFRIToken'
artifact_path = sys.argv[3] if len(sys.argv) > 3 else 'artifacts_estate/AFRIToken.json'

sources = {}
resolve(target_contract, sources)
print('resolved sources:', len(sources))

inp = {'language': 'Solidity', 'sources': sources,
       'settings': {'outputSelection': {'*': {'*': ['evm.deployedBytecode.object', 'evm.bytecode.object']}}}}
art = json.load(open(artifact_path))
target = art['deployedBytecode'].replace('0x', '').lower()

found = None
for opt, viair, evm in itertools.product([True, False], [True, False], ['london', 'cancun', 'paris', 'shanghai']):
    inp['settings'].update({'optimizer': {'enabled': opt, 'runs': 200}, 'viaIR': viair, 'evmVersion': evm})
    p = subprocess.run([SOLC, '--standard-json', '-'], input=json.dumps(inp).encode(),
                       capture_output=True, timeout=600)
    try:
        out = json.loads(p.stdout)
        bc = out['contracts'][target_contract][target_name]['evm']['deployedBytecode']['object'].lower()
        if bc == target:
            found = (opt, viair, evm)
            print('MATCH: optimizer', opt, 'viaIR', viair, 'evm', evm)
            break
        print('no match: opt', opt, 'viaIR', viair, 'evm', evm, 'len', len(bc), 'vs', len(target))
    except Exception as e:
        errs = out.get('errors', []) if 'out' in locals() else []
        print('compile fail', opt, viair, evm, str(e)[:100],
              [x.get('formattedMessage', '')[:80] for x in errs[:2]])

print('FOUND:', found)
