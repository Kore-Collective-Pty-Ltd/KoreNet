#!/usr/bin/env node

const { loadPrivatePairsEnv } = require("./lib/load-private-pairs-env");

const envLoad = loadPrivatePairsEnv();

const LIVE_BASE_ADDRESS_VARS = [
  "PRIVATE_KORESTABLE_ADDRESS",
  "PRIVATE_M0_ADDRESS",
  "PRIVATE_M1_ADDRESS",
  "PRIVATE_M2_ADDRESS",
  "PRIVATE_M3_ADDRESS",
  "PRIVATE_M4_ADDRESS",
  "PRIVATE_USDC_ADDRESS",
  "PRIVATE_USDT_ADDRESS",
  "PRIVATE_TRC20_ADDRESS",
  "PRIVATE_BTC_ADDRESS",
  "PRIVATE_KOREBTC_ADDRESS",
  "PRIVATE_XRP_ADDRESS",
];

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

const SUPPORTED_NETWORKS = new Set([
  "hardhat",
  "localhost",
  "korechain_local",
  ...Object.keys(NETWORK_DEPLOYER_KEYS),
]);

function parseArgs(argv) {
  let network = process.env.HARDHAT_NETWORK || "hardhat";
  let mode = "both";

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
    if (token === "--mode" && argv[index + 1]) {
      mode = argv[index + 1];
      index += 1;
      continue;
    }
    if (token.startsWith("--mode=")) {
      mode = token.split("=", 2)[1];
    }
  }

  return { network, mode };
}

function hasValue(name) {
  const value = process.env[name];
  return Boolean(value && String(value).trim());
}

function pushMissing(missing, names, reason) {
  missing.push({ names, reason });
}

function validateMode(mode) {
  if (!["deploy", "smoke", "both"].includes(mode)) {
    throw new Error(`Unsupported mode '${mode}'. Use deploy, smoke, or both.`);
  }
}

function isLocalNetwork(network) {
  return network === "hardhat" || network === "localhost" || network === "korechain_local";
}

function main() {
  const { network, mode } = parseArgs(process.argv.slice(2));
  validateMode(mode);

  if (!SUPPORTED_NETWORKS.has(network)) {
    throw new Error(`Unsupported network '${network}' for private-pair preflight.`);
  }

  const localNetwork = isLocalNetwork(network);
  const missing = [];
  const notes = [];

  if (localNetwork) {
    notes.push("Local network detected: mock assets and local KUSDv2 fallback are allowed.");
  } else {
    const deployerKeys = NETWORK_DEPLOYER_KEYS[network] || [];
    if (!deployerKeys.some(hasValue)) {
      pushMissing(
        missing,
        deployerKeys,
        "set one deployer key for the selected network"
      );
    }

    for (const name of LIVE_BASE_ADDRESS_VARS) {
      if (!hasValue(name)) {
        pushMissing(missing, [name], "required for live deploy/smoke runs");
      }
    }
  }

  if (mode === "smoke" || mode === "both") {
    if (!localNetwork) {
      if (!hasValue("PRIVATE_PAIR_SMOKE_OPERATOR_KEY")) {
        pushMissing(missing, ["PRIVATE_PAIR_SMOKE_OPERATOR_KEY"], "required for live smoke verification");
      }
      if (!hasValue("PRIVATE_PAIR_SMOKE_TRADER_KEY")) {
        pushMissing(missing, ["PRIVATE_PAIR_SMOKE_TRADER_KEY"], "required for live smoke verification");
      }
    } else {
      notes.push("Local smoke mode can fall back to Hardhat signers when explicit smoke keys are absent.");
    }
  }

  const summary = {
    network,
    mode,
    localNetwork,
    ok: missing.length === 0,
    loadedEnvFiles: envLoad.loaded,
    missing,
    notes,
  };

  if (summary.ok) {
    console.log(JSON.stringify(summary, null, 2));
    return;
  }

  console.error(JSON.stringify(summary, null, 2));
  process.exitCode = 1;
}

try {
  main();
} catch (error) {
  console.error(error.message);
  process.exit(1);
}