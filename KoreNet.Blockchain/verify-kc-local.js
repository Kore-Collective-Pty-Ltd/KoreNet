const fs=require('fs'),path=require('path');
const EX="https://explorer.korenet.cloud";const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const targets=[["contracts_v2/MonetaryLayerV2.sol","MonetaryLayerV2","0x2cC708B1dc8A0c323bFd30fc8b1e4a335919deb4"],["contracts/bridge/LockMintBridge.sol","LockMintBridge","0x71227fB374D6Ad79CcbC93769d305DA6aC737c7e"]];
const infos=fs.readdirSync('artifacts/build-info').map(f=>path.join('artifacts/build-info',f));
(async()=>{for(const [src,cn,addr] of targets){
 const bi=infos.map(f=>JSON.parse(fs.readFileSync(f,'utf8'))).find(b=>b.output.contracts?.[src]?.[cn]);
 if(!bi){console.log(cn,'no local build-info for',src);continue;}
 const meta=JSON.parse(bi.output.contracts[src][cn].metadata);const inp=JSON.parse(JSON.stringify(bi.input));
 inp.sources=Object.fromEntries(Object.keys(meta.sources).map(k=>[k,bi.input.sources[k]]));
 const kc=(await (await fetch(`${EX}/api/v2/smart-contracts/${addr}`)).json()).creation_bytecode.toLowerCase();
 const local=('0x'+bi.output.contracts[src][cn].evm.bytecode.object).toLowerCase();
 const strip=h=>h.slice(0,h.length-106);
 console.log(cn,'local solc',bi.solcLongVersion,'| init len kc',kc.length,'local',local.length,'| prefix(minus metadata) match',kc.startsWith(strip(local)));
 const args=kc.length>local.length?kc.slice(local.length):'';
 const body=new URLSearchParams({codeformat:"solidity-standard-json-input",contractaddress:addr,contractname:`${src}:${cn}`,compilerversion:"v"+bi.solcLongVersion,constructorArguements:args,sourceCode:JSON.stringify(inp)});
 const sub=await (await fetch(`${EX}/api?module=contract&action=verifysourcecode`,{method:"POST",body})).json();let st;
 for(let i=0;i<12;i++){await sleep(15000);st=(await (await fetch(`${EX}/api?module=contract&action=checkverifystatus&guid=${sub.result}`)).json()).result;if(!/Pending/.test(st))break;}
 console.log(cn,'->',st);
}})().catch(e=>console.log('ERR',e.message));
