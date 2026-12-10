// Wake-up tx for KoreChain (chainId 7777, Clique, createemptyblocks=false).
// Sends a 0-value self-transfer from a funded genesis validator account to
// force the chain to seal a block and prove liveness.
// Usage: KC_KEY=<64-hex-private-key> node kc-wake-tx.js [dryrun]
const { ethers } = require("ethers");

const RPC = process.env.KC_RPC || "http://localhost:18545";
const key = process.env.KC_KEY;
if (!key) { console.error("KC_KEY env required"); process.exit(1); }

(async () => {
  const provider = new ethers.JsonRpcProvider(RPC, 7777, { staticNetwork: true });
  const wallet = new ethers.Wallet("0x" + key.replace(/^0x/, ""), provider);
  console.log("derived address:", wallet.address);
  console.log("expected        : 0xfe0Df97e10f04CB100065334CD2117F01bAF6f90");

  const balance = await provider.getBalance(wallet.address);
  const block = await provider.getBlockNumber();
  console.log("block:", block, "| balance(wei):", balance.toString());

  if (process.argv[2] === "dryrun") { console.log("dryrun - not sending"); return; }

  // 0-value self-transfer; gasPrice 0 (zeroBaseFee chain, BESU_MIN_GAS_PRICE=0)
  const tx = await wallet.sendTransaction({
    to: wallet.address,
    value: 0,
    gasLimit: 21000,
    gasPrice: 0,
    nonce: await provider.getTransactionCount(wallet.address, "pending"),
    chainId: 7777,
  });
  console.log("tx sent:", tx.hash);
  const receipt = await tx.wait(1, 120000);
  console.log("mined in block:", receipt.blockNumber, "status:", receipt.status);
})().catch((e) => { console.error("ERR:", e.message || e); process.exit(1); });
