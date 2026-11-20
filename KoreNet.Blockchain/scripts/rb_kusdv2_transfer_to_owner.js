// RB-KUSDV2-CYRUS-ZAR-EQUIV-001 — KUSDv2 ERC-20 transfer from the
// KoreCosignatoryMultisig (2-of-3) to the owner destination wallet.
// Internal/DLT leg counterpart to RB-GAB-CYRUS-ZAR-4000000-001 (GAB fiat
// instruction GFS-09406eac-0e50-4397-9832-ce6efb8a6f76, AWAITING_SETTLEMENT).
//
//   dry-run (default):  node rb_kusdv2_transfer_to_owner.js
//   execute:            EXECUTE=1 MULTISIG_SUBMITTER_KEY=.. MULTISIG_CONFIRMER_KEY=..
//                       ETH_DEPLOYER_KEY=.. node rb_kusdv2_transfer_to_owner.js
//
// Amount is fixed by the runbook spec: ZAR 4,000,000.00 converted at the
// recorded USD/ZAR rate 17.409621 (2026-11-20) = 229,758.017133 KUSDv2.
const { ethers } = require("ethers");
const fs = require("fs");
const path = require("path");

const ETH_RPC = process.env.ETH_RPC || "https://ethereum-rpc.publicnode.com";
const DRY = !process.env.EXECUTE;

const MULTISIG = "0xaf3e508335c7853ba433fa2543fa22db8cfbcec5";
const KUSDV2 = "0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1";
const TO = "0xaAC15c77540e62dB653AbEBEe2852E2f4C00567f"; // owner_wallet (canonical registry)
const AMOUNT_UNITS = 229758017133n; // 229,758.017133 KUSDv2 (6 decimals)
const ZAR_EQUIV = "4000000.00 ZAR @ USD/ZAR 17.409621 (2026-11-20)";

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
    leg: "DLT-INTERNAL", counterpartRunbook: "RB-GAB-CYRUS-ZAR-4000000-001",
    gabInstructionId: "GFS-09406eac-0e50-4397-9832-ce6efb8a6f76",
    chainHead: Number(await ep.getBlockNumber()),
    transfer: {
      token: KUSDV2, from: MULTISIG, to: TO,
      amountUnits: AMOUNT_UNITS.toString(),
      amountFormatted: ethers.formatUnits(AMOUNT_UNITS, 6),
      zarEquivalent: ZAR_EQUIV,
    },
  };

  const ms = new ethers.Contract(MULTISIG, MULTISIG_ABI, ep);
  const token = new ethers.Contract(KUSDV2, ERC20_ABI, ep);
  const owners = await ms.getOwners();
  const required = Number(await ms.required());
  const nonce = Number(await ms.transactionCount());
  const msBal = await token.balanceOf(MULTISIG);
  const toBalBefore = await token.balanceOf(TO);
  out.multisig = { address: MULTISIG, owners, required, transactionCount: nonce };
  out.balances = {
    multisigKusdv2Before: ethers.formatUnits(msBal, 6),
    destKusdv2Before: ethers.formatUnits(toBalBefore, 6),
  };
  if (msBal < AMOUNT_UNITS)
    throw new Error(`insufficient KUSDv2 at multisig: ${ethers.formatUnits(msBal, 6)}`);

  const fee = await ep.getFeeData();
  out.gas = {
    gasPriceGwei: fee.gasPrice ? ethers.formatUnits(fee.gasPrice, "gwei") : null,
    maxFeePerGasGwei: fee.maxFeePerGas ? ethers.formatUnits(fee.maxFeePerGas, "gwei") : null,
  };

  let ownerA, ownerB, dep;
  if (!DRY) {
    ownerA = new ethers.Wallet(process.env.MULTISIG_SUBMITTER_KEY, ep);
    ownerB = new ethers.Wallet(process.env.MULTISIG_CONFIRMER_KEY, ep);
    dep = new ethers.Wallet(process.env.ETH_DEPLOYER_KEY, ep);
    const lower = owners.map((o) => o.toLowerCase());
    for (const [k, w] of [["SUBMITTER", ownerA], ["CONFIRMER", ownerB]]) {
      if (!lower.includes(w.address.toLowerCase()))
        throw new Error(`MULTISIG_${k}_KEY not a multisig owner: ${w.address}`);
    }
    if (ownerA.address === ownerB.address)
      throw new Error("submitter and confirmer must be DISTINCT owners");
    for (const [label, w] of [["submitter", ownerA], ["confirmer", ownerB], ["gasPayer", dep]]) {
      const bal = await ep.getBalance(w.address);
      out.exec = out.exec || {};
      out.exec[label] = { address: w.address, eth: ethers.formatEther(bal) };
      if (bal < ethers.parseEther("0.0002"))
        throw new Error(`${label} low gas: ${w.address} = ${ethers.formatEther(bal)} ETH`);
    }
  }

  // calldata: KUSDv2.transfer(TO, AMOUNT)
  const data = new ethers.Interface(ERC20_ABI)
    .encodeFunctionData("transfer", [TO, AMOUNT_UNITS]);
  out.calldata = data;

  if (DRY) { out.would = "multisig.submitTransaction(KUSDv2, 0, transfer(TO, amt)) + confirmTransaction (+executeTransaction fallback)"; }
  else {
    const g = {
      maxFeePerGas: ethers.parseUnits(process.env.ETH_MAX_FEE_GWEI || "50", "gwei"),
      maxPriorityFeePerGas: ethers.parseUnits(process.env.ETH_TIP_GWEI || "1", "gwei"),
    };
    const msA = ms.connect(ownerA), msB = ms.connect(ownerB);
    const stx = await msA.submitTransaction(KUSDV2, 0, data, g);
    const src2 = await stx.wait();
    const ev = src2.logs.map((l) => { try { return ms.interface.parseLog(l); } catch { return null; } })
      .find((e) => e && e.name === "Submission");
    const txId = Number(ev.args.transactionId);
    out.exec.submitTx = src2.hash; out.exec.txId = txId;

    const ctx2 = await msB.confirmTransaction(txId, g);
    const crc = await ctx2.wait();
    out.exec.confirmTx = crc.hash;

    const conf = await ms.isConfirmed(txId).catch(() => false);
    if (conf) {
      try {
        const etx = await msB.executeTransaction(txId, { ...g, gasLimit: 2500000 });
        const erc = await etx.wait();
        out.exec.executeTx = erc.hash;
      } catch { /* already executed by confirmTransaction */ }
    }

    // finality: wait a couple blocks then re-read balances
    await ep.waitForTransaction(out.exec.executeTx || out.exec.confirmTx);
    const msBalAfter = await token.balanceOf(MULTISIG);
    const toBalAfter = await token.balanceOf(TO);
    out.balances.multisigKusdv2After = ethers.formatUnits(msBalAfter, 6);
    out.balances.destKusdv2After = ethers.formatUnits(toBalAfter, 6);
    out.balances.destDelta = ethers.formatUnits(toBalAfter - toBalBefore, 6);
    if (toBalAfter - toBalBefore !== AMOUNT_UNITS)
      throw new Error(`post-balance mismatch: delta=${ethers.formatUnits(toBalAfter - toBalBefore, 6)}`);
  }

  const f = path.join(__dirname, "evidence", "ethereum-estate",
    `kusdv2-cyrus-zar-equiv-transfer-${Date.now()}.json`);
  fs.mkdirSync(path.dirname(f), { recursive: true });
  fs.writeFileSync(f, JSON.stringify(out, null, 2));
  console.log(JSON.stringify(out, null, 2));
  console.log("evidence:", f);
}

main().catch((e) => { console.error("FAIL:", (e.message || String(e)).slice(0, 400)); process.exit(1); });
