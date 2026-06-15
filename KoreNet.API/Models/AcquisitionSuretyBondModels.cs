using System;
using System.Collections.Generic;

namespace KoreNet.API.Models
{
    public class AcquisitionSuretyBondRequest
    {
        public string BeneficiaryName { get; set; } = "KoreNet Acquisition Entity";
        public string CounterpartyName { get; set; } = "KoreChain.io + KoreConex Joint Venture";
        public decimal BondAmount { get; set; } = 225000000m; // $225M
        public string Currency { get; set; } = "USD";
        public string Purpose { get; set; } = "Joint acquisition of KoreChain.io and KoreConex platforms with callable terms and Lloyd's insurance";
        public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
        public int MultiSignatureThreshold { get; set; } = 2;
        public int CallableWindowDays { get; set; } = 90;
        public decimal PayoutMultiplier { get; set; } = 2.0m; // 200% payout
        public bool EnableLloydsInsurance { get; set; } = true;
        public bool EnableBinanceRegistry { get; set; } = true;
        public bool EnablePlatformAccess { get; set; } = true;
        public bool EnableKoreChainNotarization { get; set; } = true;
        public bool EnableLickSignatureValidation { get; set; } = true;
        public bool EnableKoreVaultTracking { get; set; } = true;
        public bool EnableSentinelMonitoring { get; set; } = true;
        public bool EnableCosmosDbMirroring { get; set; } = true;
        public bool EnableKoreLedgerSync { get; set; } = true;
        public bool EnableKoreIdAmlKyc { get; set; } = true;
        public List<string> AttorneyEmails { get; set; } = new List<string>();
        public string PurchaseAgreementRequirements { get; set; } = "Executed purchase agreement with all parties' signatures";
        public string FallbackPayoutConditions { get; set; } = "90-day lapse without executed agreement triggers fallback payout";
    }

    public class AcquisitionSuretyBond
    {
        public string BondId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string CounterpartyName { get; set; } = string.Empty;
        public decimal BondAmount { get; set; }
        public string Currency { get; set; } = "USD";
        public string Purpose { get; set; } = string.Empty;
        public string BondType { get; set; } = "acquisition_surety_bond";
        public DateTime IssuedAt { get; set; }
        public DateTime CallableWindowStart { get; set; }
        public DateTime CallableWindowEnd { get; set; }
        public int CallableWindowDays { get; set; }
        public decimal PayoutMultiplier { get; set; }
        public decimal MaxPayoutAmount { get; set; }
        public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
        public int MultiSignatureThreshold { get; set; }
        public string Status { get; set; } = "active";
        public string NotarisedBy { get; set; } = "KoreChain-Blockchain-Authority";
        public BinanceRegistryRecord? BinanceRegistry { get; set; }
        public LloydsInsurancePolicy? LloydsInsurance { get; set; }
        public PlatformAccessProvisioning? PlatformAccess { get; set; }
        public KoreVaultTracking? VaultTracking { get; set; }
        public SentinelMonitoring? SentinelConfig { get; set; }
        public List<BondClaim> Claims { get; set; } = new List<BondClaim>();
        public List<AttorneyAccess> AuthorizedAttorneys { get; set; } = new List<AttorneyAccess>();
        public string KoreChainAnchorHash { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public CosmosDbMirror? CosmosDbConfig { get; set; }
        public KoreLedgerSync? LedgerSync { get; set; }
        public KoreIdAmlKyc? AmlKycConfig { get; set; }
        public BondFeeStructure? FeeStructure { get; set; }
    }

    public class PlatformAccessProvisioning
    {
        public string ProvisioningId { get; set; } = string.Empty;
        public DateTime ProvisionedAt { get; set; }
        public DateTime ExpiresAt { get; set; }
        public List<PlatformAccess> Platforms { get; set; } = new List<PlatformAccess>();
        public string AccessLevel { get; set; } = "operational_full";
        public bool SettlementEnabled { get; set; } = true;
        public bool LedgerReconciliationEnabled { get; set; } = true;
        public bool LiveOperationsEnabled { get; set; } = true;
    }

    public class PlatformAccess
    {
        public string PlatformName { get; set; } = string.Empty;
        public string PlatformUrl { get; set; } = string.Empty;
        public string ApiEndpoint { get; set; } = string.Empty;
        public string AccessToken { get; set; } = string.Empty;
        public List<string> EnabledFeatures { get; set; } = new List<string>();
        public DateTime AccessGrantedAt { get; set; }
        public DateTime AccessExpiresAt { get; set; }
    }

    public class KoreVaultTracking
    {
        public string TrackingId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public decimal CurrentBalance { get; set; }
        public string Currency { get; set; } = "USD";
        public string CallableStatus { get; set; } = "active";
        public DateTime LastUpdated { get; set; }
        public List<VaultTransaction> Transactions { get; set; } = new List<VaultTransaction>();
        public bool FundsEscrowed { get; set; } = true;
        public string EscrowSmartContractAddress { get; set; } = string.Empty;
    }

    public class VaultTransaction
    {
        public string TransactionId { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string TransactionType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string Status { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
    }

    public class SentinelMonitoring
    {
        public string MonitoringId { get; set; } = string.Empty;
        public string BondId { get; set; } = string.Empty;
        public bool ClaimAlertsEnabled { get; set; } = true;
        public bool ExpiryAlertsEnabled { get; set; } = true;
        public bool MisuseAlertsEnabled { get; set; } = true;
        public List<string> AlertRecipients { get; set; } = new List<string>();
        public List<SentinelTrigger> Triggers { get; set; } = new List<SentinelTrigger>();
        public DateTime LastHealthCheck { get; set; }
    }

    public class SentinelTrigger
    {
        public string TriggerId { get; set; } = string.Empty;
        public string TriggerType { get; set; } = string.Empty;
        public string Condition { get; set; } = string.Empty;
        public string Action { get; set; } = string.Empty;
        public bool IsActive { get; set; } = true;
        public DateTime CreatedAt { get; set; }
    }

    public class CosmosDbMirror
    {
        public string MirrorId { get; set; } = string.Empty;
        public string DatabaseName { get; set; } = "KoreNetBonds";
        public string ContainerName { get; set; } = "AcquisitionBonds";
        public string PartitionKey { get; set; } = "/bondId";
        public bool AutoSyncEnabled { get; set; } = true;
        public int SyncIntervalSeconds { get; set; } = 30;
        public DateTime LastSyncAt { get; set; }
        public string SyncStatus { get; set; } = "active";
    }

    public class KoreLedgerSync
    {
        public string SyncId { get; set; } = string.Empty;
        public string LedgerEndpoint { get; set; } = "https://ledger.korenet.cloud";
        public bool AutoSyncEnabled { get; set; } = true;
        public int SyncIntervalSeconds { get; set; } = 60;
        public DateTime LastSyncAt { get; set; }
        public string SyncStatus { get; set; } = "active";
        public List<LedgerEntry> Entries { get; set; } = new List<LedgerEntry>();
    }

    public class LedgerEntry
    {
        public string EntryId { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string EntryType { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string Status { get; set; } = string.Empty;
    }

    public class KoreIdAmlKyc
    {
        public string ConfigId { get; set; } = string.Empty;
        public bool AmlScreeningEnabled { get; set; } = true;
        public bool KycVerificationEnabled { get; set; } = true;
        public bool SanctionsCheckEnabled { get; set; } = true;
        public bool PepScreeningEnabled { get; set; } = true;
        public string ComplianceLevel { get; set; } = "enhanced_due_diligence";
        public List<string> ScreeningProviders { get; set; } = new List<string> { "Chainalysis", "Elliptic", "ComplyAdvantage" };
        public int ScreeningIntervalSeconds { get; set; } = 15;
    }

    public class BondClaim
    {
        public string ClaimId { get; set; } = string.Empty;
        public string BondId { get; set; } = string.Empty;
        public string ClaimType { get; set; } = string.Empty; // "purchase_agreement_executed" or "90_day_lapse"
        public DateTime ClaimSubmittedAt { get; set; }
        public string SubmittedBy { get; set; } = string.Empty;
        public string AttorneyEmail { get; set; } = string.Empty;
        public string AttorneyFirm { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public bool LickSignatureValid { get; set; }
        public string KoreChainNotarizationHash { get; set; } = string.Empty;
        public string PurchaseAgreementDocumentHash { get; set; } = string.Empty;
        public string LapseNoticeDocumentHash { get; set; } = string.Empty;
        public string ClaimStatus { get; set; } = "pending_validation";
        public decimal ClaimAmount { get; set; }
        public string Currency { get; set; } = "USD";
        public DateTime? ValidatedAt { get; set; }
        public DateTime? PayoutExecutedAt { get; set; }
        public string LloydsClaimReference { get; set; } = string.Empty;
        public string PayoutTransactionId { get; set; } = string.Empty;
    }

    public class AttorneyAccess
    {
        public string AccessId { get; set; } = string.Empty;
        public string AttorneyName { get; set; } = string.Empty;
        public string AttorneyEmail { get; set; } = string.Empty;
        public string AttorneyFirm { get; set; } = string.Empty;
        public string Side { get; set; } = string.Empty; // "buyer" or "seller"
        public string LickPublicKey { get; set; } = string.Empty;
        public bool CanSubmitClaims { get; set; } = true;
        public bool CanViewBondStatus { get; set; } = true;
        public DateTime AccessGrantedAt { get; set; }
        public DateTime AccessExpiresAt { get; set; }
        public bool IsActive { get; set; } = true;
    }

    public class AcquisitionBondCreationResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
        public string BondId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string CertificateContent { get; set; } = string.Empty;
        public BinanceRegistryRecord? BinanceRegistry { get; set; }
        public LloydsInsurancePolicy? LloydsInsurance { get; set; }
        public PlatformAccessProvisioning? PlatformAccess { get; set; }
        public KoreVaultTracking? VaultTracking { get; set; }
        public SentinelMonitoring? SentinelConfig { get; set; }
        public string KoreChainAnchorHash { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public List<AttorneyAccess> AuthorizedAttorneys { get; set; } = new List<AttorneyAccess>();
        public string BondCertificatePdfUrl { get; set; } = string.Empty;
        public string LloydsPolicyPdfUrl { get; set; } = string.Empty;
        public string ComprehensiveDocumentationPdfUrl { get; set; } = string.Empty;
    }

    public class BondClaimRequest
    {
        public string BondId { get; set; } = string.Empty;
        public string ClaimType { get; set; } = string.Empty; // "purchase_agreement_executed" or "90_day_lapse"
        public string AttorneyEmail { get; set; } = string.Empty;
        public string AttorneyFirm { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public string PurchaseAgreementDocumentHash { get; set; } = string.Empty;
        public string LapseNoticeDocumentHash { get; set; } = string.Empty;
        public byte[]? SupportingDocuments { get; set; }
    }

    public class BondClaimResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
        public string ClaimId { get; set; } = string.Empty;
        public string ClaimStatus { get; set; } = string.Empty;
        public decimal ClaimAmount { get; set; }
        public string Currency { get; set; } = "USD";
        public string LloydsClaimReference { get; set; } = string.Empty;
        public DateTime EstimatedPayoutDate { get; set; }
        public string PayoutInstructions { get; set; } = string.Empty;
    }

    public class FeeDistribution
    {
        public string RecipientName { get; set; } = string.Empty;
        public string RecipientRole { get; set; } = string.Empty;
        public decimal PercentageOfTotal { get; set; }
        public decimal AmountUsd { get; set; }
        public string Description { get; set; } = string.Empty;
    }

    public class BondFeeStructure
    {
        public List<FeeDistribution> Distributions { get; set; } = new List<FeeDistribution>();
        public decimal TotalBondAmount { get; set; }
        public string Currency { get; set; } = "USD";
        
        public static BondFeeStructure CreateDefault(decimal bondAmount)
        {
            var structure = new BondFeeStructure
            {
                TotalBondAmount = bondAmount,
                Currency = "USD",
                Distributions = new List<FeeDistribution>
                {
                    new FeeDistribution
                    {
                        RecipientName = "Kore Collective Attorney",
                        RecipientRole = "Legal Counsel - Kore Collective",
                        PercentageOfTotal = 7.5m,
                        AmountUsd = bondAmount * 0.075m,
                        Description = "Legal representation and counsel for Kore Collective"
                    },
                    new FeeDistribution
                    {
                        RecipientName = "KoreChain Attorney",
                        RecipientRole = "Legal Counsel - KoreChain",
                        PercentageOfTotal = 7.5m,
                        AmountUsd = bondAmount * 0.075m,
                        Description = "Legal representation and counsel for KoreChain"
                    },
                    new FeeDistribution
                    {
                        RecipientName = "Kore Collective (Pty) Ltd",
                        RecipientRole = "Acquiring Entity",
                        PercentageOfTotal = 5.0m,
                        AmountUsd = bondAmount * 0.05m,
                        Description = "Acquisition facilitation and operational oversight"
                    },
                    new FeeDistribution
                    {
                        RecipientName = "Equity Holdings Limited",
                        RecipientRole = "Adjudicators",
                        PercentageOfTotal = 5.0m,
                        AmountUsd = bondAmount * 0.05m,
                        Description = "Independent adjudication and dispute resolution"
                    },
                    new FeeDistribution
                    {
                        RecipientName = "Seller Operating Capital",
                        RecipientRole = "Seller",
                        PercentageOfTotal = 15.0m,
                        AmountUsd = bondAmount * 0.15m,
                        Description = "Operating capital allocation to seller"
                    }
                }
            };
            
            return structure;
        }
    }
}
