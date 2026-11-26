// KUSDv2 ERC-20 transfer from the KoreCosignatoryMultisig (2-of-3) to the
// beneficiary 0x7a94896247daB0ec307DC74764b30661C8D2E59D on Ethereum mainnet.
// Instruction evidence: pacs.008.001.08 PACS008-20261122-C1E37FBE965 (50,000
// KUSDv2 / USD-equiv). keccak256(pacs008 xml) is appended to the ERC-20
// transfer calldata — OZ ERC20 tolerates trailing calldata, so the tx
// carries the instruction hash as immutable on-chain provenance.
//   execute: EXECUTE=1 ETH_RPC=<alchemy> \
//            MULTISIG_SUBMITTER_KEY=.. MULTISIG_CONFIRMER_KEY=.. \
//            node rb_kusdv2_transfer_50k_bene.js
const { ethers } = require("ethers");
const fs = require("fs");
const path = require("path");

const ETH_RPC = process.env.ETH_RPC || "https://ethereum-rpc.publicnode.com";
const DRY = !process.env.EXECUTE;

const MULTISIG = "0xaf3e508335c7853ba433fa2543fa22db8cfbcec5";
const KUSDV2 = "0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1";
const TO = "0x7a94896247daB0ec307DC74764b30661C8D2E59D";
const AMOUNT = 50000000000n; // 50,000.000000 KUSDv2 (6 decimals)

const PACS008_FILE = process.env.PACS008_FILE || "";
const PACS008_MSGID = process.env.PACS008_MSGID || "PACS008-20261122-C1E37FBE965";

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
    destination: { address: TO },
    pacs008: { msgId: PACS008_MSGID, file: PACS008_FILE },
    chainId: Number((await ep.getNetwork()).chainId),
    chainHead: Number(await ep.getBlockNumber()),
  };

  const ms = new ethers.Contract(MULTISIG, MULTISIG_ABI, ep);
  const token = new ethers.Contract(KUSDV2, ERC20_ABI, ep);
  const owners = await ms.getOwners();
  const required = Number(await ms.required());
  out.multisig = { address: MULTISIG, owners, required, transactionCount: Number(await ms.transactionCount()) };
  out.destination.code = (await ep.getCode(TO)) === "0x" ? "EOA" : "CONTRACT";

  const msBal = await token.balanceOf(MULTISIG);
  const toBalBefore = await token.balanceOf(TO);
  out.balances = {
    multisigKusdv2Before: ethers.formatUnits(msBal, 6),
    destKusdv2Before: ethers.formatUnits(toBalBefore, 6),
  };
  if (msBal < AMOUNT)
    throw new Error(`insufficient KUSDv2: need ${ethers.formatUnits(AMOUNT, 6)} have ${ethers.formatUnits(msBal, 6)}`);

  const erc20 = new ethers.Interface(ERC20_ABI);
  let calldata = erc20.encodeFunctionData("transfer", [TO, AMOUNT]);
  if (PACS008_FILE && fs.existsSync(PACS008_FILE)) {
    const pacsHash = ethers.keccak256(fs.readFileSync(PACS008_FILE));
    calldata += pacsHash.slice(2); // append keccak256(pacs008) as trailing provenance
    out.pacs008.keccak256OnChain = pacsHash;
  }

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

  const rec = {
    leg: "KUSDV2-50000-ETH-MAINNET",
    amountUnits: AMOUNT.toString(),
    amountFormatted: ethers.formatUnits(AMOUNT, 6),
    calldata,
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
    out.exec.txs.push({ leg: rec.leg, txId, submitTx: rec.submitTx, confirmTx: rec.confirmTx, executeTx: rec.executeTx });

    const msBalAfter = await token.balanceOf(MULTISIG);
    const toBalAfter = await token.balanceOf(TO);
    out.balances.multisigKusdv2After = ethers.formatUnits(msBalAfter, 6);
    out.balances.destKusdv2After = ethers.formatUnits(toBalAfter, 6);
    out.balances.destDelta = ethers.formatUnits(toBalAfter - toBalBefore, 6);
    if (toBalAfter - toBalBefore !== AMOUNT)
      throw new Error(`post-balance mismatch: delta=${ethers.formatUnits(toBalAfter - toBalBefore, 6)} expected ${ethers.formatUnits(AMOUNT, 6)}`);
  }
  out.leg = rec;

  const f = path.join(__dirname, "evidence", "ethereum-estate",
    `kusdv2-50k-bene-${TO.slice(2, 10)}-${Date.now()}.json`);
  fs.mkdirSync(path.dirname(f), { recursive: true });
  fs.writeFileSync(f, JSON.stringify(out, null, 2));
  console.log(JSON.stringify(out, null, 2));
  console.log("evidence:", f);
}

main().catch((e) => { console.error("FAIL:", (e.message || String(e)).slice(0, 400)); process.exit(1); });
