const {ethers}=require('ethers');
const {execSync}=require('child_process');
function kv(n){return execSync(`az keyvault secret show --vault-name koreconfigsa -n ${n} --query value -o tsv 2>nul`,{encoding:'utf8'}).trim().replace(/[\r\n]/g,'')}
const DC='0xeD8c0E8818A795177c49FF5591e841fE97ac37d8';
const KUSD='0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1';
const NPM='0xC36442b4a4522E871399CD717aBDD847Ab11FE88';
const AMT=1_000_000n*1_000_000n;
(async()=>{
 const p=new ethers.JsonRpcProvider('https://ethereum-rpc.publicnode.com',1,{staticNetwork:true});
 const dep=new ethers.Wallet('0x'+kv('KORECHAIN-DEPLOYER-KEY').replace(/^0x/,''),p);
 const npm=new ethers.Contract(NPM,['function mint(tuple(address token0,address token1,uint24 fee,int24 tickLower,int24 tickUpper,uint256 amount0Desired,uint256 amount1Desired,uint256 amount0Min,uint256 amount1Min,address recipient,uint256 deadline)) payable returns (uint256 tokenId,uint128 liquidity,uint256 amount0,uint256 amount1)','function positions(uint256) view returns (uint96,address,address,address,uint24,int24,int24,uint128,uint256,uint256,uint128,uint128)'],dep);
 const nonce=await p.getTransactionCount(dep.address,'pending');
 const deadline=Math.floor(Date.now()/1000)+1800;
 const t=await npm.mint({token0:KUSD,token1:DC,fee:3000,tickLower:-887220,tickUpper:887220,amount0Desired:AMT,amount1Desired:AMT,amount0Min:0n,amount1Min:0n,recipient:dep.address,deadline},{gasLimit:1000000,nonce});
 const r=await t.wait();
 const ev=r.logs.map(l=>{try{return npm.interface.parseLog(l)}catch(e){return null}}).find(x=>x&&x.name==='IncreaseLiquidity');
 console.log('position minted tx',t.hash,'block',r.blockNumber,'| tokenId',ev?ev.args.tokenId.toString():'(check receipt)','liquidity',ev?ev.args.liquidity.toString():'?');
 const fac=new ethers.Contract('0x1F98431c8aD98523631AE4a59f267346ea31F984',['function getPool(address,address,uint24) view returns (address)'],p);
 const pool=await fac.getPool(KUSD,DC,3000);
 const pc=new ethers.Contract(pool,['function slot0() view returns (uint160,int24,uint16,uint16,uint16,uint8,bool)','function liquidity() view returns (uint128)','function token0() view returns (address)','function token1() view returns (address)'],p);
 const [s0,liq]=await Promise.all([pc.slot0(),pc.liquidity()]);
 console.log('pool',pool,'| active liquidity',liq.toString(),'| sqrtPriceX96',s0[0].toString());
})().catch(e=>{console.log('ERR',e.shortMessage||e.message);process.exit(1)});
