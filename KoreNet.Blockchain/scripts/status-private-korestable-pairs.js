#!/usr/bin/env node

const fs = require("fs");
const path = require("path");
const { loadPrivatePairsEnv } = require("./lib/load-private-pairs-env");

const envLoad = loadPrivatePairsEnv();

const NETWORK_DEPLOYER_KEYS = {
  korechain: ["KORECHAIN_DEPLOYER_KEY"],
  korechain_testnet: ["KORECHAIN_DEPLOYER_KEY"],
  ethereum: ["ETHEREUM_DEPLOYER_KEY", "ECOSYSTEM_DEPLOYER_KEY", "PRIVATE_KEY"],
  polygon: ["POLYGON_DEPLOYER_KEY", "ECOSYSTEM_DEPLOYER_KEY", "PRIVATE_KEY"],
  bsc: ["BSC_DEPLOYER_KEY", "ECOSYSTEM_DEPLOYER_KEY", "PRIVATE_KEY"],
  arbitrum: ["ARBITRUM_DEPLOYER_KEY", "ECOSYSTEM_DEPLOYER_KEY", "PRIVATE_KEY"],
  optimism: ["OPTIMISM_DEPLOYER_KEY", "ECOSYSTEM_DEPLOYER_KEY", "PRIVATE_KEY"],
  base: ["BASE_DEPLOYER_KEY", "ECOSYSTEM_DEPLOYER_KEY", "PRIVATE_KEY"],
  avalanche: ["AVALANCHE_DEPLOYER_KEY", "ECOSYSTEM_DEPLOYER_KEY", "PRIVATE_KEY"],
  "polygon-mumbai": ["MUMBAI_DEPLOYER_KEY", "ECOSYSTEM_DEPLOYER_KEY", "PRIVATE_KEY"],
  sepolia: ["SEPOLIA_DEPLOYER_KEY", "ECOSYSTEM_DEPLOYER_KEY", "PRIVATE_KEY"],
  "arbitrum-sepolia": ["ARBITRUM_SEPOLIA_DEPLOYER_KEY", "ECOSYSTEM_DEPLOYER_KEY", "PRIVATE_KEY"],
  "optimism-sepolia": ["OPTIMISM_SEPOLIA_DEPLOYER_KEY", "ECOSYSTEM_DEPLOYER_KEY", "PRIVATE_KEY"],
  "base-sepolia": ["BASE_SEPOLIA_DEPLOYER_KEY", "ECOSYSTEM_DEPLOYER_KEY", "PRIVATE_KEY"],
  "avalanche-fuji": ["AVALANCHE_FUJI_DEPLOYER_KEY", "ECOSYSTEM_DEPLOYER_KEY", "PRIVATE_KEY"],
  "bsc-testnet": ["BSC_TESTNET_DEPLOYER_KEY", "ECOSYSTEM_DEPLOYER_KEY", "PRIVATE_KEY"],
};

const PAIR_CONFIGS = [
  { key: "M0_KORESTABLE_PRIVATE", code: "M0", envVar: "PRIVATE_M0_ADDRESS", artifactPath: ["legacy_fiat", "m0"], localFallback: "deploy MockERC20 M0" },
  { key: "M1_KORESTABLE_PRIVATE", code: "M1", envVar: "PRIVATE_M1_ADDRESS", artifactPath: ["legacy_fiat", "m1"], localFallback: "deploy MockERC20 M1" },
  { key: "M2_KORESTABLE_PRIVATE", code: "M2", envVar: "PRIVATE_M2_ADDRESS", artifactPath: ["contracts", "KoreSovereignV2"], localFallback: "deploy MockERC20 M2" },
  { key: "M3_KORESTABLE_PRIVATE", code: "M3", envVar: "PRIVATE_M3_ADDRESS", artifactPath: null, localFallback: "deploy MockERC20 M3" },
  { key: "M4_KORESTABLE_PRIVATE", code: "M4", envVar: "PRIVATE_M4_ADDRESS", artifactPath: null, localFallback: "deploy MockERC20 M4" },
  { key: "USDC_KORESTABLE_PRIVATE", code: "USDC", envVar: "PRIVATE_USDC_ADDRESS", artifactPath: null, localFallback: "deploy MockERC20 USDC" },
  { key: "USDT_KORESTABLE_PRIVATE", code: "USDT", envVar: "PRIVATE_USDT_ADDRESS", artifactPath: null, localFallback: "deploy MockERC20 USDT" },
  { key: "TRC20_KORESTABLE_PRIVATE", code: "TRC20", envVar: "PRIVATE_TRC20_ADDRESS", artifactPath: null, localFallback: "deploy MockERC20 TRC20" },
  { key: "BTC_KORESTABLE_PRIVATE", code: "BTC", envVar: "PRIVATE_BTC_ADDRESS", artifactPath: null, localFallback: "deploy MockERC20 BTC" },
  { key: "KOREBTC_KORESTABLE_PRIVATE", code: "KOREBTC", envVar: "PRIVATE_KOREBTC_ADDRESS", artifactPath: null, localFallback: "deploy MockERC20 KOREBTC" },
  { key: "XRP_KORESTABLE_PRIVATE", code: "XRP", envVar: "PRIVATE_XRP_ADDRESS", artifactPath: null, localFallback: "deploy MockERC20 XRP" },
];

function parseArgs(argv) {
  let network = process.env.HARDHAT_NETWORK || "hardhat";
  let summary = false;
  let failOnMissing = false;

  for (let index = 0; index < argv.length; index += 1) {
    const token = argv[index];
    if (token === "--network" && argv[index + 1]) {
      network = argv[index + 1];
      index += 1;
      continue;
    }
    if (token.startsWith("--network=")) {
      network = token.split("=", 2)[1];
      continue;
    }
    if (token === "--summary") {
      summary = true;
      continue;
    }
    if (token === "--fail-on-missing") {
      failOnMissing = true;
    }
  }

  return { network, summary, failOnMissing };
}

function hasValue(name) {
  const value = process.env[name];
  return Boolean(value && String(value).trim());
}

function isLocalNetwork(network) {
  return network === "hardhat" || network === "localhost" || network === "korechain_local";
}

function normalizeAddress(candidate) {
  return candidate && /^0x[a-fA-F0-9]{40}$/.test(candidate) ? candidate : null;
}

function parseAddressList(value) {
  if (!value) {
    return [];
  }

  return value
    .split(",")
    .map((entry) => entry.trim())
    .filter((entry) => /^0x[a-fA-F0-9]{40}$/.test(entry));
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

function readJsonIfExists(filePath) {
  if (!fs.existsSync(filePath)) {
    return null;
  }

  return JSON.parse(fs.readFileSync(filePath, "utf8"));
}

function readPath(object, keys) {
  if (!keys) {
    return null;
  }

  return keys.reduce((value, key) => (value == null ? null : value[key]), object);
}

function summarizeKoreStable(network, monetaryDeployment) {
  const envAddress = normalizeAddress(process.env.PRIVATE_KORESTABLE_ADDRESS);
  const artifactAddress = normalizeAddress(monetaryDeployment?.contracts?.KoreStableV2);

  if (envAddress) {
    return { address: envAddress, source: "env" };
  }

  if (isLocalNetwork(network)) {
    if (artifactAddress) {
      return {
        address: artifactAddress,
        source: "deployment-artifact-if-valid",
        fallback: "deploy local KoreStableV2 if artifact address is stale",
      };
    }

    return {
      address: null,
      source: "local-fallback",
      fallback: "deploy local KoreStableV2",
    };
  }

  return {
    address: artifactAddress,
    source: artifactAddress ? "deployment-artifact" : "missing",
  };
}

function summarizePair(network, monetaryDeployment, pairConfig) {
  const envAddress = normalizeAddress(process.env[pairConfig.envVar]);
  const artifactAddress = normalizeAddress(readPath(monetaryDeployment, pairConfig.artifactPath));

  if (envAddress) {
    return {
      key: pairConfig.key,
      code: pairConfig.code,
      envVar: pairConfig.envVar,
      address: envAddress,
      source: "env",
    };
  }

  if (artifactAddress) {
    return {
      key: pairConfig.key,
      code: pairConfig.code,
      envVar: pairConfig.envVar,
      address: artifactAddress,
      source: "deployment-artifact",
      fallback: isLocalNetwork(network) ? pairConfig.localFallback : null,
    };
  }

  return {
    key: pairConfig.key,
    code: pairConfig.code,
    envVar: pairConfig.envVar,
    address: null,
    source: isLocalNetwork(network) ? "local-fallback" : "missing",
    fallback: isLocalNetwork(network) ? pairConfig.localFallback : null,
  };
}

function renderCompactSummary(summary) {
  const pairSourceCounts = summary.pairs.reduce((counts, pair) => {
    counts[pair.source] = (counts[pair.source] || 0) + 1;
    return counts;
  }, {});

  const missingPairs = summary.pairs
    .filter((pair) => pair.source === "missing")
    .map((pair) => pair.code);

  const envPairs = summary.pairs
    .filter((pair) => pair.source === "env")
    .map((pair) => pair.code);

  const missingRequirements = summary.missing
    .map((entry) => `${entry.kind}:${entry.detail.join("|")}`)
    .join(";");

  const lines = [
    `network=${summary.network}`,
    `localNetwork=${summary.localNetwork}`,
    `loadedEnvFiles=${summary.loadedEnvFiles.join(",") || "<none>"}`,
    `deployerKeyConfigured=${summary.deployerKey.configured}`,
    `koreStableSource=${summary.koreStable.source}`,
    `seedLiquidity=${summary.seedLiquidity}`,
    `feeBps=${summary.feeBps}`,
    `smokeOperatorKeyConfigured=${summary.smoke.operatorKeyConfigured}`,
    `smokeTraderKeyConfigured=${summary.smoke.traderKeyConfigured}`,
    `ready=${summary.missing.length === 0}`,
    `pairSources=${JSON.stringify(pairSourceCounts)}`,
    `envPairs=${envPairs.join(",") || "<none>"}`,
    `missingPairs=${missingPairs.join(",") || "<none>"}`,
    `missing=${missingRequirements || "<none>"}`,
  ];

  return `${lines.join("\n")}\n`;
}

function collectMissing(summary) {
  if (summary.localNetwork) {
    return [];
  }

  const missing = [];

  if (!summary.deployerKey.configured) {
    missing.push({ kind: "deployer-key", detail: summary.deployerKey.candidates });
  }

  if (summary.koreStable.source === "missing") {
    missing.push({ kind: "korestable", detail: ["PRIVATE_KORESTABLE_ADDRESS"] });
  }

  if (!summary.smoke.operatorKeyConfigured) {
    missing.push({ kind: "smoke-operator", detail: ["PRIVATE_PAIR_SMOKE_OPERATOR_KEY"] });
  }

  if (!summary.smoke.traderKeyConfigured) {
    missing.push({ kind: "smoke-trader", detail: ["PRIVATE_PAIR_SMOKE_TRADER_KEY"] });
  }

  const missingPairs = summary.pairs
    .filter((pair) => pair.source === "missing")
    .map((pair) => pair.envVar);

  if (missingPairs.length > 0) {
    missing.push({ kind: "pair-addresses", detail: missingPairs });
  }

  return missing;
}

function main() {
  const {
    network,
    summary: summaryMode,
    failOnMissing,
  } = parseArgs(process.argv.slice(2));
  const deploymentsDir = path.join(__dirname, "..", "deployments");
  const monetaryDeployment = readJsonIfExists(
    path.join(deploymentsDir, `monetary-layer-v2-${network}.json`)
  );

  const deployerKeyCandidates = NETWORK_DEPLOYER_KEYS[network] || [];
  const selectedDeployerKey = deployerKeyCandidates.find(hasValue) || null;

  const statusSummary = {
    network,
    localNetwork: isLocalNetwork(network),
    loadedEnvFiles: envLoad.loaded,
    dedicatedEnvFile: envLoad.dedicatedEnvPath,
    deployerKey: {
      selected: selectedDeployerKey,
      candidates: deployerKeyCandidates,
      configured: Boolean(selectedDeployerKey),
    },
    admin: normalizeAddress(process.env.PRIVATE_PAIR_ADMIN_ADDRESS),
    liquidityOperator:
      normalizeAddress(process.env.PRIVATE_PAIR_LIQUIDITY_OPERATOR) ||
      normalizeAddress(process.env.PRIVATE_PAIR_ADMIN_ADDRESS),
    traderAddresses: parseAddressList(process.env.PRIVATE_PAIR_TRADER_ADDRESSES),
    seedLiquidity: parseBooleanEnv(
      process.env.PRIVATE_PAIR_SEED_LIQUIDITY,
      network === "hardhat"
    ),
    feeBps: Number(process.env.PRIVATE_PAIR_FEE_BPS || "30"),
    smoke: {
      operatorKeyConfigured: hasValue("PRIVATE_PAIR_SMOKE_OPERATOR_KEY"),
      traderKeyConfigured: hasValue("PRIVATE_PAIR_SMOKE_TRADER_KEY"),
      maxDeviationBps: Number(process.env.PRIVATE_PAIR_SMOKE_MAX_DEVIATION_BPS || "50"),
      autoGrantTrader: parseBooleanEnv(
        process.env.PRIVATE_PAIR_SMOKE_AUTO_GRANT_TRADER,
        network === "hardhat"
      ),
      autoFundTrader: parseBooleanEnv(
        process.env.PRIVATE_PAIR_SMOKE_AUTO_FUND_TRADER,
        network === "hardhat"
      ),
    },
    koreStable: summarizeKoreStable(network, monetaryDeployment),
    pairs: PAIR_CONFIGS.map((pairConfig) => summarizePair(network, monetaryDeployment, pairConfig)),
  };

  statusSummary.missing = collectMissing(statusSummary);

  if (summaryMode) {
    process.stdout.write(renderCompactSummary(statusSummary));
    if (failOnMissing && statusSummary.missing.length > 0) {
      process.exitCode = 1;
    }
    return;
  }

  console.log(JSON.stringify(statusSummary, null, 2));

  if (failOnMissing && statusSummary.missing.length > 0) {
    process.exitCode = 1;
  }
}

try {
  main();
} catch (error) {
  console.error(error.message);
  process.exit(1);
}