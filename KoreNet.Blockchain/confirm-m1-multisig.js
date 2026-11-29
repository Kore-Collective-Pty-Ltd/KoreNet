// Confirm pending multisig txs 13/14/15 as Bryan (KoreSafe owner #2).
const { ethers } = require("ethers");
const MULTISIG = "0xaf3e508335c7853ba433fa2543fa22db8cfbcec5";
const ABI = [
  "function confirmTransaction(uint256 transactionId)",
  "function isConfirmed(uint256) view returns (bool)",
  "function getConfirmationCount(uint256) view returns (uint256)",
  "function transactionCount() view returns (uint256)",
];
const RPC = process.env.ETH_RPC || "https://eth-pokt.nodies.app";
const KEY = "0x" + "66cecd8ddc3b239c5baf4ccac687d8a684f6fc5ed0ef3fe6732a599751bf635f";

(async () => {
  const p = new ethers.JsonRpcProvider(RPC);
  const w = new ethers.Wallet(KEY, p);
  const ms = new ethers.Contract(MULTISIG, ABI, w);
  console.log("signer:", w.address);
  const bal = await p.getBalance(w.address);
  console.log("ETH balance:", ethers.formatEther(bal));
  const count = await ms.transactionCount();
  console.log("transactionCount:", count.toString());
  for (const id of [13n, 14n, 15n]) {
    const conf = await ms.isConfirmed(id);
    const cc = await ms.getConfirmationCount(id);
    console.log(`txId ${id}: confirmed=${conf} count=${cc}`);
    if (!conf) {
      const tx = await ms.confirmTransaction(id);
      console.log(`  sent ${tx.hash} — waiting…`);
      const rc = await tx.wait();
      console.log(`  mined block ${rc.blockNumber} status=${rc.status}`);
      const conf2 = await ms.isConfirmed(id);
      console.log(`  isConfirmed now: ${conf2}`);
    }
  }
})().catch(e => { console.error("ERR", e.shortMessage || e.message); process.exit(1); });
