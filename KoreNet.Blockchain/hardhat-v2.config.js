/**
 * hardhat-v2.config.js
 *
 * Minimal Hardhat config for compiling contracts_v2/ independently.
 * The main hardhat.config.js points sources to ./contracts; this one
 * points to ./contracts_v2 so MonetaryLayerV2 (and any new v2 contracts)
 * are compiled and their artifacts emitted under artifacts/contracts_v2/.
 *
 * Usage:
 *   cd KoreNet.Blockchain
 *   npx hardhat compile --config hardhat-v2.config.js
 */
require("@nomicfoundation/hardhat-toolbox");

/** @type import('hardhat/config').HardhatUserConfig */
module.exports = {
  paths: {
    sources:  "./contracts_v2",
    artifacts: "./artifacts",
    cache:     "./cache-v2",
  },
  solidity: {
    compilers: [
      {
        version: "0.8.20",
        settings: {
          optimizer: { enabled: true, runs: 200 },
          viaIR: true,
          evmVersion: "london",
        },
      },
      {
        version: "0.8.24",
        settings: {
          optimizer: { enabled: true, runs: 200 },
          viaIR: true,
          evmVersion: "london",
        },
      },
    ],
  },
  networks: {
    korechain: {
      url: process.env.KORECHAIN_RPC_URL || "https://rpc.korenet.cloud",
      accounts: process.env.KORECHAIN_DEPLOYER_KEY
        ? [process.env.KORECHAIN_DEPLOYER_KEY]
        : [],
      gasPrice: parseInt(process.env.KORECHAIN_GAS_PRICE || "0"),
    },
    korechain_testnet: {
      url: process.env.KORECHAIN_TESTNET_RPC_URL || "https://testnet-rpc.korenet.cloud",
      accounts: process.env.KORECHAIN_DEPLOYER_KEY
        ? [process.env.KORECHAIN_DEPLOYER_KEY]
        : [],
      gasPrice: parseInt(process.env.KORECHAIN_TESTNET_GAS_PRICE || "0"),
    },
  },
};
