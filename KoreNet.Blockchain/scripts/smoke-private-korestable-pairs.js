/* eslint-disable no-console */
const fs = require("fs");
const path = require("path");
const { ethers } = require("hardhat");
const { deployPrivateKorestablePairs } = require("./deploy-private-korestable-pairs");

function readJson(filePath) {
  return JSON.parse(fs.readFileSync(filePath, "utf8"));
}

function normalizeAddress(candidate) {
  return candidate && ethers.isAddress(candidate) ? candidate : null;
}

function parseBooleanEnv(value, defaultValue) {
  if (value == null || value === "") {
    return defaultValue;
  }

  const normalized = String(value).trim().toLowerCase();
  if (["1", "true", "yes", "on"].includes(normalized)) {
    return true;
  }
  if (["0", "false", "no", "off"].includes(normalized)) {
    return false;
  }

  throw new Error(`Invalid boolean value: ${value}`);
}

function parseIntegerEnv(value, defaultValue) {
  if (value == null || value === "") {
    return defaultValue;
  }

  const parsed = Number(value);
  if (!Number.isInteger(parsed) || parsed < 0) {
    throw new Error(`Invalid integer value: ${value}`);
  }

  return parsed;
}

function computeDeviationBps(expectedAmount, actualAmount) {
  if (expectedAmount <= 0n) {
    return 0n;
  }

  const delta = expectedAmount > actualAmount
    ? expectedAmount - actualAmount
    : actualAmount - expectedAmount;
  return (delta * 10_000n) / expectedAmount;
}

function resolvePairMaxDeviationBps(pairArtifact, defaultBps) {
  const pairCode = pairArtifact.key.replace(/_KORESTABLE_PRIVATE$/, "");
  return parseIntegerEnv(
    process.env[`PRIVATE_${pairCode}_SMOKE_MAX_DEVIATION_BPS`],
    defaultBps
  );
}

function getConfiguredWallet(envKey) {
  const privateKey = process.env[envKey];
  if (!privateKey) {
    return null;
  }

  return new ethers.Wallet(privateKey, ethers.provider);
}

async function ensureTraderRole(pair, operator, traderAddress, autoGrantTrader) {
  const traderRole = await pair.TRADER_ROLE();
  if (await pair.hasRole(traderRole, traderAddress)) {
    return;
  }

  if (!autoGrantTrader) {
    throw new Error(`Trader role missing for ${traderAddress}`);
  }

  const operatorAddress = await operator.getAddress();
  if (!(await pair.hasRole(await pair.DEFAULT_ADMIN_ROLE(), operatorAddress))) {
    throw new Error(`Operator ${operatorAddress} lacks pair admin role for ${await pair.getAddress()}`);
  }

  await (await pair.connect(operator).setTraderAccess(traderAddress, true)).wait();
}

async function fundTraderIfNeeded({ tokenAddress, trader, requiredAmount, autoFundTrader }) {
  const erc20 = await ethers.getContractAt(
    ["function balanceOf(address) view returns (uint256)"],
    tokenAddress
  );

  const balance = await erc20.balanceOf(trader.address);
  if (balance >= requiredAmount) {
    return;
  }

  if (!autoFundTrader) {
    throw new Error(`Trader balance too low for ${tokenAddress}`);
  }

  const mintableToken = await ethers.getContractAt(
    ["function mint(address,uint256)"],
    tokenAddress
  );
  await (await mintableToken.mint(trader.address, requiredAmount - balance)).wait();
}

async function smokePair({
  pairArtifact,
  operator,
  trader,
  defaultMaxDeviationBps,
  autoGrantTrader,
  autoFundTrader,
}) {
  const pair = await ethers.getContractAt("PrivateKoreLiquidityPair", pairArtifact.pair);
  const token0Address = await pair.token0();
  const baseTokenAddress = pairArtifact.baseToken;
  const inputTokenAddress = baseTokenAddress;

  const inputToken = await ethers.getContractAt(
    [
      "function decimals() view returns (uint8)",
      "function approve(address,uint256) returns (bool)",
      "function balanceOf(address) view returns (uint256)",
      "function mint(address,uint256)",
    ],
    inputTokenAddress
  );

  const reserveBaseAmount = BigInt(pairArtifact.baseAmount);
  const reserveQuoteAmount = BigInt(pairArtifact.koreStableAmount);
  const amountIn = reserveBaseAmount / 10_000n > 0n ? reserveBaseAmount / 10_000n : 1n;
  const expectedSpotAmountOut = (amountIn * reserveQuoteAmount) / reserveBaseAmount;
  const pairMaxDeviationBps = resolvePairMaxDeviationBps(
    pairArtifact,
    defaultMaxDeviationBps
  );

  await ensureTraderRole(pair, operator, trader.address, autoGrantTrader);
  await fundTraderIfNeeded({
    tokenAddress: inputTokenAddress,
    trader,
    requiredAmount: amountIn,
    autoFundTrader,
  });

  const quoteAmount = await pair.quote(inputTokenAddress, amountIn);
  if (quoteAmount <= 0n) {
    throw new Error(`Quote is zero for ${pairArtifact.key}`);
  }

  const outputTokenAddress =
    token0Address.toLowerCase() === inputTokenAddress.toLowerCase()
      ? await pair.token1()
      : token0Address;
  const outputToken = await ethers.getContractAt(
    ["function balanceOf(address) view returns (uint256)"],
    outputTokenAddress
  );

  const beforeOutput = await outputToken.balanceOf(trader.address);
  await (await inputToken.connect(trader.signer).approve(pairArtifact.pair, amountIn)).wait();
  await (
    await pair
      .connect(trader.signer)
      .swapExactInput(inputTokenAddress, amountIn, quoteAmount, trader.address)
  ).wait();
  const afterOutput = await outputToken.balanceOf(trader.address);
  const actualAmountOut = afterOutput - beforeOutput;
  const deviationBps = computeDeviationBps(expectedSpotAmountOut, actualAmountOut);

  if (actualAmountOut !== quoteAmount) {
    throw new Error(`Executed output mismatch for ${pairArtifact.key}`);
  }

  if (deviationBps > BigInt(pairMaxDeviationBps)) {
    throw new Error(
      `Deviation ${deviationBps} bps exceeds ${pairMaxDeviationBps} bps for ${pairArtifact.key}`
    );
  }

  return {
    key: pairArtifact.key,
    pairMaxDeviationBps,
    amountIn: amountIn.toString(),
    amountOut: actualAmountOut.toString(),
    quotedAmountOut: quoteAmount.toString(),
    expectedSpotAmountOut: expectedSpotAmountOut.toString(),
    deviationBps: deviationBps.toString(),
    trader: trader.address,
  };
}

async function main() {
  const hre = require("hardhat");
  const [defaultOperator, defaultTrader] = await ethers.getSigners();
  const networkName = hre.network.name;
  const deploymentsDir = path.join(__dirname, "..", "deployments");
  const artifactPath = path.join(
    deploymentsDir,
    `private-korestable-pairs-${networkName}.json`
  );

  const forceDeploy = parseBooleanEnv(
    process.env.PRIVATE_PAIR_SMOKE_FORCE_DEPLOY,
    networkName === "hardhat"
  );
  const defaultMaxDeviationBps = parseIntegerEnv(
    process.env.PRIVATE_PAIR_SMOKE_MAX_DEVIATION_BPS,
    50
  );
  const autoGrantTrader = parseBooleanEnv(
    process.env.PRIVATE_PAIR_SMOKE_AUTO_GRANT_TRADER,
    networkName === "hardhat"
  );
  const autoFundTrader = parseBooleanEnv(
    process.env.PRIVATE_PAIR_SMOKE_AUTO_FUND_TRADER,
    networkName === "hardhat"
  );
  const operator = getConfiguredWallet("PRIVATE_PAIR_SMOKE_OPERATOR_KEY") || defaultOperator;
  const traderSigner = getConfiguredWallet("PRIVATE_PAIR_SMOKE_TRADER_KEY") || defaultTrader;
  const trader = {
    address: normalizeAddress(await traderSigner.getAddress()),
    signer: traderSigner,
  };

  const deployment = forceDeploy || !fs.existsSync(artifactPath)
    ? await deployPrivateKorestablePairs()
    : readJson(artifactPath);

  const seededPairs = deployment.seededPairs || [];
  if (seededPairs.length === 0) {
    throw new Error("No seeded pairs found. Enable PRIVATE_PAIR_SEED_LIQUIDITY before smoke testing.");
  }

  const results = [];
  for (const pairArtifact of seededPairs) {
    results.push(await smokePair({
      pairArtifact,
      operator,
      trader,
      defaultMaxDeviationBps,
      autoGrantTrader,
      autoFundTrader,
    }));
  }

  const output = {
    network: networkName,
    trader: trader.address,
    operator: normalizeAddress(await operator.getAddress()),
    defaultMaxDeviationBps,
    autoGrantTrader,
    autoFundTrader,
    pairCount: results.length,
    results,
    timestamp: new Date().toISOString(),
  };

  const outputPath = path.join(
    deploymentsDir,
    `private-korestable-pairs-smoke-${networkName}.json`
  );
  fs.writeFileSync(outputPath, JSON.stringify(output, null, 2));

  console.log(`Private pair smoke results written to ${outputPath}`);
  console.log(JSON.stringify(output, null, 2));
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});