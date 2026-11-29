// KUSDv2 ERC-20 transfers from the KoreCosignatoryMultisig (2-of-3) to the
// Cyrus Technology beneficiary Safe on Ethereum.
//   leg1: 229,758.017133 KUSDv2  (ZAR 4,000,000.00 @ USD/ZAR 17.409621, GAB
//         instruction GFS-09406eac-0e50-4397-9832-ce6efb8a6f76)
//   leg2: 9,500,000.000000 KUSDv2 (USD 9.5M Cyrus settlement counterpart)
//
//   dry-run (default):  node rb_kusdv2_transfer_to_cyrus.js
//   execute:            EXECUTE=1 MULTISIG_SUBMITTER_KEY=.. MULTISIG_CONFIRMER_KEY=..
//                       node rb_kusdv2_transfer_to_cyrus.js
const { ethers } = require("ethers");
const fs = require("fs");
const path = require("path");

const ETH_RPC = process.env.ETH_RPC || "https://ethereum-rpc.publicnode.com";
const DRY = !process.env.EXECUTE;

const MULTISIG = "0xaf3e508335c7853ba433fa2543fa22db8cfbcec5";
const KUSDV2 = "0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1";
const TO = "0xBd74d25BB7ABE7C958c6be0A85efa0E3bC05b76A"; // Cyrus beneficiary Safe

const LEGS = [
  { leg: "ZAR-4000000-EQUIV", counterpartRunbook: "RB-GAB-CYRUS-ZAR-4000000-001",
    gabInstructionId: "GFS-09406eac-0e50-4397-9832-ce6efb8a6f76",
    amountUnits: 229758017133n, zarEquivalent: "4000000.00 ZAR @ 17.409621" },
  { leg: "USD-9500000-EQUIV", counterpartRunbook: "RB-GAB-CYRUS-USD-9500000-001",
    gabInstructionId: "GFS-13a9df67-3bd4-4387-8950-e90901ef2182",
    amountUnits: 9500000000000n, zarEquivalent: "9,500,000 USD (1:1 KUSDv2)" },
];

const ERC20_ABI = [
  "function transfer(address to, uint256 amount) returns (bool)",
  "function balanceOf(address) view returns (uint256)",
];
const MULTISIG_ABI = [
  "function getOwners() view returns (address[])",
  "function required() view returns (uint256)",
  "function transactionCount() view returns (uint256)",
  "function submitTransaction(address destination, uint256 value, bytes data) returns (uint256)",
  "function confirmTransaction(uint256 transactionId)",
  "function executeTransaction(uint256 transactionId)",
  "function isConfirmed(uint256) view returns (bool)",
  "event Submission(uint256 indexed transactionId)",
];

async function main() {
  const ep = new ethers.JsonRpcProvider(ETH_RPC);
  const out = {
    at: new Date().toISOString(), dryRun: DRY,
    destination: { address: TO, note: "Cyrus Technology beneficiary Safe (SafeProxy, Etherscan-verified)" },
    chainHead: Number(await ep.getBlockNumber()), legs: [],
  };

  const ms = new ethers.Contract(MULTISIG, MULTISIG_ABI, ep);
  const token = new ethers.Contract(KUSDV2, ERC20_ABI, ep);
  const owners = await ms.getOwners();
  const required = Number(await ms.required());
  const toCode = await ep.getCode(TO);
  out.multisig = { address: MULTISIG, owners, required, transactionCount: Number(await ms.transactionCount()) };
  out.destination.code = toCode === "0x" ? "EOA" : `CONTRACT (${toCode.length}b — Safe proxy expected)`;

  const msBal = await token.balanceOf(MULTISIG);
  const toBalBefore = await token.balanceOf(TO);
  out.balances = { multisigKusdv2Before: ethers.formatUnits(msBal, 6), destKusdv2Before: ethers.formatUnits(toBalBefore, 6) };

  const total = LEGS.reduce((a, l) => a + l.amountUnits, 0n);
  if (msBal < total) throw new Error(`insufficient KUSDv2: need ${ethers.formatUnits(total, 6)} have ${ethers.formatUnits(msBal, 6)}`);

  let ownerA, ownerB;
  if (!DRY) {
    ownerA = new ethers.Wallet(process.env.MULTISIG_SUBMITTER_KEY, ep);
    ownerB = new ethers.Wallet(process.env.MULTISIG_CONFIRMER_KEY, ep);
    const lower = owners.map((o) => o.toLowerCase());
    for (const [k, w] of [["SUBMITTER", ownerA], ["CONFIRMER", ownerB]]) {
      if (!lower.includes(w.address.toLowerCase()))
        throw new Error(`MULTISIG_${k}_KEY not a multisig owner: ${w.address}`);
    }
    if (ownerA.address === ownerB.address)
      throw new Error("submitter and confirmer must be DISTINCT owners");
    for (const [label, w] of [["submitter", ownerA], ["confirmer", ownerB]]) {
      const bal = await ep.getBalance(w.address);
      out.exec = out.exec || {};
      out.exec[label] = { address: w.address, eth: ethers.formatEther(bal) };
      if (bal < ethers.parseEther("0.0002"))
        throw new Error(`${label} low gas: ${w.address} = ${ethers.formatEther(bal)} ETH`);
    }
    out.exec.txs = [];
  }

  const erc20 = new ethers.Interface(ERC20_ABI);
  for (const leg of LEGS) {
    const rec = {
      ...leg, amountUnits: leg.amountUnits.toString(),
      amountFormatted: ethers.formatUnits(leg.amountUnits, 6),
      calldata: erc20.encodeFunctionData("transfer", [TO, leg.amountUnits]),
    };
    if (!DRY) {
      const g = {
        maxFeePerGas: ethers.parseUnits(process.env.ETH_MAX_FEE_GWEI || "1", "gwei"),
        maxPriorityFeePerGas: ethers.parseUnits(process.env.ETH_TIP_GWEI || "0.05", "gwei"),
      };
      const msA = ms.connect(ownerA), msB = ms.connect(ownerB);
      const stx = await msA.submitTransaction(KUSDV2, 0, rec.calldata, g);
      const src2 = await stx.wait();
      const ev = src2.logs.map((l) => { try { return ms.interface.parseLog(l); } catch { return null; } })
        .find((e) => e && e.name === "Submission");
      const txId = Number(ev.args.transactionId);
      const ctx2 = await msB.confirmTransaction(txId, g);
      const crc = await ctx2.wait();
      rec.submitTx = src2.hash; rec.txId = txId; rec.confirmTx = crc.hash;
      const conf = await ms.isConfirmed(txId).catch(() => false);
      if (conf) {
        try {
          const etx = await msB.executeTransaction(txId, { ...g, gasLimit: 2500000 });
          const erc = await etx.wait();
          rec.executeTx = erc.hash;
        } catch { /* auto-executed */ }
      }
      out.exec.txs.push({ leg: leg.leg, txId, submitTx: rec.submitTx, confirmTx: rec.confirmTx, executeTx: rec.executeTx });
    }
    out.legs.push(rec);
  }

  if (!DRY) {
    const msBalAfter = await token.balanceOf(MULTISIG);
    const toBalAfter = await token.balanceOf(TO);
    out.balances.multisigKusdv2After = ethers.formatUnits(msBalAfter, 6);
    out.balances.destKusdv2After = ethers.formatUnits(toBalAfter, 6);
    out.balances.destDelta = ethers.formatUnits(toBalAfter - toBalBefore, 6);
    if (toBalAfter - toBalBefore !== total)
      throw new Error(`post-balance mismatch: delta=${ethers.formatUnits(toBalAfter - toBalBefore, 6)} expected ${ethers.formatUnits(total, 6)}`);
  }

  const f = path.join(__dirname, "evidence", "ethereum-estate",
    `kusdv2-cyrus-safe-transfers-${Date.now()}.json`);
  fs.mkdirSync(path.dirname(f), { recursive: true });
  fs.writeFileSync(f, JSON.stringify(out, null, 2));
  console.log(JSON.stringify(out, null, 2));
  console.log("evidence:", f);
}

main().catch((e) => { console.error("FAIL:", (e.message || String(e)).slice(0, 400)); process.exit(1); });
