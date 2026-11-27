/* eslint-disable no-console */
/**
 * RB-MW-POPULATE-LOCKMINT-BRIDGE-001 — lock-mint port of KUSD value from
 * KoreChain (7777) to Ethereum (1) populating the master-wallet treasuries
 * (the cosignatory multisigs that own the MasterWallet contracts).
 *
 * Phases:
 *   A. KoreChain EscrowVault config: enable KUSD, federation signers, threshold
 *   B. Ethereum: deploy WrappedAsset + LockMintBridge, register asset, roles
 *   C. KoreChain: float approves + lockERC20 -> Locked(lockId)
 *   D. Ethereum: federation signs mintDigest, relayer calls mintFromLock
 *   E. KoreChain: float -> korechain multisig tranche (value on origin chain)
 *
 * Env: ADMIN_KEY (0xEd15 json-or-hex), DEPLOYER_KEY (0xF20C), FLOAT_KEY,
 *      ETHEREUM_RPC_URL. Outputs deployments/mw-lockmint-port-*.json
 */
const { ethers } = require("hardhat");
const fs = require("fs");
const path = require("path");

// verifiedOnChain 2026-11-27 (chainId 7777, rpc https://rpc.korenet.cloud):
//   - previous KUSDv2 0x4E46a1Fc... has NO CODE (pre-genesis, stale); canonical
//     KoreChain stablecoin is KUSD 0x215B... (18 decimals). Whether a KUSDv2
//     deployment exists on KoreChain under another address is PENDING OWNER
//     CONFIRMATION - do not substitute an unverified address.
//   - previous EscrowVault 0x22eb2EA3... has NO CODE; live vault is 0x8dcB...
//     (signerCount()=2, threshold()=2; all assetEnabled() flags still false).
const KUSD_KORE = "0x215B6fb3AbaA85Eb210Eb3990a326d939679Db4f";
const ORIGIN_DECIMALS = 18;
const ESCROW_VAULT = "0x8dcB3Bb941949eD18682e46e16Cad88c72cD61ff";
const MS_KORE = "0xA1773235fF53DED0192C5405CD7DC4E73f62ea27";
const MS_ETH = "0xaF3e508335c7853BA433fA2543fA22db8cFbcec5";
const FLOAT = "0x72Daff4107De07A01f5F84a6C72d91E9ed3e8E70";
const ADMIN = "0xEd157eFd7Bba38dB1e615409aD0125124D6ee49E";
const DEPLOYER = "0xF20C7A7EC13B326736DD34AeB036D4978f17FFc4";

const AMOUNT = ethers.parseUnits("10000000000", ORIGIN_DECIMALS); // 10B KUSD (5B per denomination)

const ERC20 = ["function approve(address,uint256) returns(bool)", "function transfer(address,uint256) returns(bool)",
    "function balanceOf(address) view returns(uint256)", "function totalSupply() view returns(uint256)",
    "function allowance(address,address) view returns(uint256)", "function symbol() view returns(string)",
    "function decimals() view returns(uint8)"];
const VAULT = ["function setAssetEnabled(address,bool)", "function addSigner(address)", "function setThreshold(uint256)",
    "function lockERC20(address,uint256,uint256,bytes32) returns(uint256)", "function nextLockId() view returns(uint256)",
    "function assetEnabled(address) view returns(bool)", "function threshold() view returns(uint256)",
    "function signerCount() view returns(uint256)", "function locks(uint256) view returns(uint256,address,address,uint256,bytes32,uint256)",
    "event Locked(uint256 indexed lockId,address indexed asset,address indexed locker,uint256 amount,uint256 destChainId,bytes32 destRecipient)"];
const LMB = ["function registerAsset(uint256,address,address)", "function addSigner(address)", "function setThreshold(uint256)",
    "function grantRole(bytes32,address)", "function renounceRole(bytes32,address)",
    "function mintFromLock(uint256,uint256,address,address,uint256,bytes[])",
    "function mintDigest(uint256,uint256,address,address,uint256) view returns(bytes32)",
    "function threshold() view returns(uint256)", "function signerCount() view returns(uint256)",
    "function consumedLocks(bytes32) view returns(bool)", "function registrations(bytes32) view returns(address)",
    "function RELAYER_ROLE() view returns(bytes32)", "function DEFAULT_ADMIN_ROLE() view returns(bytes32)",
    "function hasRole(bytes32,address) view returns(bool)", "function SIGNER_ROLE() view returns(bytes32)",
    "function assetKey(uint256,address) view returns(bytes32)"];
const WASSET = ["function grantRole(bytes32,address)", "function renounceRole(bytes32,address)",
    "function hasRole(bytes32,address) view returns(bool)",
    "function BRIDGE_ROLE() view returns(bytes32)", "function DEFAULT_ADMIN_ROLE() view returns(bytes32)",
    "function balanceOf(address) view returns(uint256)", "function totalSupply() view returns(uint256)",
    "function name() view returns(string)", "function symbol() view returns(string)"];

// low-fee patch: public RPCs report maxFee ~2x baseFee which forces the
// wallet to prove gasLimit*maxFee upfront. Cap near actual gas price so the
// deployer's thin balance clears the upfront check.
function capFees(provider) {
    provider.getFeeData = async () => new ethers.FeeData(
        ethers.parseUnits("0.17", "gwei"),
        ethers.parseUnits("0.22", "gwei"),
        ethers.parseUnits("0.005", "gwei"));
}

function k(env) {
    let v = process.env[env];
    if (!v) throw new Error(env + " unset");
    v = v.trim();
    if (v.startsWith("{")) { const j = JSON.parse(v); v = j.privateKey || j.private_key || j.key; }
    if (!v.startsWith("0x")) v = "0x" + v;
    return v;
}
const ev = (o) => JSON.stringify(o, (k, v) => typeof v === "bigint" ? v.toString() : v, 2);

async function main() {
    const net = await ethers.provider.getNetwork();
    const name = net.name;
    const phase = process.env.PHASE || "ALL";

    const admin = new ethers.Wallet(k("ADMIN_KEY"), ethers.provider);
    const deployer = new ethers.Wallet(k("DEPLOYER_KEY"), ethers.provider);
    const floatKey = process.env.FLOAT_KEY ? new ethers.Wallet(k("FLOAT_KEY"), ethers.provider) : null;
    const out = { network: name, chainId: Number(net.chainId), ts: new Date().toISOString(), txs: {} };

    if (name === "korechain" && (phase === "ALL" || phase === "ORIGIN")) {
        // ── A. EscrowVault config ─────────────────────────────────────
        const v = new ethers.Contract(ESCROW_VAULT, VAULT, admin);
        console.log("EscrowVault config (admin", admin.address + ")");
        if (!(await v.assetEnabled(KUSD_KORE))) {
            console.log("  setAssetEnabled(KUSD) ...");
            const t = await v.setAssetEnabled(KUSD_KORE, true); out.txs.enableAsset = t.hash; await t.wait();
        }
        if (Number(await v.signerCount()) < 2) {
            for (const s of [ADMIN, DEPLOYER]) {
                console.log("  addSigner", s);
                const t = await v.addSigner(s); (out.txs.addSigners = out.txs.addSigners || []).push(t.hash); await t.wait();
            }
        }
        if (Number(await v.threshold()) !== 2) {
            console.log("  setThreshold(2)");
            const t = await v.setThreshold(2); out.txs.setThreshold = t.hash; await t.wait();
        }
        console.log("  vault:", "threshold", String(await v.threshold()), "signers", String(await v.signerCount()), "assetEnabled", await v.assetEnabled(KUSD_KORE));
    }

    if (name === "ethereum" && (phase === "ALL" || phase === "DEST")) {
        // ── B. deploy destination ───────────────────────────────────
        capFees(ethers.provider);
        console.log("deploying destination on", name, "deployer", deployer.address);
        const state = readState("ethereum");
        let waAddr = process.env.WA_ADDRESS || state.wrappedAsset;
        if (!waAddr) {
            const waF = await ethers.getContractFactory("WrappedAsset", deployer);
            const wa = await waF.deploy("Wrapped KUSD (KoreChain)", "wKUSD", ORIGIN_DECIMALS, 7777, KUSD_KORE, deployer.address);
            await wa.waitForDeployment(); waAddr = await wa.getAddress();
        }
        console.log("  WrappedAsset:", waAddr); out.wrappedAsset = waAddr;

        let lbAddr = process.env.LMB_ADDRESS || state.lockMintBridge;
        if (!lbAddr) {
            const lbF = await ethers.getContractFactory("LockMintBridge", deployer);
            const lb = await lbF.deploy(deployer.address, 2);
            await lb.waitForDeployment(); lbAddr = await lb.getAddress();
        }
        console.log("  LockMintBridge:", lbAddr); out.lockMintBridge = lbAddr;

        const waC = new ethers.Contract(waAddr, WASSET, deployer);
        const lbC = new ethers.Contract(lbAddr, LMB, deployer);
        const BR = await waC.BRIDGE_ROLE();
        if (!(await waC.hasRole(BR, lbAddr))) {
            console.log("  grant BRIDGE_ROLE -> LMB");
            let t = await waC.grantRole(BR, lbAddr); out.txs.waBridgeRole = t.hash; await t.wait();
        }
        const aKey = await lbC.assetKey(7777, KUSD_KORE);
        if ((await lbC.registrations(aKey)) === ethers.ZeroAddress) {
            console.log("  registerAsset");
            const t = await lbC.registerAsset(7777, KUSD_KORE, waAddr); out.txs.register = t.hash; await t.wait();
        }
        console.log("  addSigners + relayer");
        const SIG = await lbC.SIGNER_ROLE();
        for (const s of [ADMIN, DEPLOYER]) {
            if (!(await lbC.hasRole(SIG, s))) { const t = await lbC.addSigner(s); await t.wait(); }
        }
        const REL = await lbC.RELAYER_ROLE();
        if (!(await lbC.hasRole(REL, DEPLOYER))) {
            const t = await lbC.grantRole(REL, DEPLOYER); out.txs.relayer = t.hash; await t.wait();
        }
        const DEF = await lbC.DEFAULT_ADMIN_ROLE();
        if (!(await lbC.hasRole(DEF, MS_ETH))) {
            console.log("  grant admin -> multisig");
            let t = await lbC.grantRole(DEF, MS_ETH); await t.wait();
            t = await waC.grantRole(await waC.DEFAULT_ADMIN_ROLE(), MS_ETH); await t.wait();
            t = await lbC.renounceRole(DEF, deployer.address); await t.wait();
            t = await waC.renounceRole(await waC.DEFAULT_ADMIN_ROLE(), deployer.address); await t.wait();
        }
        console.log("  done");
    }

    if (name === "korechain" && (phase === "ALL" || phase === "LOCK")) {
        // ── C. lock ────────────────────────────────────────────────
        if (!floatKey) throw new Error("FLOAT_KEY required for LOCK phase");
        const kc = new ethers.Contract(KUSD_KORE, ERC20, floatKey);
        const v = new ethers.Contract(ESCROW_VAULT, VAULT, floatKey);
        const balBefore = await kc.balanceOf(FLOAT);
        console.log("float bal:", ethers.formatUnits(balBefore, ORIGIN_DECIMALS));
        const alw = await kc.allowance(FLOAT, ESCROW_VAULT);
        if (alw < AMOUNT) { console.log("  approve..."); const t = await kc.approve(ESCROW_VAULT, AMOUNT); out.txs.approve = t.hash; await t.wait(); }
        console.log("  lockERC20 ...");
        const recip32 = ethers.zeroPadValue(MS_ETH, 32);
        const lt = await v.lockERC20(KUSD_KORE, AMOUNT, 1, recip32);
        const rc = await lt.wait();
        out.txs.lock = lt.hash;
        const evLog = rc.logs.map(l => { try { return v.interface.parseLog(l); } catch { return null; } }).find(x => x && x.name === "Locked");
        out.lockId = evLog ? String(evLog.args.lockId) : String(Number(await v.nextLockId()) - 1);
        console.log("  lockId:", out.lockId);

        // ── E. origin-chain tranche to korechain multisig ──────────
        console.log("  transfer tranche -> korechain multisig");
        const tt = await kc.transfer(MS_KORE, AMOUNT); out.txs.koreTranche = tt.hash; await tt.wait();
        console.log("  multisig kore bal:", ethers.formatUnits(await kc.balanceOf(MS_KORE), ORIGIN_DECIMALS));
    }

    if (name === "ethereum" && (phase === "ALL" || phase === "MINT")) {
        // ── D. mint ────────────────────────────────────────────────
        capFees(ethers.provider);
        const lmbAddr = process.env.LMB_ADDRESS || readState("ethereum").lockMintBridge;
        const waAddr = process.env.WA_ADDRESS || readState("ethereum").wrappedAsset;
        const lockId = process.env.LOCK_ID || readState("korechain").lockId;
        if (!lmbAddr || !waAddr || lockId === undefined) throw new Error("need LMB_ADDRESS/WA_ADDRESS/LOCK_ID or state files");
        const lbC = new ethers.Contract(lmbAddr, LMB, deployer);
        const digest = await lbC.mintDigest(7777, lockId, waAddr, MS_ETH, AMOUNT);
        console.log("mintDigest:", digest, "lockId", lockId);
        const sigs = [
            await admin.signMessage(ethers.getBytes(digest)),
            await deployer.signMessage(ethers.getBytes(digest))
        ];
        const t = await lbC.mintFromLock(7777, lockId, KUSD_KORE, MS_ETH, AMOUNT, sigs);
        out.txs.mintFromLock = t.hash; await t.wait();
        const waC = new ethers.Contract(waAddr, WASSET, deployer);
        out.wrappedBalanceMultisig = (await waC.balanceOf(MS_ETH)).toString();
        out.wrappedTotalSupply = (await waC.totalSupply()).toString();
        console.log("  wrapped bal @multisig:", ethers.formatUnits(out.wrappedBalanceMultisig, ORIGIN_DECIMALS));
    }

    const p = path.join(__dirname, "..", "deployments", `mw-lockmint-port-${name}-${phase}-${Date.now()}.json`);
    fs.writeFileSync(p, ev(out));
    console.log("wrote", p);
}
function readState(net) {
    const dir = path.join(__dirname, "..", "deployments");
    const fs2 = fs.readdirSync(dir).filter(f => f.startsWith(`mw-lockmint-port-${net}`)).sort();
    return fs2.length ? JSON.parse(fs.readFileSync(path.join(dir, fs2[fs2.length - 1]))) : {};
}
main().then(() => process.exit(0)).catch(e => { console.error("ERR", e.message); process.exit(1); });
