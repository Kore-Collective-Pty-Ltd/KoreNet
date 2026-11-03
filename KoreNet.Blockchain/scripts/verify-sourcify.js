#!/usr/bin/env node

/**
 * Verify deployed contracts on Sourcify using the API v2 endpoint.
 * (hardhat-verify 2.1.3 still targets the removed Sourcify API v1.)
 *
 * Submits the solc standard JSON input from the Hardhat build-info
 * artifacts, then polls the verification job to completion.
 *
 * Usage:
 *   node scripts/verify-sourcify.js <chainId> <address> <deployTxHash> [chainId address tx ...]
 */

const fs = require("fs");
const path = require("path");

const SOURCIFY_BASE = "https://sourcify.dev/server/v2";
const CONTRACT_IDENTIFIER = "contracts/MasterWallet.sol:MasterWallet";
const SOURCE_GLOB = "contracts/MasterWallet.sol";

function findBuildInfo() {
    const dir = path.join(__dirname, "..", "artifacts", "build-info");
    const files = fs.readdirSync(dir).filter(f => f.endsWith(".json"));
    for (const f of files.sort()) {
        const info = JSON.parse(fs.readFileSync(path.join(dir, f), "utf8"));
        if (info.input && info.input.sources && info.input.sources[SOURCE_GLOB]) {
            return info;
        }
    }
    throw new Error(`No build-info artifact contains ${SOURCE_GLOB}`);
}

async function verifyOne(buildInfo, chainId, address, creationTxHash) {
    const body = {
        stdJsonInput: buildInfo.input,
        compilerVersion: buildInfo.solcLongVersion,
        contractIdentifier: CONTRACT_IDENTIFIER,
        creationTransactionHash: creationTxHash
    };

    const res = await fetch(`${SOURCIFY_BASE}/verify/${chainId}/${address}`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            "User-Agent": "korenet-hardhat-sourcify-v2/1.0 (https://github.com/Kore-Collective-Pty-Ltd/KoreNet)"
        },
        body: JSON.stringify(body)
    });

    const text = await res.text();
    if (!res.ok) {
        return { address, chainId, status: "SUBMIT_FAILED", http: res.status, detail: text.slice(0, 500) };
    }
    const { verificationId } = JSON.parse(text);

    for (let i = 0; i < 30; i++) {
        await new Promise(r => setTimeout(r, 5000));
        const poll = await fetch(`${SOURCIFY_BASE}/verify/${verificationId}`, {
            headers: { "User-Agent": "korenet-hardhat-sourcify-v2/1.0" }
        });
        const job = await poll.json();
        if (job.isJobCompleted) {
            return {
                address,
                chainId,
                status: job.contract?.match || job.contract?.runtimeMatch || "COMPLETED",
                verificationId,
                contract: job.contract
            };
        }
        if (job.error) {
            return { address, chainId, status: "FAILED", verificationId, error: job.error };
        }
    }
    return { address, chainId, status: "TIMEOUT", verificationId };
}

async function main() {
    const args = process.argv.slice(2);
    if (args.length === 0 || args.length % 3 !== 0) {
        console.error("Usage: node scripts/verify-sourcify.js <chainId> <address> <deployTxHash> [chainId address tx ...]");
        process.exit(1);
    }

    const buildInfo = findBuildInfo();
    console.log(`build-info: solc ${buildInfo.solcLongVersion}`);

    const results = [];
    for (let i = 0; i < args.length; i += 3) {
        const [chainId, address, txHash] = args.slice(i, i + 3);
        console.log(`verifying ${address} on chain ${chainId}...`);
        results.push(await verifyOne(buildInfo, chainId, address, txHash));
        console.log(`  -> ${results[results.length - 1].status}`);
    }

    const outPath = path.join(__dirname, "..", "deployments", `sourcify-verification-${Date.now()}.json`);
    fs.writeFileSync(outPath, JSON.stringify(results, null, 2));
    console.log(`results: ${outPath}`);
    console.log(JSON.stringify(results.map(r => ({ chainId: r.chainId, address: r.address, status: r.status })), null, 2));
}

main().catch(err => {
    console.error(err);
    process.exit(1);
});
