#!/usr/bin/env node

/**
 * Deploy the KoreCosignatoryMultisig (2-of-3) and hand MasterWallet
 * ownership to it.
 *
 * Owners (default): M1 admin + Bryan Maiden + Guy Vandal cosignatories.
 *   - deployer signer deploys the multisig (pays gas)
 *   - ADMIN_KEY signer (current MasterWallet owner) calls
 *     transferOwnership(multisig) on each deployed MasterWallet
 *   - if the admin can't afford gas on a priced chain, the deployer tops
 *     it up with just enough for the transfer txs (FUND_ADMIN_WEI,
 *     default 0.0001 ETH)
 *
 * Usage:
 *   KORECHAIN_DEPLOYER_KEY=... ADMIN_KEY=... \
 *   npx hardhat run scripts/deploy-cosignatory-multisig.js --network korechain
 */

const { ethers } = require("hardhat");
const fs = require("fs");
const path = require("path");

const DEFAULT_OWNERS = [
    "0xEd157eFd7Bba38dB1e615409aD0125124D6ee49E", // M1 admin (monetary-layer-v2-admin-wallet)
    "0xfded8728b1FD7518Be6E0945F14beF342C242721", // Bryan Maiden cosignatory
    "0xAf4ca70896EFcbd6A02cC1ba64FE6f2631281a1e"  // Guy Vandal cosignatory
];

let TX_OVERRIDES = {};

async function main() {
    const owners = (process.env.COSIGNATORY_OWNERS || "")
        .split(",").map(s => s.trim()).filter(Boolean);
    const ownerList = owners.length ? owners : DEFAULT_OWNERS;
    const required = parseInt(process.env.COSIGNATORY_REQUIRED || "2", 10);

    const [deployer] = await ethers.getSigners();
    const network = await ethers.provider.getNetwork();
    const feeData = await ethers.provider.getFeeData();
    if ((feeData.gasPrice || 0n) === 0n) {
        TX_OVERRIDES = { gasPrice: 0n };
    }

    console.log(`Network: ${network.name} (${network.chainId})`);
    console.log(`Deployer: ${deployer.address} (bal ${ethers.formatEther(await ethers.provider.getBalance(deployer.address))})`);
    console.log(`Owners:   ${ownerList.join(", ")}  required=${required}`);

    // ── Deploy (or reuse) multisig ──────────────────────────────────
    let multisigAddress = (process.env.MULTISIG_ADDRESS || "").trim();
    let deployTxHash = null;
    let multisig;
    if (multisigAddress) {
        multisig = await ethers.getContractAt("KoreCosignatoryMultisig", multisigAddress, deployer);
        console.log(`\nReusing multisig: ${multisigAddress}`);
    } else {
        const Multisig = await ethers.getContractFactory("KoreCosignatoryMultisig");
        multisig = await Multisig.deploy(ownerList, required, TX_OVERRIDES);
        await multisig.waitForDeployment();
        multisigAddress = await multisig.getAddress();
        deployTxHash = multisig.deploymentTransaction().hash;
        console.log(`\nMultisig deployed: ${multisigAddress}`);
    }
    console.log(`  owners on-chain: ${(await multisig.getOwners()).join(", ")}`);
    console.log(`  required:        ${await multisig.required()}`);

    const evidence = {
        operation: "cosignatory-multisig-deploy",
        network: network.name,
        chainId: network.chainId.toString(),
        multisig: multisigAddress,
        owners: ownerList,
        required,
        deployTxHash,
        timestamp: new Date().toISOString(),
        ownershipTransfers: []
    };

    // ── Hand MasterWallet ownership to the multisig ──────────────────
    const deploymentsDir = path.join(__dirname, "..", "deployments");
    const prefix = `master-wallets-tf-m1-${network.name}-`;
    const reportFile = fs.readdirSync(deploymentsDir)
        .filter(f => f.startsWith(prefix) && f.endsWith(".json"))
        .sort().slice(-1)[0];

    const adminKey = process.env.ADMIN_KEY;
    if (!reportFile || !adminKey) {
        console.log(`\nNOTE: ${!reportFile ? "no deployment report" : "ADMIN_KEY unset"} — skipping ownership transfer.`);
        console.log(`Transfer owner() on each MasterWallet to ${multisigAddress} when ready.`);
    } else {
        const data = JSON.parse(fs.readFileSync(path.join(deploymentsDir, reportFile), "utf8"));
        // ADMIN_KEY may be a raw hex key or a Key Vault JSON blob
        // ({"privateKey": "0x…", …}) — extract the key without printing it.
        let rawKey = adminKey.trim();
        if (rawKey.startsWith("{")) {
            try { rawKey = JSON.parse(rawKey).privateKey || rawKey; } catch { /* keep raw */ }
        }
        const admin = new ethers.Wallet(
            rawKey.startsWith("0x") ? rawKey : "0x" + rawKey,
            ethers.provider
        );
        const adminBal = await ethers.provider.getBalance(admin.address);
        console.log(`\nAdmin signer: ${admin.address} (bal ${ethers.formatEther(adminBal)})`);

        // Top the admin up if it can't pay gas on a priced chain.
        if ((feeData.gasPrice || 0n) > 0n) {
            const topUp = BigInt(process.env.FUND_ADMIN_WEI || ethers.parseEther("0.0001").toString());
            if (adminBal < topUp) {
                console.log(`  funding admin with ${ethers.formatEther(topUp)} for gas...`);
                await (await deployer.sendTransaction({ to: admin.address, value: topUp })).wait();
            }
        }

        for (const w of data.masterWallets) {
            const wallet = new ethers.Contract(w.address, [
                "function owner() view returns (address)",
                "function transferOwnership(address newOwner)"
            ], admin);
            const current = await wallet.owner();
            const entry = { symbol: w.symbol, address: w.address, previousOwner: current };
            if (current.toLowerCase() === multisigAddress.toLowerCase()) {
                entry.status = "ALREADY_MULTISIG";
            } else if (current.toLowerCase() !== admin.address.toLowerCase()) {
                entry.status = "SKIPPED_NOT_ADMIN_OWNED";
            } else {
                const tx = await wallet.transferOwnership(multisigAddress, TX_OVERRIDES);
                await tx.wait();
                const after = await wallet.owner();
                entry.txHash = tx.hash;
                entry.finalOwner = after;
                entry.status = after.toLowerCase() === multisigAddress.toLowerCase() ? "TRANSFERRED" : "FAILED_VERIFY";
            }
            evidence.ownershipTransfers.push(entry);
            console.log(`  ${w.symbol} ${w.address}: ${entry.status}${entry.txHash ? " (" + entry.txHash + ")" : ""}`);
        }
    }

    const outPath = path.join(
        deploymentsDir,
        `cosignatory-multisig-${network.name}-${Date.now()}.json`
    );
    fs.writeFileSync(outPath, JSON.stringify(evidence, null, 2));
    console.log(`\nevidence: ${outPath}`);
}

main()
    .then(() => process.exit(0))
    .catch((e) => {
        console.error(e);
        process.exit(1);
    });
