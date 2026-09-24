namespace KoreNet.JPM.Genesis.Module.Services.Regulators;

// ============================================================================
// SARB GENESIS (South African Reserve Bank)
// ============================================================================

public interface ISARBGenesisService
{
    Task<SARBGenesisResult> InitializeSARBGenesisAsync(SARBGenesisRequest request);
    Task<SARBGenesisResult> ValidateSARBComplianceAsync(string transactionId, SARBComplianceRequest compliance);
    Task<SARBGenesisResult> GenerateSARBReportAsync(string genesisId, SARBReportType reportType);
    Task<SARBGenesisResult> SubmitSARBFilingAsync(string genesisId, SARBFilingRequest filing);
    Task<SARBGenesisResult> GetSARBApprovalStatusAsync(string filingId);
    Task<SARBGenesisResult> ValidateExchangeControlAsync(string transactionId, decimal amount, string currency);
    Task<SARBGenesisResult> GenerateBOPReportAsync(string genesisId); // Balance of Payments
    Task<SARBGenesisResult> ValidatePrudentialRequirementsAsync(string entityId);
}

// ============================================================================
// BOA REG GENESIS (Bank of America Regulatory)
// ============================================================================

public interface IBoARegGenesisService
{
    Task<BoARegGenesisResult> InitializeBoAGenesisAsync(BoAGenesisRequest request);
    Task<BoARegGenesisResult> ValidateBoAComplianceAsync(string transactionId, BoAComplianceRequest compliance);
    Task<BoARegGenesisResult> GenerateBoAReportAsync(string genesisId, BoAReportType reportType);
    Task<BoARegGenesisResult> SubmitBoAFilingAsync(string genesisId, BoAFilingRequest filing);
    Task<BoARegGenesisResult> ValidateDoddFrankComplianceAsync(string transactionId);
    Task<BoARegGenesisResult> ValidateVolckerRuleAsync(string transactionId);
    Task<BoARegGenesisResult> GenerateCCARReportAsync(string genesisId); // Comprehensive Capital Analysis and Review
    Task<BoARegGenesisResult> ValidateBSAComplianceAsync(string transactionId); // Bank Secrecy Act
}

// ============================================================================
// AFRA GENESIS (African Financial Regulatory Authority)
// ============================================================================

public interface IAFRAGenesisService
{
    Task<AFRAGenesisResult> InitializeAFRAGenesisAsync(AFRAGenesisRequest request);
    Task<AFRAGenesisResult> ValidateAFRAComplianceAsync(string transactionId, AFRAComplianceRequest compliance);
    Task<AFRAGenesisResult> GenerateAFRAReportAsync(string genesisId, AFRAReportType reportType);
    Task<AFRAGenesisResult> SubmitAFRAFilingAsync(string genesisId, AFRAFilingRequest filing);
    Task<AFRAGenesisResult> ValidatePanAfricanComplianceAsync(string transactionId);
    Task<AFRAGenesisResult> ValidateAfCFTAComplianceAsync(string transactionId); // African Continental Free Trade Area
    Task<AFRAGenesisResult> GenerateRegionalReportAsync(string genesisId, string region);
    Task<AFRAGenesisResult> ValidateCrossAfricanTransferAsync(string transactionId);
}

// ============================================================================
// ACB GENESIS (African Central Banks)
// ============================================================================

public interface IACBGenesisService
{
    Task<ACBGenesisResult> InitializeACBGenesisAsync(ACBGenesisRequest request);
    Task<ACBGenesisResult> ValidateACBComplianceAsync(string transactionId, ACBComplianceRequest compliance);
    Task<ACBGenesisResult> GenerateACBReportAsync(string genesisId, ACBReportType reportType);
    Task<ACBGenesisResult> SubmitACBFilingAsync(string genesisId, ACBFilingRequest filing);
    Task<ACBGenesisResult> ValidateMonetaryPolicyComplianceAsync(string transactionId, string centralBank);
    Task<ACBGenesisResult> ValidateReserveRequirementsAsync(string entityId, string centralBank);
    Task<ACBGenesisResult> GenerateCentralBankReportAsync(string genesisId, string centralBank);
    Task<ACBGenesisResult> ValidateInterCentralBankTransferAsync(string transactionId);
}

// ============================================================================
// BIS BASEL V GENESIS (Bank for International Settlements)
// ============================================================================

public interface IBISBaselVGenesisService
{
    Task<BISBaselVGenesisResult> InitializeBISGenesisAsync(BISGenesisRequest request);
    Task<BISBaselVGenesisResult> ValidateBaselVComplianceAsync(string transactionId, BaselVComplianceRequest compliance);
    Task<BISBaselVGenesisResult> GenerateBISReportAsync(string genesisId, BISReportType reportType);
    Task<BISBaselVGenesisResult> CalculateCapitalRequirementsAsync(string entityId);
    Task<BISBaselVGenesisResult> ValidateLiquidityCoverageRatioAsync(string entityId);
    Task<BISBaselVGenesisResult> ValidateNetStableFundingRatioAsync(string entityId);
    Task<BISBaselVGenesisResult> ValidateLeverageRatioAsync(string entityId);
    Task<BISBaselVGenesisResult> GenerateRiskWeightedAssetsReportAsync(string entityId);
    Task<BISBaselVGenesisResult> ValidateCounterpartyCreditRiskAsync(string transactionId);
    Task<BISBaselVGenesisResult> ValidateMarketRiskAsync(string portfolioId);
    Task<BISBaselVGenesisResult> ValidateOperationalRiskAsync(string entityId);
    Task<BISBaselVGenesisResult> GeneratePillar3DisclosureAsync(string entityId);
}

// ============================================================================
// REGULATOR RESULT MODELS
// ============================================================================

public record SARBGenesisResult(bool Success, string SARBId, object SARBData, string Message, string? ApprovalCode = null);
public record BoARegGenesisResult(bool Success, string BoAId, object BoAData, string Message, string? RegulatoryCode = null);
public record AFRAGenesisResult(bool Success, string AFRAId, object AFRAData, string Message, string? RegionalCode = null);
public record ACBGenesisResult(bool Success, string ACBId, object ACBData, string Message, string? CentralBankCode = null);
public record BISBaselVGenesisResult(bool Success, string BISId, object BISData, string Message, decimal? CapitalRatio = null);

// ============================================================================
// REGULATOR REQUEST MODELS
// ============================================================================

public record SARBGenesisRequest(string GenesisId, string EntityId, string TransactionType, Dictionary<string, object> SARBParameters);
public record SARBComplianceRequest(string TransactionId, decimal Amount, string Currency, string Purpose, string SourceOfFunds);
public record SARBFilingRequest(string FilingType, string EntityId, object FilingData, DateTime FilingDate);
public enum SARBReportType { ExchangeControl, BalanceOfPayments, Prudential, AML, CrossBorder }

public record BoAGenesisRequest(string GenesisId, string EntityId, string TransactionType, Dictionary<string, object> BoAParameters);
public record BoAComplianceRequest(string TransactionId, decimal Amount, string Currency, string TransactionPurpose);
public record BoAFilingRequest(string FilingType, string EntityId, object FilingData, DateTime FilingDate);
public enum BoAReportType { DoddFrank, Volcker, CCAR, BSA, AML, ConsumerProtection }

public record AFRAGenesisRequest(string GenesisId, string EntityId, string TransactionType, string[] Regions, Dictionary<string, object> AFRAParameters);
public record AFRAComplianceRequest(string TransactionId, decimal Amount, string Currency, string SourceCountry, string DestinationCountry);
public record AFRAFilingRequest(string FilingType, string EntityId, string Region, object FilingData, DateTime FilingDate);
public enum AFRAReportType { PanAfrican, AfCFTA, Regional, CrossBorder, AML }

public record ACBGenesisRequest(string GenesisId, string EntityId, string CentralBank, Dictionary<string, object> ACBParameters);
public record ACBComplianceRequest(string TransactionId, decimal Amount, string Currency, string CentralBank);
public record ACBFilingRequest(string FilingType, string EntityId, string CentralBank, object FilingData, DateTime FilingDate);
public enum ACBReportType { MonetaryPolicy, ReserveRequirements, InterBank, Liquidity, Capital }

public record BISGenesisRequest(string GenesisId, string EntityId, string BaselFramework, Dictionary<string, object> BISParameters);
public record BaselVComplianceRequest(string TransactionId, decimal Amount, string Currency, string RiskCategory, decimal RiskWeight);
public enum BISReportType { CapitalAdequacy, LiquidityCoverage, NetStableFunding, Leverage, RiskWeightedAssets, Pillar3 }
