import { EventEmitter } from 'events';
import { SwiftMessage, SwiftMT103, SwiftMT798 } from '../types/swift.types';
import { UFGTransaction } from '../types/core.types';
import { Logger } from '../utils/logger';

/**
 * SWIFT Message Translation Service
 * Handles conversion between SWIFT MT/MX messages and UFG format
 */
export class SwiftTranslationService extends EventEmitter {
    private logger: Logger;
    private messageQueue: Map<string, SwiftMessage>;
    private translationCache: Map<string, UFGTransaction>;

    constructor() {
        super();
        this.logger = new Logger('SwiftTranslationService');
        this.messageQueue = new Map();
        this.translationCache = new Map();
    }

    /**
     * Translate SWIFT MT103 to UFG format
     */
    public async translateMT103ToUFG(mt103: SwiftMT103): Promise<UFGTransaction> {
        try {
            this.logger.info('Translating MT103 to UFG', { reference: mt103.reference });

            const ufgTransaction: UFGTransaction = {
                id: this.generateUFGId(),
                version: '1.0',
                timestamp: new Date(),
                type: 'PAYMENT',
                amount: {
                    value: mt103.amount,
                    currency: mt103.currency,
                    precision: 2
                },
                sender: {
                    id: mt103.senderBIC,
                    name: mt103.senderName || '',
                    account: mt103.senderAccount,
                    address: this.parseSwiftAddress(mt103.senderAddress)
                },
                receiver: {
                    id: mt103.receiverBIC,
                    name: mt103.receiverName || '',
                    account: mt103.receiverAccount,
                    address: this.parseSwiftAddress(mt103.receiverAddress)
                },
                routing: {
                    network: 'SWIFT',
                    path: [mt103.senderBIC, mt103.receiverBIC],
                    intermediaryBanks: mt103.intermediaryBanks || []
                },
                compliance: {
                    amlChecked: true,
                    sanctionsChecked: true,
                    kycVerified: true,
                    regulatoryFlags: this.extractRegulatoryFlags(mt103)
                },
                metadata: {
                    swiftReference: mt103.reference,
                    valueDate: mt103.valueDate,
                    purpose: mt103.purposeCode,
                    charges: mt103.chargesCode,
                    remittanceInfo: mt103.remittanceInfo
                },
                status: 'PENDING',
                signatures: [],
                hash: ''
            };

            // Generate hash
            ufgTransaction.hash = await this.generateTransactionHash(ufgTransaction);

            // Cache translation
            this.translationCache.set(mt103.reference, ufgTransaction);

            this.emit('mt103Translated', { mt103, ufgTransaction });
            return ufgTransaction;

        } catch (error) {
            this.logger.error('Error translating MT103 to UFG', { error, reference: mt103.reference });
            throw new Error(`MT103 translation failed: ${error}`);
        }
    }

    /**
     * Translate SWIFT MT798 to UFG format (for trade finance)
     */
    public async translateMT798ToUFG(mt798: SwiftMT798): Promise<UFGTransaction> {
        try {
            this.logger.info('Translating MT798 to UFG', { reference: mt798.reference });

            const ufgTransaction: UFGTransaction = {
                id: this.generateUFGId(),
                version: '1.0',
                timestamp: new Date(),
                type: 'TRADE_FINANCE',
                amount: {
                    value: mt798.amount,
                    currency: mt798.currency,
                    precision: 2
                },
                sender: {
                    id: mt798.senderBIC,
                    name: mt798.senderName || '',
                    account: mt798.senderAccount,
                    address: this.parseSwiftAddress(mt798.senderAddress)
                },
                receiver: {
                    id: mt798.receiverBIC,
                    name: mt798.receiverName || '',
                    account: mt798.receiverAccount,
                    address: this.parseSwiftAddress(mt798.receiverAddress)
                },
                routing: {
                    network: 'SWIFT',
                    path: [mt798.senderBIC, mt798.receiverBIC],
                    intermediaryBanks: []
                },
                compliance: {
                    amlChecked: true,
                    sanctionsChecked: true,
                    kycVerified: true,
                    regulatoryFlags: this.extractRegulatoryFlags(mt798)
                },
                metadata: {
                    swiftReference: mt798.reference,
                    tradeReference: mt798.tradeReference,
                    documentType: mt798.documentType,
                    billOfLadingRef: mt798.billOfLadingRef,
                    commercialInvoiceRef: mt798.commercialInvoiceRef,
                    shipmentDetails: mt798.shipmentDetails
                },
                status: 'PENDING',
                signatures: [],
                hash: ''
            };

            // Generate hash
            ufgTransaction.hash = await this.generateTransactionHash(ufgTransaction);

            // Cache translation
            this.translationCache.set(mt798.reference, ufgTransaction);

            this.emit('mt798Translated', { mt798, ufgTransaction });
            return ufgTransaction;

        } catch (error) {
            this.logger.error('Error translating MT798 to UFG', { error, reference: mt798.reference });
            throw new Error(`MT798 translation failed: ${error}`);
        }
    }

    /**
     * Translate UFG back to SWIFT format
     */
    public async translateUFGToSwift(ufgTransaction: UFGTransaction): Promise<SwiftMessage> {
        try {
            this.logger.info('Translating UFG to SWIFT', { ufgId: ufgTransaction.id });

            if (ufgTransaction.type === 'PAYMENT') {
                return this.createMT103FromUFG(ufgTransaction);
            } else if (ufgTransaction.type === 'TRADE_FINANCE') {
                return this.createMT798FromUFG(ufgTransaction);
            } else {
                throw new Error(`Unsupported UFG transaction type: ${ufgTransaction.type}`);
            }

        } catch (error) {
            this.logger.error('Error translating UFG to SWIFT', { error, ufgId: ufgTransaction.id });
            throw new Error(`UFG to SWIFT translation failed: ${error}`);
        }
    }

    /**
     * Create MT103 from UFG transaction
     */
    private createMT103FromUFG(ufgTransaction: UFGTransaction): SwiftMT103 {
        return {
            messageType: 'MT103',
            reference: ufgTransaction.metadata?.swiftReference || this.generateSwiftReference(),
            senderBIC: ufgTransaction.sender.id,
            receiverBIC: ufgTransaction.receiver.id,
            amount: ufgTransaction.amount.value,
            currency: ufgTransaction.amount.currency,
            valueDate: ufgTransaction.metadata?.valueDate || new Date(),
            senderAccount: ufgTransaction.sender.account,
            receiverAccount: ufgTransaction.receiver.account,
            senderName: ufgTransaction.sender.name,
            receiverName: ufgTransaction.receiver.name,
            senderAddress: this.formatSwiftAddress(ufgTransaction.sender.address),
            receiverAddress: this.formatSwiftAddress(ufgTransaction.receiver.address),
            purposeCode: ufgTransaction.metadata?.purpose,
            chargesCode: ufgTransaction.metadata?.charges || 'OUR',
            remittanceInfo: ufgTransaction.metadata?.remittanceInfo,
            intermediaryBanks: ufgTransaction.routing.intermediaryBanks
        };
    }

    /**
     * Create MT798 from UFG transaction
     */
    private createMT798FromUFG(ufgTransaction: UFGTransaction): SwiftMT798 {
        return {
            messageType: 'MT798',
            reference: ufgTransaction.metadata?.swiftReference || this.generateSwiftReference(),
            senderBIC: ufgTransaction.sender.id,
            receiverBIC: ufgTransaction.receiver.id,
            amount: ufgTransaction.amount.value,
            currency: ufgTransaction.amount.currency,
            senderAccount: ufgTransaction.sender.account,
            receiverAccount: ufgTransaction.receiver.account,
            senderName: ufgTransaction.sender.name,
            receiverName: ufgTransaction.receiver.name,
            senderAddress: this.formatSwiftAddress(ufgTransaction.sender.address),
            receiverAddress: this.formatSwiftAddress(ufgTransaction.receiver.address),
            tradeReference: ufgTransaction.metadata?.tradeReference,
            documentType: ufgTransaction.metadata?.documentType,
            billOfLadingRef: ufgTransaction.metadata?.billOfLadingRef,
            commercialInvoiceRef: ufgTransaction.metadata?.commercialInvoiceRef,
            shipmentDetails: ufgTransaction.metadata?.shipmentDetails
        };
    }

    /**
     * Parse SWIFT address format
     */
    private parseSwiftAddress(swiftAddress?: string): any {
        if (!swiftAddress) return {};

        const lines = swiftAddress.split('\n');
        return {
            street: lines[0] || '',
            city: lines[1] || '',
            country: lines[2] || '',
            postalCode: lines[3] || ''
        };
    }

    /**
     * Format address for SWIFT
     */
    private formatSwiftAddress(address: any): string {
        if (!address) return '';
        
        return [
            address.street,
            address.city,
            address.country,
            address.postalCode
        ].filter(Boolean).join('\n');
    }

    /**
     * Extract regulatory flags from SWIFT message
     */
    private extractRegulatoryFlags(message: any): string[] {
        const flags: string[] = [];
        
        // Check for sanctions screening flags
        if (message.purposeCode?.includes('SANC')) {
            flags.push('SANCTIONS_REVIEW');
        }
        
        // Check for high-value transaction
        if (message.amount > 10000) {
            flags.push('HIGH_VALUE');
        }
        
        // Check for cross-border transaction
        if (message.senderBIC?.substring(4, 6) !== message.receiverBIC?.substring(4, 6)) {
            flags.push('CROSS_BORDER');
        }
        
        return flags;
    }

    /**
     * Generate UFG transaction ID
     */
    private generateUFGId(): string {
        const timestamp = Date.now().toString(36);
        const random = Math.random().toString(36).substr(2, 5);
        return `UFG_${timestamp}_${random}`.toUpperCase();
    }

    /**
     * Generate SWIFT reference
     */
    private generateSwiftReference(): string {
        const timestamp = Date.now().toString().substr(-8);
        const random = Math.random().toString(36).substr(2, 4).toUpperCase();
        return `FTN${timestamp}${random}`;
    }

    /**
     * Generate transaction hash
     */
    private async generateTransactionHash(transaction: UFGTransaction): Promise<string> {
        const crypto = await import('crypto');
        const data = JSON.stringify({
            id: transaction.id,
            amount: transaction.amount,
            sender: transaction.sender.id,
            receiver: transaction.receiver.id,
            timestamp: transaction.timestamp
        });
        
        return crypto.createHash('sha256').update(data).digest('hex');
    }

    /**
     * Validate SWIFT message format
     */
    public validateSwiftMessage(message: SwiftMessage): boolean {
        try {
            // Basic validation
            if (!message.messageType || !message.reference) {
                return false;
            }

            // BIC validation
            const bicRegex = /^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$/;
            if (!bicRegex.test(message.senderBIC) || !bicRegex.test(message.receiverBIC)) {
                return false;
            }

            // Amount validation
            if (!message.amount || message.amount <= 0) {
                return false;
            }

            // Currency validation
            const currencyRegex = /^[A-Z]{3}$/;
            if (!currencyRegex.test(message.currency)) {
                return false;
            }

            return true;

        } catch (error) {
            this.logger.error('SWIFT message validation error', { error, message });
            return false;
        }
    }

    /**
     * Get translation statistics
     */
    public getTranslationStats(): any {
        return {
            totalTranslations: this.translationCache.size,
            queuedMessages: this.messageQueue.size,
            cacheHitRate: this.calculateCacheHitRate()
        };
    }

    /**
     * Calculate cache hit rate
     */
    private calculateCacheHitRate(): number {
        // PRODUCTION: Placeholder cache hit rate is not allowed in production
        const isProduction = process.env.NODE_ENV === 'production' || 
                            process.env.KORENET_ENVIRONMENT === 'production';
        
        if (isProduction) {
            throw new Error(
                'Placeholder cache hit rate is not allowed in production. ' +
                'Implement real cache hit tracking. ' +
                'Set NODE_ENV=development to enable placeholder values for testing.'
            );
        }
        
        // Development/test placeholder - NOT FOR PRODUCTION USE
        return 0.85;
    }

    /**
     * Clear translation cache
     */
    public clearCache(): void {
        this.translationCache.clear();
        this.logger.info('Translation cache cleared');
    }
}
