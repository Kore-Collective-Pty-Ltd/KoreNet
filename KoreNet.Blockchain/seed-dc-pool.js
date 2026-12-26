const {ethers}=require('ethers');
const {execSync}=require('child_process');
function kv(n){return execSync(`az keyvault secret show --vault-name koreconfigsa -n ${n} --query value -o tsv 2>nul`,{encoding:'utf8'}).trim().replace(/[\r\n]/g,'')}
const DC='0xeD8c0E8818A795177c49FF5591e841fE97ac37d8';
const KUSD='0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1';
const ML2='0xb28c23931275AbA9C791Ee6Eaa7A0dEF168C01D3';
const NPM='0xC36442b4a4522E871399CD717aBDD847Ab11FE88';
const AMT=1_000_000n*1_000_000n; // 1M at 6 decimals
const SQRT_1TO1=79228162514264337593543950336n;
(async()=>{
 const p=new ethers.JsonRpcProvider('https://ethereum-rpc.publicnode.com',1,{staticNetwork:true});
 const depKey=kv('KORECHAIN-DEPLOYER-KEY').replace(/^0x/,'');
 const dep=new ethers.Wallet('0x'+depKey,p);
 const monRaw=JSON.parse(kv('monetary-layer-v2-admin-wallet'));
 const mon=new ethers.Wallet(monRaw.privateKey.startsWith('0x')?monRaw.privateKey:'0x'+monRaw.privateKey,p);
 console.log('deployer',dep.address,'| monetary-op',mon.address);
 const dc=new ethers.Contract(DC,['function CONTROLLER_ROLE() view returns (bytes32)','function hasRole(bytes32,address) view returns (bool)','function grantRole(bytes32,address)','function mint(address,uint256)','function balanceOf(address) view returns (uint256)','function approve(address,uint256) returns (bool)'],dep);
 const kusd=new ethers.Contract(KUSD,['function balanceOf(address) view returns (uint256)','function approve(address,uint256) returns (bool)'],dep);
 const ml=new ethers.Contract(ML2,['function mintM1(address,uint256,string)'],mon);
 // 1. controller role on DC
 const cr=await dc.CONTROLLER_ROLE();
 if(!(await dc.hasRole(cr,dep.address))){
  const t=await dc.grantRole(cr,dep.address);await t.wait();console.log('1. CONTROLLER_ROLE granted to deployer, tx',t.hash);
 } else console.log('1. CONTROLLER_ROLE already held');
 // 2. mint 1M DC
 if((await dc.balanceOf(dep.address))<AMT){
  const t=await dc.mint(dep.address,AMT);await t.wait();console.log('2. minted 1M DC, tx',t.hash);
 } else console.log('2. DC already minted');
 // 3. mint 1M KUSDv2 via monetary layer
 if((await kusd.balanceOf(dep.address))<AMT){
  const t=await ml.mintM1(dep.address,AMT,'DC-KUSDv2 pool activation seed 2026-12-12');await t.wait();console.log('3. minted 1M KUSDv2 via MonetaryLayerV2, tx',t.hash);
 } else console.log('3. KUSDv2 already present');
 // 4. create+init pool — token0=KUSDv2 (lower address), token1=DC
 const npm=new ethers.Contract(NPM,['function createAndInitializePoolIfNecessary(address,address,uint24,uint160) payable returns (address)','function mint(tuple(address token0,address token1,uint24 fee,int24 tickLower,int24 tickUpper,uint256 amount0Desired,uint256 amount1Desired,uint256 amount0Min,uint256 amount1Min,address recipient,uint256 deadline)) payable returns (uint256,uint128,uint256,uint256)'],dep);
 const t4=await npm.createAndInitializePoolIfNecessary(KUSD,DC,3000,SQRT_1TO1,{gasLimit:5000000});
 const r4=await t4.wait();console.log('4. pool created/initialized, tx',t4.hash);
 // 5. approvals
 await (await kusd.approve(NPM,AMT)).wait();
 await (await dc.approve(NPM,AMT)).wait();
 console.log('5. approvals set');
 // 6. mint full-range position
 const deadline=Math.floor(Date.now()/1000)+1800;
 const t6=await npm.mint({token0:KUSD,token1:DC,fee:3000,tickLower:-887220,tickUpper:887220,amount0Desired:AMT,amount1Desired:AMT,amount0Min:0n,amount1Min:0n,recipient:dep.address,deadline},{gasLimit:1000000});
 const r6=await t6.wait();
 console.log('6. liquidity position minted, tx',t6.hash,'block',r6.blockNumber);
 console.log('final balances — DC:',ethers.formatUnits(await dc.balanceOf(dep.address),6),'KUSDv2:',ethers.formatUnits(await kusd.balanceOf(dep.address),6));
})().catch(e=>{console.log('ERR',e.shortMessage||e.message);process.exit(1)});
