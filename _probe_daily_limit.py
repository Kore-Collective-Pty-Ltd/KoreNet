from web3 import Web3

w3=Web3(Web3.HTTPProvider('https://rpc.korenet.cloud'))
addr=Web3.to_checksum_address('0x82e01223d51Eb87e16A03E24687EDF0F294da6f1')
names=['dailyMintingLimit','dailyMintedAmount','lastMintReset','maxTotalSupply','mintingFee','feeRecipient']
for n in names:
    outs=[{'type':'uint256'}]
    if n=='feeRecipient': outs=[{'type':'address'}]
    abi=[{'inputs':[],'name':n,'outputs':outs,'stateMutability':'view','type':'function'}]
    c=w3.eth.contract(address=addr,abi=abi)
    try:
        v=getattr(c.functions,n)().call()
        print(n,'=',v)
    except Exception as e:
        print(n,'=ERR',e.__class__.__name__)
