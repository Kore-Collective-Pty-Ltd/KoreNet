from web3 import Web3
w3 = Web3(Web3.HTTPProvider('https://rpc.korenet.cloud'))
print('connected', w3.is_connected())
if w3.is_connected():
    print('chainId', w3.eth.chain_id)
    executor = '0x438372206cE93F3D7A7E7eF9Eb1B635D14B43524'
    print('executor_balance_wei', w3.eth.get_balance(executor))
    try:
        accts = w3.eth.accounts
        print('rpc_accounts', accts)
        for a in accts[:10]:
            print('acct_balance_wei', a, w3.eth.get_balance(a))
    except Exception as e:
        print('rpc_accounts_error', e)
