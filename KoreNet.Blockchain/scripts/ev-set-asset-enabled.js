// Execute EscrowVault.setAssetEnabled(KUSD, true) on KoreChain (chainId 7777)
// Key material stays in memory only; never printed.
const { ethers } = require('ethers');
const { execSync } = require('child_process');

const RPC = 'https://rpc.korenet.cloud';
const EV = '0x8dcB3Bb941949eD18682e46e16Cad88c72cD61ff';
const KUSD = '0x215B6fb3AbaA85Eb210Eb3990a326d939679Db4f';
const EXPECTED_ADMIN = '0xfe0df97e10f04cb100065334cd2117f01baf6f90';

const EV_ABI = [
  'function setAssetEnabled(address asset, bool enabled)',
  'function assetEnabled(address) view returns (bool)',
  'function hasRole(bytes32,address) view returns (bool)',
  'function paused() view returns (bool)'
];

function getKeyFromK8s() {
  const b64 = execSync('kubectl get secret -n korechain-mainnet korechain-validator-keys -o jsonpath={.data.key0}')
    .toString().trim();
  const hex = Buffer.from(b64, 'base64').toString('utf8').trim();
  return hex.startsWith('0x') ? hex : '0x' + hex;
}

(async () => {
  const provider = new ethers.JsonRpcProvider(RPC);
  const key = getKeyFromK8s();
  const wallet = new ethers.Wallet(key, provider);
  const addr = wallet.address;
  console.log('derived signer address:', addr);
  if (addr.toLowerCase() !== EXPECTED_ADMIN.toLowerCase()) {
    console.error('MISMATCH: derived address is not the expected DEFAULT_ADMIN_ROLE holder. ABORTING.');
    process.exit(1);
  }

  const ev = new ethers.Contract(EV, EV_ABI, wallet);
  const DEFAULT_ADMIN = '0x0000000000000000000000000000000000000000000000000000000000000000';
  const hasAdmin = await ev.hasRole(DEFAULT_ADMIN, addr);
  console.log('hasRole(DEFAULT_ADMIN_ROLE):', hasAdmin);
  if (!hasAdmin) { console.error('signer lacks DEFAULT_ADMIN_ROLE on-chain. ABORTING.'); process.exit(1); }

  const before = await ev.assetEnabled(KUSD);
  console.log('assetEnabled(KUSD) before:', before);
  if (before) { console.log('already enabled — no tx needed'); process.exit(0); }

  const nonce = await provider.getTransactionCount(addr);
  const fee = await provider.getFeeData();
  console.log('nonce:', nonce, 'gasPrice:', fee.gasPrice?.toString());
  const nativeBal = await provider.getBalance(addr);
  console.log('native balance:', ethers.formatEther(nativeBal));

  const tx = await ev.setAssetEnabled(KUSD, true, {
    gasPrice: fee.gasPrice ?? 0n,
    gasLimit: 100000n,
    nonce
  });
  console.log('tx sent:', tx.hash);
  const receipt = await tx.wait();
  console.log('mined in block:', receipt.blockNumber, 'status:', receipt.status);

  const after = await new ethers.Contract(EV, EV_ABI, provider).assetEnabled(KUSD);
  console.log('assetEnabled(KUSD) after:', after);
  console.log(JSON.stringify({ txHash: tx.hash, block: receipt.blockNumber, status: receipt.status, assetEnabled: after }));
})().catch(e => { console.error('FATAL', e.message); process.exit(1); });
