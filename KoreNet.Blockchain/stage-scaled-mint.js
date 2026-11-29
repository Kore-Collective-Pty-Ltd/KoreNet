// Stage + execute a SCALED KUSDv2/USDT V3 mint on treasury multisig
// 0xaf3e5083...cec5 (2-of-3) for the OVEX-funded path (~R3M ZAR -> ~169k USDT).
//
// Approvals from txs 13/14 (100.5M/100M) already cover any smaller mint —
// this submits ONLY the mint (next txId) as owner #1, then confirms as Bryan.
//
// Usage:
//   node stage-scaled-mint.js quote            -> preview amounts, no submit
//   node stage-scaled-mint.js submit <usdt>    -> owner#1 submitTransaction (USDT units, e.g. 169000)
//   node stage-scaled-mint.js confirm <txId>   -> Bryan confirmTransaction(txId)
//   node stage-scaled-mint.js run <usdt>       -> submit + confirm + verify (after funding)
//
// Env: MS_OWNER_KEY (64-hex, from korechain-genesis-deploy adminKey),
//      ETH_RPC, KUSDV2_PER_USDT (default 1.005), SAFETY (default 0.97 -> desired = USDT*SAFETY)
const { ethers } = require("ethers");
const { execSync } = require("child_process");
const crypto = require("crypto");

const ETH_RPC = process.env.ETH_RPC || "https://ethereum-rpc.publicnode.com";
const KV = "koreconfigsa";
const MULTISIG = "0xaf3e508335c7853ba433fa2543fa22db8cfbcec5";
const KUSDV2 = "0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1";
const USDT = "0xdAC17F958D2ee523a2206206994597C13D831ec7";
const NPM = "0xC36442b4a4522E871399CD717aBDD847Ab11FE88";
const POOL = "0x4219457EF303F8d8ed3072E5BDDd7263FF5379B9";
const FEE = 500, TICK_LOWER = -100, TICK_UPPER = 0;
const RATIO = parseFloat(process.env.KUSDV2_PER_USDT || "1.005");
const SAFETY = parseFloat(process.env.SAFETY || "0.97");

const MS_ABI = [
  "function getOwners() view returns (address[])",
  "function required() view returns (uint256)",
  "function transactionCount() view returns (uint256)",
  "function submitTransaction(address,uint256,bytes) returns (uint256)",
  "function confirmTransaction(uint256)",
  "function isConfirmed(uint256) view returns (bool)",
  "function transactions(uint256) view returns (address,uint256,bytes,bool)",
  "event Submission(uint256 indexed transactionId)",
];
const ERC20_ABI = ["function balanceOf(address) view returns (uint256)"];
const POOL_ABI = ["function liquidity() view returns (uint128)", "function slot0() view returns (uint160,int24,uint16,uint16,uint16,uint8,bool)"];
const IFACE = new ethers.Interface([
  "function mint((address token0,address token1,uint24 fee,int24 tickLower,int24 tickUpper,uint256 amount0Desired,uint256 amount1Desired,uint256 amount0Min,uint256 amount1Min,address recipient,uint256 deadline)) returns (uint256,uint128,uint256,uint256)",
  "function submitTransaction(address,uint256,bytes) returns (uint256)",
]);

function amounts(usdtHuman) {
  // desired USDT capped at SAFETY*expected so a slightly-low deposit can't revert
  const usdt = ethers.parseUnits((usdtHuman * SAFETY).toFixed(6), 6);
  const kusd = ethers.parseUnits((usdtHuman * RATIO * SAFETY).toFixed(6), 6);
  return { usdt, kusd };
}
function mintData(usdt, kusd) {
  return IFACE.encodeFunctionData("mint", [{
    token0: KUSDV2, token1: USDT, fee: FEE, tickLower: TICK_LOWER, tickUpper: TICK_UPPER,
    amount0Desired: kusd, amount1Desired: usdt, amount0Min: 0n, amount1Min: 0n,
    recipient: MULTISIG, deadline: BigInt(Math.floor(Date.now() / 1000) + 30 * 86400),
  }]);
}
function ownerKey() {
  const k = process.env.MS_OWNER_KEY;
  if (!k) throw new Error("MS_OWNER_KEY required");
  return k.startsWith("0x") ? k : "0x" + k;
}
function kv(n) { return execSync(`az keyvault secret show --vault-name ${KV} --name ${n} --query value -o tsv`, { encoding: "utf8" }).trim(); }
function bryanKey() {
  const ks = JSON.parse(kv("cosignatory-bryan-maiden-koresafe-keystore"));
  const raw = kv("bryan-maiden-lick-key").trim();
  const hex = raw.startsWith("0x") ? raw.slice(2) : raw;
  let lick; try { lick = Buffer.from(hex, "hex"); } catch { lick = Buffer.from(raw, "utf8"); }
  const evm = ks.entries.find(e => e.address_type === "EVM" || e.chain === "EVM");
  const nonce = Buffer.from(evm.encrypted_private_key.nonce_b64, "base64");
  const ct = Buffer.from(evm.encrypted_private_key.ciphertext_b64, "base64");
  const info = Buffer.from(evm.encrypted_private_key.kdf_info_b64, "base64");
  const encKey = crypto.hkdfSync("sha256", lick, nonce, info, 32);
  const d = crypto.createDecipheriv("aes-256-gcm", encKey, nonce.subarray(0, 12));
  d.setAAD(info);
  const key = "0x" + Buffer.concat([d.update(ct), d.final()]).toString("hex");
  const w = new ethers.Wallet(key);
  if (w.address.toLowerCase() !== "0xfded8728b1fd7518be6e0945f14bef342c242721") throw new Error("key mismatch");
  return key;
}

(async () => {
  const [cmd, arg] = process.argv.slice(2);
  const ep = new ethers.JsonRpcProvider(ETH_RPC);
  const ms = new ethers.Contract(MULTISIG, MS_ABI, ep);
  const usdt = new ethers.Contract(USDT, ERC20_ABI, ep);
  const kusd = new ethers.Contract(KUSDV2, ERC20_ABI, ep);
  const pool = new ethers.Contract(POOL, POOL_ABI, ep);

  if (cmd === "quote") {
    const usdtHuman = parseFloat(arg || "169000");
    const { usdt: u, kusd: k } = amounts(usdtHuman);
    console.log(`target USDT=${usdtHuman} -> desired USDT=${ethers.formatUnits(u, 6)} KUSDv2=${ethers.formatUnits(k, 6)} (ratio ${RATIO}, safety ${SAFETY})`);
    const [msU, msK, s0, l0] = await Promise.all([usdt.balanceOf(MULTISIG), kusd.balanceOf(MULTISIG), pool.slot0(), pool.liquidity()]);
    console.log(`multisig USDT=${ethers.formatUnits(msU, 6)} KUSDv2=${ethers.formatUnits(msK, 6)} | pool tick=${s0[1]} activeLiq=${l0}`);
    console.log(`next txId=${await ms.transactionCount()}`);
    return;
  }

  if (cmd === "submit") {
    const usdtHuman = parseFloat(arg);
    if (!usdtHuman) throw new Error("usage: submit <usdtHuman>");
    const { usdt: u, kusd: k } = amounts(usdtHuman);
    const data = mintData(u, k);
    const w = new ethers.Wallet(ownerKey(), ep);
    const owners = await ms.getOwners();
    if (!owners.map(o => o.toLowerCase()).includes(w.address.toLowerCase())) throw new Error("not an owner");
    console.log(`submitting mint: USDT=${ethers.formatUnits(u, 6)} KUSDv2=${ethers.formatUnits(k, 6)} as ${w.address}`);
    const msW = ms.connect(w);
    const tx = await msW.submitTransaction(NPM, 0, data, { maxFeePerGas: ethers.parseUnits("3", "gwei"), maxPriorityFeePerGas: ethers.parseUnits("0.5", "gwei") });
    const rc = await tx.wait();
    const ev = rc.logs.map(l => { try { return ms.interface.parseLog(l); } catch { return null; } }).find(e => e && e.name === "Submission");
    console.log(`submitted txId=${ev ? ev.args.transactionId.toString() : "?"} hash=${rc.hash}`);
    return;
  }

  if (cmd === "confirm") {
    const txId = BigInt(arg);
    const w = new ethers.Wallet(bryanKey(), ep);
    console.log("signing as", w.address);
    const tx = await ms.connect(w).confirmTransaction(txId, { gasLimit: 300000n });
    const rc = await tx.wait();
    console.log("mined", rc.blockNumber, "status", rc.status);
    if (rc.status !== 1) throw new Error("confirm reverted — check funding vs mint params");
    const [, , , executed] = await ms.transactions(txId);
    const [s1, l1] = await Promise.all([pool.slot0(), pool.liquidity()]);
    console.log(`executed=${executed} activeLiq=${l1} tick=${s1[1]}`);
    console.log(executed && l1 > 0n ? "M1 LIQUIDITY LIVE" : "executed but liquidity 0 — investigate");
    return;
  }

  if (cmd === "run") {
    const usdtHuman = parseFloat(arg);
    if (!usdtHuman) throw new Error("usage: run <usdtHuman>");
    process.argv[2] = "submit"; process.argv[3] = arg;
    // submit then confirm
    const { usdt: u } = amounts(usdtHuman);
    const w1 = new ethers.Wallet(ownerKey(), ep);
    const data = mintData(...Object.values(amounts(usdtHuman)));
    const msW = ms.connect(w1);
    const tx = await msW.submitTransaction(NPM, 0, data, { maxFeePerGas: ethers.parseUnits("3", "gwei"), maxPriorityFeePerGas: ethers.parseUnits("0.5", "gwei") });
    const rc = await tx.wait();
    const ev = rc.logs.map(l => { try { return ms.interface.parseLog(l); } catch { return null; } }).find(e => e && e.name === "Submission");
    const txId = ev.args.transactionId;
    console.log(`submitted txId=${txId} — USDT desired=${ethers.formatUnits(u, 6)}; need multisig USDT >= that`);
    const [msU] = await Promise.all([usdt.balanceOf(MULTISIG)]);
    if (msU < u) { console.log(`WAITING: multisig USDT=${ethers.formatUnits(msU, 6)} < desired ${ethers.formatUnits(u, 6)} — confirm later with: node stage-scaled-mint.js confirm ${txId}`); return; }
    const w2 = new ethers.Wallet(bryanKey(), ep);
    const c = await ms.connect(w2).confirmTransaction(txId, { gasLimit: 300000n });
    const crc = await c.wait();
    console.log("confirm mined", crc.blockNumber, "status", crc.status);
    const [, , , ex] = await ms.transactions(txId);
    const l1 = await pool.liquidity();
    console.log(`executed=${ex} activeLiq=${l1}`);
    return;
  }

  console.log("commands: quote [usdt] | submit <usdt> | confirm <txId> | run <usdt>");
})().catch(e => { console.error("ERR", e.shortMessage || e.message); process.exit(1); });
