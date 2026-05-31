const { ethers } = require('ethers');
const winston = require('winston');

/**
 * WalletService - Handles MasterWallet operations and metadata management
 * Provides secure wallet creation and 5B metadata token management
 */
class WalletService {
    constructor(config) {
        this.config = config;
        this.logger = winston.createLogger({
            level: 'info',
            format: winston.format.combine(
                winston.format.timestamp(),
                winston.format.json()
            ),
            defaultMeta: { service: 'WalletService' }
        });
        
        this.provider = null;
        this.signer = null;
        this.contract = null;
        
        // MasterWallet ABI
        this.walletABI = [
            'constructor(string name, string symbol, address initialOwner, address feeRecipient)',
            'function createWallet(string walletType)',
            'function mintMetadataToken(address to, string metadataJson) payable returns (uint256)',
            'function batchMintMetadataTokens(address to, string[] metadataJsonArray) payable returns (uint256[])',
            'function getTokenMetadata(uint256 tokenId) view returns (string)',
            'function getTokenMetadataHash(uint256 tokenId) view returns (bytes32)',
            'function getWalletInfo(address wallet) view returns (tuple(address owner, uint256 createdAt, uint256 tokenCount, bool isActive, string walletType))',
            'function getWalletTokens(address wallet) view returns (uint256[])',
            'function getWalletTokensPaginated(address wallet, uint256 offset, uint256 limit) view returns (uint256[], uint256)',
            'function deactivateWallet(address wallet)',
            'function reactivateWallet(address wallet)',
            'function setAuthorizedMinter(address minter, bool authorized)',
            'function setMintingFee(uint256 mintingFee, address feeRecipient)',
            'function togglePublicMint(bool enabled)',
            'function getContractStats() view returns (uint256, uint256, uint256, uint256, bool, bool)',
            'function wallets(address) view returns (address, uint256, uint256, bool, string)',
            'function authorizedMinters(address) view returns (bool)',
            'function userMintCounts(address) view returns (uint256)',
            'function totalWallets() view returns (uint256)',
            'function mintingFee() view returns (uint256)',
            'function feeRecipient() view returns (address)',
            'function publicMintEnabled() view returns (bool)',
            'function paused() view returns (bool)',
            'function owner() view returns (address)',
            'function totalSupply() view returns (uint256)',
            'function tokenURI(uint256 tokenId) view returns (string)',
            'function ownerOf(uint256 tokenId) view returns (address)',
            'function balanceOf(address owner) view returns (uint256)',
            'function burn(uint256 tokenId)',
            'function pause()',
            'function unpause()',
            'function emergencyWithdraw()',
            'event WalletCreated(address indexed wallet, string walletType, uint256 timestamp)',
            'event WalletDeactivated(address indexed wallet, uint256 timestamp)',
            'event MetadataTokenMinted(uint256 indexed tokenId, address indexed to, address indexed wallet, string metadataHash)',
            'event BatchMinted(address indexed to, uint256 startTokenId, uint256 quantity, address indexed wallet)',
            'event MintingFeeUpdated(uint256 newFee, address newRecipient)',
            'event AuthorizedMinterUpdated(address indexed minter, bool authorized)',
            'event PublicMintToggled(bool enabled)'
        ];
        
        this.init();
    }

    async init() {
        try {
            this.logger.info('Initializing Wallet service...', {
                network: this.config.network,
                walletAddress: this.config.walletAddress
            });

            // Initialize provider
            this.provider = new ethers.JsonRpcProvider(this.config.rpcUrl);
            
            // Initialize signer
            this.signer = new ethers.Wallet(this.config.privateKey, this.provider);
            
            // Initialize contract
            this.contract = new ethers.Contract(
                this.config.walletAddress,
                this.walletABI,
                this.signer
            );

            // Verify contract connection
            const contractStats = await this.contract.getContractStats();
            
            this.logger.info('✅ Wallet service initialized successfully', {
                address: this.config.walletAddress,
                currentSupply: contractStats[0].toString(),
                maxSupply: contractStats[1].toString(),
                totalWallets: contractStats[2].toString()
            });
            
        } catch (error) {
            this.logger.error('❌ Failed to initialize Wallet service:', error);
            throw error;
        }
    }

    /**
     * Get master wallet contract information
     */
    async getWalletContractInfo() {
        try {
            const stats = await this.contract.getContractStats();
            const owner = await this.contract.owner();
            const mintingFee = await this.contract.mintingFee();
            const feeRecipient = await this.contract.feeRecipient();

            return {
                address: this.config.walletAddress,
                currentSupply: stats[0].toString(),
                maxSupply: stats[1].toString(),
                totalWallets: stats[2].toString(),
                mintingFee: ethers.formatEther(stats[3]),
                mintingFeeWei: stats[3].toString(),
                publicMintEnabled: stats[4],
                paused: stats[5],
                owner,
                feeRecipient,
                chainId: (await this.provider.getNetwork()).chainId
            };
        } catch (error) {
            this.logger.error('Error getting wallet contract info:', error);
            throw error;
        }
    }

    /**
     * Create a new wallet
     */
    createWalletData(walletType) {
        try {
            return {
                to: this.config.walletAddress,
                value: 0,
                data: this.contract.interface.encodeFunctionData('createWallet', [walletType]),
                description: `Create ${walletType} wallet`
            };
        } catch (error) {
            this.logger.error('Error creating wallet data:', error);
            throw error;
        }
    }

    /**
     * Get wallet information
     */
    async getWalletInfo(address) {
        try {
            const walletInfo = await this.contract.getWalletInfo(address);
            
            return {
                address,
                owner: walletInfo.owner,
                createdAt: new Date(Number(walletInfo.createdAt) * 1000).toISOString(),
                tokenCount: walletInfo.tokenCount.toString(),
                isActive: walletInfo.isActive,
                walletType: walletInfo.walletType
            };
        } catch (error) {
            this.logger.error('Error getting wallet info:', error);
            throw error;
        }
    }

    /**
     * Get wallet tokens with pagination
     */
    async getWalletTokens(address, offset = 0, limit = 100) {
        try {
            const result = await this.contract.getWalletTokensPaginated(address, offset, limit);
            
            return {
                tokens: result[0].map(tokenId => tokenId.toString()),
                totalTokens: result[1].toString(),
                offset,
                limit,
                hasMore: offset + limit < Number(result[1])
            };
        } catch (error) {
            this.logger.error('Error getting wallet tokens:', error);
            throw error;
        }
    }

    /**
     * Create mint metadata token transaction data
     */
    createMintTokenData(to, metadataJson, mintingFee = null) {
        try {
            const fee = mintingFee || "0";
            const feeWei = ethers.parseEther(fee);
            
            return {
                to: this.config.walletAddress,
                value: feeWei,
                data: this.contract.interface.encodeFunctionData('mintMetadataToken', [to, metadataJson]),
                description: `Mint metadata token to ${to}`
            };
        } catch (error) {
            this.logger.error('Error creating mint token data:', error);
            throw error;
        }
    }

    /**
     * Create batch mint metadata tokens transaction data
     */
    createBatchMintData(to, metadataJsonArray, mintingFee = null) {
        try {
            if (metadataJsonArray.length > 1000) {
                throw new Error('Batch size exceeds limit of 1000 tokens');
            }
            
            const fee = mintingFee || "0";
            const totalFee = ethers.parseEther((parseFloat(fee) * metadataJsonArray.length).toString());
            
            return {
                to: this.config.walletAddress,
                value: totalFee,
                data: this.contract.interface.encodeFunctionData('batchMintMetadataTokens', [to, metadataJsonArray]),
                description: `Batch mint ${metadataJsonArray.length} metadata tokens to ${to}`
            };
        } catch (error) {
            this.logger.error('Error creating batch mint data:', error);
            throw error;
        }
    }

    /**
     * Get token metadata
     */
    async getTokenMetadata(tokenId) {
        try {
            const metadata = await this.contract.getTokenMetadata(tokenId);
            const metadataHash = await this.contract.getTokenMetadataHash(tokenId);
            const tokenURI = await this.contract.tokenURI(tokenId);
            const owner = await this.contract.ownerOf(tokenId);
            
            return {
                tokenId: tokenId.toString(),
                metadata,
                metadataHash,
                tokenURI,
                owner
            };
        } catch (error) {
            this.logger.error('Error getting token metadata:', error);
            throw error;
        }
    }

    /**
     * Get multiple token metadata
     */
    async getMultipleTokenMetadata(tokenIds) {
        try {
            const promises = tokenIds.map(async (tokenId) => {
                try {
                    return await this.getTokenMetadata(tokenId);
                } catch (error) {
                    return {
                        tokenId: tokenId.toString(),
                        error: error.message
                    };
                }
            });
            
            return await Promise.all(promises);
        } catch (error) {
            this.logger.error('Error getting multiple token metadata:', error);
            throw error;
        }
    }

    /**
     * Create deactivate wallet transaction data
     */
    createDeactivateWalletData(walletAddress) {
        try {
            return {
                to: this.config.walletAddress,
                value: 0,
                data: this.contract.interface.encodeFunctionData('deactivateWallet', [walletAddress]),
                description: `Deactivate wallet ${walletAddress}`
            };
        } catch (error) {
            this.logger.error('Error creating deactivate wallet data:', error);
            throw error;
        }
    }

    /**
     * Create reactivate wallet transaction data
     */
    createReactivateWalletData(walletAddress) {
        try {
            return {
                to: this.config.walletAddress,
                value: 0,
                data: this.contract.interface.encodeFunctionData('reactivateWallet', [walletAddress]),
                description: `Reactivate wallet ${walletAddress}`
            };
        } catch (error) {
            this.logger.error('Error creating reactivate wallet data:', error);
            throw error;
        }
    }

    /**
     * Create set authorized minter transaction data
     */
    createSetAuthorizedMinterData(minter, authorized) {
        try {
            return {
                to: this.config.walletAddress,
                value: 0,
                data: this.contract.interface.encodeFunctionData('setAuthorizedMinter', [minter, authorized]),
                description: `${authorized ? 'Authorize' : 'Unauthorize'} minter ${minter}`
            };
        } catch (error) {
            this.logger.error('Error creating set authorized minter data:', error);
            throw error;
        }
    }

    /**
     * Create set minting fee transaction data
     */
    createSetMintingFeeData(feeInEther, feeRecipient) {
        try {
            const feeWei = ethers.parseEther(feeInEther.toString());
            
            return {
                to: this.config.walletAddress,
                value: 0,
                data: this.contract.interface.encodeFunctionData('setMintingFee', [feeWei, feeRecipient]),
                description: `Set minting fee to ${feeInEther} ETH with recipient ${feeRecipient}`
            };
        } catch (error) {
            this.logger.error('Error creating set minting fee data:', error);
            throw error;
        }
    }

    /**
     * Create toggle public mint transaction data
     */
    createTogglePublicMintData(enabled) {
        try {
            return {
                to: this.config.walletAddress,
                value: 0,
                data: this.contract.interface.encodeFunctionData('togglePublicMint', [enabled]),
                description: `${enabled ? 'Enable' : 'Disable'} public minting`
            };
        } catch (error) {
            this.logger.error('Error creating toggle public mint data:', error);
            throw error;
        }
    }

    /**
     * Create burn token transaction data
     */
    createBurnTokenData(tokenId) {
        try {
            return {
                to: this.config.walletAddress,
                value: 0,
                data: this.contract.interface.encodeFunctionData('burn', [tokenId]),
                description: `Burn token ${tokenId}`
            };
        } catch (error) {
            this.logger.error('Error creating burn token data:', error);
            throw error;
        }
    }

    /**
     * Create pause contract transaction data
     */
    createPauseData(pause = true) {
        try {
            const functionName = pause ? 'pause' : 'unpause';
            
            return {
                to: this.config.walletAddress,
                value: 0,
                data: this.contract.interface.encodeFunctionData(functionName, []),
                description: `${pause ? 'Pause' : 'Unpause'} master wallet contract`
            };
        } catch (error) {
            this.logger.error('Error creating pause data:', error);
            throw error;
        }
    }

    /**
     * Check if address is authorized minter
     */
    async isAuthorizedMinter(address) {
        try {
            const authorized = await this.contract.authorizedMinters(address);
            return {
                address,
                authorized
            };
        } catch (error) {
            this.logger.error('Error checking authorized minter:', error);
            throw error;
        }
    }

    /**
     * Get user mint count
     */
    async getUserMintCount(address) {
        try {
            const count = await this.contract.userMintCounts(address);
            return {
                address,
                mintCount: count.toString()
            };
        } catch (error) {
            this.logger.error('Error getting user mint count:', error);
            throw error;
        }
    }

    /**
     * Get wallet created events
     */
    async getWalletCreatedEvents(fromBlock = 'latest', toBlock = 'latest', limit = 100) {
        try {
            const filter = this.contract.filters.WalletCreated();
            const events = await this.contract.queryFilter(filter, fromBlock, toBlock);
            
            return events.slice(-limit).map(event => ({
                transactionHash: event.transactionHash,
                blockNumber: event.blockNumber,
                wallet: event.args.wallet,
                walletType: event.args.walletType,
                timestamp: new Date(Number(event.args.timestamp) * 1000).toISOString()
            }));
        } catch (error) {
            this.logger.error('Error getting wallet created events:', error);
            throw error;
        }
    }

    /**
     * Get metadata token minted events
     */
    async getMetadataTokenMintedEvents(fromBlock = 'latest', toBlock = 'latest', limit = 100) {
        try {
            const filter = this.contract.filters.MetadataTokenMinted();
            const events = await this.contract.queryFilter(filter, fromBlock, toBlock);
            
            return events.slice(-limit).map(event => ({
                transactionHash: event.transactionHash,
                blockNumber: event.blockNumber,
                tokenId: event.args.tokenId.toString(),
                to: event.args.to,
                wallet: event.args.wallet,
                metadataHash: event.args.metadataHash
            }));
        } catch (error) {
            this.logger.error('Error getting metadata token minted events:', error);
            throw error;
        }
    }

    /**
     * Get batch minted events
     */
    async getBatchMintedEvents(fromBlock = 'latest', toBlock = 'latest', limit = 100) {
        try {
            const filter = this.contract.filters.BatchMinted();
            const events = await this.contract.queryFilter(filter, fromBlock, toBlock);
            
            return events.slice(-limit).map(event => ({
                transactionHash: event.transactionHash,
                blockNumber: event.blockNumber,
                to: event.args.to,
                startTokenId: event.args.startTokenId.toString(),
                quantity: event.args.quantity.toString(),
                wallet: event.args.wallet
            }));
        } catch (error) {
            this.logger.error('Error getting batch minted events:', error);
            throw error;
        }
    }

    /**
     * Generate sample metadata JSON
     */
    static generateSampleMetadata(type = 'transaction', customData = {}) {
        const timestamp = new Date().toISOString();
        const baseMetadata = {
            version: "1.0",
            type,
            timestamp,
            network: "korenet",
            ...customData
        };

        const templates = {
            transaction: {
                ...baseMetadata,
                transactionId: ethers.hexlify(ethers.randomBytes(32)),
                amount: "1000.00",
                currency: "KORE",
                from: "0x" + ethers.hexlify(ethers.randomBytes(20)).slice(2),
                to: "0x" + ethers.hexlify(ethers.randomBytes(20)).slice(2),
                status: "completed"
            },
            user: {
                ...baseMetadata,
                userId: ethers.hexlify(ethers.randomBytes(16)),
                username: `user_${Date.now()}`,
                email: `user${Date.now()}@korenet.cloud`,
                status: "active",
                createdAt: timestamp
            },
            asset: {
                ...baseMetadata,
                assetId: ethers.hexlify(ethers.randomBytes(16)),
                name: `Asset_${Date.now()}`,
                description: "KoreNet digital asset",
                properties: {
                    rarity: "common",
                    category: "digital"
                }
            }
        };

        return JSON.stringify(templates[type] || templates.transaction);
    }

    /**
     * Validate metadata JSON
     */
    static validateMetadata(metadataJson) {
        try {
            const parsed = JSON.parse(metadataJson);
            const size = Buffer.byteLength(metadataJson, 'utf8');
            
            if (size > 10000) {
                throw new Error('Metadata exceeds 10KB limit');
            }
            
            if (!parsed.timestamp || !parsed.type) {
                throw new Error('Metadata must include timestamp and type fields');
            }
            
            return {
                valid: true,
                size,
                parsed
            };
        } catch (error) {
            return {
                valid: false,
                error: error.message
            };
        }
    }

    /**
     * Format token amount
     */
    static formatAmount(amount, decimals = 18) {
        try {
            return ethers.formatUnits(amount, decimals);
        } catch (error) {
            throw new Error('Invalid amount format');
        }
    }

    /**
     * Parse token amount
     */
    static parseAmount(amount, decimals = 18) {
        try {
            return ethers.parseUnits(amount.toString(), decimals);
        } catch (error) {
            throw new Error('Invalid amount format');
        }
    }
}

module.exports = WalletService;