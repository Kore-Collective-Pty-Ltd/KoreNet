/**
 * Universal Financial Grammar (UFG) Engine
 * 
 * The UFG Engine is responsible for creating, validating, and processing
 * Universal Financial Grammar passports that serve as the standardized
 * format for all financial transactions in the KoreGateway system.
 */

import { v4 as uuidv4 } from 'uuid';
import { z } from 'zod';
import { 
  UFGPassport, 
  KoreID, 
  AssetType, 
  ISO3166Country,
  Transaction,
  TransactionStatus,
  APIResponse
} from '@types/index';

// =============================================================================
// UFG VALIDATION SCHEMAS
// =============================================================================

const KoreIDSchema = z.object({
  id: z.string().uuid(),
  type: z.enum(["individual", "institution", "sovereign"]),
  credentials: z.object({
    biometric: z.object({
      fingerprint: z.string(),
      faceId: z.string(),
      voiceprint: z.string(),
      retinalScan: z.string().optional()
    }),
    documents: z.array(z.object({
      type: z.string(),
      number: z.string(),
      issuingAuthority: z.string(),
      issuedDate: z.date(),
      expiryDate: z.date().optional(),
      digitalHash: z.string(),
      verificationStatus: z.enum(["pending", "verified", "invalid"])
    })),
    certificates: z.array(z.object({
      type: z.string(),
      issuer: z.string(),
      subject: z.string(),
      serialNumber: z.string(),
      validFrom: z.date(),
      validTo: z.date(),
      publicKey: z.string(),
      signature: z.string()
    }))
  }),
  kycStatus: z.enum(["pending", "verified", "rejected"]),
  amlRisk: z.enum(["low", "medium", "high"]),
  jurisdiction: z.string(),
  createdAt: z.date(),
  lastUpdated: z.date()
});

const UFGPassportSchema = z.object({
  ufgVersion: z.string(),
  passport: z.object({
    transactionId: z.string().uuid(),
    timestamp: z.string().datetime(),
    participants: z.object({
      sender: KoreIDSchema,
      receiver: KoreIDSchema,
      intermediaries: z.array(KoreIDSchema)
    }),
    assets: z.object({
      type: z.nativeEnum(AssetType),
      amount: z.string(),
      currency: z.string(),
      metadata: z.record(z.unknown())
    }),
    compliance: z.object({
      jurisdiction: z.string(),
      regulations: z.array(z.string()),
      sanctions: z.record(z.unknown())
    }),
    smartContract: z.object({
      conditions: z.record(z.unknown()),
      triggers: z.array(z.string()),
      escrow: z.boolean()
    })
  })
});

// =============================================================================
// UFG ENGINE INTERFACE
// =============================================================================

export interface UFGEngineConfig {
  version: string;
  defaultJurisdiction: ISO3166Country;
  strictValidation: boolean;
  encryptionEnabled: boolean;
}

export interface UFGCreationOptions {
  sender: KoreID;
  receiver: KoreID;
  intermediaries?: KoreID[];
  assetType: AssetType;
  amount: string;
  currency: string;
  jurisdiction?: ISO3166Country;
  regulations?: string[];
  smartContractConditions?: Record<string, unknown>;
  escrowRequired?: boolean;
  customMetadata?: Record<string, unknown>;
}

export interface UFGValidationResult {
  isValid: boolean;
  errors: string[];
  warnings: string[];
  riskScore: number;
  complianceFlags: string[];
}

// =============================================================================
// UFG ENGINE IMPLEMENTATION
// =============================================================================

export class UFGEngine {
  private config: UFGEngineConfig;
  private readonly CURRENT_VERSION = "1.0.0";

  constructor(config: UFGEngineConfig) {
    this.config = {
      ...config,
      version: this.CURRENT_VERSION
    };
  }

  /**
   * Creates a new UFG Passport
   */
  public async createPassport(options: UFGCreationOptions): Promise<APIResponse<UFGPassport>> {
    try {
      const transactionId = uuidv4();
      const timestamp = new Date().toISOString();

      const passport: UFGPassport = {
        ufgVersion: this.CURRENT_VERSION,
        passport: {
          transactionId,
          timestamp,
          participants: {
            sender: options.sender,
            receiver: options.receiver,
            intermediaries: options.intermediaries || []
          },
          assets: {
            type: options.assetType,
            amount: options.amount,
            currency: options.currency,
            metadata: {
              customData: options.customMetadata || {},
              createdBy: "UFGEngine",
              processingNode: process.env.NODE_ID || "unknown"
            }
          },
          compliance: {
            jurisdiction: options.jurisdiction || this.config.defaultJurisdiction,
            regulations: options.regulations || [],
            sanctions: {
              checked: false,
              lists: [],
              lastCheck: timestamp
            }
          },
          smartContract: {
            conditions: options.smartContractConditions || {},
            triggers: this._generateDefaultTriggers(options),
            escrow: options.escrowRequired || false
          }
        }
      };

      // Validate the created passport
      const validation = await this.validatePassport(passport);
      if (!validation.isValid && this.config.strictValidation) {
        return {
          success: false,
          error: {
            code: "UFG_VALIDATION_FAILED",
            message: "Passport validation failed",
            details: { errors: validation.errors }
          },
          timestamp: new Date(),
          requestId: uuidv4()
        };
      }

      return {
        success: true,
        data: passport,
        timestamp: new Date(),
        requestId: uuidv4()
      };

    } catch (error) {
      return {
        success: false,
        error: {
          code: "UFG_CREATION_ERROR",
          message: error instanceof Error ? error.message : "Unknown error",
          details: { originalError: error }
        },
        timestamp: new Date(),
        requestId: uuidv4()
      };
    }
  }

  /**
   * Validates a UFG Passport
   */
  public async validatePassport(passport: UFGPassport): Promise<UFGValidationResult> {
    const errors: string[] = [];
    const warnings: string[] = [];
    let riskScore = 0;
    const complianceFlags: string[] = [];

    try {
      // Schema validation
      const schemaResult = UFGPassportSchema.safeParse(passport);
      if (!schemaResult.success) {
        errors.push(...schemaResult.error.errors.map(e => `Schema validation: ${e.path.join('.')} - ${e.message}`));
      }

      // Version compatibility check
      if (passport.ufgVersion !== this.CURRENT_VERSION) {
        warnings.push(`UFG version mismatch: ${passport.ufgVersion} vs ${this.CURRENT_VERSION}`);
        riskScore += 10;
      }

      // Amount validation
      if (!this._isValidAmount(passport.passport.assets.amount)) {
        errors.push("Invalid amount format");
        riskScore += 20;
      }

      // Participant validation
      const participantValidation = await this._validateParticipants(passport.passport.participants);
      errors.push(...participantValidation.errors);
      warnings.push(...participantValidation.warnings);
      riskScore += participantValidation.riskScore;

      // Compliance validation
      const complianceValidation = await this._validateCompliance(passport.passport.compliance);
      errors.push(...complianceValidation.errors);
      complianceFlags.push(...complianceValidation.flags);
      riskScore += complianceValidation.riskScore;

      // Smart contract validation
      const contractValidation = await this._validateSmartContract(passport.passport.smartContract);
      errors.push(...contractValidation.errors);
      warnings.push(...contractValidation.warnings);

      return {
        isValid: errors.length === 0,
        errors,
        warnings,
        riskScore: Math.min(riskScore, 100),
        complianceFlags
      };

    } catch (error) {
      return {
        isValid: false,
        errors: [`Validation error: ${error instanceof Error ? error.message : 'Unknown error'}`],
        warnings,
        riskScore: 100,
        complianceFlags
      };
    }
  }

  /**
   * Transforms a UFG Passport for different blockchain networks
   */
  public async transformForBlockchain(
    passport: UFGPassport, 
    targetNetwork: string
  ): Promise<APIResponse<Record<string, unknown>>> {
    try {
      let transformedData: Record<string, unknown>;

      switch (targetNetwork.toLowerCase()) {
        case 'ethereum':
          transformedData = await this._transformForEthereum(passport);
          break;
        case 'solana':
          transformedData = await this._transformForSolana(passport);
          break;
        case 'cosmos':
          transformedData = await this._transformForCosmos(passport);
          break;
        default:
          throw new Error(`Unsupported blockchain network: ${targetNetwork}`);
      }

      return {
        success: true,
        data: transformedData,
        timestamp: new Date(),
        requestId: uuidv4()
      };

    } catch (error) {
      return {
        success: false,
        error: {
          code: "UFG_TRANSFORM_ERROR",
          message: error instanceof Error ? error.message : "Transform failed",
          details: { targetNetwork, originalPassport: passport }
        },
        timestamp: new Date(),
        requestId: uuidv4()
      };
    }
  }

  /**
   * Extracts routing information from a UFG Passport
   */
  public extractRouting(passport: UFGPassport): {
    source: string;
    destination: string;
    intermediaries: string[];
    assetType: AssetType;
    amount: string;
    jurisdiction: string;
  } {
    return {
      source: passport.passport.participants.sender.id,
      destination: passport.passport.participants.receiver.id,
      intermediaries: passport.passport.participants.intermediaries.map(i => i.id),
      assetType: passport.passport.assets.type,
      amount: passport.passport.assets.amount,
      jurisdiction: passport.passport.compliance.jurisdiction
    };
  }

  // =============================================================================
  // PRIVATE HELPER METHODS
  // =============================================================================

  private _generateDefaultTriggers(options: UFGCreationOptions): string[] {
    const triggers: string[] = [];

    // Add standard compliance triggers
    triggers.push("kyc_verified");
    triggers.push("sanctions_cleared");

    // Add asset-specific triggers
    switch (options.assetType) {
      case AssetType.RWA_REAL_ESTATE:
        triggers.push("property_transfer_registered");
        triggers.push("title_deed_updated");
        break;
      case AssetType.RWA_COMMODITY:
        triggers.push("delivery_confirmed");
        triggers.push("quality_verified");
        break;
      case AssetType.FIAT:
        triggers.push("bank_confirmation");
        break;
      case AssetType.CRYPTOCURRENCY:
        triggers.push("network_confirmation");
        break;
    }

    // Add escrow triggers if required
    if (options.escrowRequired) {
      triggers.push("escrow_funded");
      triggers.push("conditions_met");
    }

    return triggers;
  }

  private _isValidAmount(amount: string): boolean {
    try {
      const num = parseFloat(amount);
      return !isNaN(num) && num > 0 && num < Number.MAX_SAFE_INTEGER;
    } catch {
      return false;
    }
  }

  private async _validateParticipants(participants: UFGPassport['passport']['participants']): Promise<{
    errors: string[];
    warnings: string[];
    riskScore: number;
  }> {
    const errors: string[] = [];
    const warnings: string[] = [];
    let riskScore = 0;

    // Validate sender
    if (participants.sender.kycStatus !== "verified") {
      if (participants.sender.kycStatus === "rejected") {
        errors.push("Sender KYC status is rejected");
        riskScore += 50;
      } else {
        warnings.push("Sender KYC status is pending");
        riskScore += 20;
      }
    }

    // Validate receiver
    if (participants.receiver.kycStatus !== "verified") {
      if (participants.receiver.kycStatus === "rejected") {
        errors.push("Receiver KYC status is rejected");
        riskScore += 50;
      } else {
        warnings.push("Receiver KYC status is pending");
        riskScore += 20;
      }
    }

    // Check AML risk levels
    if (participants.sender.amlRisk === "high") {
      warnings.push("Sender has high AML risk");
      riskScore += 30;
    }
    if (participants.receiver.amlRisk === "high") {
      warnings.push("Receiver has high AML risk");
      riskScore += 30;
    }

    // Validate intermediaries
    for (const intermediary of participants.intermediaries) {
      if (intermediary.kycStatus !== "verified") {
        warnings.push(`Intermediary ${intermediary.id} is not KYC verified`);
        riskScore += 10;
      }
    }

    return { errors, warnings, riskScore };
  }

  private async _validateCompliance(compliance: UFGPassport['passport']['compliance']): Promise<{
    errors: string[];
    flags: string[];
    riskScore: number;
  }> {
    const errors: string[] = [];
    const flags: string[] = [];
    let riskScore = 0;

    // Validate jurisdiction
    if (!compliance.jurisdiction || compliance.jurisdiction.length !== 2) {
      errors.push("Invalid jurisdiction format");
      riskScore += 25;
    }

    // Check for required regulations
    const requiredRegulations = ["AML", "KYC"];
    for (const required of requiredRegulations) {
      if (!compliance.regulations.includes(required)) {
        flags.push(`Missing ${required} compliance`);
        riskScore += 15;
      }
    }

    // Check sanctions
    if (!compliance.sanctions || typeof compliance.sanctions !== 'object') {
      flags.push("Sanctions data missing or invalid");
      riskScore += 20;
    }

    return { errors, flags, riskScore };
  }

  private async _validateSmartContract(smartContract: UFGPassport['passport']['smartContract']): Promise<{
    errors: string[];
    warnings: string[];
  }> {
    const errors: string[] = [];
    const warnings: string[] = [];

    // Validate triggers
    if (smartContract.triggers.length === 0) {
      warnings.push("No smart contract triggers defined");
    }

    // Validate conditions for escrow
    if (smartContract.escrow && Object.keys(smartContract.conditions).length === 0) {
      warnings.push("Escrow enabled but no conditions defined");
    }

    return { errors, warnings };
  }

  private async _transformForEthereum(passport: UFGPassport): Promise<Record<string, unknown>> {
    return {
      to: passport.passport.participants.receiver.id,
      value: passport.passport.assets.amount,
      data: this._encodePassportData(passport),
      gasLimit: "21000",
      gasPrice: "20000000000", // 20 gwei
      chainId: 1 // Mainnet
    };
  }

  private async _transformForSolana(passport: UFGPassport): Promise<Record<string, unknown>> {
    return {
      instructions: [
        {
          programId: "11111111111111111111111111111111", // System program
          accounts: [
            { pubkey: passport.passport.participants.sender.id, isSigner: true, isWritable: true },
            { pubkey: passport.passport.participants.receiver.id, isSigner: false, isWritable: true }
          ],
          data: this._encodePassportData(passport)
        }
      ],
      recentBlockhash: await this._fetchSolanaRecentBlockhash(), // Fetched from Solana network
      feePayer: passport.passport.participants.sender.id
    };
  }

  private async _transformForCosmos(passport: UFGPassport): Promise<Record<string, unknown>> {
    return {
      chain_id: "cosmoshub-4",
      account_number: "0",
      sequence: "0",
      fee: {
        amount: [{ denom: "uatom", amount: "5000" }],
        gas: "200000"
      },
      msgs: [
        {
          type: "cosmos-sdk/MsgSend",
          value: {
            from_address: passport.passport.participants.sender.id,
            to_address: passport.passport.participants.receiver.id,
            amount: [
              {
                denom: passport.passport.assets.currency.toLowerCase(),
                amount: passport.passport.assets.amount
              }
            ]
          }
        }
      ],
      memo: JSON.stringify({
        ufg_passport: passport,
        version: this.CURRENT_VERSION
      })
    };
  }

  private _encodePassportData(passport: UFGPassport): string {
    // This would use proper encoding for blockchain data
    // For now, returning a base64 encoded JSON string
    return Buffer.from(JSON.stringify(passport)).toString('base64');
  }

  private async _fetchSolanaRecentBlockhash(): Promise<string> {
    const solanaRpcUrl = process.env.SOLANA_RPC_URL;
    
    if (!solanaRpcUrl || solanaRpcUrl.includes('placeholder') || solanaRpcUrl.includes('test')) {
      throw new Error(
        'Production Solana RPC URL required for blockchain operations. ' +
        'Configure SOLANA_RPC_URL environment variable with valid production endpoint.'
      );
    }

    try {
      const response = await fetch(solanaRpcUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          jsonrpc: '2.0',
          id: 1,
          method: 'getRecentBlockhash',
          params: []
        })
      });

      if (!response.ok) {
        throw new Error(`Solana RPC request failed: ${response.statusText}`);
      }

      const data = await response.json();
      if (data.error) {
        throw new Error(`Solana RPC error: ${data.error.message}`);
      }

      return data.result.value.blockhash;
    } catch (error) {
      throw new Error(
        `Failed to fetch Solana recent blockhash. Production requires real Solana RPC connectivity. Error: ${error}`
      );
    }
  }
}

// =============================================================================
// UFG PASSPORT UTILITIES
// =============================================================================

export class UFGPassportUtils {
  /**
   * Generates a hash for a UFG Passport
   */
  public static generatePassportHash(passport: UFGPassport): string {
    const crypto = require('crypto');
    const passportString = JSON.stringify(passport, Object.keys(passport).sort());
    return crypto.createHash('sha256').update(passportString).digest('hex');
  }

  /**
   * Compares two UFG Passports for equality
   */
  public static comparePassports(passport1: UFGPassport, passport2: UFGPassport): boolean {
    return this.generatePassportHash(passport1) === this.generatePassportHash(passport2);
  }

  /**
   * Extracts transaction summary from a UFG Passport
   */
  public static extractSummary(passport: UFGPassport): {
    id: string;
    from: string;
    to: string;
    amount: string;
    currency: string;
    timestamp: string;
  } {
    return {
      id: passport.passport.transactionId,
      from: passport.passport.participants.sender.id,
      to: passport.passport.participants.receiver.id,
      amount: passport.passport.assets.amount,
      currency: passport.passport.assets.currency,
      timestamp: passport.passport.timestamp
    };
  }

  /**
   * Validates passport signature
   */
  public static async validateSignature(
    passport: UFGPassport, 
    signature: string, 
    publicKey: string
  ): Promise<boolean> {
    try {
      const crypto = require('crypto');
      const verify = crypto.createVerify('SHA256');
      verify.update(JSON.stringify(passport));
      verify.end();
      
      return verify.verify(publicKey, signature, 'base64');
    } catch (error) {
      console.error('Signature validation error:', error);
      return false;
    }
  }
}

// =============================================================================
// EXPORTS
// =============================================================================

export default UFGEngine;
export { UFGPassportUtils };
