const { ethers } = require("ethers");
const MULTISIG = "0xaf3e508335c7853ba433fa2543fa22db8cfbcec5";
const ABI = [
  "function confirmTransaction(uint256 transactionId)",
  "function isConfirmed(uint256) view returns (bool)",
];
const p = new ethers.JsonRpcProvider("https://eth-pokt.nodies.app");
const w = new ethers.Wallet("0x66cecd8ddc3b239c5baf4ccac687d8a684f6fc5ed0ef3fe6732a599751bf635f", p);
const ms = new ethers.Contract(MULTISIG, ABI, w);
(async () => {
  console.log("isConfirmed(15):", await ms.isConfirmed(15n));
  const fee = await p.getFeeData();
  const tx = await ms.confirmTransaction(15n, {
    gasLimit: 200000n,
    maxFeePerGas: (fee.maxFeePerGas || fee.gasPrice || 0n) * 2n,
    maxPriorityFeePerGas: fee.maxPriorityFeePerGas || 0n,
  });
  console.log("sent", tx.hash);
  const rc = await tx.wait();
  console.log("mined block", rc.blockNumber, "status", rc.status, "gasUsed", rc.gasUsed.toString());
  console.log("isConfirmed(15):", await ms.isConfirmed(15n));
})().catch(e => { console.error("ERR", e.shortMessage || e.message); process.exit(1); });
