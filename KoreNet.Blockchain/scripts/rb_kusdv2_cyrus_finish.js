// Finish the two-leg Cyrus Safe KUSDv2 transfer — idempotent resume:
//   txId 10 already submitted (leg1 229,758.017133) -> confirm from 2nd owner
//   leg2 9,500,000 -> submit + confirm
//   EXECUTE=1 MULTISIG_SUBMITTER_KEY=.. MULTISIG_CONFIRMER_KEY=..
const { ethers } = require("ethers");
const fs = require("fs");
const path = require("path");

const ETH_RPC = process.env.ETH_RPC || "https://ethereum-rpc.publicnode.com";
const MULTISIG = "0xaf3e508335c7853ba433fa2543fa22db8cfbcec5";
const KUSDV2 = "0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1";
const TO = "0xBd74d25BB7ABE7C958c6be0A85efa0E3bC05b76A";

const ERC20_ABI = [
  "function transfer(address to, uint256 amount) returns (bool)",
  "function balanceOf(address) view returns (uint256)",
];
const MULTISIG_ABI = [
  "function getOwners() view returns (address[])",
  "function required() view returns (uint256)",
  "function transactionCount() view returns (uint256)",
  "function transactions(uint256) view returns (address,uint256,bytes,bool)",
  "function confirmations(uint256,address) view returns (bool)",
  "function getConfirmationCount(uint256) view returns (uint256)",
  "function submitTransaction(address destination, uint256 value, bytes data) returns (uint256)",
  "function confirmTransaction(uint256 transactionId)",
  "function executeTransaction(uint256 transactionId)",
  "function isConfirmed(uint256) view returns (bool)",
  "event Submission(uint256 indexed transactionId)",
];

const LEGS = [
  { leg: "ZAR-4000000-EQUIV", txId: null, amountUnits: 229758017133n, ref: "GFS-09406eac-0e50-4397-9832-ce6efb8a6f76" },
  { leg: "USD-9500000-EQUIV", txId: null, amountUnits: 9500000000000n, ref: "GFS-13a9df67-3bd4-4387-8950-e90901ef2182" },
];

const enc = new ethers.Interface(ERC20_ABI);
const legData = (amt) => enc.encodeFunctionData("transfer", [TO, amt]);

async function main() {
  const ep = new ethers.JsonRpcProvider(ETH_RPC);
  const out = { at: new Date().toISOString(), destination: TO, legs: [] };
  const ms = new ethers.Contract(MULTISIG, MULTISIG_ABI, ep);
  const token = new ethers.Contract(KUSDV2, ERC20_ABI, ep);

  const owners = await ms.getOwners();
  const ownerA = new ethers.Wallet(process.env.MULTISIG_SUBMITTER_KEY, ep);
  const ownerB = new ethers.Wallet(process.env.MULTISIG_CONFIRMER_KEY, ep);
  const g = {
    maxFeePerGas: ethers.parseUnits(process.env.ETH_MAX_FEE_GWEI || "1", "gwei"),
    maxPriorityFeePerGas: ethers.parseUnits(process.env.ETH_TIP_GWEI || "0.05", "gwei"),
    gasLimit: 300000,
  };
  const msB = ms.connect(ownerB), msA = ms.connect(ownerA);
  const toBalBefore = await token.balanceOf(TO);

  // match existing multisig txs to legs by calldata
  const count = Number(await ms.transactionCount());
  const done = new Set();
  for (let i = 0; i < count; i++) {
    const tx = await ms.transactions(i);
    if (tx[0].toLowerCase() !== KUSDV2.toLowerCase()) continue;
    for (const leg of LEGS) {
      if (tx[2] === legData(leg.amountUnits)) { leg.txId = i; leg.executed = tx[3]; }
    }
  }

  for (const leg of LEGS) {
    const rec = { leg: leg.leg, ref: leg.ref, amountFormatted: ethers.formatUnits(leg.amountUnits, 6) };
    // submit if not found
    if (leg.txId === null) {
      const stx = await msA.submitTransaction(KUSDV2, 0, legData(leg.amountUnits), g);
      const rc = await stx.wait();
      const ev = rc.logs.map((l) => { try { return ms.interface.parseLog(l); } catch { return null; } })
        .find((e) => e && e.name === "Submission");
      leg.txId = Number(ev.args.transactionId);
      rec.submitTx = rc.hash;
    }
    rec.txId = leg.txId;

    // confirm if needed + execute
    if (!(await ms.transactions(leg.txId))[3]) {
      const confCount = Number(await ms.getConfirmationCount(leg.txId));
      const bryanConf = await ms.confirmations(leg.txId, ownerB.address);
      const adminConf = await ms.confirmations(leg.txId, ownerA.address);
      if (confCount < 2) {
        const confirmer = !bryanConf ? msB : (!adminConf ? msA : null);
        if (!confirmer) throw new Error(`tx${leg.txId}: no remaining owner key to confirm`);
        const ctx = await confirmer.confirmTransaction(leg.txId, g);
        const crc = await ctx.wait();
        rec.confirmTx = crc.hash;
      }
      const txNow = await ms.transactions(leg.txId);
      if (!txNow[3] && (await ms.isConfirmed(leg.txId))) {
        try {
          const etx = await msB.executeTransaction(leg.txId, { ...g, gasLimit: 2500000 });
          const erc = await etx.wait();
          rec.executeTx = erc.hash;
        } catch (e) { rec.execNote = "auto-exec or raced"; }
      }
      const fin = await ms.transactions(leg.txId);
      rec.executed = fin[3];
      if (!fin[3]) throw new Error(`tx${leg.txId} confirmed but not executed — investigate before continuing`);
    } else {
      rec.executed = true; rec.note = "already executed";
    }
    out.legs.push(rec);
    console.log(`leg ${leg.leg}: txId=${rec.txId} executed=${rec.executed}`);
  }

  const toBalAfter = await token.balanceOf(TO);
  out.balances = {
    destBefore: ethers.formatUnits(toBalBefore, 6),
    destAfter: ethers.formatUnits(toBalAfter, 6),
    destDelta: ethers.formatUnits(toBalAfter - toBalBefore, 6),
    multisigAfter: ethers.formatUnits(await token.balanceOf(MULTISIG), 6),
  };
  const expected = LEGS.filter(l => l.txId !== null).reduce((a, l) => a + l.amountUnits, 0n);
  if (toBalAfter - toBalBefore !== expected)
    throw new Error(`delta mismatch: ${ethers.formatUnits(toBalAfter - toBalBefore, 6)} vs ${ethers.formatUnits(expected, 6)}`);

  const f = path.join(__dirname, "evidence", "ethereum-estate", `kusdv2-cyrus-safe-transfers-final-${Date.now()}.json`);
  fs.mkdirSync(path.dirname(f), { recursive: true });
  fs.writeFileSync(f, JSON.stringify(out, null, 2));
  console.log(JSON.stringify(out, null, 2));
  console.log("evidence:", f);
}

main().catch((e) => { console.error("FAIL:", (e.message || String(e)).slice(0, 400)); process.exit(1); });
