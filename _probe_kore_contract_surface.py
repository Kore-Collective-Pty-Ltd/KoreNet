from web3 import Web3

w3=Web3(Web3.HTTPProvider('https://rpc.korenet.cloud'))
addr=Web3.to_checksum_address('0x82e01223d51Eb87e16A03E24687EDF0F294da6f1')
funcs=[
('owner',[]),('maxSupply',[]),('cap',[]),('mintingFee',[]),('mintingEnabled',[]),('publicMintEnabled',[]),('paused',[]),('transfersEnabled',[]),('MINTER_ROLE',[]),('TREASURY_ROLE',[]),
('canMint',[]),('isMinter',[Web3.to_checksum_address('0x438372206cE93F3D7A7E7eF9Eb1B635D14B43524')]),('isAuthorizedMinter',[Web3.to_checksum_address('0x438372206cE93F3D7A7E7eF9Eb1B635D14B43524')]),
('symbol',[]),('name',[]),('decimals',[]),('totalSupply',[])
]
# dynamic abi for each call
for name,args in funcs:
    inputs=[]
    for a in args:
        t='address' if isinstance(a,str) and a.startswith('0x') and len(a)==42 else 'uint256'
        inputs.append({'type':t})
    out=[{'type':'bool'}]
    if name in ('owner',): out=[{'type':'address'}]
    elif name in ('maxSupply','cap','mintingFee','totalSupply','decimals'): out=[{'type':'uint256'}]
    elif name in ('symbol','name'): out=[{'type':'string'}]
    elif name in ('MINTER_ROLE','TREASURY_ROLE'): out=[{'type':'bytes32'}]
    abi=[{'inputs':inputs,'name':name,'outputs':out,'stateMutability':'view','type':'function'}]
    c=w3.eth.contract(address=addr,abi=abi)
    try:
        v=getattr(c.functions,name)(*args).call()
        if isinstance(v, bytes):
            v=v.hex()
        print(name,'=',v)
    except Exception as e:
        print(name,'= ERR',e.__class__.__name__)

# try mint signatures via estimate from owner key
owner_pk='0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80'
owner=w3.eth.account.from_key(owner_pk).address
recipient=Web3.to_checksum_address('0x5b73C48d5829F8454B4f7087535480B55EA1Fc25')
amount=1
cands=[
    ([{'type':'address'},{'type':'uint256'}],'mint',[recipient,amount]),
    ([{'type':'address'},{'type':'uint256'},{'type':'string'}],'mint',[recipient,amount,'TEST']),
    ([{'type':'uint256'}],'mint',[amount]),
    ([{'type':'address'},{'type':'uint256'},{'type':'bytes32'}],'mint',[recipient,amount,b'\x00'*32]),
    ([{'type':'bytes32'},{'type':'address'},{'type':'uint256'}],'mint',[b'\x00'*32,recipient,amount]),
]
for ins,name,args in cands:
    abi=[{'inputs':ins,'name':name,'outputs':[],'stateMutability':'nonpayable','type':'function'}]
    c=w3.eth.contract(address=addr,abi=abi)
    try:
        g=getattr(c.functions,name)(*args).estimate_gas({'from':owner})
        print('estimate',name,ins,'OK',g)
    except Exception as e:
        print('estimate',name,ins,'ERR',str(e)[:150])
