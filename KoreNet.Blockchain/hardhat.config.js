require("@nomicfoundation/hardhat-toolbox");
require("@openzeppelin/hardhat-upgrades");
require("dotenv").config();

/** @type import('hardhat/config').HardhatUserConfig */
module.exports = {
  solidity: {
    compilers: [
      {
        version: "0.8.20",
        settings: {
          optimizer: { enabled: true, runs: 200 },
          viaIR: true
        }
      },
      {
        version: "0.8.24",
        settings: {
          optimizer: { enabled: true, runs: 200 },
          viaIR: true,
          evmVersion: "cancun"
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
    ethereum: {
      url: process.env.ETHEREUM_RPC_URL || "https://eth-mainnet.alchemyapi.io/v2/YOUR-API-KEY",
      accounts: process.env.PRIVATE_KEY ? [process.env.PRIVATE_KEY] : [],
      chainId: 1,
      gasPrice: 20000000000, // 20 gwei
    },
    polygon: {
      url: process.env.POLYGON_RPC_URL || "https://polygon-rpc.com",
      accounts: process.env.PRIVATE_KEY ? [process.env.PRIVATE_KEY] : [],
      chainId: 137,
      gasPrice: 30000000000, // 30 gwei
    },
    bsc: {
      url: process.env.BSC_RPC_URL || "https://bsc-dataseed1.binance.org",
      accounts: process.env.PRIVATE_KEY ? [process.env.PRIVATE_KEY] : [],
      chainId: 56,
      gasPrice: 5000000000, // 5 gwei
    },
    "polygon-mumbai": {
      url: process.env.MUMBAI_RPC_URL || "https://rpc-mumbai.maticvigil.com",
      accounts: process.env.PRIVATE_KEY ? [process.env.PRIVATE_KEY] : [],
      chainId: 80001,
      gasPrice: 1000000000, // 1 gwei
    },
    sepolia: {
      url: process.env.SEPOLIA_RPC_URL || "https://sepolia.infura.io/v3/YOUR-API-KEY",
      accounts: process.env.PRIVATE_KEY ? [process.env.PRIVATE_KEY] : [],
      chainId: 11155111,
    },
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
  etherscan: {
    apiKey: {
      mainnet: process.env.ETHERSCAN_API_KEY,
      polygon: process.env.POLYGONSCAN_API_KEY,
      bsc: process.env.BSCSCAN_API_KEY,
      polygonMumbai: process.env.POLYGONSCAN_API_KEY
    }
  },
  gasReporter: {
    enabled: process.env.REPORT_GAS !== undefined,
    currency: "USD"
  }
};
