from decimal import Decimal
from web3 import Web3
from web3.exceptions import ContractLogicError
import json
from datetime import datetime, timezone
from pathlib import Path

rpc='https://rpc.korenet.cloud'
admin_pk='0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80'
recipient='0x5b73C48d5829F8454B4f7087535480B55EA1Fc25'
TARGET=1_000_000_000

TOKENS=[
    {"symbol": "KBOND", "address": "0x809d550fca64d94Bd9F66E60752A544199cfAC3D", "decimals": 6},
    {"symbol": "KUBI", "address": "0x1291Be112d480055DaFd8a610b7d1e203891C274", "decimals": 18},
    {"symbol": "KCARD", "address": "0xb7278A61aa25c888815aFC32Ad3cC52fF24fE575", "decimals": 6},
    {"symbol": "KORE", "address": "0x82e01223d51Eb87e16A03E24687EDF0F294da6f1", "decimals": 18},
    {"symbol": "KSILVER", "address": "0x7969c5eD335650692Bc04293B07F5BF2e7A673C0", "decimals": 8},
    {"symbol": "KSOV", "address": "0xc351628EB244ec633d5f21fBD6621e1a683B1181", "decimals": 18},
    {"symbol": "KMIRROR", "address": "0xcbEAF3BDe82155F56486Fb5a1072cb8baAf547cc", "decimals": 6},
    {"symbol": "KDAO", "address": "0xB0D4afd8879eD9F52b28595d31B441D079B2Ca07", "decimals": 18},
    {"symbol": "wKBTC", "address": "0x922D6956C99E12DFeB3224DEA977D0939758A1Fe", "decimals": 8},
    {"symbol": "KGOLD", "address": "0x1fA02b2d6A771842690194Cf62D91bdd92BfE28d", "decimals": 8},
    {"symbol": "KTLOCK", "address": "0x04C89607413713Ec9775E14b954286519d836FEf", "decimals": 18},
]

ERC20=[
    {"inputs":[],"name":"symbol","outputs":[{"type":"string"}],"stateMutability":"view","type":"function"},
    {"inputs":[],"name":"decimals","outputs":[{"type":"uint8"}],"stateMutability":"view","type":"function"},
    {"inputs":[{"name":"account","type":"address"}],"name":"balanceOf","outputs":[{"type":"uint256"}],"stateMutability":"view","type":"function"},
]
MINT_REASON=[
    {"inputs":[{"type":"address"},{"type":"uint256"},{"type":"string"}],"name":"mint","outputs":[],"stateMutability":"nonpayable","type":"function"}
]
MINT_SIMPLE=[
    {"inputs":[{"type":"address"},{"type":"uint256"}],"name":"mint","outputs":[],"stateMutability":"nonpayable","type":"function"}
]

def to_raw(n,dec):
    return int(Decimal(n) * (Decimal(10) ** dec))

def to_whole(raw,dec):
    return Decimal(raw) / (Decimal(10) ** dec)

w3=Web3(Web3.HTTPProvider(rpc))
acct=w3.eth.account.from_key(admin_pk)
rec=Web3.to_checksum_address(recipient)
nonce=w3.eth.get_transaction_count(acct.address)
gas_price=w3.eth.gas_price

print('connected',w3.is_connected(),'chainId',w3.eth.chain_id)
print('signer',acct.address,'balance',w3.eth.get_balance(acct.address))

results=[]
for t in TOKENS:
    row={"symbol":t['symbol'],"address":t['address'],"decimals":t['decimals']}
    try:
        addr=Web3.to_checksum_address(t['address'])
        dec=t['decimals']
        c_ro=w3.eth.contract(address=addr,abi=ERC20)
        cur_raw=c_ro.functions.balanceOf(rec).call()
        tgt_raw=to_raw(TARGET,dec)
        row['current']=str(to_whole(cur_raw,dec))
        if cur_raw>=tgt_raw:
            row['status']='SKIPPED_ALREADY_AT_TARGET'
            print('-',t['symbol'],row['status'])
            results.append(row)
            continue

        delta=tgt_raw-cur_raw
        reason=f'RB-TOKEN-MINT-SUPPLY-UPLIFT-001/{t["symbol"]}'

        # prefer reason signature
        c_reason=w3.eth.contract(address=addr,abi=MINT_REASON)
        c_simple=w3.eth.contract(address=addr,abi=MINT_SIMPLE)

        def can_estimate(amount):
            try:
                c_reason.functions.mint(rec,amount,reason).estimate_gas({'from':acct.address})
                return 'reason',None
            except Exception as e1:
                try:
                    c_simple.functions.mint(rec,amount).estimate_gas({'from':acct.address})
                    return 'simple',None
                except Exception as e2:
                    return None, f'reason:{str(e1)[:180]} | simple:{str(e2)[:180]}'

        mode,err=can_estimate(delta)
        mint_raw=delta
        est_err=err
        if mode is None:
            # binary search max amount currently possible
            lo,hi=1,delta
            best=0
            best_mode=None
            while lo<=hi:
                mid=(lo+hi)//2
                m,_=can_estimate(mid)
                if m:
                    best=mid
                    best_mode=m
                    lo=mid+1
                else:
                    hi=mid-1
            if best==0:
                row['status']='FAILED_NO_MINT_PATH'
                row['error']=est_err
                print('-',t['symbol'],row['status'])
                results.append(row)
                continue
            mint_raw=best
            mode=best_mode
            row['partial']=True

        if mode=='reason':
            tx=c_reason.functions.mint(rec,mint_raw,reason).build_transaction({
                'from':acct.address,'nonce':nonce,'chainId':w3.eth.chain_id,'gas':900000,'gasPrice':gas_price
            })
        else:
            tx=c_simple.functions.mint(rec,mint_raw).build_transaction({
                'from':acct.address,'nonce':nonce,'chainId':w3.eth.chain_id,'gas':700000,'gasPrice':gas_price
            })

        signed=w3.eth.account.sign_transaction(tx,admin_pk)
        txh=w3.eth.send_raw_transaction(signed.raw_transaction)
        nonce+=1
        rcpt=w3.eth.wait_for_transaction_receipt(txh,timeout=240)
        post_raw=c_ro.functions.balanceOf(rec).call()
        row['txHash']=txh.hex()
        row['mode']=mode
        row['minted']=str(to_whole(mint_raw if rcpt.status==1 else 0,dec))
        row['post']=str(to_whole(post_raw,dec))
        row['gasUsed']=rcpt.gasUsed
        row['blockNumber']=rcpt.blockNumber
        row['status']='MINTED' if rcpt.status==1 else 'FAILED_TX_REVERTED'
        print('-',t['symbol'],row['status'],'minted',row['minted'])
    except Exception as e:
        row['status']='FAILED'
        row['error']=str(e)
        print('-',t['symbol'],'FAILED')
    results.append(row)

out={
    'runbook':'RB-TOKEN-MINT-SUPPLY-UPLIFT-001',
    'timestamp':datetime.now(timezone.utc).isoformat(),
    'chainId':w3.eth.chain_id,
    'signer':acct.address,
    'recipient':recipient,
    'target':TARGET,
    'results':results,
}
out_path=Path('docs/reports')/f'token-mint-sweep-{datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")}.json'
out_path.write_text(json.dumps(out,indent=2),encoding='utf-8')
print('result_file',out_path)
print('minted_count',sum(1 for r in results if r.get('status')=='MINTED'))
print('failed_count',sum(1 for r in results if str(r.get('status','')).startswith('FAILED')))
