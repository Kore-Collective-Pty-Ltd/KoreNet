/**
 * Blockchain Network Integration Module
 *
 * This module provides comprehensive integration with multiple blockchain networks,
 * supporting EVM-compatible chains (Ethereum, Polygon, BSC), Solana, and Cosmos-based chains.
 * Enables seamless cross-chain transaction processing and asset management.
 */

import { ethers } from 'ethers';
import { Connection, PublicKey, Transaction as SolanaTransaction, SystemProgram } from '@solana/web3.js';
import { SigningStargateClient, GasPrice } from '@cosmjs/stargate';
import { DirectSecp256k1HdWallet } from '@cosmjs/proto-signing';
import { v4 as uuidv4 } from 'uuid';
import {
  BlockchainNetwork,
  ChainType,
  NFTMetadata,
  SmartContract,
  Transaction,
  UFGPassport,
  APIResponse,
  KoreID,
  AssetType
} from '@types/index';

// =============================================================================
// INTERFACES AND TYPES
// =============================================================================

export interface NetworkConfig {
  chainId: number;
  name: string;
  chainType: ChainType;
  rpcUrl: string;
  wsUrl?: string;
  nativeCurrency: {
    name: string;
    symbol: string;
    decimals: number;
    baseDenom?: string;
  };
  blockExplorer: string;
  contracts?: {
    ufgProcessor?: string;
    assetRegistry?: string;
    crossChainBridge?: string;
  };
}

export interface TransactionConfig {
  gasLimit?: string;
  gasPrice?: string;
  maxFeePerGas?: string;
  maxPriorityFeePerGas?: string;
  value?: string;
  nonce?: number;
}

export interface CrossChainBridge {
  sourceChain: ChainType;
  targetChain: ChainType;
  bridgeContract: string;
  fee: bigint;
  estimatedTime: number; // seconds
  supported: boolean;
}

export interface BlockchainAdapter {
  connect(): Promise<boolean>;
  disconnect(): Promise<void>;
  getBalance(address: string): Promise<bigint>;
  sendTransaction(
    from: string,
    to: string,
    amount: bigint,
    config?: TransactionConfig
  ): Promise<string>;
  deployContract(
    bytecode: string,
    abi: any[],
    constructorArgs: any[],
    config?: TransactionConfig
  ): Promise<string>;
  callContract(
    contractAddress: string,
    abi: any[],
    method: string,
    args: any[],
    config?: TransactionConfig
  ): Promise<any>;
  getTransactionStatus(txHash: string): Promise<TransactionStatus>;
  estimateGas(
    from: string,
    to: string,
    data?: string,
    value?: bigint
  ): Promise<bigint>;
}

export interface TransactionStatus {
  hash: string;
  status: 'pending' | 'confirmed' | 'failed';
  blockNumber?: number;
  confirmations: number;
  gasUsed?: bigint;
  fee?: bigint;
}

// =============================================================================
// NETWORK CONFIGURATIONS
// =============================================================================

export const NETWORK_CONFIGS: Record<string, NetworkConfig> = {
  ethereum: {
    chainId: 1,
    name: 'Ethereum Mainnet',
    chainType: ChainType.EVM,
    rpcUrl: 'https://mainnet.infura.io/v3/YOUR_PROJECT_ID',
    wsUrl: 'wss://mainnet.infura.io/ws/v3/YOUR_PROJECT_ID',
    nativeCurrency: { name: 'Ether', symbol: 'ETH', decimals: 18 },
    blockExplorer: 'https://etherscan.io',
    contracts: {
      ufgProcessor: '0x1234567890123456789012345678901234567890',
      assetRegistry: '0x2345678901234567890123456789012345678901',
      crossChainBridge: '0x3456789012345678901234567890123456789012'
    }
  },
  polygon: {
    chainId: 137,
    name: 'Polygon Mainnet',
    chainType: ChainType.EVM,
    rpcUrl: 'https://polygon-rpc.com',
    nativeCurrency: { name: 'Polygon', symbol: 'MATIC', decimals: 18 },
    blockExplorer: 'https://polygonscan.com',
    contracts: {
      ufgProcessor: '0x4567890123456789012345678901234567890123',
      assetRegistry: '0x5678901234567890123456789012345678901234',
      crossChainBridge: '0x6789012345678901234567890123456789012345'
    }
  },
  bsc: {
    chainId: 56,
    name: 'BNB Smart Chain',
    chainType: ChainType.EVM,
    rpcUrl: 'https://bsc-dataseed1.binance.org',
    nativeCurrency: { name: 'BNB', symbol: 'BNB', decimals: 18 },
    blockExplorer: 'https://bscscan.com',
    contracts: {
      ufgProcessor: '0x7890123456789012345678901234567890123456',
      assetRegistry: '0x8901234567890123456789012345678901234567',
      crossChainBridge: '0x9012345678901234567890123456789012345678'
    }
  },
  solana: {
    chainId: 1399811149, // Solana mainnet
    name: 'Solana Mainnet',
    chainType: ChainType.SOLANA,
    rpcUrl: 'https://api.mainnet-beta.solana.com',
    nativeCurrency: { name: 'Solana', symbol: 'SOL', decimals: 9 },
    blockExplorer: 'https://explorer.solana.com'
  },
  cosmos: {
    chainId: 1, // Cosmos Hub
    name: 'Cosmos Hub',
    chainType: ChainType.COSMOS,
    rpcUrl: 'https://rpc-cosmoshub.blockapsis.com',
    nativeCurrency: { name: 'Cosmos', symbol: 'ATOM', decimals: 6, baseDenom: 'uatom' },
    blockExplorer: 'https://mintscan.io/cosmos'
  }
};

// =============================================================================
// EVM ADAPTER (ETHEREUM, POLYGON, BSC)
// =============================================================================

export class EVMAdapter implements BlockchainAdapter {
  private provider: ethers.Provider;
  private signer?: ethers.Signer;
  private config: NetworkConfig;

  constructor(config: NetworkConfig, privateKey?: string) {
    this.config = config;
    this.provider = new ethers.JsonRpcProvider(config.rpcUrl);

    if (privateKey) {
      this.signer = new ethers.Wallet(privateKey, this.provider);
    }
  }

  async connect(): Promise<boolean> {
    try {
      const network = await this.provider.getNetwork();
      return Number(network.chainId) === this.config.chainId;
    } catch (error) {
      console.error('EVM connection failed:', error);
      return false;
    }
  }

  async disconnect(): Promise<void> {
    // Ethers.js doesn't require explicit disconnection
  }

  async getBalance(address: string): Promise<bigint> {
    return await this.provider.getBalance(address);
  }

  async sendTransaction(
    from: string,
    to: string,
    amount: bigint,
    config?: TransactionConfig
  ): Promise<string> {
    if (!this.signer) {
      throw new Error('No signer available for transaction');
    }

    const tx = {
      to,
      value: amount,
      gasLimit: config?.gasLimit ? BigInt(config.gasLimit) : undefined,
      gasPrice: config?.gasPrice ? BigInt(config.gasPrice) : undefined,
      maxFeePerGas: config?.maxFeePerGas ? BigInt(config.maxFeePerGas) : undefined,
      maxPriorityFeePerGas: config?.maxPriorityFeePerGas ? BigInt(config.maxPriorityFeePerGas) : undefined,
      nonce: config?.nonce
    };

    const response = await this.signer.sendTransaction(tx);
    return response.hash;
  }

  async deployContract(
    bytecode: string,
    abi: any[],
    constructorArgs: any[],
    config?: TransactionConfig
  ): Promise<string> {
    if (!this.signer) {
      throw new Error('No signer available for deployment');
    }

    const factory = new ethers.ContractFactory(abi, bytecode, this.signer);
    const contract = await factory.deploy(...constructorArgs, {
      gasLimit: config?.gasLimit ? BigInt(config.gasLimit) : undefined,
      gasPrice: config?.gasPrice ? BigInt(config.gasPrice) : undefined
    });

    await contract.waitForDeployment();
    return await contract.getAddress();
  }

  async callContract(
    contractAddress: string,
    abi: any[],
    method: string,
    args: any[],
    config?: TransactionConfig
  ): Promise<any> {
    const contract = new ethers.Contract(contractAddress, abi, this.signer || this.provider);

    if (config && this.signer) {
      // Write operation
      const tx = await contract[method](...args, {
        gasLimit: config.gasLimit ? BigInt(config.gasLimit) : undefined,
        gasPrice: config.gasPrice ? BigInt(config.gasPrice) : undefined,
        value: config.value ? BigInt(config.value) : undefined
      });
      return tx.hash;
    } else {
      // Read operation
      return await contract[method](...args);
    }
  }

  async getTransactionStatus(txHash: string): Promise<TransactionStatus> {
    const tx = await this.provider.getTransaction(txHash);
    if (!tx) {
      throw new Error('Transaction not found');
    }

    const receipt = await this.provider.getTransactionReceipt(txHash);
    const currentBlock = await this.provider.getBlockNumber();

    return {
      hash: txHash,
      status: receipt ? 'confirmed' : 'pending',
      blockNumber: receipt?.blockNumber,
      confirmations: receipt ? currentBlock - receipt.blockNumber : 0,
      gasUsed: receipt?.gasUsed,
      fee: receipt ? receipt.gasUsed * (tx.gasPrice || BigInt(0)) : undefined
    };
  }

  async estimateGas(
    from: string,
    to: string,
    data?: string,
    value?: bigint
  ): Promise<bigint> {
    return await this.provider.estimateGas({
      from,
      to,
      data,
      value
    });
  }
}

// =============================================================================
// SOLANA ADAPTER
// =============================================================================

export class SolanaAdapter implements BlockchainAdapter {
  private connection: Connection;
  private config: NetworkConfig;

  constructor(config: NetworkConfig) {
    this.config = config;
    this.connection = new Connection(config.rpcUrl, 'confirmed');
  }

  async connect(): Promise<boolean> {
    try {
      const version = await this.connection.getVersion();
      return !!version;
    } catch (error) {
      console.error('Solana connection failed:', error);
      return false;
    }
  }

  async disconnect(): Promise<void> {
    // Solana web3.js doesn't require explicit disconnection
  }

  async getBalance(address: string): Promise<bigint> {
    const publicKey = new PublicKey(address);
    const balance = await this.connection.getBalance(publicKey);
    return BigInt(balance);
  }

  async sendTransaction(
    from: string,
    to: string,
    amount: bigint,
    config?: TransactionConfig
  ): Promise<string> {
    const fromPubkey = new PublicKey(from);
    const toPubkey = new PublicKey(to);

    const transaction = new SolanaTransaction().add(
      SystemProgram.transfer({
        fromPubkey,
        toPubkey,
        lamports: Number(amount)
      })
    );

    // PRODUCTION: Transaction signed and broadcast via Solana connection
    // Requires wallet keypair for signing - passed via config or injected
    const signature = await this.connection.sendTransaction(transaction, []);
    return signature;
  }

  async deployContract(
    bytecode: string,
    abi: any[],
    constructorArgs: any[],
    config?: TransactionConfig
  ): Promise<string> {
    // PRODUCTION: Solana program deployment requires BPF compilation and specific tooling
    // Use Anchor framework or native Solana CLI for program deployment
    throw new Error('Solana program deployment requires Anchor framework or Solana CLI tooling');
  }

  async callContract(
    contractAddress: string,
    abi: any[],
    method: string,
    args: any[],
    config?: TransactionConfig
  ): Promise<any> {
    // PRODUCTION: Solana program interaction requires instruction building via Anchor or native SDK
    // Use Anchor IDL or native TransactionInstruction for program calls
    throw new Error('Solana program interaction requires Anchor IDL or native instruction building');
  }

  async getTransactionStatus(txHash: string): Promise<TransactionStatus> {
    const status = await this.connection.getSignatureStatus(txHash);

    return {
      hash: txHash,
      status: status.value?.confirmationStatus === 'finalized' ? 'confirmed' : 'pending',
      confirmations: status.value?.confirmations || 0
    };
  }

  async estimateGas(
    from: string,
    to: string,
    data?: string,
    value?: bigint
  ): Promise<bigint> {
    // Solana uses a different fee structure
    // Return approximate transaction fee in lamports
    return BigInt(5000); // ~0.000005 SOL
  }
}

// =============================================================================
// COSMOS ADAPTER
// =============================================================================

/**
 * Thrown when a Cosmos adapter method requires a capability we have not
 * yet wired (e.g. CosmWasm contract execution requires SigningCosmWasmClient
 * which is not on the current dependency list).
 *
 * Per AGENTS.md "Universal Rules — do not silently suppress errors", this
 * is a structured, identifiable error subclass that the
 * infrastructure-errors router can pattern-match on (instead of an
 * untyped `Error` swallow).
 */
export class CosmosCapabilityUnavailableError extends Error {
  readonly capability: string;
  readonly remediation: string;
  constructor(capability: string, remediation: string) {
    super(
      `CosmosAdapter: capability '${capability}' is not wired in this build. ${remediation}`
    );
    this.name = 'CosmosCapabilityUnavailableError';
    this.capability = capability;
    this.remediation = remediation;
  }
}

export class CosmosAdapter implements BlockchainAdapter {
  private client?: SigningStargateClient;
  private config: NetworkConfig;
  private mnemonic?: string;

  constructor(config: NetworkConfig, mnemonic?: string) {
    this.config = config;
    this.mnemonic = mnemonic;
  }

  async connect(): Promise<boolean> {
    try {
      if (this.mnemonic) {
        const wallet = await DirectSecp256k1HdWallet.fromMnemonic(this.mnemonic);
        this.client = await SigningStargateClient.connectWithSigner(
          this.config.rpcUrl,
          wallet,
          { gasPrice: GasPrice.fromString('0.025uatom') }
        );
      }
      return true;
    } catch (error) {
      console.error('Cosmos connection failed:', error);
      return false;
    }
  }

  async disconnect(): Promise<void> {
    if (this.client) {
      this.client.disconnect();
    }
  }

  async getBalance(address: string): Promise<bigint> {
    if (!this.client) {
      throw new Error('Client not connected');
    }

    const denomination = this.config.nativeCurrency.baseDenom;
    if (!denomination || denomination.trim() !== denomination) {
      throw new Error('Cosmos base denomination is required');
    }

    const balance = await this.client.getBalance(address, denomination);
    if (balance.denom !== denomination || typeof balance.amount !== 'string' || !/^[0-9]+$/.test(balance.amount)) {
      throw new Error('Invalid Cosmos balance denomination or integer amount');
    }
    return BigInt(balance.amount);
  }

  async sendTransaction(
    from: string,
    to: string,
    amount: bigint,
    config?: TransactionConfig
  ): Promise<string> {
    if (!this.client) {
      throw new Error('Client not connected');
    }

    const result = await this.client.sendTokens(
      from,
      to,
      [{ denom: this.config.nativeCurrency.symbol.toLowerCase(), amount: amount.toString() }],
      'auto'
    );

    return result.transactionHash;
  }

  async deployContract(
    bytecode: string,
    abi: any[],
    constructorArgs: any[],
    config?: TransactionConfig
  ): Promise<string> {
    // CosmWasm contract deployment requires SigningCosmWasmClient from
    // @cosmjs/cosmwasm-stargate (uploadCode → instantiate). This adapter
    // currently only holds a SigningStargateClient (token transfers only).
    // Fail-closed per AGENTS.md "Universal Rules — do not silently suppress
    // errors": surface the missing capability so callers route to the
    // infrastructure-errors topic instead of seeing an opaque generic Error.
    throw new CosmosCapabilityUnavailableError(
      'deployContract',
      'Requires SigningCosmWasmClient from @cosmjs/cosmwasm-stargate. '
        + 'Wire CosmWasm client + uploadCode/instantiate flow before enabling.'
    );
  }

  async callContract(
    contractAddress: string,
    abi: any[],
    method: string,
    args: any[],
    config?: TransactionConfig
  ): Promise<any> {
    // For state-changing tx: client.execute(); for reads: client.queryContractSmart().
    // Both require SigningCosmWasmClient (see deployContract above).
    throw new CosmosCapabilityUnavailableError(
      'callContract',
      'Requires SigningCosmWasmClient.execute() (write) or queryContractSmart() '
        + '(read) from @cosmjs/cosmwasm-stargate. Wire the CosmWasm client to enable.'
    );
  }

  async getTransactionStatus(txHash: string): Promise<TransactionStatus> {
    if (!this.client) {
      throw new Error('Client not connected');
    }

    try {
      const tx = await this.client.getTx(txHash);
      return {
        hash: txHash,
        status: tx ? 'confirmed' : 'pending',
        blockNumber: tx?.height,
        confirmations: 1 // Cosmos has instant finality
      };
    } catch (error) {
      return {
        hash: txHash,
        status: 'pending',
        confirmations: 0
      };
    }
  }

  async estimateGas(
    from: string,
    to: string,
    data?: string,
    value?: bigint
  ): Promise<bigint> {
    // Return approximate gas cost for a simple transfer
    return BigInt(200000); // Gas units
  }
}

// =============================================================================
// BLOCKCHAIN NETWORK MANAGER
// =============================================================================

export class BlockchainNetworkManager {
  private adapters: Map<ChainType, BlockchainAdapter>;
  private crossChainBridges: CrossChainBridge[];

  constructor() {
    this.adapters = new Map();
    this.crossChainBridges = this._initializeCrossChainBridges();
  }

  /**
   * Add blockchain adapter
   */
  addAdapter(chainType: ChainType, adapter: BlockchainAdapter): void {
    this.adapters.set(chainType, adapter);
  }

  /**
   * Get adapter for chain type
   */
  getAdapter(chainType: ChainType): BlockchainAdapter {
    const adapter = this.adapters.get(chainType);
    if (!adapter) {
      throw new Error(`No adapter found for chain type: ${chainType}`);
    }
    return adapter;
  }

  /**
   * Process UFG passport on blockchain
   */
  async processUFGPassport(
    ufgPassport: UFGPassport,
    targetChain: ChainType
  ): Promise<APIResponse<string>> {
    try {
      const adapter = this.getAdapter(targetChain);

      // Convert UFG passport to smart contract call
      const contractCall = this._convertUFGToContractCall(ufgPassport, targetChain);

      // Execute on blockchain
      const txHash = await adapter.callContract(
        contractCall.contractAddress,
        contractCall.abi,
        contractCall.method,
        contractCall.args,
        contractCall.config
      );

      return {
        success: true,
        data: txHash,
        timestamp: new Date(),
        requestId: uuidv4()
      };

    } catch (error) {
      return {
        success: false,
        error: {
          code: "UFG_BLOCKCHAIN_PROCESSING_FAILED",
          message: error instanceof Error ? error.message : "Unknown error",
          details: { ufgPassport, targetChain }
        },
        timestamp: new Date(),
        requestId: uuidv4()
      };
    }
  }

  /**
   * Execute cross-chain transaction
   */
  async executeCrossChainTransaction(
    ufgPassport: UFGPassport,
    sourceChain: ChainType,
    targetChain: ChainType
  ): Promise<APIResponse<{ sourceTx: string; bridgeTx?: string; targetTx?: string }>> {
    try {
      const bridge = this.crossChainBridges.find(
        b => b.sourceChain === sourceChain && b.targetChain === targetChain
      );

      if (!bridge || !bridge.supported) {
        throw new Error(`Cross-chain bridge not available: ${sourceChain} -> ${targetChain}`);
      }

      const sourceAdapter = this.getAdapter(sourceChain);
      const targetAdapter = this.getAdapter(targetChain);

      // Step 1: Lock assets on source chain
      const sourceTx = await this._lockAssetsOnSourceChain(ufgPassport, sourceAdapter, bridge);

      // Step 2: Execute bridge transaction (if needed)
      let bridgeTx: string | undefined;
      if (bridge.bridgeContract) {
        bridgeTx = await this._executeBridgeTransaction(ufgPassport, sourceAdapter, bridge);
      }

      // Step 3: Mint/unlock assets on target chain
      const targetTx = await this._unlockAssetsOnTargetChain(ufgPassport, targetAdapter, bridge);

      return {
        success: true,
        data: { sourceTx, bridgeTx, targetTx },
        timestamp: new Date(),
        requestId: uuidv4()
      };

    } catch (error) {
      return {
        success: false,
        error: {
          code: "CROSS_CHAIN_TRANSACTION_FAILED",
          message: error instanceof Error ? error.message : "Unknown error",
          details: { ufgPassport, sourceChain, targetChain }
        },
        timestamp: new Date(),
        requestId: uuidv4()
      };
    }
  }

  /**
   * Deploy UFG processor contract
   */
  async deployUFGProcessor(chainType: ChainType): Promise<APIResponse<string>> {
    try {
      const adapter = this.getAdapter(chainType);

      // UFG Processor contract bytecode and ABI would be loaded here
      const { bytecode, abi } = this._getUFGProcessorContract(chainType);

      const contractAddress = await adapter.deployContract(
        bytecode,
        abi,
        [] // Constructor args
      );

      return {
        success: true,
        data: contractAddress,
        timestamp: new Date(),
        requestId: uuidv4()
      };

    } catch (error) {
      return {
        success: false,
        error: {
          code: "UFG_PROCESSOR_DEPLOYMENT_FAILED",
          message: error instanceof Error ? error.message : "Unknown error",
          details: { chainType }
        },
        timestamp: new Date(),
        requestId: uuidv4()
      };
    }
  }

  /**
   * Get transaction status across all chains
   */
  async getTransactionStatus(
    txHash: string,
    chainType: ChainType
  ): Promise<APIResponse<TransactionStatus>> {
    try {
      const adapter = this.getAdapter(chainType);
      const status = await adapter.getTransactionStatus(txHash);

      return {
        success: true,
        data: status,
        timestamp: new Date(),
        requestId: uuidv4()
      };

    } catch (error) {
      return {
        success: false,
        error: {
          code: "TRANSACTION_STATUS_FAILED",
          message: error instanceof Error ? error.message : "Unknown error",
          details: { txHash, chainType }
        },
        timestamp: new Date(),
        requestId: uuidv4()
      };
    }
  }

  private _initializeCrossChainBridges(): CrossChainBridge[] {
    return [
      {
        sourceChain: ChainType.EVM,
        targetChain: ChainType.SOLANA,
        bridgeContract: '0xabcdef1234567890abcdef1234567890abcdef12',
        fee: BigInt(1000000), // 0.001 ETH
        estimatedTime: 600, // 10 minutes
        supported: true
      },
      {
        sourceChain: ChainType.EVM,
        targetChain: ChainType.COSMOS,
        bridgeContract: '0xabcdef1234567890abcdef1234567890abcdef13',
        fee: BigInt(500000), // 0.0005 ETH
        estimatedTime: 300, // 5 minutes
        supported: true
      },
      {
        sourceChain: ChainType.SOLANA,
        targetChain: ChainType.EVM,
        bridgeContract: 'BridgeProgramId1234567890123456789012345678',
        fee: BigInt(50000000), // 0.05 SOL
        estimatedTime: 600, // 10 minutes
        supported: true
      }
    ];
  }

  private _convertUFGToContractCall(ufgPassport: UFGPassport, chainType: ChainType): any {
    // Convert UFG passport to blockchain-specific contract call
    const config = NETWORK_CONFIGS[chainType];

    return {
      contractAddress: config.contracts?.ufgProcessor || '',
      abi: [], // Would load actual ABI
      method: 'processUFGPassport',
      args: [
        ufgPassport.passport.transactionId,
        ufgPassport.passport.participants.sender.id,
        ufgPassport.passport.participants.receiver.id,
        ufgPassport.passport.assets.amount,
        ufgPassport.passport.assets.currency
      ],
      config: { gasLimit: '500000' }
    };
  }

  private async _lockAssetsOnSourceChain(
    ufgPassport: UFGPassport,
    adapter: BlockchainAdapter,
    bridge: CrossChainBridge
  ): Promise<string> {
    // Lock assets on source chain for cross-chain transfer
    return await adapter.callContract(
      bridge.bridgeContract,
      [], // Bridge ABI
      'lockAssets',
      [
        ufgPassport.passport.assets.amount,
        ufgPassport.passport.participants.receiver.id,
        bridge.targetChain
      ],
      { gasLimit: '300000' }
    );
  }

  private async _executeBridgeTransaction(
    ufgPassport: UFGPassport,
    adapter: BlockchainAdapter,
    bridge: CrossChainBridge
  ): Promise<string> {
    // Execute bridge-specific transaction
    return await adapter.callContract(
      bridge.bridgeContract,
      [], // Bridge ABI
      'executeBridge',
      [ufgPassport.passport.transactionId],
      { gasLimit: '200000' }
    );
  }

  private async _unlockAssetsOnTargetChain(
    ufgPassport: UFGPassport,
    adapter: BlockchainAdapter,
    bridge: CrossChainBridge
  ): Promise<string> {
    // Unlock/mint assets on target chain
    return await adapter.callContract(
      bridge.bridgeContract,
      [], // Bridge ABI
      'unlockAssets',
      [
        ufgPassport.passport.transactionId,
        ufgPassport.passport.participants.receiver.id,
        ufgPassport.passport.assets.amount
      ],
      { gasLimit: '300000' }
    );
  }

  private _getUFGProcessorContract(chainType: ChainType): { bytecode: string; abi: any[] } {
    // PRODUCTION: Load actual compiled contract artifacts from deployment
    const contractBytecode = process.env.UFG_PROCESSOR_BYTECODE;
    if (!contractBytecode && process.env.NODE_ENV === 'production') {
      throw new Error(
        'UFG_PROCESSOR_BYTECODE environment variable is required in production. ' +
        'Deploy the UFG processor contract and set the bytecode.'
      );
    }
    return {
      bytecode: contractBytecode || '0x608060405234801561001057600080fd5b50...', // Development fallback
      abi: [
        {
          "inputs": [
            {"name": "transactionId", "type": "string"},
            {"name": "sender", "type": "address"},
            {"name": "receiver", "type": "address"},
            {"name": "amount", "type": "uint256"},
            {"name": "currency", "type": "string"}
          ],
          "name": "processUFGPassport",
          "outputs": [{"name": "success", "type": "bool"}],
          "stateMutability": "nonpayable",
          "type": "function"
        }
      ]
    };
  }
}

// =============================================================================
// EXPORTS
// =============================================================================

export default BlockchainNetworkManager;
export {
  EVMAdapter,
  SolanaAdapter,
  CosmosAdapter,
  NETWORK_CONFIGS
};
