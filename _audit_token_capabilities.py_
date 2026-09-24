from web3 import Web3

rpc='https://rpc.korenet.cloud'
w3=Web3(Web3.HTTPProvider(rpc))
TOKENS=[
('KBOND','0x809d550fca64d94Bd9F66E60752A544199cfAC3D'),
('KUBI','0x1291Be112d480055DaFd8a610b7d1e203891C274'),
('KCARD','0xb7278A61aa25c888815aFC32Ad3cC52fF24fE575'),
('KORE','0x82e01223d51Eb87e16A03E24687EDF0F294da6f1'),
('KSILVER','0x7969c5eD335650692Bc04293B07F5BF2e7A673C0'),
('KSOV','0xc351628EB244ec633d5f21fBD6621e1a683B1181'),
('KMIRROR','0xcbEAF3BDe82155F56486Fb5a1072cb8baAf547cc'),
('KDAO','0xB0D4afd8879eD9F52b28595d31B441D079B2Ca07'),
('wKBTC','0x922D6956C99E12DFeB3224DEA977D0939758A1Fe'),
('KGOLD','0x1fA02b2d6A771842690194Cf62D91bdd92BfE28d'),
('KTLOCK','0x04C89607413713Ec9775E14b954286519d836FEf'),
]
abi=[
 {"inputs":[],"name":"symbol","outputs":[{"type":"string"}],"stateMutability":"view","type":"function"},
 {"inputs":[],"name":"name","outputs":[{"type":"string"}],"stateMutability":"view","type":"function"},
 {"inputs":[],"name":"decimals","outputs":[{"type":"uint8"}],"stateMutability":"view","type":"function"},
 {"inputs":[],"name":"totalSupply","outputs":[{"type":"uint256"}],"stateMutability":"view","type":"function"},
 {"inputs":[{"type":"address"}],"name":"balanceOf","outputs":[{"type":"uint256"}],"stateMutability":"view","type":"function"},
]
abi_mint=[{"inputs":[{"type":"address"},{"type":"uint256"}],"name":"mint","outputs":[],"stateMutability":"nonpayable","type":"function"}]
abi_role=[{"inputs":[],"name":"MINTER_ROLE","outputs":[{"type":"bytes32"}],"stateMutability":"view","type":"function"}]
acct='0x438372206cE93F3D7A7E7eF9Eb1B635D14B43524'
for s,a in TOKENS:
    ca=Web3.to_checksum_address(a)
    code=w3.eth.get_code(ca)
    print(f'[{s}] code_len={len(code)}')
    c=w3.eth.contract(address=ca,abi=abi)
    for fn in ('symbol','name','decimals','totalSupply'):
        try:
            v=getattr(c.functions,fn)().call()
            print(f'  {fn}={v}')
        except Exception as e:
            print(f'  {fn}=ERR:{e.__class__.__name__}')
    try:
        b=c.functions.balanceOf(Web3.to_checksum_address(acct)).call()
        print(f'  balanceOf(executor)={b}')
    except Exception as e:
        print(f'  balanceOf=ERR:{e.__class__.__name__}')
    try:
        c2=w3.eth.contract(address=ca,abi=abi_mint)
        c2.functions.mint(Web3.to_checksum_address(acct),1).estimate_gas({'from':Web3.to_checksum_address(acct)})
        print('  mint_estimate=OK')
    except Exception as e:
        print(f'  mint_estimate=ERR:{str(e)[:120]}')
    try:
        c3=w3.eth.contract(address=ca,abi=abi_role)
        r=c3.functions.MINTER_ROLE().call()
        print(f'  MINTER_ROLE={r.hex()}')
    except Exception as e:
        print(f'  MINTER_ROLE=ERR:{e.__class__.__name__}')
