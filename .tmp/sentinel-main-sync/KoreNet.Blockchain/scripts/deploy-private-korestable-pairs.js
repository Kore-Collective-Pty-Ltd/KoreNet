/* eslint-disable no-console */
const { ethers } = require("hardhat");
const fs = require("fs");
const path = require("path");

function readJsonIfExists(filePath) {
  if (!fs.existsSync(filePath)) {
    return null;
  }
  return JSON.parse(fs.readFileSync(filePath, "utf8"));
}

function normalizeAddress(candidate) {
  return candidate && ethers.isAddress(candidate) ? candidate : null;
}

function parseAddressList(value) {
  if (!value) {
    return [];
  }

  return value
    .split(",")
    .map((entry) => entry.trim())
    .filter((entry) => entry.length > 0)
    .filter((entry) => ethers.isAddress(entry));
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

function parseSeedWholeUnits(value, fallback) {
  const resolved = value == null || value === "" ? fallback : value;
  return String(resolved);
}

function readEnvString(value) {
  return value == null || value === "" ? null : String(value);
}

function isUsableTokenAddress(candidate) {
  return Boolean(candidate && candidate !== ethers.ZeroAddress);
}

async function ensurePairTokenAddress({
  networkName,
  envAddress,
  fallbackAddress,
  mockName,
  mockSymbol,
  mockDecimals,
  deployedMocks,
}) {
  const resolvedAddress = normalizeAddress(envAddress) || normalizeAddress(fallbackAddress);
  if (isUsableTokenAddress(resolvedAddress)) {
    if (networkName !== "hardhat") {
      return resolvedAddress;
    }

    const code = await ethers.provider.getCode(resolvedAddress);
    if (code && code !== "0x") {
      return resolvedAddress;
    }
  }

  if (networkName !== "hardhat") {
    return resolvedAddress;
  }

  const MockToken = await ethers.getContractFactory("MockERC20");
  const mockToken = await MockToken.deploy(mockName, mockSymbol, mockDecimals);
  await mockToken.waitForDeployment();

  const mockAddress = await mockToken.getAddress();
  deployedMocks.push({
    name: mockName,
    symbol: mockSymbol,
    decimals: mockDecimals,
    address: mockAddress,
  });

  return mockAddress;
}

async function isExpectedKoreStableAddress(candidate) {
  const resolvedAddress = normalizeAddress(candidate);
  if (!isUsableTokenAddress(resolvedAddress)) {
    return false;
  }

  const code = await ethers.provider.getCode(resolvedAddress);
  if (!code || code === "0x") {
    return false;
  }

  try {
    const token = await ethers.getContractAt(
      [
        "function symbol() view returns (string)",
        "function decimals() view returns (uint8)",
      ],
      resolvedAddress
    );

    const [symbol, decimals] = await Promise.all([
      token.symbol(),
      token.decimals(),
    ]);

    return symbol === "KUSDv2" && Number(decimals) === 6;
  } catch {
    return false;
  }
}

async function resolveKoreStableAddress({
  networkName,
  admin,
  envAddress,
  fallbackAddress,
}) {
  const explicitAddress = normalizeAddress(envAddress);
  if (isUsableTokenAddress(explicitAddress)) {
    return {
      address: explicitAddress,
      source: "env",
    };
  }

  const recordedAddress = normalizeAddress(fallbackAddress);
  if (networkName !== "hardhat") {
    return {
      address: recordedAddress,
      source: recordedAddress ? "deployment-artifact" : "missing",
    };
  }

  if (await isExpectedKoreStableAddress(recordedAddress)) {
    return {
      address: recordedAddress,
      source: "deployment-artifact",
    };
  }

  const KoreStableV2 = await ethers.getContractFactory("KoreStableV2");
  const koreStable = await KoreStableV2.deploy(admin);
  await koreStable.waitForDeployment();

  return {
    address: await koreStable.getAddress(),
    source: "deployed-local-korestablev2",
  };
}

async function getErc20Metadata(tokenAddress) {
  const token = await ethers.getContractAt(
    [
      "function symbol() view returns (string)",
      "function decimals() view returns (uint8)",
      "function balanceOf(address) view returns (uint256)",
      "function approve(address,uint256) returns (bool)",
    ],
    tokenAddress
  );

  const [symbol, decimals] = await Promise.all([
    token.symbol(),
    token.decimals(),
  ]);

  return { token, symbol, decimals: Number(decimals) };
}

async function ensureLocalMintableBalance({
  tokenAddress,
  recipient,
  requiredAmount,
  tokenSymbol,
  grantControllerRole,
}) {
  if (requiredAmount === 0n) {
    return { funded: false, mintedAmount: 0n };
  }

  const erc20 = await ethers.getContractAt(
    ["function balanceOf(address) view returns (uint256)"],
    tokenAddress
  );
  const existingBalance = await erc20.balanceOf(recipient);
  if (existingBalance >= requiredAmount) {
    return { funded: false, mintedAmount: 0n };
  }

  const deficit = requiredAmount - existingBalance;

  if (grantControllerRole) {
    const token = await ethers.getContractAt(
      [
        "function CONTROLLER_ROLE() view returns (bytes32)",
        "function hasRole(bytes32,address) view returns (bool)",
        "function grantRole(bytes32,address)",
        "function mint(address,uint256,string)",
      ],
      tokenAddress
    );
    const controllerRole = await token.CONTROLLER_ROLE();
    if (!(await token.hasRole(controllerRole, recipient))) {
      await (await token.grantRole(controllerRole, recipient)).wait();
    }
    await (await token.mint(recipient, deficit, "private-pair-seed")).wait();
    return { funded: true, mintedAmount: deficit };
  }

  const token = await ethers.getContractAt(
    ["function mint(address,uint256)"],
    tokenAddress
  );
  await (await token.mint(recipient, deficit)).wait();
  return { funded: true, mintedAmount: deficit };
}

function getPegPlan(pairDefinition) {
  const baseUnits = parseSeedWholeUnits(
    process.env[`PRIVATE_${pairDefinition.seedCode}_PEG_BASE_UNITS`],
    pairDefinition.defaultPegBaseUnits
  );
  const koreStableUnits = parseSeedWholeUnits(
    process.env[`PRIVATE_${pairDefinition.seedCode}_PEG_KORESTABLE_UNITS`],
    pairDefinition.defaultPegKoreStableUnits
  );

  if (BigInt(baseUnits) <= 0n || BigInt(koreStableUnits) <= 0n) {
    throw new Error(`Peg units must be positive for ${pairDefinition.key}`);
  }

  return {
    baseUnits,
    koreStableUnits,
    source:
      process.env[`PRIVATE_${pairDefinition.seedCode}_PEG_BASE_UNITS`] ||
      process.env[`PRIVATE_${pairDefinition.seedCode}_PEG_KORESTABLE_UNITS`]
        ? "env"
        : "default",
  };
}

function getSeedPlan(pairDefinition) {
  const pegPlan = getPegPlan(pairDefinition);
  const baseUnits = parseSeedWholeUnits(
    process.env[`PRIVATE_${pairDefinition.seedCode}_SEED_BASE_UNITS`],
    pairDefinition.defaultSeedBaseUnits
  );
  const explicitQuoteUnits = readEnvString(
    process.env[`PRIVATE_${pairDefinition.seedCode}_SEED_KORESTABLE_UNITS`]
  );
  const derivedQuoteUnits = (
    (BigInt(baseUnits) * BigInt(pegPlan.koreStableUnits)) /
    BigInt(pegPlan.baseUnits)
  ).toString();
  const quoteUnits = explicitQuoteUnits || derivedQuoteUnits;

  return {
    baseUnits,
    quoteUnits,
    source: explicitQuoteUnits ? "seed-env" : "peg-derived",
  };
}

function toRatioString(numerator, denominator) {
  if (denominator === 0n) {
    return null;
  }

  const scale = 1_000_000n;
  const scaled = (numerator * scale) / denominator;
  const whole = scaled / scale;
  const fractional = (scaled % scale).toString().padStart(6, "0").replace(/0+$/, "");
  return fractional.length > 0 ? `${whole}.${fractional}` : whole.toString();
}

function toWholeUnitRatioString({
  numeratorAmount,
  numeratorDecimals,
  denominatorAmount,
  denominatorDecimals,
}) {
  const normalizedNumerator = numeratorAmount * (10n ** BigInt(denominatorDecimals));
  const normalizedDenominator = denominatorAmount * (10n ** BigInt(numeratorDecimals));
  return toRatioString(normalizedNumerator, normalizedDenominator);
}

async function deployPrivateKorestablePairs() {
  const hre = require("hardhat");
  const [deployer] = await ethers.getSigners();
  const network = await ethers.provider.getNetwork();
  const networkName = hre.network.name;

  const deploymentsDir = path.join(__dirname, "..", "deployments");
  const monetaryPath = path.join(
    deploymentsDir,
    `monetary-layer-v2-${networkName}.json`
  );
  const monetaryDeployment = readJsonIfExists(monetaryPath);

  const admin = normalizeAddress(process.env.PRIVATE_PAIR_ADMIN_ADDRESS) || deployer.address;
  const liquidityOperator =
    normalizeAddress(process.env.PRIVATE_PAIR_LIQUIDITY_OPERATOR) || admin;
  const traderAddresses = parseAddressList(process.env.PRIVATE_PAIR_TRADER_ADDRESSES);
  const feeBps = Number(process.env.PRIVATE_PAIR_FEE_BPS || "30");
  const seedLiquidity = parseBooleanEnv(
    process.env.PRIVATE_PAIR_SEED_LIQUIDITY,
    networkName === "hardhat"
  );

  if (!Number.isInteger(feeBps) || feeBps < 0 || feeBps > 1000) {
    throw new Error(`PRIVATE_PAIR_FEE_BPS must be in [0,1000]; got ${feeBps}`);
  }

  const koreStableResolution = await resolveKoreStableAddress({
    networkName,
    admin,
    envAddress: process.env.PRIVATE_KORESTABLE_ADDRESS,
    fallbackAddress: monetaryDeployment?.contracts?.KoreStableV2,
  });
  const koreStableAddress = koreStableResolution.address;

  if (!koreStableAddress) {
    throw new Error(
      "KoreStableV2 address not found. Set PRIVATE_KORESTABLE_ADDRESS or deploy the monetary layer first."
    );
  }

  const deployedMocks = [];

  const pairDefinitions = [
    {
      key: "M0_KORESTABLE_PRIVATE",
      seedCode: "M0",
      symbol: "M0/KUSDv2",
      defaultSeedBaseUnits: "1000000",
      defaultPegBaseUnits: "1",
      defaultPegKoreStableUnits: "1",
      token: await ensurePairTokenAddress({
        networkName,
        envAddress: process.env.PRIVATE_M0_ADDRESS,
        fallbackAddress: monetaryDeployment?.legacy_fiat?.m0,
        mockName: "Mock M0",
        mockSymbol: "M0",
        mockDecimals: 18,
        deployedMocks,
      }),
    },
    {
      key: "M1_KORESTABLE_PRIVATE",
      seedCode: "M1",
      symbol: "M1/KUSDv2",
      defaultSeedBaseUnits: "1000000",
      defaultPegBaseUnits: "1",
      defaultPegKoreStableUnits: "1",
      token: await ensurePairTokenAddress({
        networkName,
        envAddress: process.env.PRIVATE_M1_ADDRESS,
        fallbackAddress: monetaryDeployment?.legacy_fiat?.m1,
        mockName: "Mock M1",
        mockSymbol: "M1",
        mockDecimals: 18,
        deployedMocks,
      }),
    },
    {
      key: "M2_KORESTABLE_PRIVATE",
      seedCode: "M2",
      symbol: "M2/KUSDv2",
      defaultSeedBaseUnits: "1000000",
      defaultPegBaseUnits: "1",
      defaultPegKoreStableUnits: "1",
      token: await ensurePairTokenAddress({
        networkName,
        envAddress: process.env.PRIVATE_M2_ADDRESS,
        fallbackAddress: monetaryDeployment?.contracts?.KoreSovereignV2,
        mockName: "Mock M2",
        mockSymbol: "M2",
        mockDecimals: 6,
        deployedMocks,
      }),
    },
    {
      key: "M3_KORESTABLE_PRIVATE",
      seedCode: "M3",
      symbol: "M3/KUSDv2",
      defaultSeedBaseUnits: "1000000",
      defaultPegBaseUnits: "1",
      defaultPegKoreStableUnits: "1",
      token: await ensurePairTokenAddress({
        networkName,
        envAddress: process.env.PRIVATE_M3_ADDRESS,
        fallbackAddress: null,
        mockName: "Mock M3",
        mockSymbol: "M3",
        mockDecimals: 6,
        deployedMocks,
      }),
    },
    {
      key: "M4_KORESTABLE_PRIVATE",
      seedCode: "M4",
      symbol: "M4/KUSDv2",
      defaultSeedBaseUnits: "1000000",
      defaultPegBaseUnits: "1",
      defaultPegKoreStableUnits: "1",
      token: await ensurePairTokenAddress({
        networkName,
        envAddress: process.env.PRIVATE_M4_ADDRESS,
        fallbackAddress: null,
        mockName: "Mock M4",
        mockSymbol: "M4",
        mockDecimals: 6,
        deployedMocks,
      }),
    },
    {
      key: "USDC_KORESTABLE_PRIVATE",
      seedCode: "USDC",
      symbol: "USDC/KUSDv2",
      defaultSeedBaseUnits: "1000000",
      defaultPegBaseUnits: "1",
      defaultPegKoreStableUnits: "1",
      token: await ensurePairTokenAddress({
        networkName,
        envAddress: process.env.PRIVATE_USDC_ADDRESS,
        fallbackAddress: null,
        mockName: "Mock USD Coin",
        mockSymbol: "USDC",
        mockDecimals: 6,
        deployedMocks,
      }),
    },
    {
      key: "USDT_KORESTABLE_PRIVATE",
      seedCode: "USDT",
      symbol: "USDT/KUSDv2",
      defaultSeedBaseUnits: "1000000",
      defaultPegBaseUnits: "1",
      defaultPegKoreStableUnits: "1",
      token: await ensurePairTokenAddress({
        networkName,
        envAddress: process.env.PRIVATE_USDT_ADDRESS,
        fallbackAddress: null,
        mockName: "Mock Tether USD",
        mockSymbol: "USDT",
        mockDecimals: 6,
        deployedMocks,
      }),
    },
    {
      key: "TRC20_KORESTABLE_PRIVATE",
      seedCode: "TRC20",
      symbol: "TRC20/KUSDv2",
      defaultSeedBaseUnits: "1000000",
      defaultPegBaseUnits: "1",
      defaultPegKoreStableUnits: "1",
      token: await ensurePairTokenAddress({
        networkName,
        envAddress: process.env.PRIVATE_TRC20_ADDRESS,
        fallbackAddress: null,
        mockName: "Mock TRC20 Dollar",
        mockSymbol: "TRC20",
        mockDecimals: 6,
        deployedMocks,
      }),
    },
    {
      key: "BTC_KORESTABLE_PRIVATE",
      seedCode: "BTC",
      symbol: "BTC/KUSDv2",
      defaultSeedBaseUnits: "100",
      defaultPegBaseUnits: "1",
      defaultPegKoreStableUnits: "10000",
      token: await ensurePairTokenAddress({
        networkName,
        envAddress: process.env.PRIVATE_BTC_ADDRESS,
        fallbackAddress: null,
        mockName: "Mock Bitcoin",
        mockSymbol: "BTC",
        mockDecimals: 8,
        deployedMocks,
      }),
    },
    {
      key: "KOREBTC_KORESTABLE_PRIVATE",
      seedCode: "KOREBTC",
      symbol: "KoreBTC/KUSDv2",
      defaultSeedBaseUnits: "100",
      defaultPegBaseUnits: "1",
      defaultPegKoreStableUnits: "10000",
      token: await ensurePairTokenAddress({
        networkName,
        envAddress: process.env.PRIVATE_KOREBTC_ADDRESS,
        fallbackAddress: null,
        mockName: "Mock KoreBTC",
        mockSymbol: "KOREBTC",
        mockDecimals: 8,
        deployedMocks,
      }),
    },
    {
      key: "XRP_KORESTABLE_PRIVATE",
      seedCode: "XRP",
      symbol: "XRP/KUSDv2",
      defaultSeedBaseUnits: "1000000",
      defaultPegBaseUnits: "1",
      defaultPegKoreStableUnits: "1",
      token: await ensurePairTokenAddress({
        networkName,
        envAddress: process.env.PRIVATE_XRP_ADDRESS,
        fallbackAddress: null,
        mockName: "Mock XRP",
        mockSymbol: "XRP",
        mockDecimals: 6,
        deployedMocks,
      }),
    },
  ];

  console.log(`Deploying private KoreStable pairs on ${networkName} (${network.chainId})`);
  console.log(`  deployer=${deployer.address}`);
  console.log(`  admin=${admin}`);
  console.log(`  liquidityOperator=${liquidityOperator}`);
  console.log(`  traders=${traderAddresses.join(",") || "<none>"}`);
  console.log(`  koreStable=${koreStableAddress}`);
  console.log(`  koreStableSource=${koreStableResolution.source}`);
  console.log(`  seedLiquidity=${seedLiquidity}`);

  const Factory = await ethers.getContractFactory("PrivateKoreLiquidityFactory");
  const factory = await Factory.deploy(admin);
  await factory.waitForDeployment();
  const factoryAddress = await factory.getAddress();

  const createdPairs = [];
  const skippedPairs = [];
  const seededPairs = [];

  const LIQUIDITY_ADMIN_ROLE = ethers.keccak256(
    ethers.toUtf8Bytes("LIQUIDITY_ADMIN_ROLE")
  );

  for (const pairDefinition of pairDefinitions) {
    if (!pairDefinition.token || pairDefinition.token === ethers.ZeroAddress) {
      skippedPairs.push({
        ...pairDefinition,
        reason: "missing token address",
      });
      continue;
    }

    if (pairDefinition.token.toLowerCase() === koreStableAddress.toLowerCase()) {
      skippedPairs.push({
        ...pairDefinition,
        reason: "token matches KoreStable address",
      });
      continue;
    }

    const tx = await factory.createPair(
      pairDefinition.key,
      pairDefinition.symbol,
      admin,
      pairDefinition.token,
      koreStableAddress,
      feeBps
    );
    await tx.wait();

    const pairRecord = await factory.pairAt(createdPairs.length);
    const pair = await ethers.getContractAt(
      "PrivateKoreLiquidityPair",
      pairRecord.pair
    );

    if (liquidityOperator.toLowerCase() !== admin.toLowerCase()) {
      await (await pair.grantRole(LIQUIDITY_ADMIN_ROLE, liquidityOperator)).wait();
    }

    for (const traderAddress of traderAddresses) {
      await (await pair.setTraderAccess(traderAddress, true)).wait();
    }

    if (seedLiquidity) {
      const [baseMeta, quoteMeta] = await Promise.all([
        getErc20Metadata(pairDefinition.token),
        getErc20Metadata(koreStableAddress),
      ]);
      const pegPlan = getPegPlan(pairDefinition);
      const seedPlan = getSeedPlan(pairDefinition);
      const baseAmount = ethers.parseUnits(seedPlan.baseUnits, baseMeta.decimals);
      const quoteAmount = ethers.parseUnits(seedPlan.quoteUnits, quoteMeta.decimals);
      const pairToken0 = await pair.token0();

      if (networkName === "hardhat") {
        await ensureLocalMintableBalance({
          tokenAddress: pairDefinition.token,
          recipient: deployer.address,
          requiredAmount: baseAmount,
          tokenSymbol: baseMeta.symbol,
          grantControllerRole: false,
        });
        await ensureLocalMintableBalance({
          tokenAddress: koreStableAddress,
          recipient: deployer.address,
          requiredAmount: quoteAmount,
          tokenSymbol: quoteMeta.symbol,
          grantControllerRole: koreStableResolution.source === "deployed-local-korestablev2",
        });
      }

      await (await baseMeta.token.approve(pairRecord.pair, baseAmount)).wait();
      await (await quoteMeta.token.approve(pairRecord.pair, quoteAmount)).wait();

      const amount0 =
        pairToken0.toLowerCase() === pairDefinition.token.toLowerCase()
          ? baseAmount
          : quoteAmount;
      const amount1 =
        pairToken0.toLowerCase() === pairDefinition.token.toLowerCase()
          ? quoteAmount
          : baseAmount;

      await (await pair.addLiquidity(amount0, amount1)).wait();

      seededPairs.push({
        key: pairDefinition.key,
        pair: pairRecord.pair,
        baseToken: pairDefinition.token,
        baseSymbol: baseMeta.symbol,
        pricingModel: "constant-product",
        pegPolicy: "soft-pegged-around-korestable via configured reserve ratio",
        pegBaseUnits: pegPlan.baseUnits,
        pegKoreStableUnits: pegPlan.koreStableUnits,
        pegSource: pegPlan.source,
        expectedPegKoreStablePerBaseUnit: toRatioString(
          BigInt(pegPlan.koreStableUnits),
          BigInt(pegPlan.baseUnits)
        ),
        expectedPegBaseUnitsPerKoreStable: toRatioString(
          BigInt(pegPlan.baseUnits),
          BigInt(pegPlan.koreStableUnits)
        ),
        reserveRatioBaseToKoreStable: `${seedPlan.baseUnits}:${seedPlan.quoteUnits}`,
        liquidityRatioSource: seedPlan.source,
        impliedKoreStablePerBaseUnit: toWholeUnitRatioString({
          numeratorAmount: quoteAmount,
          numeratorDecimals: quoteMeta.decimals,
          denominatorAmount: baseAmount,
          denominatorDecimals: baseMeta.decimals,
        }),
        impliedBaseUnitsPerKoreStable: toWholeUnitRatioString({
          numeratorAmount: baseAmount,
          numeratorDecimals: baseMeta.decimals,
          denominatorAmount: quoteAmount,
          denominatorDecimals: quoteMeta.decimals,
        }),
        baseAmount: baseAmount.toString(),
        koreStableAmount: quoteAmount.toString(),
      });
    }

    createdPairs.push({
      key: pairDefinition.key,
      symbol: pairDefinition.symbol,
      pair: pairRecord.pair,
      token: pairDefinition.token,
      koreStable: koreStableAddress,
      traders: traderAddresses,
    });
  }

  const output = {
    network: networkName,
    chainId: Number(network.chainId),
    deployer: deployer.address,
    admin,
    liquidityOperator,
    feeBps,
    factory: factoryAddress,
    koreStable: koreStableAddress,
    koreStableSource: koreStableResolution.source,
    seedLiquidity,
    traders: traderAddresses,
    mockTokens: deployedMocks,
    pairs: createdPairs,
    seededPairs,
    skippedPairs,
    timestamp: new Date().toISOString(),
  };

  const outputPath = path.join(
    deploymentsDir,
    `private-korestable-pairs-${networkName}.json`
  );
  fs.writeFileSync(outputPath, JSON.stringify(output, null, 2));

  console.log(`Private pair deployment written to ${outputPath}`);
  console.log(JSON.stringify(output, null, 2));

  return {
    ...output,
    outputPath,
  };
}

if (require.main === module) {
  deployPrivateKorestablePairs().catch((error) => {
    console.error(error);
    process.exit(1);
  });
}

module.exports = {
  deployPrivateKorestablePairs,
};