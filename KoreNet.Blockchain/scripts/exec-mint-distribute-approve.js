// Execute b) mint, c) transfer, d1) approve on KoreChain. Keys in memory only.
const { ethers } = require('ethers');
const { execSync } = require('child_process');

const RPC = 'https://rpc.korenet.cloud';
const KUSD = '0x215B6fb3AbaA85Eb210Eb3990a326d939679Db4f';
const EV = '0x8dcB3Bb941949eD18682e46e16Cad88c72cD61ff';
const HOLDER = '0xCB749c91246DFE9f197AD64c6DC2b9886FDAF598';
const DEPLOYER = '0xF20C7A7EC13B326736DD34AeB036D4978f17FFc4';
const MINT_AMT = 9990000000000000000000000000n;
const TRANSFER_AMT = 10000000000000000000000000n;
const APPROVE_AMT = 10000000000000000000000000000n;

const KUSD_ABI = [
  'function mint(address to, uint256 amount, string reason)',
  'function transfer(address to, uint256 amount) returns (bool)',
  'function approve(address spender, uint256 amount) returns (bool)',
  'function balanceOf(address) view returns (uint256)',
  'function allowance(address owner, address spender) view returns (uint256)',
  'function totalSupply() view returns (uint256)'
];

function sh(cmd) { return execSync(cmd, { stdio: ['ignore', 'pipe', 'pipe'] }).toString().trim(); }

function getDeployerKey() {
  try {
    const b64 = sh('kubectl get secret -n korenet korechain-besu-keys -o jsonpath={.data.deployer\\.key}');
    const hex = Buffer.from(b64, 'base64').toString('utf8').trim();
    if (/^(0x)?[0-9a-fA-F]{64}$/.test(hex)) return hex.startsWith('0x') ? hex : '0x' + hex;
  } catch (e) {}
  try {
    const b64 = sh('kubectl get secret -n korechain-mainnet korechain-genesis-deploy -o jsonpath={.data.deployerKey}');
    const hex = Buffer.from(b64, 'base64').toString('utf8').trim();
    if (/^(0x)?[0-9a-fA-F]{64}$/.test(hex)) return hex.startsWith('0x') ? hex : '0x' + hex;
  } catch (e) {}
  throw new Error('deployer key not found in k8s');
}

function getHolderKey() {
  const val = sh('az keyvault secret show --vault-name koreconfigsa --name m1-economy-float-wallet --query value -o tsv');
  const obj = JSON.parse(val);
  const hex = String(obj.privateKey).replace(/^0x/i, '');
  if (!/^[0-9a-fA-F]{64}$/.test(hex)) throw new Error('holder key format unexpected');
  return '0x' + hex;
}

(async () => {
  const provider = new ethers.JsonRpcProvider(RPC);
  const deployer = new ethers.Wallet(getDeployerKey(), provider);
  const holder = new ethers.Wallet(getHolderKey(), provider);
  console.log('deployer derived:', deployer.address, deployer.address.toLowerCase() === DEPLOYER.toLowerCase() ? 'MATCH' : 'MISMATCH-ABORT');
  console.log('holder derived:', holder.address, holder.address.toLowerCase() === HOLDER.toLowerCase() ? 'MATCH' : 'MISMATCH-ABORT');
  if (deployer.address.toLowerCase() !== DEPLOYER.toLowerCase() || holder.address.toLowerCase() !== HOLDER.toLowerCase()) process.exit(1);

  const kusdD = new ethers.Contract(KUSD, KUSD_ABI, deployer);
  const kusdH = new ethers.Contract(KUSD, KUSD_ABI, holder);
  const kusdR = new ethers.Contract(KUSD, KUSD_ABI, provider);

  console.log('pre: totalSupply', (await kusdR.totalSupply()).toString(), 'holderBal', (await kusdR.balanceOf(HOLDER)).toString());

  // b) mint
  console.log('--- b) mint 9.99B to holder');
  const txb = await kusdD.mint(HOLDER, MINT_AMT, 'M1 economy float distribution for lock-mint corridor', { gasPrice: 0, gasLimit: 300000n });
  console.log('tx sent:', txb.hash);
  const rb = await txb.wait();
  console.log('b status:', rb.status, 'block:', rb.blockNumber);
  if (rb.status !== 1) { console.error('MINT FAILED — halting'); process.exit(1); }

  // c) transfer existing 10M
  console.log('--- c) transfer 10M deployer->holder');
  const txc = await kusdD.transfer(HOLDER, TRANSFER_AMT, { gasPrice: 0, gasLimit: 200000n });
  console.log('tx sent:', txc.hash);
  const rc = await txc.wait();
  console.log('c status:', rc.status, 'block:', rc.blockNumber);
  if (rc.status !== 1) { console.error('TRANSFER FAILED — halting'); process.exit(1); }

  const hb = await kusdR.balanceOf(HOLDER);
  console.log('holder balance now:', hb.toString(), '=', ethers.formatUnits(hb, 18), 'KUSD');
  if (hb !== APPROVE_AMT) console.warn('NOTE: holder balance != exactly 1e28');

  // d1) approve
  console.log('--- d1) holder approve EV for 1e28');
  const txd = await kusdH.approve(EV, APPROVE_AMT, { gasPrice: 0, gasLimit: 200000n });
  console.log('tx sent:', txd.hash);
  const rd = await txd.wait();
  console.log('d1 status:', rd.status, 'block:', rd.blockNumber);
  if (rd.status !== 1) { console.error('APPROVE FAILED — halting'); process.exit(1); }

  const alw = await kusdR.allowance(HOLDER, EV);
  console.log('allowance(holder,EV):', alw.toString());
  console.log('RESULT', JSON.stringify({ mint: txb.hash, transfer: txc.hash, approve: txd.hash, holderBalance: hb.toString(), allowance: alw.toString(), supply: (await kusdR.totalSupply()).toString() }));
})().catch(e => { console.error('FATAL', e.message); process.exit(1); });
