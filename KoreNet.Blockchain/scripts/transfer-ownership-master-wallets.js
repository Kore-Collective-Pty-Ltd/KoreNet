#!/usr/bin/env node

/**
 * Transfer ownership of the denominated master wallets to a governed
 * admin address. Reads the deployment reports written by
 * deploy-master-wallets-tf-m1.js, calls Ownable.transferOwnership on
 * each contract, then re-reads owner() and writes an evidence file.
 *
 * Usage:
 *   NEW_OWNER=0x... npx hardhat run scripts/transfer-ownership-master-wallets.js \
 *     --network <network>
 *
 * Uses the newest deployments/master-wallets-tf-m1-<network>-*.json report,
 * or the file(s) named in MW_DEPLOYMENT_FILES (comma-separated).
 */

const { ethers } = require("hardhat");
const fs = require("fs");
const path = require("path");

const OWNER_ABI = [
    "function owner() view returns (address)",
    "function transferOwnership(address newOwner)",
    "function name() view returns (string)"
];

let TX_OVERRIDES = {};

async function main() {
    const newOwner = process.env.NEW_OWNER;
    if (!newOwner || !ethers.isAddress(newOwner)) {
        throw new Error("NEW_OWNER env var must be a valid address");
    }

    const [deployer] = await ethers.getSigners();
    const network = await ethers.provider.getNetwork();

    const deploymentsDir = path.join(__dirname, "..", "deployments");
    let files = (process.env.MW_DEPLOYMENT_FILES || "")
        .split(",").map(s => s.trim()).filter(Boolean);
    if (files.length === 0) {
        const prefix = `master-wallets-tf-m1-${network.name}-`;
        files = fs.readdirSync(deploymentsDir)
            .filter(f => f.startsWith(prefix) && f.endsWith(".json"))
            .sort()
            .slice(-1)
            .map(f => path.join(deploymentsDir, f));
    }
    if (files.length === 0) {
        throw new Error(`No master-wallets-tf-m1 deployment report found for network ${network.name}`);
    }

    const feeData = await ethers.provider.getFeeData();
    if ((feeData.gasPrice || 0n) === 0n) {
        TX_OVERRIDES = { gasPrice: 0n };
    }

    console.log(`Network: ${network.name} (${network.chainId})`);
    console.log(`Current owner: ${deployer.address}`);
    console.log(`New owner:     ${newOwner}`);

    const evidence = {
        operation: "master-wallet-ownership-transfer",
        network: network.name,
        chainId: network.chainId.toString(),
        previousOwner: deployer.address,
        newOwner,
        timestamp: new Date().toISOString(),
        transfers: []
    };

    for (const file of files) {
        const data = JSON.parse(fs.readFileSync(file, "utf8"));
        for (const w of data.masterWallets) {
            const contract = new ethers.Contract(w.address, OWNER_ABI, deployer);
            const current = await contract.owner();
            const entry = { symbol: w.symbol, address: w.address, previousOwner: current };

            if (current.toLowerCase() === newOwner.toLowerCase()) {
                entry.status = "ALREADY_TRANSFERRED";
            } else if (current.toLowerCase() !== deployer.address.toLowerCase()) {
                entry.status = "SKIPPED_NOT_DEPLOYER_OWNED";
            } else {
                const tx = await contract.transferOwnership(newOwner, TX_OVERRIDES);
                await tx.wait();
                const after = await contract.owner();
                entry.txHash = tx.hash;
                entry.finalOwner = after;
                entry.status = after.toLowerCase() === newOwner.toLowerCase() ? "TRANSFERRED" : "FAILED_VERIFY";
            }

            evidence.transfers.push(entry);
            console.log(`  ${w.symbol} ${w.address}: ${entry.status}${entry.txHash ? " (" + entry.txHash + ")" : ""}`);
        }
    }

    const outPath = path.join(
        __dirname, "..", "deployments",
        `master-wallets-ownership-transfer-${network.name}-${Date.now()}.json`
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
