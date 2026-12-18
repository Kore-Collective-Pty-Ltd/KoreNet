const { ethers } = require('ethers');
const winston = require('winston');

/**
 * TokenService - Handles KoreStable ERC-20 token operations
 * Provides secure token management capabilities
 */
class TokenService {
    constructor(config) {
        this.config = config;
        this.logger = winston.createLogger({
            level: 'info',
            format: winston.format.combine(
                winston.format.timestamp(),
                winston.format.json()
            ),
            defaultMeta: { service: 'TokenService' }
        });
        
        this.provider = null;
        this.signer = null;
        this.contract = null;
        
        // KoreStable ABI (minimal required functions)
        this.tokenABI = [
            'function name() view returns (string)',
            'function symbol() view returns (string)',
            'function decimals() view returns (uint8)',
            'function totalSupply() view returns (uint256)',
            'function maxSupply() view returns (uint256)',
            'function balanceOf(address account) view returns (uint256)',
            'function allowance(address owner, address spender) view returns (uint256)',
            'function transfer(address to, uint256 amount) returns (bool)',
            'function transferFrom(address from, address to, uint256 amount) returns (bool)',
            'function approve(address spender, uint256 amount) returns (bool)',
            'function mint(address to, uint256 amount) returns (bool)',
            'function burn(uint256 amount) returns (bool)',
            'function burnFrom(address account, uint256 amount) returns (bool)',
            'function pause() returns (bool)',
            'function unpause() returns (bool)',
            'function paused() view returns (bool)',
            'function blacklist(address account) returns (bool)',
            'function unblacklist(address account) returns (bool)',
            'function isBlacklisted(address account) view returns (bool)',
            'function setMintingFee(uint256 fee) returns (bool)',
            'function setMaxDailyMint(uint256 amount) returns (bool)',
            'function getDailyMintAmount(address account) view returns (uint256)',
            'function hasRole(bytes32 role, address account) view returns (bool)',
            'function grantRole(bytes32 role, address account)',
            'function revokeRole(bytes32 role, address account)',
            'function owner() view returns (address)',
            'event Transfer(address indexed from, address indexed to, uint256 value)',
            'event Approval(address indexed owner, address indexed spender, uint256 value)',
            'event Mint(address indexed to, uint256 amount)',
            'event Burn(address indexed from, uint256 amount)'
        ];
        
        this.init();
    }

    async init() {
        try {
            this.logger.info('Initializing Token service...', {
                network: this.config.network,
                tokenAddress: this.config.tokenAddress
            });

            // Initialize provider
            this.provider = new ethers.JsonRpcProvider(this.config.rpcUrl);
            
            // Initialize signer
            this.signer = new ethers.Wallet(this.config.privateKey, this.provider);
            
            // Initialize contract
            this.contract = new ethers.Contract(
                this.config.tokenAddress,
                this.tokenABI,
                this.signer
            );

            // Verify contract connection
            const name = await this.contract.name();
            const symbol = await this.contract.symbol();
            
            this.logger.info('✅ Token service initialized successfully', {
                name,
                symbol,
                address: this.config.tokenAddress
            });
            
        } catch (error) {
            this.logger.error('❌ Failed to initialize Token service:', error);
            throw error;
        }
    }

    /**
     * Get token information
     */
    async getTokenInfo() {
        try {
            const [name, symbol, decimals, totalSupply, maxSupply, paused] = await Promise.all([
                this.contract.name(),
                this.contract.symbol(),
                this.contract.decimals(),
                this.contract.totalSupply(),
                this.contract.maxSupply(),
                this.contract.paused()
            ]);

            return {
                name,
                symbol,
                decimals,
                totalSupply: ethers.formatUnits(totalSupply, decimals),
                maxSupply: ethers.formatUnits(maxSupply, decimals),
                paused,
                address: this.config.tokenAddress,
                chainId: (await this.provider.getNetwork()).chainId
            };
        } catch (error) {
            this.logger.error('Error getting token info:', error);
            throw error;
        }
    }

    /**
     * Get account balance
     */
    async getBalance(address) {
        try {
            const balance = await this.contract.balanceOf(address);
            const decimals = await this.contract.decimals();
            
            return {
                address,
                balance: ethers.formatUnits(balance, decimals),
                balanceWei: balance.toString()
            };
        } catch (error) {
            this.logger.error('Error getting balance:', error);
            throw error;
        }
    }

    /**
     * Get multiple account balances
     */
    async getBalances(addresses) {
        try {
            const decimals = await this.contract.decimals();
            const balancePromises = addresses.map(addr => this.contract.balanceOf(addr));
            const balances = await Promise.all(balancePromises);

            return addresses.map((address, index) => ({
                address,
                balance: ethers.formatUnits(balances[index], decimals),
                balanceWei: balances[index].toString()
            }));
        } catch (error) {
            this.logger.error('Error getting balances:', error);
            throw error;
        }
    }

    /**
     * Get allowance
     */
    async getAllowance(owner, spender) {
        try {
            const allowance = await this.contract.allowance(owner, spender);
            const decimals = await this.contract.decimals();
            
            return {
                owner,
                spender,
                allowance: ethers.formatUnits(allowance, decimals),
                allowanceWei: allowance.toString()
            };
        } catch (error) {
            this.logger.error('Error getting allowance:', error);
            throw error;
        }
    }

    /**
     * Create transfer transaction data
     */
    createTransferData(to, amount) {
        try {
            const decimals = 6; // KoreStable uses 6 decimals
            const amountWei = ethers.parseUnits(amount.toString(), decimals);
            
            return {
                to: this.config.tokenAddress,
                value: 0,
                data: this.contract.interface.encodeFunctionData('transfer', [to, amountWei]),
                description: `Transfer ${amount} KORE to ${to}`
            };
        } catch (error) {
            this.logger.error('Error creating transfer data:', error);
            throw error;
        }
    }

    /**
     * Create mint transaction data
     */
    createMintData(to, amount) {
        try {
            const decimals = 6; // KoreStable uses 6 decimals
            const amountWei = ethers.parseUnits(amount.toString(), decimals);
            
            return {
                to: this.config.tokenAddress,
                value: 0,
                data: this.contract.interface.encodeFunctionData('mint', [to, amountWei]),
                description: `Mint ${amount} KORE to ${to}`
            };
        } catch (error) {
            this.logger.error('Error creating mint data:', error);
            throw error;
        }
    }

    /**
     * Create burn transaction data
     */
    createBurnData(amount) {
        try {
            const decimals = 6; // KoreStable uses 6 decimals
            const amountWei = ethers.parseUnits(amount.toString(), decimals);
            
            return {
                to: this.config.tokenAddress,
                value: 0,
                data: this.contract.interface.encodeFunctionData('burn', [amountWei]),
                description: `Burn ${amount} KORE`
            };
        } catch (error) {
            this.logger.error('Error creating burn data:', error);
            throw error;
        }
    }

    /**
     * Create approve transaction data
     */
    createApproveData(spender, amount) {
        try {
            const decimals = 6; // KoreStable uses 6 decimals
            const amountWei = ethers.parseUnits(amount.toString(), decimals);
            
            return {
                to: this.config.tokenAddress,
                value: 0,
                data: this.contract.interface.encodeFunctionData('approve', [spender, amountWei]),
                description: `Approve ${amount} KORE for ${spender}`
            };
        } catch (error) {
            this.logger.error('Error creating approve data:', error);
            throw error;
        }
    }

    /**
     * Create blacklist transaction data
     */
    createBlacklistData(account, blacklist = true) {
        try {
            const functionName = blacklist ? 'blacklist' : 'unblacklist';
            
            return {
                to: this.config.tokenAddress,
                value: 0,
                data: this.contract.interface.encodeFunctionData(functionName, [account]),
                description: `${blacklist ? 'Blacklist' : 'Unblacklist'} account ${account}`
            };
        } catch (error) {
            this.logger.error('Error creating blacklist data:', error);
            throw error;
        }
    }

    /**
     * Create pause transaction data
     */
    createPauseData(pause = true) {
        try {
            const functionName = pause ? 'pause' : 'unpause';
            
            return {
                to: this.config.tokenAddress,
                value: 0,
                data: this.contract.interface.encodeFunctionData(functionName, []),
                description: `${pause ? 'Pause' : 'Unpause'} token contract`
            };
        } catch (error) {
            this.logger.error('Error creating pause data:', error);
            throw error;
        }
    }

    /**
     * Check if account is blacklisted
     */
    async isBlacklisted(address) {
        try {
            const blacklisted = await this.contract.isBlacklisted(address);
            return {
                address,
                blacklisted
            };
        } catch (error) {
            this.logger.error('Error checking blacklist status:', error);
            throw error;
        }
    }

    /**
     * Get daily mint amount for account
     */
    async getDailyMintAmount(address) {
        try {
            const amount = await this.contract.getDailyMintAmount(address);
            const decimals = await this.contract.decimals();
            
            return {
                address,
                dailyMintAmount: ethers.formatUnits(amount, decimals),
                dailyMintAmountWei: amount.toString()
            };
        } catch (error) {
            this.logger.error('Error getting daily mint amount:', error);
            throw error;
        }
    }

    /**
     * Check if address has specific role
     */
    async hasRole(role, address) {
        try {
            // Convert role string to bytes32 hash
            const roleHash = ethers.keccak256(ethers.toUtf8Bytes(role));
            const hasRole = await this.contract.hasRole(roleHash, address);
            
            return {
                address,
                role,
                hasRole
            };
        } catch (error) {
            this.logger.error('Error checking role:', error);
            throw error;
        }
    }

    /**
     * Create role grant transaction data
     */
    createGrantRoleData(role, account) {
        try {
            const roleHash = ethers.keccak256(ethers.toUtf8Bytes(role));
            
            return {
                to: this.config.tokenAddress,
                value: 0,
                data: this.contract.interface.encodeFunctionData('grantRole', [roleHash, account]),
                description: `Grant ${role} role to ${account}`
            };
        } catch (error) {
            this.logger.error('Error creating grant role data:', error);
            throw error;
        }
    }

    /**
     * Create role revoke transaction data
     */
    createRevokeRoleData(role, account) {
        try {
            const roleHash = ethers.keccak256(ethers.toUtf8Bytes(role));
            
            return {
                to: this.config.tokenAddress,
                value: 0,
                data: this.contract.interface.encodeFunctionData('revokeRole', [roleHash, account]),
                description: `Revoke ${role} role from ${account}`
            };
        } catch (error) {
            this.logger.error('Error creating revoke role data:', error);
            throw error;
        }
    }

    /**
     * Get token transfer events
     */
    async getTransferEvents(fromBlock = 'latest', toBlock = 'latest', limit = 100) {
        try {
            const filter = this.contract.filters.Transfer();
            const events = await this.contract.queryFilter(filter, fromBlock, toBlock);
            
            const decimals = await this.contract.decimals();
            
            return events.slice(-limit).map(event => ({
                transactionHash: event.transactionHash,
                blockNumber: event.blockNumber,
                from: event.args.from,
                to: event.args.to,
                value: ethers.formatUnits(event.args.value, decimals),
                valueWei: event.args.value.toString()
            }));
        } catch (error) {
            this.logger.error('Error getting transfer events:', error);
            throw error;
        }
    }

    /**
     * Get token mint events
     */
    async getMintEvents(fromBlock = 'latest', toBlock = 'latest', limit = 100) {
        try {
            const filter = this.contract.filters.Mint();
            const events = await this.contract.queryFilter(filter, fromBlock, toBlock);
            
            const decimals = await this.contract.decimals();
            
            return events.slice(-limit).map(event => ({
                transactionHash: event.transactionHash,
                blockNumber: event.blockNumber,
                to: event.args.to,
                amount: ethers.formatUnits(event.args.amount, decimals),
                amountWei: event.args.amount.toString()
            }));
        } catch (error) {
            this.logger.error('Error getting mint events:', error);
            throw error;
        }
    }

    /**
     * Validate token address format
     */
    static isValidAddress(address) {
        return ethers.isAddress(address);
    }

    /**
     * Format token amount
     */
    static formatAmount(amount, decimals = 6) {
        try {
            return ethers.formatUnits(amount, decimals);
        } catch (error) {
            throw new Error('Invalid amount format');
        }
    }

    /**
     * Parse token amount
     */
    static parseAmount(amount, decimals = 6) {
        try {
            return ethers.parseUnits(amount.toString(), decimals);
        } catch (error) {
            throw new Error('Invalid amount format');
        }
    }
}

module.exports = TokenService;