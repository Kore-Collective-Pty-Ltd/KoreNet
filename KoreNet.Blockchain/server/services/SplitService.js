const { ethers } = require('ethers');
const winston = require('winston');

/**
 * SplitService - Handles SplitForwarder contract operations
 * Provides payment splitting and forwarding capabilities
 */
class SplitService {
    constructor(config) {
        this.config = config;
        this.logger = winston.createLogger({
            level: 'info',
            format: winston.format.combine(
                winston.format.timestamp(),
                winston.format.json()
            ),
            defaultMeta: { service: 'SplitService' }
        });
        
        this.provider = null;
        this.signer = null;
        this.contract = null;
        
        // SplitForwarder ABI
        this.splitABI = [
            'function forwardERC20(address token, uint256 amount)',
            'function forwardStoredERC20(address token)',
            'function forwardETH() payable',
            'function setRecipients(address[] addresses, uint16[] bps, string[] names)',
            'function setRecipientActive(uint256 index, bool active)',
            'function setAuthorizedForwarder(address forwarder, bool authorized)',
            'function setForwardingFee(uint256 fee, address feeRecipient)',
            'function setMinForwardAmount(uint256 minAmount)',
            'function pause()',
            'function unpause()',
            'function emergencyWithdraw(address token, address to, uint256 amount)',
            'function getRecipientsCount() view returns (uint256)',
            'function getActiveRecipientCount() view returns (uint256)',
            'function getTotalActiveBPS() view returns (uint256)',
            'function getRecipient(uint256 index) view returns (address addr, uint16 bps, string name, bool active)',
            'function recipients(uint256) view returns (address addr, uint16 bps, string name, bool active)',
            'function authorizedForwarders(address) view returns (bool)',
            'function totalForwarded(address) view returns (uint256)',
            'function recipientReceived(address, address) view returns (uint256)',
            'function minForwardAmount() view returns (uint256)',
            'function forwardingFee() view returns (uint256)',
            'function feeRecipient() view returns (address)',
            'function paused() view returns (bool)',
            'function owner() view returns (address)',
            'event PaymentForwarded(address indexed token, address indexed sender, uint256 totalAmount, uint256 recipientCount, uint256 fee)',
            'event RecipientPaid(address indexed recipient, address indexed token, uint256 amount, string recipientName)',
            'event RecipientsUpdated(uint256 recipientCount, uint256 totalBPS)',
            'event AuthorizedForwarderUpdate(address indexed forwarder, bool authorized)',
            'event ForwardingFeeUpdate(uint256 newFee, address newFeeRecipient)'
        ];
        
        this.init();
    }

    async init() {
        try {
            this.logger.info('Initializing Split service...', {
                network: this.config.network,
                splitAddress: this.config.splitAddress
            });

            // Initialize provider
            this.provider = new ethers.JsonRpcProvider(this.config.rpcUrl);
            
            // Initialize signer
            this.signer = new ethers.Wallet(this.config.privateKey, this.provider);
            
            // Initialize contract
            this.contract = new ethers.Contract(
                this.config.splitAddress,
                this.splitABI,
                this.signer
            );

            // Verify contract connection
            const recipientCount = await this.contract.getRecipientsCount();
            
            this.logger.info('✅ Split service initialized successfully', {
                address: this.config.splitAddress,
                recipientCount: recipientCount.toString()
            });
            
        } catch (error) {
            this.logger.error('❌ Failed to initialize Split service:', error);
            throw error;
        }
    }

    /**
     * Get split contract information
     */
    async getSplitInfo() {
        try {
            const [
                recipientCount,
                activeRecipientCount,
                totalActiveBPS,
                minForwardAmount,
                forwardingFee,
                feeRecipient,
                paused,
                owner
            ] = await Promise.all([
                this.contract.getRecipientsCount(),
                this.contract.getActiveRecipientCount(),
                this.contract.getTotalActiveBPS(),
                this.contract.minForwardAmount(),
                this.contract.forwardingFee(),
                this.contract.feeRecipient(),
                this.contract.paused(),
                this.contract.owner()
            ]);

            return {
                address: this.config.splitAddress,
                recipientCount: recipientCount.toString(),
                activeRecipientCount: activeRecipientCount.toString(),
                totalActiveBPS: totalActiveBPS.toString(),
                totalActivePercentage: (Number(totalActiveBPS) / 100).toString(),
                minForwardAmount: minForwardAmount.toString(),
                forwardingFee: forwardingFee.toString(),
                forwardingFeePercentage: (Number(forwardingFee) / 100).toString(),
                feeRecipient,
                paused,
                owner,
                chainId: (await this.provider.getNetwork()).chainId
            };
        } catch (error) {
            this.logger.error('Error getting split info:', error);
            throw error;
        }
    }

    /**
     * Get all recipients
     */
    async getRecipients() {
        try {
            const count = await this.contract.getRecipientsCount();
            const recipients = [];

            for (let i = 0; i < count; i++) {
                const recipient = await this.contract.getRecipient(i);
                recipients.push({
                    index: i,
                    address: recipient.addr,
                    bps: recipient.bps.toString(),
                    percentage: (Number(recipient.bps) / 100).toString(),
                    name: recipient.name,
                    active: recipient.active
                });
            }

            return recipients;
        } catch (error) {
            this.logger.error('Error getting recipients:', error);
            throw error;
        }
    }

    /**
     * Get recipient statistics
     */
    async getRecipientStats(recipientAddress, tokenAddress = null) {
        try {
            let totalReceived;
            
            if (tokenAddress) {
                totalReceived = await this.contract.recipientReceived(recipientAddress, tokenAddress);
            } else {
                // Get ETH received (tokenAddress = 0x0)
                totalReceived = await this.contract.recipientReceived(recipientAddress, ethers.ZeroAddress);
            }

            return {
                recipient: recipientAddress,
                token: tokenAddress || 'ETH',
                totalReceived: totalReceived.toString(),
                totalReceivedFormatted: tokenAddress ? 
                    ethers.formatUnits(totalReceived, 6) : // Assuming token has 6 decimals
                    ethers.formatEther(totalReceived)
            };
        } catch (error) {
            this.logger.error('Error getting recipient stats:', error);
            throw error;
        }
    }

    /**
     * Get total forwarded amounts
     */
    async getTotalForwarded(tokenAddress = null) {
        try {
            const token = tokenAddress || ethers.ZeroAddress;
            const totalForwarded = await this.contract.totalForwarded(token);

            return {
                token: tokenAddress || 'ETH',
                totalForwarded: totalForwarded.toString(),
                totalForwardedFormatted: tokenAddress ?
                    ethers.formatUnits(totalForwarded, 6) : // Assuming token has 6 decimals
                    ethers.formatEther(totalForwarded)
            };
        } catch (error) {
            this.logger.error('Error getting total forwarded:', error);
            throw error;
        }
    }

    /**
     * Create ERC20 forward transaction data
     */
    createForwardERC20Data(tokenAddress, amount) {
        try {
            const decimals = 6; // Assuming token has 6 decimals (adjust as needed)
            const amountWei = ethers.parseUnits(amount.toString(), decimals);
            
            return {
                to: this.config.splitAddress,
                value: 0,
                data: this.contract.interface.encodeFunctionData('forwardERC20', [tokenAddress, amountWei]),
                description: `Forward ${amount} tokens to split recipients`
            };
        } catch (error) {
            this.logger.error('Error creating forward ERC20 data:', error);
            throw error;
        }
    }

    /**
     * Create stored ERC20 forward transaction data
     */
    createForwardStoredERC20Data(tokenAddress) {
        try {
            return {
                to: this.config.splitAddress,
                value: 0,
                data: this.contract.interface.encodeFunctionData('forwardStoredERC20', [tokenAddress]),
                description: `Forward stored ${tokenAddress} tokens to split recipients`
            };
        } catch (error) {
            this.logger.error('Error creating forward stored ERC20 data:', error);
            throw error;
        }
    }

    /**
     * Create ETH forward transaction data
     */
    createForwardETHData(amount) {
        try {
            const amountWei = ethers.parseEther(amount.toString());
            
            return {
                to: this.config.splitAddress,
                value: amountWei,
                data: this.contract.interface.encodeFunctionData('forwardETH', []),
                description: `Forward ${amount} ETH to split recipients`
            };
        } catch (error) {
            this.logger.error('Error creating forward ETH data:', error);
            throw error;
        }
    }

    /**
     * Create set recipients transaction data
     */
    createSetRecipientsData(recipients) {
        try {
            const addresses = recipients.map(r => r.address);
            const bps = recipients.map(r => r.bps);
            const names = recipients.map(r => r.name);
            
            // Validate total BPS doesn't exceed 10000 (100%)
            const totalBPS = bps.reduce((sum, bp) => sum + Number(bp), 0);
            if (totalBPS > 10000) {
                throw new Error(`Total BPS (${totalBPS}) exceeds maximum (10000)`);
            }
            
            return {
                to: this.config.splitAddress,
                value: 0,
                data: this.contract.interface.encodeFunctionData('setRecipients', [addresses, bps, names]),
                description: `Update split recipients (${recipients.length} recipients, ${totalBPS / 100}% total)`
            };
        } catch (error) {
            this.logger.error('Error creating set recipients data:', error);
            throw error;
        }
    }

    /**
     * Create set recipient active transaction data
     */
    createSetRecipientActiveData(index, active) {
        try {
            return {
                to: this.config.splitAddress,
                value: 0,
                data: this.contract.interface.encodeFunctionData('setRecipientActive', [index, active]),
                description: `${active ? 'Activate' : 'Deactivate'} recipient at index ${index}`
            };
        } catch (error) {
            this.logger.error('Error creating set recipient active data:', error);
            throw error;
        }
    }

    /**
     * Create set authorized forwarder transaction data
     */
    createSetAuthorizedForwarderData(forwarder, authorized) {
        try {
            return {
                to: this.config.splitAddress,
                value: 0,
                data: this.contract.interface.encodeFunctionData('setAuthorizedForwarder', [forwarder, authorized]),
                description: `${authorized ? 'Authorize' : 'Unauthorize'} forwarder ${forwarder}`
            };
        } catch (error) {
            this.logger.error('Error creating set authorized forwarder data:', error);
            throw error;
        }
    }

    /**
     * Create set forwarding fee transaction data
     */
    createSetForwardingFeeData(fee, feeRecipient) {
        try {
            if (fee > 1000) { // Max 10%
                throw new Error('Fee cannot exceed 1000 BPS (10%)');
            }
            
            return {
                to: this.config.splitAddress,
                value: 0,
                data: this.contract.interface.encodeFunctionData('setForwardingFee', [fee, feeRecipient]),
                description: `Set forwarding fee to ${fee / 100}% with recipient ${feeRecipient}`
            };
        } catch (error) {
            this.logger.error('Error creating set forwarding fee data:', error);
            throw error;
        }
    }

    /**
     * Create set minimum forward amount transaction data
     */
    createSetMinForwardAmountData(minAmount) {
        try {
            return {
                to: this.config.splitAddress,
                value: 0,
                data: this.contract.interface.encodeFunctionData('setMinForwardAmount', [minAmount]),
                description: `Set minimum forward amount to ${minAmount}`
            };
        } catch (error) {
            this.logger.error('Error creating set min forward amount data:', error);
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
                to: this.config.splitAddress,
                value: 0,
                data: this.contract.interface.encodeFunctionData(functionName, []),
                description: `${pause ? 'Pause' : 'Unpause'} split contract`
            };
        } catch (error) {
            this.logger.error('Error creating pause data:', error);
            throw error;
        }
    }

    /**
     * Create emergency withdraw transaction data
     */
    createEmergencyWithdrawData(tokenAddress, to, amount) {
        try {
            let amountWei;
            let description;
            
            if (tokenAddress === ethers.ZeroAddress) {
                // ETH withdrawal
                amountWei = ethers.parseEther(amount.toString());
                description = `Emergency withdraw ${amount} ETH to ${to}`;
            } else {
                // Token withdrawal
                const decimals = 6; // Assuming token has 6 decimals
                amountWei = ethers.parseUnits(amount.toString(), decimals);
                description = `Emergency withdraw ${amount} tokens to ${to}`;
            }
            
            return {
                to: this.config.splitAddress,
                value: 0,
                data: this.contract.interface.encodeFunctionData('emergencyWithdraw', [tokenAddress, to, amountWei]),
                description
            };
        } catch (error) {
            this.logger.error('Error creating emergency withdraw data:', error);
            throw error;
        }
    }

    /**
     * Check if address is authorized forwarder
     */
    async isAuthorizedForwarder(address) {
        try {
            const authorized = await this.contract.authorizedForwarders(address);
            return {
                address,
                authorized
            };
        } catch (error) {
            this.logger.error('Error checking authorized forwarder:', error);
            throw error;
        }
    }

    /**
     * Get payment forwarded events
     */
    async getPaymentForwardedEvents(fromBlock = 'latest', toBlock = 'latest', limit = 100) {
        try {
            const filter = this.contract.filters.PaymentForwarded();
            const events = await this.contract.queryFilter(filter, fromBlock, toBlock);
            
            return events.slice(-limit).map(event => ({
                transactionHash: event.transactionHash,
                blockNumber: event.blockNumber,
                token: event.args.token,
                sender: event.args.sender,
                totalAmount: event.args.totalAmount.toString(),
                recipientCount: event.args.recipientCount.toString(),
                fee: event.args.fee.toString()
            }));
        } catch (error) {
            this.logger.error('Error getting payment forwarded events:', error);
            throw error;
        }
    }

    /**
     * Get recipient paid events
     */
    async getRecipientPaidEvents(fromBlock = 'latest', toBlock = 'latest', limit = 100) {
        try {
            const filter = this.contract.filters.RecipientPaid();
            const events = await this.contract.queryFilter(filter, fromBlock, toBlock);
            
            return events.slice(-limit).map(event => ({
                transactionHash: event.transactionHash,
                blockNumber: event.blockNumber,
                recipient: event.args.recipient,
                token: event.args.token,
                amount: event.args.amount.toString(),
                recipientName: event.args.recipientName
            }));
        } catch (error) {
            this.logger.error('Error getting recipient paid events:', error);
            throw error;
        }
    }

    /**
     * Validate split configuration
     */
    static validateSplitConfig(recipients) {
        // Check for duplicate addresses
        const addresses = recipients.map(r => r.address.toLowerCase());
        if (new Set(addresses).size !== addresses.length) {
            throw new Error('Duplicate recipient addresses found');
        }

        // Check total BPS
        const totalBPS = recipients.reduce((sum, r) => sum + Number(r.bps), 0);
        if (totalBPS > 10000) {
            throw new Error(`Total BPS (${totalBPS}) exceeds maximum (10000)`);
        }

        // Validate addresses
        recipients.forEach((recipient, index) => {
            if (!ethers.isAddress(recipient.address)) {
                throw new Error(`Invalid address at index ${index}: ${recipient.address}`);
            }
            if (Number(recipient.bps) <= 0 || Number(recipient.bps) > 10000) {
                throw new Error(`Invalid BPS at index ${index}: ${recipient.bps}`);
            }
            if (!recipient.name || recipient.name.trim().length === 0) {
                throw new Error(`Invalid name at index ${index}`);
            }
        });

        return true;
    }

    /**
     * Format BPS to percentage
     */
    static bpsToPercentage(bps) {
        return (Number(bps) / 100).toString();
    }

    /**
     * Format percentage to BPS
     */
    static percentageToBps(percentage) {
        return Math.round(Number(percentage) * 100);
    }
}

module.exports = SplitService;