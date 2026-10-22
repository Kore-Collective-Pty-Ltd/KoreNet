"""Verify the Ethereum-mainnet estate on Sourcify (no API key needed).

For each deployed contract:
  - uses the hardhat build-info standard-json input when the contract is in it
  - otherwise constructs a stdJsonInput by resolving imports (estate/v2 set:
    solc 0.8.24, optimizer on/200, viaIR, evmVersion london -- confirmed by
    bytecode match against artifacts_estate)
Submits POST /server/v2/verify/1/{address} and polls the job.
"""
import json, re, os, subprocess, sys, time, urllib.request, urllib.error

ROOT = r'C:/Code/KoreNetFinal/KoreNet/KoreNet.Blockchain'
os.chdir(ROOT)

# label -> (contractName, sourcePath, address, deployTx)
CONTRACTS = [
    ("KoreStableV2",                "KoreStableV2",                "contracts_v2/KoreStableV2.sol", "0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1", "0xd8cb51a357b5c5f19b5ac97d78b280410446e4c2296a1b5ccf41e8ffa23a97b0"),
    ("KoreSovereignV2",             "KoreSovereignV2",             "contracts_v2/KoreSovereignV2.sol", "0x5b61f82e9d8495dd33957D449746780348e3F50b", "0xe105e29c736515bf3568bbe32a26ef51cabbfd4bba5e57b88f6e4cde2bc20bcd"),
    ("MonetaryLayerV2",             "MonetaryLayerV2",             "contracts_v2/MonetaryLayerV2.sol", "0xb28c23931275AbA9C791Ee6Eaa7A0dEF168C01D3", "0x0c5c09902336ad72d274fe2c3106b8a39d65b91c93d869a364832f550ec6ebee"),
    ("KoreTimelock",                "KoreTimelock",                "contracts_v2/KoreTimelock.sol", "0x618beba1bC37Aa5e05e2bc04Ba10f8FfaAaBE17f", "0x64051e38357d58c90178a89a8cd289dfea2794d50213446ddb4929219aff9860"),
    ("DissolutionClaimRegistry",    "DissolutionClaimRegistry",    "contracts/monetary/DissolutionClaimRegistry.sol", "0xB9815510cC074e69501083a64A8231df3253A206", "0x4e03aa6f89130460faa0d465576a7289c7da3cf4095601ed58a7bd4898cdb1f8"),
    ("ReserveAttestationRegistry",  "ReserveAttestationRegistry",  "contracts/monetary/ReserveAttestationRegistry.sol", "0x7E6382B65e6C799d9302881aE7643e52F2B89DCA", "0x670ac21d0f8f831d7adc6ba8e6258a48352447cecbb9da3d64506cce1f659820"),
    ("KorePaymentMirror",           "KorePaymentMirror",           "contracts/KorePaymentMirror.sol", "0x70a1a9E065dD1389004b2F9591106C6E60364F92", "0x0a5b8d563729816b33b013a161953225450167559bfeb25771be71c890ea34c5"),
    ("KoreStableLegacy",            "KoreStable",                  "contracts/KoreStable.sol", "0x698Ea730E3a92ec56ED9C0c6526843333509d85C", "0x870abc150edec009f65ee3358a1d81e2537dbafe68501abed15d7f41bb61f36b"),
    ("AFRIToken",                   "AFRIToken",                   "contracts_v2/AFRIToken.sol", "0xbee80e3A3c714f0376DE4f877e4Aca39e0b91852", "0x7fe4b90e4ad33eff7fa81414111d68f7efd112198ccf040df0e95e9937f26ea7"),
    ("AFRAToken",                   "AFRAToken",                   "contracts_v2/AFRAToken.sol", "0x14c58cAB9680A4B735a5132c132cF00467Ec7A6f", "0x9a8c592ef9280eddfbfe73781f6b4608a613b5f72de9307c616faa8381017511"),
    ("FUXToken",                    "FUXToken",                    "contracts/tokens/FUXToken.sol", "0x1dA5c0eb6124C9e54f08e26Cbd05663cCC1eA8aA", "0x5bf9e825a703ff9806bcb8402ff7961fcc23fafb06515aa9033543e5a9a75c97"),
    ("HELPToken",                   "HELPToken",                   "contracts/tokens/HELPToken.sol", "0x1184De2FC325813e2DeeE1Cf0FEb5B403Ea467aa", "0x6bbb6153563a0f2101714e2fff35347a78422ad0c29011974d2401399d109d8e"),
    ("KoreCoin",                    "KoreCoin",                    "contracts_v2/KoreCoin.sol", "0x3E927302025F2E1E1c639c469dE823275dCeCFc3", "0xbf6fb74b6ccbb43e96bf8fb02098d8e848558dcbc882a879a67b3b1759181e77"),
    ("KoreSilver",                  "KoreSilver",                  "contracts/tokens/KoreSilver.sol", "0xcafb558B1C59fDDF3875A5713F5e7F1014237027", "0xe18e3b57dc157cd507a93a623d6e59acc990ab554014474477b8a87f225555ad"),
    ("KoreSovereignCoin",           "KoreSovereignCoin",           "contracts/tokens/KoreSovereignCoin.sol", "0x5Eba237881033d4a985B3c577e94e0b6D1a76BBe", "0xd8cdf701a52ac1638d57c4d763ce669d6fd5ad7df31e05244d4c82f42a8aef55"),
    ("KoreVault",                   "KoreVault",                   "contracts/security/KoreVault.sol", "0x29bb8e8D90be31Cf23357472c56d0B209F0F9A9f", "0xea2288c7343e3fd6ad2323df118f7495bdf4218cbb4f74fd2eb068cb9de28743"),
    ("KoreNow",                     "KoreNow",                     "contracts/performance/KoreNow.sol", "0x4Efb297aFF59348562e443f5f425120706fb09C6", "0x46f09ef976ba1c6ff7ee4c2c5229021a0cf53d4452c7127dff06e97a41bc7189"),
    ("MasterWallet",                "MasterWallet",                "contracts/MasterWallet.sol", "0xE428530DeE9925f697a2BF59A24cAB882AbA709e", "0x0807b2851cafd9a135128bd8941a357df37ed47bf4d499e962df35bc760bca59"),
    ("SplitForwarder",              "SplitForwarder",              "contracts/SplitForwarder.sol", "0xFbdeD2b386461eCC2e80895176fed7Ce8764573d", "0x71f87d9f903364159a64540322bcc8fd4968945373f75264ec621b07ae19756d"),
    ("CentralBankEscrowSystem",     "CentralBankEscrowSystem",     "contracts/escrow/CentralBankEscrowSystem.sol", "0xF436285F050eF26edDb4775172078cE4fFa25d21", "0x0afa8a17b1f77eb01959ac2d031431f2e6e47c34c60bc87573799befb4ea76e9"),
    ("WrappedKoreBTC",              "WrappedKoreBTC",              "contracts/korebtc/WrappedKoreBTC.sol", "0xF94A6edD74E36B9570394a302c8Fa085F79D3C5b", "0x4bb74e8a443d13a3ac37623df41bc58051241104222bc9bc7e4f5cabd65bb4bf"),
    ("WrappedAsset",                "WrappedAsset",                "contracts/bridge/WrappedAsset.sol", "0x34f55e6Ab5cad63A6Bc54c7fc9009bfAB70e4810", "0xcbe5e11a5bc70aa643b37e4a11764b08113c8894fd057d50352d27c8b7d84608"),
    ("EscrowVault",                 "EscrowVault",                 "contracts/bridge/EscrowVault.sol", "0x215B6fb3AbaA85Eb210Eb3990a326d939679Db4f", "0x99d7c93197028cb5bf07d0e0ec22ef48bc7dd6696111dcc88d08a7bdd00996f8"),
    ("LockMintBridge",              "LockMintBridge",              "contracts/bridge/LockMintBridge.sol", "0x47ab5Ce1fBA3b429634Bfd51C35CdCcF51FfE8c4", "0xcbe5e11a5bc70aa643b37e4a11764b08113c8894fd057d50352d27c8b7d84608"),
    ("PrivateKoreLiquidityFactory", "PrivateKoreLiquidityFactory", "contracts/dex/PrivateKoreLiquidityFactory.sol", "0xD068a557776D1fD60E4b0aA15dE84776108515C3", "0xda741cf65bd6f625a4445b7b00d10d1d9ea7f645481a19dfe7a6f149ea72c9e2"),
    ("KoreBond",                    "KoreBond",                    "contracts/instruments/KoreBond.sol", "0x3311047c0c3FF9e5649a0fcd1d7D81500e0C76A7", "0xe40d08fd0612e75f598c3865634f5b25559604c99e37c665c67f86383ca120dd"),
    ("KoreCard",                    "KoreCard",                    "contracts/instruments/KoreCard.sol", "0x3c683a3516b0c863580ca1C8470ae915EF581C27", "0x886dff444b05f1ff1241567818a7cb9e9f1771cce005cdb2ab8aeb9a07067018"),
    ("KoreUBI",                     "KoreUBI",                     "contracts/instruments/KoreUBI.sol", "0x649a0BD1E6d5210e6AA0D6D376F8c237FafFD678", "0x4a0364e21fc1c92956e98baac3c53ee39b7ef70ed3851794736dc440f27e87bb"),
    ("KoreNetProofOfFundsRegistry", "KoreNetProofOfFundsRegistry", "contracts/regulatory/KoreNetProofOfFundsRegistry.sol", "0xdE69AE891dee2D9c15025f6e34bF55B4D01db70A", "0xa46886e321964e41924ff34c8f6338368d9e79c4ca2a9d8ac186ff955f06dd68"),
    ("RegulatoryRegistrationSystem","RegulatoryRegistrationSystem","contracts/regulatory/RegulatoryRegistrationSystem.sol", "0x0f08a079Ff7ba387c8609D5383Fc55c3C9e24C6d", "0xe15194dce55cb5924edcd1b8115e513a3f0945a0b1d87e10bf97618a5d14c79b"),
    ("LedgerSynchronizationSystem", "LedgerSynchronizationSystem", "contracts/sync/LedgerSynchronizationSystem.sol", "0xafA62f1eB11F3287F696E94622AE5c42DF6c9e96", "0xcff1cd0989a652a28f77b58dd4b0adaeb8658a8f7c2899ed7cd8d2eba749a7b9"),
    ("KoreDAO",                     "KoreDAO",                     "contracts_v2/KoreDAO.sol", "0xA8C11672097653194EE390E192d9B76A1906abd4", "0xe891921e6b7084a566477290e1172b8f88100bdf53feb9211d827620887786ad"),
    ("BillOfLadingEntry",           "BillOfLading",                "contracts/external/BillOfLadingEntry.sol", "0xdeb7499cFB7A243987CF09D72a973f85A7aA5e23", "0xe04e9e307e0693eb4666f0e107fdfee95b9ff454d3b2171aaef3992fc626b4ab"),
    ("GoldBackedTokenEntry",        "GoldBackedToken",             "contracts/external/GoldBackedTokenEntry.sol", "0xAC3702FeF47EE83653610E001ed88E84687829fd", "0x4f57b2178946b61450020507e07e1b2ed3ed25bcdf239fdce3ee52268c64d3c2"),
    ("KoreChainNotaryEntry",        "KoreChainNotary",             "contracts/external/KoreChainNotaryEntry.sol", "0xDa819Fc91bE794D55B449B5865572A8BE1458254", "0xa65f655a8e9b26bdcf15a98b1c59fc4a8f1e02ef5a5af2b8b9e58b116e077559"),
    ("KoreEscrowEntry",             "KoreEscrow",                  "contracts/external/KoreEscrowEntry.sol", "0xB13468c2872C837B78ea91F2D7a587F619FC51ac", "0x2861248c6f64cd7c1a92aad4f568cd48c6b790c5d3fcf191fc9238c7372b18ed"),
    ("OmniversalEscrowEntry",       "OmniversalEscrow",            "contracts/external/OmniversalEscrowEntry.sol", "0x3156c3F9fc0C670a881a05B6a2a139216029f67C", "0x756c0949a27f2236f87fb1eb945a12d84b0004bdd63c44f0a573835d5755e8a6"),
    ("PaymentMirrorToken",          "PaymentMirrorToken",          "contracts/tokens/PaymentMirrorToken.sol", "0x9C30d133710259dFD9f174f1b3Dcc4A1aA2D9ABA", "0xb5ebcb50b94c5af7e28286154d2f2e42fab2e8bb5bf5a244ef8e31bbce5f27ca"),
    ("KoreBTCBridge",               "KoreBTCBridge",               "contracts/korebtc/KoreBTCBridge.sol", "0x788F61B9062d0E0A7ab5CcEb1542451A6E7dbe3D", "0x26f72fd38f0f5a7669bf48259b470b307f73394001159d7105a45facd028827e"),
    ("KoreNetIntegrated",           "KoreNetIntegrated",           "contracts/KoreNetIntegrated.sol", "0xDb2285EED5A7ddb9B0fa80B22CeeE597eA6F1488", "0xdc8b321f83eec4b2d7402d62bef263f3d81db89b3b271408637d882ff517f10f"),
    ("ABSANostroConnector",         "ABSANostroConnector",         "contracts/banking/ABSANostroConnector.sol", "0x8Ed785ad6df54673888f6073023F7Bc6Fb86B595", "0x16a876f19ac1b1675a7aa9c014d6640485fb1a45e6a1f220571aa4e66f351a26"),
    ("PrivateKoreLiquidityPair",    "PrivateKoreLiquidityPair",    "contracts/dex/PrivateKoreLiquidityPair.sol", "0xF655502509fEC2D7D15bf7a361F990A037850a28", None),
]

# --- map contractName+sourcePath -> build-info input ---
BI_INPUTS = {}
import glob
for bi in glob.glob('artifacts/build-info/*.json'):
    d = json.load(open(bi))
    for src, names in d['output']['contracts'].items():
        for n in names:
            BI_INPUTS[(src, n)] = (d['input'], d['solcLongVersion'])

def read_source(key):
    path = 'node_modules/' + key if key.startswith('@') else key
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

def post(url, payload):
    r = urllib.request.Request(url, data=json.dumps(payload).encode(),
                               headers={'Content-Type': 'application/json', 'User-Agent': 'korenet-verify/1.0'})
    return urllib.request.urlopen(r, timeout=120)

def get(url):
    r = urllib.request.Request(url, headers={'User-Agent': 'korenet-verify/1.0'})
    return urllib.request.urlopen(r, timeout=60)

def main():
    results = {}
    constructed_cache = {}
    for label, cname, spath, addr, tx in CONTRACTS:
        try:
            # already verified?
            try:
                lu = json.loads(get(f'https://sourcify.dev/server/v2/contract/1/{addr}?fields=match').read())
                if lu.get('match') in ('exact_match', 'match'):
                    results[label] = {'address': addr, 'status': 'already_verified', 'match': lu['match']}
                    print(label, 'ALREADY', lu['match'], flush=True)
                    continue
            except urllib.error.HTTPError:
                pass

            key = (spath, cname)
            if key in BI_INPUTS:
                inp, solc_long = BI_INPUTS[key]
                ident = f'{spath}:{cname}'
            else:
                if spath not in constructed_cache:
                    sources = {}
                    resolve(spath, sources)
                    constructed_cache[spath] = {
                        'language': 'Solidity', 'sources': sources,
                        'settings': {'optimizer': {'enabled': True, 'runs': 200}, 'viaIR': True,
                                     'evmVersion': 'london',
                                     'outputSelection': {'*': {'*': ['*']}}}}
                inp = constructed_cache[spath]
                solc_long = '0.8.24+commit.e11b9ed9'
                ident = f'{spath}:{cname}'

            payload = {'stdJsonInput': inp, 'compilerVersion': solc_long, 'contractIdentifier': ident}
            if tx:
                payload['creationTransactionHash'] = tx

            res = json.loads(post(f'https://sourcify.dev/server/v2/verify/1/{addr}', payload).read())
            vid = res.get('verificationId')
            if not vid:
                results[label] = {'address': addr, 'status': 'submit_failed', 'response': res}
                print(label, 'SUBMIT FAILED', res, flush=True)
                continue

            verdict = None
            for _ in range(90):
                time.sleep(4)
                st = json.loads(get(f'https://sourcify.dev/server/v2/verify/{vid}').read())
                if st.get('isJobCompleted'):
                    c = st.get('contract', {})
                    verdict = {'match': c.get('match'), 'runtimeMatch': c.get('runtimeMatch'),
                               'creationMatch': c.get('creationMatch'), 'error': st.get('error')}
                    break
            results[label] = {'address': addr, 'verificationId': vid, 'status': 'done', **(verdict or {'error': 'poll timeout'})}
            print(label, verdict, flush=True)
        except Exception as e:
            results[label] = {'address': addr, 'status': 'error', 'error': str(e)[:300]}
            print(label, 'ERROR', str(e)[:200], flush=True)

    os.makedirs('evidence/ethereum-estate', exist_ok=True)
    out = 'evidence/ethereum-estate/sourcify-verification-20261021.json'
    json.dump({'generatedAt': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
               'chainId': 1, 'verifier': 'sourcify.dev', 'results': results},
              open(out, 'w'), indent=2)
    print('wrote', out)


if __name__ == '__main__':
    main()
