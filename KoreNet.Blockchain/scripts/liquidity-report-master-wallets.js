#!/usr/bin/env node

/**
 * Combined liquidity report for the denominated dual master wallets
 * (Tokenised Funds 5B + M1 Ethereum 5B) across every deployment report
 * passed on the command line.
 *
 * Reads deployments/master-wallets-tf-m1-<network>-*.json files, refreshes
 * on-chain stats via public RPCs when reachable (falls back to
 * deployment-time stats), then writes:
 *   reports/master-wallets-liquidity-report-<stamp>.json
 *   reports/master-wallets-liquidity-report-<stamp>.md
 *
 * Usage:
 *   node scripts/liquidity-report-master-wallets.js deployments/master-wallets-tf-m1-*.json
 */

const { ethers } = require("ethers");
const fs = require("fs");
const path = require("path");

const BATCH_MINT_LIMIT = 1000;

const CHAIN_RPC = {
    "7777": () => process.env.KORECHAIN_RPC_URL || "https://rpc.korenet.cloud",
    "1": () => process.env.ETHEREUM_RPC_URL || "https://eth.llamarpc.com"
};

const STATS_ABI = [
    "function getContractStats() view returns (uint256, uint256, uint256, uint256, bool, bool)",
    "function name() view returns (string)",
    "function symbol() view returns (string)"
];

async function refreshStats(wallet, chainId) {
    const rpcFactory = CHAIN_RPC[chainId];
    if (!rpcFactory) return null;
    try {
        const provider = new ethers.JsonRpcProvider(rpcFactory(), Number(chainId), { staticNetwork: true });
        const contract = new ethers.Contract(wallet.address, STATS_ABI, provider);
        const stats = await contract.getContractStats();
        return {
            currentSupply: stats[0].toString(),
            maxSupply: stats[1].toString(),
            totalWallets: stats[2].toString(),
            mintingFee: ethers.formatEther(stats[3]),
            publicMintEnabled: stats[4],
            paused: stats[5],
            source: "on-chain"
        };
    } catch (err) {
        return null;
    }
}

function walletMetrics(w, live) {
    const currentSupply = BigInt(live ? live.currentSupply : w.currentSupply);
    const maxSupply = BigInt(live ? live.maxSupply : w.maxSupply);
    const available = maxSupply - currentSupply;
    const utilizationPct = maxSupply === 0n ? "0" : ((Number(currentSupply * 1000000n / maxSupply)) / 10000).toFixed(4);
    const feeEth = live ? live.mintingFee : w.mintingFee;
    return {
        key: w.key,
        name: w.name,
        symbol: w.symbol,
        address: w.address,
        designation: w.designation,
        denomination: w.denomination,
        currentSupply: currentSupply.toString(),
        maxSupply: maxSupply.toString(),
        availableCapacity: available.toString(),
        utilizationPct,
        totalWallets: live ? live.totalWallets : w.totalWallets,
        mintingFeeEth: feeEth,
        publicMintEnabled: live ? live.publicMintEnabled : w.publicMintEnabled,
        paused: live ? live.paused : w.paused,
        designationTokenId: w.designationTokenId,
        deployTxHash: w.deployTxHash,
        statsSource: live ? live.source : "deployment-report",
        batchesToSaturate: (available / BigInt(BATCH_MINT_LIMIT)).toString(),
        fullSaturationFeeEth: (parseFloat(feeEth) * Number(available)).toFixed(4)
    };
}

function renderMarkdown(report) {
    const lines = [];
    lines.push("# KoreNet Master Wallet Liquidity Report");
    lines.push("");
    lines.push(`Generated: ${report.generatedAt}`);
    lines.push(`Wallets: ${report.wallets.length} | Networks: ${report.networks.join(", ")}`);
    lines.push("");
    lines.push("| Wallet | Symbol | Chain | Designation | Supply | Max Capacity | Available | Utilisation | Public Mint | Paused |");
    lines.push("|---|---|---|---|---|---|---|---|---|---|---|");
    for (const w of report.wallets) {
        lines.push(
            `| ${w.name} | ${w.symbol} | ${w.network} (${w.chainId}) | ${w.designation} | ${Number(w.currentSupply).toLocaleString()} | ${Number(w.maxSupply).toLocaleString()} | ${Number(w.availableCapacity).toLocaleString()} | ${w.utilizationPct}% | ${w.publicMintEnabled} | ${w.paused} |`
        );
    }
    lines.push("");
    lines.push("## Aggregate liquidity");
    lines.push("");
    for (const d of report.aggregates.perDenomination) {
        lines.push(`- **${d.denomination}**: ${Number(d.currentSupply).toLocaleString()} issued / ${Number(d.maxSupply).toLocaleString()} capacity across ${d.walletCount} wallet(s) — ${d.utilizationPct}% utilised`);
    }
    lines.push(`- **Combined**: ${Number(report.aggregates.combined.currentSupply).toLocaleString()} issued / ${Number(report.aggregates.combined.maxSupply).toLocaleString()} capacity (${report.aggregates.combined.utilizationPct}% utilised)`);
    lines.push("");
    lines.push("## Contract addresses");
    lines.push("");
    for (const w of report.wallets) {
        lines.push(`- ${w.symbol} (${w.network}): \`${w.address}\` — deploy tx \`${w.deployTxHash}\``);
    }
    lines.push("");
    lines.push("## Notes");
    lines.push("");
    lines.push("- Each MasterWallet holds up to 5,000,000,000 metadata tokens (ERC-721), batch mint limit 1,000 tokens/tx.");
    lines.push("- Token #1 on each contract is the genesis designation token recording the denomination on-chain.");
    lines.push(`- Minting fee per token: ${report.wallets[0] ? report.wallets[0].mintingFeeEth : "n/a"} native; fee accrual at full saturation is theoretical (${report.wallets[0] ? report.wallets[0].fullSaturationFeeEth : "n/a"} native per wallet).`);
    lines.push("");
    return lines.join("\n");
}

async function main() {
    const files = process.argv.slice(2);
    if (files.length === 0) {
        console.error("Usage: node scripts/liquidity-report-master-wallets.js <deployment-report.json> [...]");
        process.exit(1);
    }

    const wallets = [];
    const networks = new Set();

    for (const file of files) {
        const data = JSON.parse(fs.readFileSync(file, "utf8"));
        networks.add(`${data.network} (${data.chainId})`);
        for (const w of data.masterWallets) {
            const live = await refreshStats(w, data.chainId);
            const metrics = walletMetrics(w, live);
            metrics.network = data.network;
            metrics.chainId = data.chainId;
            metrics.deployer = data.deployer;
            metrics.deploymentFile = path.basename(file);
            wallets.push(metrics);
        }
    }

    const byDenom = {};
    for (const w of wallets) {
        const d = byDenom[w.denomination] || (byDenom[w.denomination] = { denomination: w.denomination, walletCount: 0, currentSupply: 0n, maxSupply: 0n, availableCapacity: 0n });
        d.walletCount++;
        d.currentSupply += BigInt(w.currentSupply);
        d.maxSupply += BigInt(w.maxSupply);
        d.availableCapacity += BigInt(w.availableCapacity);
    }
    const perDenomination = Object.values(byDenom).map(d => ({
        ...d,
        currentSupply: d.currentSupply.toString(),
        maxSupply: d.maxSupply.toString(),
        availableCapacity: d.availableCapacity.toString(),
        utilizationPct: ((Number(d.currentSupply * 1000000n / d.maxSupply)) / 10000).toFixed(4)
    }));

    const combined = wallets.reduce((a, w) => ({
        currentSupply: a.currentSupply + BigInt(w.currentSupply),
        maxSupply: a.maxSupply + BigInt(w.maxSupply),
        availableCapacity: a.availableCapacity + BigInt(w.availableCapacity)
    }), { currentSupply: 0n, maxSupply: 0n, availableCapacity: 0n });

    const report = {
        operation: "master-wallet-liquidity-report",
        generatedAt: new Date().toISOString(),
        networks: [...networks],
        wallets,
        aggregates: {
            perDenomination,
            combined: {
                currentSupply: combined.currentSupply.toString(),
                maxSupply: combined.maxSupply.toString(),
                availableCapacity: combined.availableCapacity.toString(),
                utilizationPct: ((Number(combined.currentSupply * 1000000n / combined.maxSupply)) / 10000).toFixed(4)
            }
        }
    };

    const reportsDir = path.join(__dirname, "..", "reports");
    fs.mkdirSync(reportsDir, { recursive: true });
    const stamp = report.generatedAt.replace(/[:.]/g, "-");
    const jsonPath = path.join(reportsDir, `master-wallets-liquidity-report-${stamp}.json`);
    const mdPath = path.join(reportsDir, `master-wallets-liquidity-report-${stamp}.md`);
    fs.writeFileSync(jsonPath, JSON.stringify(report, null, 2));
    fs.writeFileSync(mdPath, renderMarkdown(report));

    console.log(JSON.stringify({ jsonPath, mdPath, wallets: wallets.length }, null, 2));
}

main().catch((err) => {
    console.error(err);
    process.exit(1);
});
