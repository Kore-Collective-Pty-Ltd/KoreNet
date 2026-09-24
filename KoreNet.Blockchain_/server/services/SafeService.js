const { ethers } = require('ethers');
const Safe = require('@safe-global/safe-core-sdk').default;
const EthersAdapter = require('@safe-global/safe-ethers-lib').default;
const SafeServiceClient = require('@safe-global/safe-service-client').default;
const winston = require('winston');

/**
 * SafeService - Handles Gnosis Safe multisig operations
 * Provides secure transaction proposal and execution capabilities
 */
class SafeService {
    constructor(config) {
        this.config = config;
        this.logger = winston.createLogger({
            level: 'info',
            format: winston.format.combine(
                winston.format.timestamp(),
                winston.format.json()
            ),
            defaultMeta: { service: 'SafeService' }
        });
        
        this.provider = null;
        this.signer = null;
        this.ethAdapter = null;
        this.safe = null;
        this.safeService = null;
        
        this.init();
    }

    async init() {
        try {
            this.logger.info('Initializing Safe service...', {
                network: this.config.network,
                safeAddress: this.config.safeAddress
            });

            // Initialize provider
            this.provider = new ethers.JsonRpcProvider(this.config.rpcUrl);
            
            // Initialize signer
            this.signer = new ethers.Wallet(this.config.privateKey, this.provider);
            
            // Initialize Ethers adapter
            this.ethAdapter = new EthersAdapter({
                ethers,
                signerOrProvider: this.signer
            });

            // Initialize Safe SDK
            this.safe = await Safe.create({
                ethAdapter: this.ethAdapter,
                safeAddress: this.config.safeAddress
            });

            // Initialize Safe Service Client for transaction service
            const serviceUrls = {
                mainnet: 'https://safe-transaction-mainnet.safe.global',
                goerli: 'https://safe-transaction-goerli.safe.global',
                polygon: 'https://safe-transaction-polygon.safe.global',
                mumbai: 'https://safe-transaction-mumbai.safe.global',
                bsc: 'https://safe-transaction-bsc.safe.global',
                sepolia: 'https://safe-transaction-sepolia.safe.global'
            };

            if (serviceUrls[this.config.network]) {
                this.safeService = new SafeServiceClient({
                    txServiceUrl: serviceUrls[this.config.network],
                    ethAdapter: this.ethAdapter
                });
            }

            this.logger.info('✅ Safe service initialized successfully');
            
        } catch (error) {
            this.logger.error('❌ Failed to initialize Safe service:', error);
            throw error;
        }
    }

    /**
     * Get Safe information
     */
    async getSafeInfo() {
        try {
            const safeAddress = await this.safe.getAddress();
            const threshold = await this.safe.getThreshold();
            const owners = await this.safe.getOwners();
            const nonce = await this.safe.getNonce();
            const balance = await this.provider.getBalance(safeAddress);

            return {
                address: safeAddress,
                threshold,
                owners,
                nonce,
                balance: ethers.formatEther(balance),
                chainId: (await this.provider.getNetwork()).chainId
            };
        } catch (error) {
            this.logger.error('Error getting Safe info:', error);
            throw error;
        }
    }

    /**
     * Propose a transaction to the Safe
     */
    async proposeTransaction(to, value, data, operation = 0) {
        try {
            this.logger.info('Proposing Safe transaction...', {
                to,
                value: value.toString(),
                dataLength: data ? data.length : 0
            });

            // Create Safe transaction
            const safeTransactionData = {
                to,
                value: value.toString(),
                data: data || '0x',
                operation
            };

            const safeTransaction = await this.safe.createTransaction({
                safeTransactionData
            });

            // Sign the transaction
            const signedTransaction = await this.safe.signTransaction(safeTransaction);

            // If Safe service is available, propose the transaction
            if (this.safeService) {
                const safeTxHash = await this.safe.getTransactionHash(signedTransaction);
                const senderAddress = await this.signer.getAddress();

                await this.safeService.proposeTransaction({
                    safeAddress: await this.safe.getAddress(),
                    safeTransactionData: signedTransaction.data,
                    safeTxHash,
                    senderAddress,
                    senderSignature: signedTransaction.signatures.get(senderAddress.toLowerCase()).data
                });

                this.logger.info('✅ Transaction proposed to Safe service', {
                    safeTxHash
                });

                return {
                    success: true,
                    safeTxHash,
                    transaction: signedTransaction.data
                };
            } else {
                // Return signed transaction for manual processing
                this.logger.info('✅ Transaction signed (no Safe service available)', {
                    nonce: signedTransaction.data.nonce
                });

                return {
                    success: true,
                    transaction: signedTransaction,
                    requiresManualExecution: true
                };
            }

        } catch (error) {
            this.logger.error('❌ Error proposing transaction:', error);
            throw error;
        }
    }

    /**
     * Execute a Safe transaction (if threshold is met)
     */
    async executeTransaction(safeTxHash) {
        try {
            if (!this.safeService) {
                throw new Error('Safe service not available for transaction execution');
            }

            const transaction = await this.safeService.getTransaction(safeTxHash);
            const safeTransaction = await this.safe.createTransaction({
                safeTransactionData: transaction
            });

            // Check if transaction has enough confirmations
            if (transaction.confirmations.length < transaction.confirmationsRequired) {
                throw new Error(`Insufficient confirmations: ${transaction.confirmations.length}/${transaction.confirmationsRequired}`);
            }

            // Execute the transaction
            const executeTxResponse = await this.safe.executeTransaction(safeTransaction);
            const receipt = await executeTxResponse.transactionResponse?.wait();

            this.logger.info('✅ Safe transaction executed', {
                safeTxHash,
                txHash: receipt?.hash
            });

            return {
                success: true,
                txHash: receipt?.hash,
                blockNumber: receipt?.blockNumber,
                gasUsed: receipt?.gasUsed?.toString()
            };

        } catch (error) {
            this.logger.error('❌ Error executing Safe transaction:', error);
            throw error;
        }
    }

    /**
     * Get pending transactions
     */
    async getPendingTransactions() {
        try {
            if (!this.safeService) {
                return { transactions: [], message: 'Safe service not available' };
            }

            const safeAddress = await this.safe.getAddress();
            const pendingTxs = await this.safeService.getPendingTransactions(safeAddress);

            return {
                transactions: pendingTxs.results.map(tx => ({
                    safeTxHash: tx.safeTxHash,
                    to: tx.to,
                    value: tx.value,
                    data: tx.data,
                    confirmations: tx.confirmations?.length || 0,
                    confirmationsRequired: tx.confirmationsRequired,
                    submissionDate: tx.submissionDate,
                    executionDate: tx.executionDate,
                    isExecuted: tx.isExecuted,
                    isSuccessful: tx.isSuccessful
                }))
            };

        } catch (error) {
            this.logger.error('Error getting pending transactions:', error);
            throw error;
        }
    }

    /**
     * Confirm/sign a pending transaction
     */
    async confirmTransaction(safeTxHash) {
        try {
            if (!this.safeService) {
                throw new Error('Safe service not available');
            }

            const senderAddress = await this.signer.getAddress();
            
            // Get the transaction
            const transaction = await this.safeService.getTransaction(safeTxHash);
            
            // Create and sign the transaction
            const safeTransaction = await this.safe.createTransaction({
                safeTransactionData: transaction
            });
            
            const signedTransaction = await this.safe.signTransaction(safeTransaction);
            const signature = signedTransaction.signatures.get(senderAddress.toLowerCase()).data;

            // Submit the confirmation
            await this.safeService.confirmTransaction(safeTxHash, signature);

            this.logger.info('✅ Transaction confirmed', {
                safeTxHash,
                signer: senderAddress
            });

            return {
                success: true,
                safeTxHash,
                signer: senderAddress
            };

        } catch (error) {
            this.logger.error('❌ Error confirming transaction:', error);
            throw error;
        }
    }

    /**
     * Create a token transfer transaction
     */
    async proposeTokenTransfer(tokenAddress, to, amount) {
        try {
            // ERC20 transfer function signature
            const transferABI = ['function transfer(address to, uint256 amount) returns (bool)'];
            const tokenInterface = new ethers.Interface(transferABI);
            
            const data = tokenInterface.encodeFunctionData('transfer', [to, amount]);

            return await this.proposeTransaction(tokenAddress, 0, data);

        } catch (error) {
            this.logger.error('Error proposing token transfer:', error);
            throw error;
        }
    }

    /**
     * Create a contract interaction transaction
     */
    async proposeContractCall(contractAddress, functionName, args, abi, value = 0) {
        try {
            const contractInterface = new ethers.Interface(abi);
            const data = contractInterface.encodeFunctionData(functionName, args);

            return await this.proposeTransaction(contractAddress, value, data);

        } catch (error) {
            this.logger.error('Error proposing contract call:', error);
            throw error;
        }
    }

    /**
     * Get transaction history
     */
    async getTransactionHistory(limit = 20) {
        try {
            if (!this.safeService) {
                return { transactions: [], message: 'Safe service not available' };
            }

            const safeAddress = await this.safe.getAddress();
            const txHistory = await this.safeService.getMultisigTransactions(safeAddress, {
                limit,
                executed: true
            });

            return {
                transactions: txHistory.results.map(tx => ({
                    safeTxHash: tx.safeTxHash,
                    to: tx.to,
                    value: tx.value,
                    data: tx.data,
                    executionDate: tx.executionDate,
                    blockNumber: tx.blockNumber,
                    transactionHash: tx.transactionHash,
                    gasUsed: tx.gasUsed,
                    isSuccessful: tx.isSuccessful
                }))
            };

        } catch (error) {
            this.logger.error('Error getting transaction history:', error);
            throw error;
        }
    }
}

module.exports = SafeService;