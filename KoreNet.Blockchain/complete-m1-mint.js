// Complete the M1 liquidity mint once the multisig is funded with USDT.
//
// txId 15 (NPM.mint V3 KUSDv2/USDT [-100,0] fee=500, ~100.5M KUSDv2 + 100M USDT)
// is submitted on multisig 0xaf3e5083...cec5 with 1/2 confirmations (owner #1).
// This script:
//   1. Verifies multisig USDT balance covers the mint
//   2. Confirms txId 15 as Bryan (KoreSafe owner 0xfded...2721)
//   3. Waits for auto-execution and verifies the new position went live
//
// Bryan's EVM key is resolved at runtime from Azure Key Vault:
//   cosignatory-bryan-maiden-koresafe-keystore (AES-256-GCM, HKDF-SHA256)
//   unwrapped with bryan-maiden-lick-key. No key material is stored on disk.
//
// Env: ETH_RPC (default publicnode), MIN_USDT (default 100000000).
const { ethers } = require("ethers");
const crypto = require("crypto");
const { execSync } = require("child_process");

const KV = "koreconfigsa";
const MULTISIG = "0xaf3e508335c7853ba433fa2543fa22db8cfbcec5";
const USDT = "0xdAC17F958D2ee523a2206206994597C13D831ec7";
const NPM = "0xC36442b4a4522E871399CD717aBDD847Ab11FE88";
const POOL = "0x4219457EF303F8d8ed3072E5BDDd7263FF5379B9";
const MIN_USDT = BigInt(process.env.MIN_USDT || "100000000000000"); // 100M USDT (6dp)
const RPC = process.env.ETH_RPC || "https://ethereum-rpc.publicnode.com";

const MS_ABI = [
  "function confirmTransaction(uint256)",
  "function isConfirmed(uint256) view returns (bool)",
  "function transactions(uint256) view returns (address,uint256,bytes,bool)",
];
const ERC20_ABI = ["function balanceOf(address) view returns (uint256)"];
const POOL_ABI = ["function liquidity() view returns (uint128)", "function slot0() view returns (uint160,int24,uint16,uint16,uint16,uint8,bool)"];

function kv(secret) {
  return execSync(
    `az keyvault secret show --vault-name ${KV} --name ${secret} --query value -o tsv`,
    { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] }
  ).trim();
}

function resolveLickKey(raw) {
  const s = raw.trim();
  const hex = s.startsWith("0x") ? s.slice(2) : s;
  try { return Buffer.from(hex, "hex"); } catch { return Buffer.from(s, "utf8"); }
}

function decryptEntry(entry, hmacKey) {
  const epk = entry.encrypted_private_key;
  const nonce = Buffer.from(epk.nonce_b64, "base64");
  const ct = Buffer.from(epk.ciphertext_b64, "base64");
  const info = Buffer.from(epk.kdf_info_b64, "base64");
  const encKey = crypto.hkdfSync("sha256", hmacKey, nonce, info, 32);
  const d = crypto.createDecipheriv("aes-256-gcm", encKey, nonce.subarray(0, 12));
  d.setAAD(info);
  const pt = Buffer.concat([d.update(ct), d.final()]);
  return "0x" + pt.toString("hex");
}

function bryanKey() {
  const ks = JSON.parse(kv("cosignatory-bryan-maiden-koresafe-keystore"));
  const lick = resolveLickKey(kv("bryan-maiden-lick-key"));
  const evm = ks.entries.find((e) => e.address_type === "EVM" || e.chain === "EVM");
  const key = decryptEntry(evm, lick);
  const w = new ethers.Wallet(key);
  if (w.address.toLowerCase() !== "0xfded8728b1fd7518be6e0945f14bef342c242721")
    throw new Error("decrypted key does not match Bryan's owner address");
  return key;
}

(async () => {
  const p = new ethers.JsonRpcProvider(RPC);
  const ms = new ethers.Contract(MULTISIG, MS_ABI, p);
  const usdt = new ethers.Contract(USDT, ERC20_ABI, p);
  const pool = new ethers.Contract(POOL, POOL_ABI, p);

  const [msUsdt, msKusd] = await Promise.all([
    usdt.balanceOf(MULTISIG),
    new ethers.Contract("0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1", ERC20_ABI, p).balanceOf(MULTISIG),
  ]);
  console.log(`multisig USDT=${ethers.formatUnits(msUsdt, 6)} KUSDv2=${ethers.formatUnits(msKusd, 6)}`);
  const [slot0, liq0] = await Promise.all([pool.slot0(), pool.liquidity()]);
  console.log(`pool tick=${slot0[1]} activeLiq=${liq0}`);

  const [, , , executed] = await ms.transactions(15n);
  const alreadyConfirmed = await ms.isConfirmed(15n);
  console.log(`tx15 executed=${executed} isConfirmed=${alreadyConfirmed}`);
  if (executed || alreadyConfirmed) { console.log("already done"); return; }

  if (msUsdt < MIN_USDT) {
    console.log(`BLOCKED: need >= ${ethers.formatUnits(MIN_USDT, 6)} USDT at multisig, have ${ethers.formatUnits(msUsdt, 6)}`);
    process.exit(2);
  }

  const key = bryanKey();
  const w = new ethers.Wallet(key, p);
  const msW = new ethers.Contract(MULTISIG, MS_ABI, w);
  console.log("signing as", w.address, "ETH", ethers.formatEther(await p.getBalance(w.address)));

  const tx = await msW.confirmTransaction(15n, { gasLimit: 300000n });
  console.log("confirm sent", tx.hash);
  const rc = await tx.wait();
  console.log("mined", rc.blockNumber, "status", rc.status);
  if (rc.status !== 1) throw new Error("confirm tx reverted — check USDT amount vs mint params");

  const [, , , exec2] = await ms.transactions(15n);
  const [slot1, liq1] = await Promise.all([pool.slot0(), pool.liquidity()]);
  console.log(`tx15 executed=${exec2} | pool activeLiq ${liq0} -> ${liq1} tick=${slot1[1]}`);
  console.log(exec2 && liq1 > 0n ? "M1 LIQUIDITY LIVE" : "mint executed but pool liquidity still 0 — investigate");
})().catch((e) => { console.error("ERR", e.shortMessage || e.message); process.exit(1); });
