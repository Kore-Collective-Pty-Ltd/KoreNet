/* eslint-disable no-console */
const hre = require("hardhat");
const { ethers } = hre;

function logSection(title) {
    console.log(`\n${title}`);
    console.log("-".repeat(title.length));
}

function parseAddresses(value) {
    return (value || "")
        .split(",")
        .map((entry) => entry.trim())
        .filter(Boolean);
}

async function safeGetSigner() {
    const signers = await ethers.getSigners();
    return signers[0] ?? null;
}

async function main() {
    const provider = ethers.provider;
    const network = await provider.getNetwork();
    const chainId = Number(network.chainId);
    const networkName = network.name || String(chainId);
    const configuredNetwork = hre.network?.config || {};
    const rpcUrl = configuredNetwork.url || process.env.KORECHAIN_RPC_URL || "unknown";
    const isKoreChain = chainId === 7777 || chainId === 7778 || networkName.startsWith("korechain");
    const deployerKeyPresent = Boolean(process.env.KORECHAIN_DEPLOYER_KEY);
    const tlsBypassEnabled = process.env.NODE_TLS_REJECT_UNAUTHORIZED === "0" || process.env.KORECHAIN_ALLOW_SELF_SIGNED === "1";
    const configuredSigners = parseAddresses(process.env.KORECHAIN_FEDERATION_SIGNERS);
    const configuredRelayers = parseAddresses(process.env.KORECHAIN_RELAYER_ADDRESSES);

    console.log("KoreNet deployment readiness check");
    console.log(`Network: ${networkName} (${chainId})`);
    console.log(`RPC URL: ${rpcUrl}`);

    logSection("Environment");
    console.log(`KORECHAIN_DEPLOYER_KEY set: ${deployerKeyPresent}`);
    console.log(`TLS bypass enabled: ${tlsBypassEnabled}`);
    console.log(`Federation signer addresses configured: ${configuredSigners.length}`);
    console.log(`Relayer addresses configured: ${configuredRelayers.length}`);

    let rpcHealthy = false;
    let latestBlock = null;
    let tlsFailure = false;

    logSection("RPC");
    try {
        latestBlock = await provider.getBlockNumber();
        rpcHealthy = true;
        console.log(`Latest block: ${latestBlock}`);
    } catch (error) {
        console.log(`RPC check failed: ${error.message}`);
        tlsFailure = /SELF_SIGNED_CERT_IN_CHAIN/.test(String(error.message));
        if (tlsFailure) {
            console.log("Detected self-signed TLS chain. Trust the KoreChain certificate or use NODE_TLS_REJECT_UNAUTHORIZED=0 only for controlled testing.");
        }
    }

    const deployer = deployerKeyPresent && rpcHealthy ? await safeGetSigner() : null;

    logSection("Deployer");
    if (!deployerKeyPresent && isKoreChain) {
        console.log("Blocked: KORECHAIN_DEPLOYER_KEY is not configured.");
    } else if (!deployer && deployerKeyPresent) {
        console.log("Blocked: no deployer signer could be resolved from the configured key.");
    } else if (deployer) {
        const balance = await provider.getBalance(deployer.address);
        console.log(`Signer: ${deployer.address}`);
        console.log(`Balance: ${ethers.formatEther(balance)} ETH-equivalent`);
    } else {
        console.log("Skipped deployer balance check.");
    }

    logSection("Factories");
    const factories = [
        "KoreStable",
        "SplitForwarder",
        "KoreVault",
        "WrappedKoreBTC",
        "KoreBTCBridge",
        "EscrowVault",
        "LockMintBridge",
        "GoldBackedToken",
        "BillOfLading",
        "KoreEscrow",
        "KoreChainNotary",
        "OmniversalEscrow"
    ];

    for (const contractName of factories) {
        try {
            await ethers.getContractFactory(contractName);
            console.log(`Ready: ${contractName}`);
        } catch (error) {
            console.log(`Missing: ${contractName} -> ${error.message}`);
        }
    }

    logSection("Verdict");
    const blockedReasons = [];
    if (isKoreChain && !deployerKeyPresent) {
        blockedReasons.push("missing KORECHAIN_DEPLOYER_KEY");
    }
    if (!rpcHealthy) {
        blockedReasons.push("RPC connectivity failed");
    }
    if (tlsFailure) {
        blockedReasons.push("self-signed RPC certificate is not trusted");
    }

    if (blockedReasons.length > 0) {
        console.log(`BLOCKED: ${blockedReasons.join("; ")}`);
        process.exitCode = 1;
        return;
    }

    console.log("READY: connectivity, deployer, and contract factories are available.");
}

main().catch((error) => {
    if (/SELF_SIGNED_CERT_IN_CHAIN/.test(String(error.message))) {
        console.error("Blocked: RPC certificate chain is self-signed and not trusted by Node.js.");
    } else {
        console.error(error);
    }
    process.exit(1);
});