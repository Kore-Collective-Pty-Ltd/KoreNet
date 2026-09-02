using System;
using System.ComponentModel.DataAnnotations;

namespace KoreNet.API.Models
{
    // -------------------------------------------------------------------------
    // FNB Treasury Flow — two-leg vault→treasury→corporate orchestration models
    // -------------------------------------------------------------------------

    public class FnbTreasuryFlowRequest
    {
        /// <summary>KoreNet vault ID that funds originate from (Leg 1 source).</summary>
        [Required]
        public string VaultId { get; set; } = string.Empty;

        /// <summary>Amount to move (ZAR).</summary>
        [Required]
        [Range(0.01, double.MaxValue)]
        public decimal Amount { get; set; }

        public string Currency { get; set; } = "ZAR";

        /// <summary>Payment reference visible on both legs of the transfer.</summary>
        public string Reference { get; set; } = string.Empty;

        /// <summary>Caller-supplied idempotency key; auto-generated when null.</summary>
        public string? IdempotencyKey { get; set; }

        /// <summary>Service-principal performing the operation (audit trail).</summary>
        public string? InitiatedBy { get; set; }

        /// <summary>
        /// When true, validates the flow without executing any transfers.
        /// Useful for pre-flight checks in UAT.
        /// </summary>
        public bool DryRun { get; set; } = false;
    }

    public class FnbBoundTreasuryFlowRequest : FnbTreasuryFlowRequest
    {
        [Required]
        public string ExpectedTreasuryAccountId { get; set; } = string.Empty;

        [Required]
        public string ExpectedCorporateAccountId { get; set; } = string.Empty;
    }

    public class FnbTreasuryFlowResult
    {
        public bool Success { get; set; }

        /// <summary>Correlation ID for both legs; equals the idempotency key used.</summary>
        public string FlowId { get; set; } = string.Empty;

        /// <summary>FNB transaction ID for Leg 1 (vault → treasury account).</summary>
        public string? Leg1TransferId { get; set; }

        /// <summary>FNB transaction ID for Leg 2 (treasury account → corporate account).</summary>
        public string? Leg2TransferId { get; set; }

        public string Status { get; set; } = string.Empty;
        public string? Error { get; set; }
        public DateTime ExecutedAt { get; set; }

        /// <summary>True when the request was processed as a dry-run (no funds moved).</summary>
        public bool IsDryRun { get; set; }
    }

    public class TransferResult
    {
        public bool Success { get; set; }
        public string TransferId { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public string BlockchainTxId { get; set; } = string.Empty;
        public string ExternalAddress { get; set; } = string.Empty;
        public decimal ConvertedAmount { get; set; }
        public string ExtractionResult { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class TransferStatus
    {
        public string TransferId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class VaultToBankTransferRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string BankAccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
        public string[] Signers { get; set; } = Array.Empty<string>();
        public string SwiftCode { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public bool BypassSignatures { get; set; } = false;
        public bool AutoApprove { get; set; } = false;
        public bool SuperadminOverride { get; set; } = false;
    }

    public class HighValueTransferRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Purpose { get; set; } = string.Empty;
        public string[] Signers { get; set; } = Array.Empty<string>();
        public string ComplianceReference { get; set; } = string.Empty;
    }

    public class ABSASettlementRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SettlementType { get; set; } = string.Empty;
        public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
    }

    public class BankAccountPairing
    {
        public string PairingId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string BankAccountId { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string AccountType { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string RoutingNumber { get; set; } = string.Empty;
        public bool IsActive { get; set; }
        public DateTime PairedAt { get; set; }
        public string VaultType { get; set; } = string.Empty;
        public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
        public int MultiSignatureThreshold { get; set; }
        public string KCSAReference { get; set; } = string.Empty;
    }

    public class CapitecTransferRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public decimal Amount { get; set; } = 15000000;
        public string Currency { get; set; } = "ZAR";
        public string Purpose { get; set; } = string.Empty;
        public string[] Signers { get; set; } = Array.Empty<string>();
        public string ComplianceReference { get; set; } = string.Empty;
    }

    public class BitcoinTransferRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string ToAddress { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "BTC";
        public string Purpose { get; set; } = string.Empty;
        public string Priority { get; set; } = "Normal";
        public string[] Signers { get; set; } = Array.Empty<string>();
    }


    public class StraightBankTransferRequest
    {
        [Required]
        public string VaultId { get; set; } = string.Empty;

        [Required]
        public string BankAccountId { get; set; } = string.Empty;

        [Required]
        public decimal Amount { get; set; }

        [Required]
        public string Currency { get; set; } = string.Empty;

        [Required]
        public string[] Signers { get; set; } = Array.Empty<string>();

        [Required]
        public string SwiftCode { get; set; } = string.Empty;

        [Required]
        public string BeneficiaryName { get; set; } = string.Empty;
    }

    public class AbsaFromVaultTransferRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string Reference { get; set; } = string.Empty;
        public string[] Signers { get; set; } = Array.Empty<string>();
    }

    public class AbsaVaultToAccountRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string Reference { get; set; } = string.Empty;
    }

    public class AbsaTransferResult
    {
        public bool Success { get; set; }
        public string TransferId { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class NedbankFromVaultTransferRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string Reference { get; set; } = string.Empty;
        public string[] Signers { get; set; } = Array.Empty<string>();
    }

    public class NedbankVaultToAccountRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string Reference { get; set; } = string.Empty;
    }

    public class NedbankTransferResult
    {
        public bool Success { get; set; }
        public string TransferId { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class TymebankFromVaultTransferRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string Reference { get; set; } = string.Empty;
        public string[] Signers { get; set; } = Array.Empty<string>();
    }

    public class TymebankVaultToAccountRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string Reference { get; set; } = string.Empty;
    }

    public class TymebankTransferResult
    {
        public bool Success { get; set; }
        public string TransferId { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class AfricanBankFromVaultTransferRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string Reference { get; set; } = string.Empty;
        public string[] Signers { get; set; } = Array.Empty<string>();
    }

    public class AfricanBankVaultToAccountRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string Reference { get; set; } = string.Empty;
    }

    public class AfricanBankTransferResult
    {
        public bool Success { get; set; }
        public string TransferId { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class IthalaFromVaultTransferRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string Reference { get; set; } = string.Empty;
        public string[] Signers { get; set; } = Array.Empty<string>();
    }

    public class IthalaVaultToAccountRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string Reference { get; set; } = string.Empty;
    }

    public class IthalaTransferResult
    {
        public bool Success { get; set; }
        public string TransferId { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class FnbFromVaultTransferRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string Reference { get; set; } = string.Empty;
        public string[] Signers { get; set; } = Array.Empty<string>();
        public string VaultSource { get; set; } = "FNB_INSTITUTIONAL";
        public bool ExcludeInvestec { get; set; } = true;
        public bool AutoApprove { get; set; } = false;
        public bool BypassSignatures { get; set; } = false;
    }

    public class FnbVaultToAccountRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string Reference { get; set; } = string.Empty;
        public string VaultSource { get; set; } = string.Empty;
        public bool ExcludeInvestec { get; set; } = false;
        /// <summary>Caller-supplied idempotency key; auto-generated if null. Required for safe retries.</summary>
        public string? IdempotencyKey { get; set; }
        /// <summary>Service-principal identity initiating the transfer; replaces hardcoded constant.</summary>
        public string? InitiatedBy { get; set; }
    }

    public class FnbAccountToAccountRequest
    {
        public string SourceAccountId { get; set; } = string.Empty;
        public string DestinationAccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string Reference { get; set; } = string.Empty;
        public string? IdempotencyKey { get; set; }
        public string? InitiatedBy { get; set; }
    }

    public class FnbTransferResult
    {
        public bool Success { get; set; }
        public string TransferId { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class CapitecFromVaultTransferRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string Reference { get; set; } = string.Empty;
        public string[] Signers { get; set; } = Array.Empty<string>();

        /// <summary>Caller-supplied key used to de-duplicate retried transfers.</summary>
        public string IdempotencyKey { get; set; } = string.Empty;

        /// <summary>Identity of the workflow or operator that initiated the transfer.</summary>
        public string InitiatedBy { get; set; } = string.Empty;
    }

    public class CapitecVaultToAccountRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string Reference { get; set; } = string.Empty;
    }

    public class CapitecTransferResult
    {
        public bool Success { get; set; }
        public string TransferId { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class StanlibFromVaultTransferRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string Reference { get; set; } = string.Empty;
        public string[] Signers { get; set; } = Array.Empty<string>();
    }

    public class StanlibVaultToAccountRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string Reference { get; set; } = string.Empty;
    }

    public class StanlibTransferResult
    {
        public bool Success { get; set; }
        public string TransferId { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class CallableBondAbsaDrawdownRequest
    {
        public string SourceVaultId { get; set; } = string.Empty;
        public string BeneficiaryAccountId { get; set; } = "63042640359";
        public decimal BondAmount { get; set; } = 1000000000;
        public string Currency { get; set; } = "USD";
        public string BeneficiaryName { get; set; } = "LW Dixon Att Trust";
        public string BeneficiaryBank { get; set; } = "FNB";
        public string BeneficiaryBranchCode { get; set; } = "250655";
        public string KoreCollectiveReference { get; set; } = "Kore Collective";
        public string[] Signers { get; set; } = new[] { "General Benjii", "BW Maiden" };
    }

    public class SovereignSuretyBondRequest
    {
        public string SourceVaultId { get; set; } = string.Empty;
        public string BeneficiaryAccountId { get; set; } = string.Empty;
        public decimal BondAmount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryBank { get; set; } = string.Empty;
        public string BeneficiaryBranchCode { get; set; } = string.Empty;
        public string Purpose { get; set; } = "infrastructure_development";
        public string KCSAVaultReference { get; set; } = "KCSA Vault (500B EUR Kore Collective SA)";
        public string[] Signers { get; set; } = new[] { "General Benjii", "BW Maiden" };
        public string Username { get; set; } = string.Empty;
        public string Password { get; set; } = string.Empty;
    }

    public class SovereignSuretyBondResult
    {
        public bool Success { get; set; }
        public string BondId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string InsurancePolicyId { get; set; } = string.Empty;
        public string TransferId { get; set; } = string.Empty;
        public string MT103Reference { get; set; } = string.Empty;
        public string CertificateId { get; set; } = string.Empty;
        public decimal BondAmount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryBank { get; set; } = string.Empty;
        public string Status { get; set; } = "active";
        public bool ImmediateDrawdownExecuted { get; set; }
        public bool InsuranceWrapped { get; set; }
        public bool CallableStatus { get; set; }
        public bool LloydsWrapped { get; set; }
        public bool BinanceRegistered { get; set; }
        public bool PaymentOnInvoice { get; set; }
        public bool TransferFeesCovered { get; set; }
        public bool PropertyTitleTransfer { get; set; }
        public string GuarantorName { get; set; } = string.Empty;
        public string BranchCode { get; set; } = string.Empty;
        public DateTime IssuedAt { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class AbsaVaultReinitializationRequest
    {
        public string Purpose { get; set; } = "sovereign_surety_bonds";
        public bool EnableDrawdownManagement { get; set; } = true;
        public bool EnableImmediatePayAndClear { get; set; } = true;
        public string[] AuthorizedSigners { get; set; } = new[] { "General Benjii", "BW Maiden" };
    }

    public class AbsaVaultReinitializationResult
    {
        public bool Success { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public string KrptId { get; set; } = string.Empty;
        public string AbsaIntegrationStatus { get; set; } = string.Empty;
        public string StandardBankPairingStatus { get; set; } = string.Empty;
        public bool DrawdownManagementEnabled { get; set; }
        public bool ImmediatePayAndClearEnabled { get; set; }
        public string Capacity { get; set; } = string.Empty;
        public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
        public string Message { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }

    public class WilkoAccountingTransferRequest
    {
        public decimal Amount { get; set; } = 1000000.0m;
        public string Currency { get; set; } = "ZAR";
        public string BeneficiaryName { get; set; } = "WILKO ACCOUNTING (PTY) LTD";
        public string AccountNumber { get; set; } = "012748994";
        public string BankName { get; set; } = "Standard Bank";
        public string BranchCode { get; set; } = "012345";
        public string SwiftCode { get; set; } = "SBZAZAJJ";
        public string Reference { get; set; } = "Approved transfer to Wilko Accounting";
        public string AuthorizedBy { get; set; } = "bryan@korenet.cloud";
        public bool AutoApproval { get; set; } = true;
    }

    public class WilkoAccountingTransferResult
    {
        public bool Success { get; set; }
        public string TransferId { get; set; } = string.Empty;
        public string MT103Reference { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string Status { get; set; } = "approved";
        public bool AutoApprovalApplied { get; set; }
        public DateTime ProcessedAt { get; set; }
        public string Message { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }

    public class CallableBondCertificate
    {
        public string CertificateNumber { get; set; } = string.Empty;
        public string BondKoreID { get; set; } = string.Empty;
        public DateTime IssueDate { get; set; }
        public string IssuingAuthority { get; set; } = "KoreNet-Sovereign-Authority";
        public string BondType { get; set; } = "Immediately Callable Surety Bond";
        public decimal BondAmount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BankingInstitution { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string BranchCode { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public List<ExchangeIntegration> ExchangeListings { get; set; } = new();
        public SmartContractDetails ContractDetails { get; set; } = new();
        public string DigitalSignature { get; set; } = string.Empty;
        public bool CallableStatus { get; set; } = true;
        public bool InsuranceWrapped { get; set; } = true;
    }

    public class ExchangeIntegration
    {
        public string Exchange { get; set; } = string.Empty;
        public string TradingPair { get; set; } = string.Empty;
        public string ComplianceStatus { get; set; } = string.Empty;
        public string ApiEndpoint { get; set; } = string.Empty;
    }

    public class SmartContractDetails
    {
        public string EthereumAddress { get; set; } = string.Empty;
        public string KoreChainAddress { get; set; } = string.Empty;
        public string BinanceSmartChainAddress { get; set; } = string.Empty;
        public string TokenStandard { get; set; } = "ERC-3643";
        public decimal TotalSupply { get; set; }
        public List<LiquidityPool> LiquidityPools { get; set; } = new();
    }

    public class LiquidityPool
    {
        public string Platform { get; set; } = string.Empty;
        public string Pair { get; set; } = string.Empty;
        public decimal Liquidity { get; set; }
    }


    public class CallableBondRequest
    {
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string BranchCode { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string Currency { get; set; } = "ZAR";
        public decimal Amount { get; set; } = 10000000m;
    }

    public class InvestecNostroVaultRequest
    {
        public string CustodianId { get; set; } = string.Empty;
        public decimal VaultAmount { get; set; }
        public string VaultType { get; set; } = "sovereign_nostro";
        public string BondType { get; set; } = "sovereign_infinity";
        public string InsuranceType { get; set; } = "global_collateral";
        public string SovereignAccountNumber { get; set; } = string.Empty;
        public string[] GlobalCollateralAccounts { get; set; } = Array.Empty<string>();
        public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
        public int MultiSignatureThreshold { get; set; } = 2;
        public bool EnableEscrow { get; set; } = true;
        public bool EnableLedgerSync { get; set; } = true;
        public bool EnableSTP { get; set; } = true;
        public bool EnableMoneyCreation { get; set; } = true;
        public bool EnableGoldCertificates { get; set; } = true;
        public bool EnableInfinityFeatures { get; set; } = true;
    }

    public class InvestecNostroVaultResult
    {
        public bool Success { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public string SovereignAccountNumber { get; set; } = string.Empty;
        public string[] PairedGlobalCollateralAccounts { get; set; } = Array.Empty<string>();
        public string BankName { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string VaultType { get; set; } = string.Empty;
        public string BondType { get; set; } = string.Empty;
        public string InsuranceType { get; set; } = string.Empty;
        public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
        public int MultiSignatureThreshold { get; set; }
        public decimal WeeklyTransferLimit { get; set; }
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string CallableInsuranceBondId { get; set; } = string.Empty;
        public string GoldCertificateId { get; set; } = string.Empty;
        public bool EscrowEnabled { get; set; }
        public bool LedgerSyncEnabled { get; set; }
        public bool STPEnabled { get; set; }
        public bool MoneyCreationEnabled { get; set; }
        public bool GoldCertificatesEnabled { get; set; }
        public bool InfinityFeaturesEnabled { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class GlobalCollateralAccountPairingRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string AccountHolderName { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string CollateralType { get; set; } = "global_sovereign";
        public bool EnableInfinityFeatures { get; set; } = true;
        public bool EnableMoneyCreation { get; set; } = true;
        public bool EnableGoldCertificates { get; set; } = true;
    }

    public class GoldCertificateRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public decimal GoldAmount { get; set; }
        public string GoldUnit { get; set; } = "oz";
        public string CertificateType { get; set; } = "sovereign_gold";
        public string BackingVault { get; set; } = string.Empty;
    }

    public class GoldCertificateResult
    {
        public bool Success { get; set; }
        public string CertificateId { get; set; } = string.Empty;
        public string CertificateNumber { get; set; } = string.Empty;
        public decimal GoldAmount { get; set; }
        public string GoldUnit { get; set; } = string.Empty;
        public string BlockchainAddress { get; set; } = string.Empty;
        public string SmartContractHash { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }

    public class WiseBusinessTransferRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
        public string[] Signers { get; set; } = Array.Empty<string>();
        public string AccountHolder { get; set; } = string.Empty;
        public string Iban { get; set; } = string.Empty;
        public string SortCode { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string SwiftBic { get; set; } = string.Empty;
        public string TargetCurrency { get; set; } = string.Empty;
    }

    public class CreateInstitutionalVaultRequest
    {
        public string OwnerId { get; set; } = string.Empty;
        public double InitialBalance { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string VaultName { get; set; } = string.Empty;
        public int MultiSigThreshold { get; set; } = 2;
        public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
        public string VaultType { get; set; } = "institutional";
        public string Jurisdiction { get; set; } = "SOUTH_AFRICA";
        public double WeeklyLimit { get; set; }
        public string RegulatoryComplianceLevel { get; set; } = "INSTITUTIONAL_GRADE";
    }

    public class BankAccountPairingRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string BankAccountId { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string BranchCode { get; set; } = string.Empty;
        public string AccountHolder { get; set; } = string.Empty;
        public string AccountType { get; set; } = "business";
    }

    public class CardTransactionRequest
    {
        public string CardId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string MerchantName { get; set; } = string.Empty;
        public string TransactionType { get; set; } = "purchase";
        public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
    }

    public class CardTransactionResult
    {
        public bool Success { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public decimal RemainingBalance { get; set; }
        public string Status { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }

    public class NostroTransferRequest
    {
        public string SourceVaultId { get; set; } = string.Empty;
        public string DestinationVaultId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "EUR";
        public string TransferType { get; set; } = "nostro_to_nostro";
        public string Priority { get; set; } = "IMMEDIATE";
        public string SettlementMode { get; set; } = "T0_REAL_TIME";
        public string Reference { get; set; } = string.Empty;
        public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
        public bool GenerateSwiftMT103 { get; set; } = true;
        public bool EnableAuditTrail { get; set; } = true;
        public string ComplianceLevel { get; set; } = "ENHANCED";
        public string BeneficiaryCountry { get; set; } = "SOUTH AFRICA";
    }

    public class NostroTransferResult
    {
        public bool Success { get; set; }
        public string TransferId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string SwiftMT103Reference { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
        public string? PdfPath { get; set; }
    }
    public class WiseBeneficiaryRequest
    {
        public string AccountHolder { get; set; } = string.Empty;
        public string Iban { get; set; } = string.Empty;
        public string SwiftBic { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string SortCode { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string BankAddress { get; set; } = string.Empty;
        public string Currency { get; set; } = "GBP";
        public decimal Amount { get; set; }
        public string Reference { get; set; } = string.Empty;
        public bool FlashSettle { get; set; } = true;
        public bool Anchoring { get; set; } = true;
        public string SourceBridge { get; set; } = "vale";
        public string PayoutRoute { get; set; } = "boc->wise-gbp";
        public string[] Signers { get; set; } = Array.Empty<string>();
        public bool ApprovedExecution { get; set; } = false;
        public bool DryRun { get; set; } = false;
    }

    public class WiseBeneficiaryResult
    {
        public bool Success { get; set; }
        public string TransferId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public string? PdfPath { get; set; }
        public string Mt103Base64 { get; set; } = string.Empty;
    }

    public class BOCBridgeTransferRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string SourceBridge { get; set; } = "vale";
        public string PayoutRoute { get; set; } = "boc->wise-gbp";
        public bool FlashSettle { get; set; } = true;
        public bool Anchoring { get; set; } = true;
        public bool RealTimeSettlement { get; set; } = true;
        public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
        public string Reference { get; set; } = string.Empty;
    }

    public class HSBCHKVaultSyncRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string MasterVaultId { get; set; } = "KV-MASTER-EUR-500B";
        public string[] SyncTargets { get; set; } = new[] { "fabric-data", "quantum-postman", "lick-engine" };
        public string SyncMode { get; set; } = "full_initialization";
        public string Jurisdiction { get; set; } = "HongKong";
    }

    public class VaultToAccountTransferRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string FromVaultId { get; set; } = string.Empty;
        public string ToAccountNumber { get; set; } = string.Empty;
        public string ToAccountName { get; set; } = string.Empty;
        public string ToRoutingNumber { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string Purpose { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
        public string PaymentMethod { get; set; } = "ACH";
        public string SettlementType { get; set; } = "T+0";
        public bool EnableAutoApproval { get; set; } = true;
        public bool BypassSignatureVerification { get; set; } = true;
        public string[] Signers { get; set; } = Array.Empty<string>();
        public bool ApprovedExecution { get; set; } = true;
        public bool DryRun { get; set; } = false;
        public string IdempotencyKey { get; set; } = string.Empty;
        public string[] AuditTags { get; set; } = Array.Empty<string>();
        public string Description { get; set; } = string.Empty;
        public string ExecutionMode { get; set; } = "PRODUCTION";
        public string Timestamp { get; set; } = string.Empty;
        public string InitiatedBy { get; set; } = string.Empty;
    }
}
