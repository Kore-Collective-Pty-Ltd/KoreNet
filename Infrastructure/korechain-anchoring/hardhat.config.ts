import { HardhatUserConfig } from "hardhat/config";
import "@nomicfoundation/hardhat-toolbox";
import * as dotenv from "dotenv";

dotenv.config();

const KORECHAIN_RPC_URL = process.env.KORECHAIN_RPC_URL || "https://rpc.korenet.cloud";
const KORECHAIN_TESTNET_RPC_URL = process.env.KORECHAIN_TESTNET_RPC_URL || "https://testnet-rpc.korenet.cloud";
const DEPLOYER_PRIVATE_KEY = process.env.KORECHAIN_DEPLOYER_KEY || "0x0000000000000000000000000000000000000000000000000000000000000000";

const config: HardhatUserConfig = {
  solidity: {
    version: "0.8.20",
    settings: {
      optimizer: {
        enabled: true,
        runs: 200,
      },
      evmVersion: "paris",
    },
  },
  networks: {
    hardhat: {
      chainId: 31337,
    },
    korechain: {
      url: KORECHAIN_RPC_URL,
      accounts: DEPLOYER_PRIVATE_KEY !== "0x0000000000000000000000000000000000000000000000000000000000000000" 
        ? [DEPLOYER_PRIVATE_KEY] 
        : [],
      chainId: parseInt(process.env.KORECHAIN_CHAIN_ID || "7777"),
      gasPrice: "auto",
    },
    korechain_testnet: {
      url: KORECHAIN_TESTNET_RPC_URL,
      accounts: DEPLOYER_PRIVATE_KEY !== "0x0000000000000000000000000000000000000000000000000000000000000000" 
        ? [DEPLOYER_PRIVATE_KEY] 
        : [],
      chainId: parseInt(process.env.KORECHAIN_TESTNET_CHAIN_ID || "7778"),
      gasPrice: "auto",
    },
  },
  paths: {
    sources: "./contracts",
    tests: "./test",
    cache: "./cache",
    artifacts: "./artifacts",
  },
  typechain: {
    outDir: "typechain-types",
    target: "ethers-v6",
  },
};

export default config;
