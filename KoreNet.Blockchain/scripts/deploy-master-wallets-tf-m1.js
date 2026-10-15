#!/usr/bin/env node

/**
 * Deploy the denominated dual master wallets for KoreNet:
 *   - Master Wallet 1: Tokenised Funds        (5B capacity, symbol KORE-TF1)
 *   - Master Wallet 2: M1 Ethereum Tokens     (5B capacity, symbol KORE-M1E)
 *
 * Modeled on deploy-dual-master-wallets.js. Adds an on-chain genesis
 * designation token minted on each contract recording the denomination,
 * and writes a deployment report to deployments/ for the liquidity
 * report generator.
 *
 * Usage:
 *   npx hardhat run scripts/deploy-master-wallets-tf-m1.js --network <network>
 */

const { ethers } = require("hardhat");
const fs = require("fs");
const path = require("path");

// Chains with a zero gas oracle (e.g. KoreChain) reject EIP-1559 txs from a
// zero-balance deployer because upfront cost uses maxFeePerGas. When the
// oracle reports 0 gwei we send legacy gasPrice:0 transactions instead.
// On priced chains this stays empty and ethers picks EIP-1559 fees itself.
let TX_OVERRIDES = {};

const WALLET_SPECS = [
    {
        key: "MW1",
        name: "KoreNet Master Wallet - Tokenised Funds",
        symbol: "KORE-TF1",
        designation: "TOKENISED_FUNDS",
        denomination: "tokenised_fund_units"
    },
    {
        key: "MW2",
        name: "KoreNet Master Wallet - M1 Ethereum",
        symbol: "KORE-M1E",
        designation: "M1_ETHEREUM_TOKENS",
        denomination: "m1_ethereum_tokens"
    }
];

async function main() {
    console.log("Deploying denominated dual master wallets (TF 5B + M1-ETH 5B)...");
    console.log("================================================================");

    const [deployer] = await ethers.getSigners();
    const network = await ethers.provider.getNetwork();
    const deployerBalance = await ethers.provider.getBalance(deployer.address);
    const feeData = await ethers.provider.getFeeData();

    console.log(`Network:  ${network.name} (chainId ${network.chainId})`);
    console.log(`Deployer: ${deployer.address}`);
    console.log(`Balance:  ${ethers.formatEther(deployerBalance)} native`);
    console.log(`Gas:      ${ethers.formatUnits(feeData.gasPrice || 0n, "gwei")} gwei`);

    if ((feeData.gasPrice || 0n) === 0n) {
        TX_OVERRIDES = { gasPrice: 0n };
    }

    const results = {
        operation: "denominated-dual-master-wallet-deploy",
        network: network.name,
        chainId: network.chainId.toString(),
        deployer: deployer.address,
        deployerBalanceWei: deployerBalance.toString(),
        gasPriceWei: (feeData.gasPrice || 0n).toString(),
        timestamp: new Date().toISOString(),
        masterWallets: []
    };

    const MasterWallet = await ethers.getContractFactory("MasterWallet");

    for (const spec of WALLET_SPECS) {
        console.log(`\nDeploying ${spec.key}: ${spec.name} (${spec.symbol})...`);

        const wallet = await MasterWallet.deploy(
            spec.name,
            spec.symbol,
            deployer.address,
            deployer.address,
            TX_OVERRIDES
        );
        await wallet.waitForDeployment();
        const address = await wallet.getAddress();
        console.log(`  deployed at: ${address}`);

        console.log(`  configuring ${spec.symbol}...`);
        await (await wallet.setAuthorizedMinter(deployer.address, true, TX_OVERRIDES)).wait();
        await (await wallet.setMintingFee(ethers.parseEther("0.001"), deployer.address, TX_OVERRIDES)).wait();
        await (await wallet.togglePublicMint(true, TX_OVERRIDES)).wait();

        // Genesis designation token — records the denomination on-chain.
        const designationMetadata = JSON.stringify({
            version: "1.0",
            type: "master_wallet_designation",
            designation: spec.designation,
            denomination: spec.denomination,
            capacity: "5000000000",
            masterWallet: spec.key,
            chainId: network.chainId.toString(),
            issuedBy: deployer.address,
            timestamp: new Date().toISOString()
        });
        const mintTx = await wallet.mintMetadataToken(deployer.address, designationMetadata, TX_OVERRIDES);
        const mintReceipt = await mintTx.wait();
        console.log(`  designation token minted (tx ${mintTx.hash})`);

        const stats = await wallet.getContractStats();
        const walletInfo = {
            key: spec.key,
            name: spec.name,
            symbol: spec.symbol,
            designation: spec.designation,
            denomination: spec.denomination,
            address,
            deployTxHash: wallet.deploymentTransaction().hash,
            designationTokenId: "1",
            designationMintTxHash: mintTx.hash,
            currentSupply: stats[0].toString(),
            maxSupply: stats[1].toString(),
            totalWallets: stats[2].toString(),
            mintingFee: ethers.formatEther(stats[3]),
            publicMintEnabled: stats[4],
            paused: stats[5]
        };
        results.masterWallets.push(walletInfo);

        console.log(`  supply ${walletInfo.currentSupply}/${walletInfo.maxSupply} | wallets ${walletInfo.totalWallets} | fee ${walletInfo.mintingFee} | publicMint ${walletInfo.publicMintEnabled} | paused ${walletInfo.paused}`);
    }

    const deploymentsDir = path.join(__dirname, "..", "deployments");
    fs.mkdirSync(deploymentsDir, { recursive: true });
    const stamp = results.timestamp.replace(/[:.]/g, "-");
    const reportPath = path.join(
        deploymentsDir,
        `master-wallets-tf-m1-${network.name}-${stamp}.json`
    );
    fs.writeFileSync(reportPath, JSON.stringify(results, null, 2));
    console.log(`\nDeployment report: ${reportPath}`);

    console.log("\nSummary:");
    for (const w of results.masterWallets) {
        console.log(`  ${w.key} ${w.symbol} ${w.address}  (${w.designation}, ${w.currentSupply}/${w.maxSupply})`);
    }

    return results;
}

main()
    .then(() => {
        console.log("\nDual master wallet deployment completed.");
        process.exit(0);
    })
    .catch((error) => {
        console.error("\nDeployment failed:");
        console.error(error);
        process.exit(1);
    });
