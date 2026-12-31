// KoreNet lock-mint relayer â€” KoreChain <-> Amitis
// Watches bridge-lock custody addresses, signs mint attestations with the
// federation keys it custodies, and submits mintFromLock on the destination.
// HONEST POSTURE: both signer keys per direction are custodied by this one
// service (same fleet custody model as the rest of the estate); the 2-of-2
// contract threshold is enforced on-chain regardless.
const { ethers } = require("ethers");
const fs = require("fs");

const ORACLE_ABI = null; // not needed
const BRIDGE_ABI = [
  "function mintFromLock(uint256,uint256,address,address,uint256,bytes[])",
  "function mintDigest(uint256,uint256,address,address,uint256) view returns (bytes32)",
  "function lockKey(uint256,uint256) view returns (bytes32)",
  "function consumedLocks(bytes32) view returns (bool)",
  "function assetKey(uint256,address) view returns (bytes32)",
  "function registrations(bytes32) view returns (address,uint256,address,bool)"
];
const ERC20_ABI = ["event Transfer(address indexed,address indexed,uint256)"];
const BURN_TOPIC = null; // computed below via iface
const BURN_ABI = ["event BurnForUnlock(uint256 indexed burnId, address indexed wrapped, address indexed burner, uint256 amount, uint256 originChainId, bytes32 originRecipient)",
                  "function transfer(address,uint256) returns (bool)"];

const cfg = {
  korechain: {
    rpc: process.env.KORECHAIN_RPC,
    bridge: process.env.KORECHAIN_BRIDGE,
    lock: process.env.KORECHAIN_LOCK.toLowerCase(),
    chainId: 7777,
    signers: [process.env.KORECHAIN_SIGNER1_KEY, process.env.KORECHAIN_SIGNER2_KEY],
    relayerKey: process.env.KORECHAIN_RELAYER_KEY,
  },
  amitis: {
    rpc: process.env.AMITIS_RPC,
    bridge: process.env.AMITIS_BRIDGE,
    lock: process.env.AMITIS_LOCK.toLowerCase(),
    chainId: 7778,
    signers: [process.env.AMITIS_SIGNER1_KEY, process.env.AMITIS_SIGNER2_KEY],
    relayerKey: process.env.AMITIS_RELAYER_KEY,
  },
};
const ZERO = ethers.ZeroAddress;
const STATE_FILE = "/state/relayer-state.json";

function loadState() {
  try { return JSON.parse(fs.readFileSync(STATE_FILE, "utf8")); } catch { return { korechainBlock: null, amitisBlock: null, seen: {} }; }
}
function saveState(s) {
  fs.writeFileSync(STATE_FILE, JSON.stringify(s));
}

async function relayLock(dst, dstProvider, dstBridge, originChainId, lockId, originToken, recipient, amount, txRef) {
  const lKey = await dstBridge.lockKey(originChainId, lockId);
  if (await dstBridge.consumedLocks(lKey)) { console.log("[skip] consumed", txRef.slice(0, 14)); return; }
  const aKey = await dstBridge.assetKey(originChainId, originToken);
  const reg = await dstBridge.registrations(aKey);
  if (!reg[0] || reg[0] === ZERO) { console.log("[skip] unregistered", txRef.slice(0, 14)); return; }
  const digest = await dstBridge.mintDigest(originChainId, lockId, reg[0], recipient, amount);
  const sigs = [];
  for (const k of dst.signers) {
    const w = new ethers.Wallet(k.replace(/^0x/, ""));
    sigs.push(await w.signMessage(ethers.getBytes(digest)));
  }
  const relayer = new ethers.Wallet(dst.relayerKey.replace(/^0x/, ""), dstProvider);
  const b = dstBridge.connect(relayer);
  try {
    const tx = await b.mintFromLock(originChainId, lockId, originToken, recipient, amount, sigs, { gasLimit: 1500000 });
    const r = await tx.wait();
    if (r.status === 1) console.log("[MINTED]", originChainId, "->", dst.chainId, "amount", amount.toString(), "tx", tx.hash);
    else console.log("[revert-onchain]", txRef.slice(0, 14));
  } catch (e) {
    console.log("[revert]", txRef.slice(0, 14), String(e.shortMessage || e.message).slice(0, 120));
  }
}

async function scanKorechain(state, providers, bridges) {
  const src = providers.korechain, dst = providers.amitis;
  const m1 = process.env.KORECHAIN_M1;
  const head = await src.getBlockNumber();
  let from = state.korechainBlock ? state.korechainBlock + 1 : Math.max(0, head - 500);
  if (from > head) return;
  const iface = new ethers.Interface(ERC20_ABI);
  const topic = iface.getEvent("Transfer").topicHash;
  const logs = await src.getLogs({ address: m1, topics: [topic, null, ethers.zeroPadValue(cfg.korechain.lock, 32)], fromBlock: from, toBlock: head });
  for (const l of logs) {
    const txh = l.transactionHash;
    if (state.seen[txh]) continue;
    const lockId = BigInt(txh);
    const amount = BigInt(l.data);
    const sender = "0x" + l.topics[1].slice(-40);
    console.log("[lock-kc]", txh.slice(0, 14), "amt", amount.toString());
    await relayLock(cfg.amitis, dst, bridges.amitis, 7777, lockId, m1, sender, amount, txh);
    state.seen[txh] = true;
  }
  state.korechainBlock = head;
}

async function scanAmitis(state, providers, bridges) {
  const src = providers.amitis, dst = providers.korechain;
  const head = await src.getBlockNumber();
  let from = state.amitisBlock ? state.amitisBlock + 1 : Math.max(0, head - 500);
  if (from > head) return;
  for (let bn = from; bn <= head; bn++) {
    const blk = await src.getBlock(bn, true);
    if (!blk) continue;
    for (const tx of blk.prefetchedTransactions ?? blk.transactions.map(t => blk.getTransaction(t)) ) {
      const t = typeof tx === "string" ? await src.getTransaction(tx) : tx;
      if (!t || !t.to || t.to.toLowerCase() !== cfg.amitis.lock) continue;
      if (BigInt(t.value) === 0n) continue;
      if (state.seen[t.hash]) continue;
      const lockId = BigInt(t.hash);
      console.log("[lock-am]", t.hash.slice(0, 14), "amt", t.value.toString());
      await relayLock(cfg.korechain, dst, bridges.korechain, 7778, lockId, ZERO, t.from, BigInt(t.value), t.hash);
      state.seen[t.hash] = true;
    }
  }
  state.amitisBlock = head;
}

function initStateAtHead(state, kcHead, amHead) {
  if (state.korechainBlock == null && state.amitisBlock == null && !state.initialized) {
    state.korechainBlock = kcHead; state.amitisBlock = amHead; state.initialized = true;
    console.log("[*] first run — initialized at heads kc", kcHead, "am", amHead, "(historical bootstrap locks excluded by design)");
  }
  return state;
}

async function scanBurns(state, providers) {
  // BurnForUnlock on amitis (WM1 burned) -> release M1 on korechain from the lock
  // BurnForUnlock on korechain (WAMTS burned) -> release native AMTS on amitis from the lock
  const iface = new ethers.Interface(BURN_ABI);
  const topic = iface.getEvent("BurnForUnlock").topicHash;
  for (const side of ["amitis", "korechain"]) {
    const src = providers[side];
    const head = await src.getBlockNumber();
    const key = side + "BurnBlock";
    let from = state[key] ? state[key] + 1 : head; // no historical lookback: bootstrap-era burns out of scope
    if (state[key] == null) { state[key] = head; continue; }
    if (from > head) continue;
    const logs = await src.getLogs({ address: cfg[side].bridge, topics: [topic], fromBlock: from, toBlock: head });
    for (const l of logs) {
      const txh = l.transactionHash + "-" + l.logIndex;
      if (state.seen[txh]) continue;
      const parsed = iface.parseLog({ topics: l.topics, data: l.data });
      const amount = BigInt(parsed.args.amount);
      const recip32 = parsed.args.originRecipient;
      const recipient = "0x" + recip32.slice(-40);
      const origin = side === "amitis" ? "korechain" : "amitis";
      console.log("[burn]", side, "amt", amount.toString(), "-> release on", origin);
      try {
        const lockKey = process.env[origin.toUpperCase() + "_LOCK_KEY"];
        const lockSigner = new ethers.Wallet(lockKey.replace(/^0x/, ""), providers[origin]);
        if (side === "amitis") {
          // release M1 ERC20 on korechain
          const m1 = new ethers.Contract(process.env.KORECHAIN_M1, ["function transfer(address,uint256) returns (bool)"], lockSigner);
          const tx = await m1.transfer(recipient, amount, { gasLimit: 200000 });
          const r = await tx.wait();
          console.log(r.status === 1 ? "[RELEASED] M1 on korechain tx " + tx.hash : "[release-revert]");
        } else {
          // release native AMTS on amitis
          const tx = await lockSigner.sendTransaction({ to: recipient, value: amount, gasLimit: 100000 });
          const r = await tx.wait();
          console.log(r.status === 1 ? "[RELEASED] AMTS on amitis tx " + tx.hash : "[release-revert]");
        }
      } catch (e) {
        console.log("[release-err]", String(e.shortMessage || e.message).slice(0, 120));
      }
      state.seen[txh] = true;
    }
    state[key] = head;
  }
}

(async () => {
  const providers = {
    korechain: new ethers.JsonRpcProvider(cfg.korechain.rpc),
    amitis: new ethers.JsonRpcProvider(cfg.amitis.rpc),
  };
  const bridges = {
    korechain: new ethers.Contract(cfg.korechain.bridge, BRIDGE_ABI, providers.korechain),
    amitis: new ethers.Contract(cfg.amitis.bridge, BRIDGE_ABI, providers.amitis),
  };
  console.log("[*] relayer up; scanning both directions every 20s");
  const bootState = initStateAtHead(loadState(), await providers.korechain.getBlockNumber(), await providers.amitis.getBlockNumber());
  saveState(bootState);
  for (;;) {
    const state = loadState();
    try { await scanKorechain(state, providers, bridges); } catch (e) { console.log("[err-kc]", String(e).slice(0, 120)); }
    try { await scanAmitis(state, providers, bridges); } catch (e) { console.log("[err-am]", String(e).slice(0, 120)); }
    try { await scanBurns(state, providers); } catch (e) { console.log("[err-burn]", String(e).slice(0, 120)); }
    saveState(state);
    await new Promise(r => setTimeout(r, 20000));
  }
})().catch(e => { console.error(e); process.exit(1); });
