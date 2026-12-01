const { ethers } = require("ethers");
const { execSync } = require("child_process");

const TARGETS = {
  "0xfded8728b1fd7518be6e0945f14bef342c242721": "BRYAN",
  "0xaf4ca70896efcbd6a02cc1ba64fe6f2631281a1e": "GUY",
  "0xed157efd": "OWNER1-prefix",
};

function b64(s){ return Buffer.from(s,'base64').toString('utf8').trim(); }
function getKeys(ns, name){
  try {
    const out = execSync(`kubectl get secret ${name} -n ${ns} -o jsonpath={.data}`,{encoding:'utf8'});
    const d = JSON.parse(out);
    return Object.entries(d).map(([k,v])=>({secret:`${ns}/${name}`,key:k,val:b64(v)}));
  } catch(e){ return []; }
}

const secrets = [
  ["korechain-mainnet","korechain-genesis-deploy"],
  ["korechain-mainnet","m1-genesis-deployer"],
  ["korenet-copilot","korechain-genesis-deploy"],
  ["korenet","korechain-genesis-deploy"],
  ["korenet","korechain-besu-keys"],
  ["korenet","korechain-monetary-operator"],
  ["korechain-mainnet","korechain-validator-keys"],
  ["korenet","korenet-secrets"],
];

for (const [ns,name] of secrets){
  for (const {secret,key,val} of getKeys(ns,name)){
    if (!/key|private|secret|seed|mnemonic/i.test(key) && !/^[0-9a-fA-F]{64}$/.test(val.replace(/^0x/,''))) continue;
    const hex = val.replace(/^0x/,'').trim();
    if (!/^[0-9a-fA-F]{64}$/.test(hex)) { console.log(`${secret} :: ${key} -> (not raw 32B hex, len ${hex.length})`); continue; }
    try {
      const addr = new ethers.Wallet('0x'+hex).address.toLowerCase();
      const tag = TARGETS[addr] || (addr.startsWith('0xed157efd') ? 'OWNER1?' : '');
      console.log(`${secret} :: ${key} -> ${addr} ${tag}`);
    } catch(e){ console.log(`${secret} :: ${key} -> derive fail`); }
  }
}
