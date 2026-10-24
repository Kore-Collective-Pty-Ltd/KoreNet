require("@nomicfoundation/hardhat-toolbox");
require("@openzeppelin/hardhat-upgrades");
require("./scripts/lib/load-private-pairs-env").loadPrivatePairsEnv();

// Resolve deployer private key for a given chain. We allow a chain-specific
// env var (e.g. ETHEREUM_DEPLOYER_KEY) or fall back to the shared
// ECOSYSTEM_DEPLOYER_KEY / PRIVATE_KEY. Returns [] if nothing is set so
// Hardhat can still parse the config without secrets (fail-closed at deploy
// time, not at parse time).
function resolveAccounts(chainEnvVar) {
  const key =
    process.env[chainEnvVar] ||
    process.env.ECOSYSTEM_DEPLOYER_KEY ||
    process.env.PRIVATE_KEY;
  return key ? [key] : [];
}

/** @type import('hardhat/config').HardhatUserConfig */
module.exports = {
  paths: {
    sources: "./contracts"
  },
  solidity: {
    compilers: [
      {
        version: "0.8.20",
        settings: {
          optimizer: { enabled: true, runs: 200 },
          viaIR: true,
          evmVersion: "london"
        }
      },
      {
        version: "0.8.24",
        settings: {
          optimizer: { enabled: true, runs: 200 },
          viaIR: true,
          evmVersion: "london"
        }
      }
    ]
  },
  networks: {
    hardhat: {
      chainId: 1337
    },
    localhost: {
      url: "http://127.0.0.1:8545"
    },
    korechain_local: {
      url: "http://127.0.0.1:8548",
      accounts: "remote",
      chainId: 1337,
      gasPrice: "auto",
    },
    korechain: {
      url: process.env.KORECHAIN_RPC_URL || "https://rpc.korenet.cloud",
      accounts: process.env.KORECHAIN_DEPLOYER_KEY ? [process.env.KORECHAIN_DEPLOYER_KEY] : [],
      chainId: parseInt(process.env.KORECHAIN_CHAIN_ID || "7777"),
      gasPrice: "auto",
    },
    korechain_testnet: {
      url: process.env.KORECHAIN_TESTNET_RPC_URL || "https://testnet-rpc.korenet.cloud",
      accounts: process.env.KORECHAIN_DEPLOYER_KEY ? [process.env.KORECHAIN_DEPLOYER_KEY] : [],
      chainId: parseInt(process.env.KORECHAIN_TESTNET_CHAIN_ID || "7778"),
      gasPrice: "auto",
    },
    // ── Public EVM mainnets (PR-6 ecosystem deploys) ─────────────────────────
    ethereum: {
      url: process.env.ETHEREUM_RPC_URL || "https://eth.llamarpc.com",
      accounts: resolveAccounts("ETHEREUM_DEPLOYER_KEY"),
      chainId: 1,
      gasPrice: "auto",
    },
    polygon: {
      url: process.env.POLYGON_RPC_URL || "https://polygon-rpc.com",
      accounts: resolveAccounts("POLYGON_DEPLOYER_KEY"),
      chainId: 137,
      gasPrice: "auto",
    },
    bsc: {
      url: process.env.BSC_RPC_URL || "https://bsc-dataseed1.binance.org",
      accounts: resolveAccounts("BSC_DEPLOYER_KEY"),
      chainId: 56,
      gasPrice: "auto",
    },
    arbitrum: {
      url: process.env.ARBITRUM_RPC_URL || "https://arb1.arbitrum.io/rpc",
      accounts: resolveAccounts("ARBITRUM_DEPLOYER_KEY"),
      chainId: 42161,
      gasPrice: "auto",
    },
    optimism: {
      url: process.env.OPTIMISM_RPC_URL || "https://mainnet.optimism.io",
      accounts: resolveAccounts("OPTIMISM_DEPLOYER_KEY"),
      chainId: 10,
      gasPrice: "auto",
    },
    base: {
      url: process.env.BASE_RPC_URL || "https://mainnet.base.org",
      accounts: resolveAccounts("BASE_DEPLOYER_KEY"),
      chainId: 8453,
      gasPrice: "auto",
    },
    avalanche: {
      url: process.env.AVALANCHE_RPC_URL || "https://api.avax.network/ext/bc/C/rpc",
      accounts: resolveAccounts("AVALANCHE_DEPLOYER_KEY"),
      chainId: 43114,
      gasPrice: "auto",
    },
    // ── Public EVM testnets (deployment rehearsal) ───────────────────────────
    "polygon-mumbai": {
      url: process.env.MUMBAI_RPC_URL || "https://rpc-mumbai.maticvigil.com",
      accounts: resolveAccounts("MUMBAI_DEPLOYER_KEY"),
      chainId: 80001,
      gasPrice: "auto",
    },
    sepolia: {
      url: process.env.SEPOLIA_RPC_URL || "https://rpc.sepolia.org",
      accounts: resolveAccounts("SEPOLIA_DEPLOYER_KEY"),
      chainId: 11155111,
      gasPrice: "auto",
    },
    "arbitrum-sepolia": {
      url: process.env.ARBITRUM_SEPOLIA_RPC_URL || "https://sepolia-rollup.arbitrum.io/rpc",
      accounts: resolveAccounts("ARBITRUM_SEPOLIA_DEPLOYER_KEY"),
      chainId: 421614,
      gasPrice: "auto",
    },
    "optimism-sepolia": {
      url: process.env.OPTIMISM_SEPOLIA_RPC_URL || "https://sepolia.optimism.io",
      accounts: resolveAccounts("OPTIMISM_SEPOLIA_DEPLOYER_KEY"),
      chainId: 11155420,
      gasPrice: "auto",
    },
    "base-sepolia": {
      url: process.env.BASE_SEPOLIA_RPC_URL || "https://sepolia.base.org",
      accounts: resolveAccounts("BASE_SEPOLIA_DEPLOYER_KEY"),
      chainId: 84532,
      gasPrice: "auto",
    },
    "avalanche-fuji": {
      url: process.env.AVALANCHE_FUJI_RPC_URL || "https://api.avax-test.network/ext/bc/C/rpc",
      accounts: resolveAccounts("AVALANCHE_FUJI_DEPLOYER_KEY"),
      chainId: 43113,
      gasPrice: "auto",
    },
    "bsc-testnet": {
      url: process.env.BSC_TESTNET_RPC_URL || "https://data-seed-prebsc-1-s1.binance.org:8545",
      accounts: resolveAccounts("BSC_TESTNET_DEPLOYER_KEY"),
      chainId: 97,
      gasPrice: "auto",
    },
    // ── Tron (non-EVM, separate tronbox toolchain; kept for reference only) ──
    tron: {
      url: process.env.TRON_RPC_URL || "https://api.trongrid.io",
      accounts: process.env.TRON_PRIVATE_KEY ? [process.env.TRON_PRIVATE_KEY] : [],
      chainId: 728126428,
      gasPrice: 420000000000,
      headers: {
        "TRON-PRO-API-KEY": process.env.TRON_API_KEY || ""
      }
    },
    "tron-shasta": {
      url: process.env.TRON_SHASTA_RPC_URL || "https://api.shasta.trongrid.io",
      accounts: process.env.TRON_PRIVATE_KEY ? [process.env.TRON_PRIVATE_KEY] : [],
      chainId: 2494104990,
      gasPrice: 420000000000,
      headers: {
        "TRON-PRO-API-KEY": process.env.TRON_API_KEY || ""
      }
    }
  },
  sourcify: {
    enabled: true
  },
  etherscan: {
    // hardhat-verify only uses the Etherscan V2 (multichain) API when apiKey is a
    // single string; the per-network map below still targets the retired V1 API.
    apiKey: process.env.ETHERSCAN_V2_API_KEY || {
      mainnet:       process.env.ETHERSCAN_API_KEY || "",
      polygon:       process.env.POLYGONSCAN_API_KEY || "",
      bsc:           process.env.BSCSCAN_API_KEY || "",
      arbitrumOne:   process.env.ARBISCAN_API_KEY || "",
      optimisticEthereum: process.env.OPTIMISTIC_ETHERSCAN_API_KEY || "",
      base:          process.env.BASESCAN_API_KEY || "",
      avalanche:     process.env.SNOWTRACE_API_KEY || "",
      polygonMumbai: process.env.POLYGONSCAN_API_KEY || "",
      sepolia:       process.env.ETHERSCAN_API_KEY || "",
      arbitrumSepolia:  process.env.ARBISCAN_API_KEY || "",
      optimisticSepolia: process.env.OPTIMISTIC_ETHERSCAN_API_KEY || "",
      baseSepolia:   process.env.BASESCAN_API_KEY || "",
      avalancheFujiTestnet: process.env.SNOWTRACE_API_KEY || "",
      bscTestnet:    process.env.BSCSCAN_API_KEY || ""
    }
  },
  gasReporter: {
    enabled: process.env.REPORT_GAS !== undefined,
    currency: "USD"
  }
};
