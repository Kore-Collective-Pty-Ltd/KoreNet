namespace KoreNation.Module.Services;

public interface IKoreNationService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Nation/Jurisdiction Management
    Task<NationResult> RegisterNationAsync(RegisterNationRequest request);
    Task<NationInfo> GetNationAsync(string nationId);
    Task<IEnumerable<NationInfo>> ListNationsAsync(NationQueryRequest query);
    Task<bool> UpdateNationAsync(string nationId, NationUpdate update);
    Task<bool> DeactivateNationAsync(string nationId, string reason);
    
    // Regulatory Framework
    Task<RegulatoryFramework> GetRegulatoryFrameworkAsync(string nationId);
    Task<bool> UpdateRegulatoryFrameworkAsync(string nationId, RegulatoryFrameworkUpdate update);
    Task<IEnumerable<Regulation>> GetRegulationsAsync(string nationId, string? category = null);
    Task<ComplianceCheck> CheckComplianceAsync(string nationId, ComplianceCheckRequest request);
    
    // Currency & Monetary Policy
    Task<CurrencyInfo> GetNationalCurrencyAsync(string nationId);
    Task<IEnumerable<CurrencyInfo>> GetSupportedCurrenciesAsync(string nationId);
    Task<ExchangeRateInfo> GetExchangeRateAsync(string nationId, string fromCurrency, string toCurrency);
    Task<MonetaryPolicy> GetMonetaryPolicyAsync(string nationId);
    
    // Financial Institutions
    Task<IEnumerable<FinancialInstitution>> GetFinancialInstitutionsAsync(string nationId);
    Task<FinancialInstitution> GetFinancialInstitutionAsync(string institutionId);
    Task<FinancialInstitutionResult> RegisterFinancialInstitutionAsync(RegisterInstitutionRequest request);
    Task<bool> UpdateFinancialInstitutionAsync(string institutionId, InstitutionUpdate update);
    
    // Cross-Border Operations
    Task<CrossBorderResult> InitiateCrossBorderTransferAsync(CrossBorderRequest request);
    Task<CrossBorderStatus> GetCrossBorderStatusAsync(string transferId);
    Task<IEnumerable<CrossBorderAgreement>> GetCrossBorderAgreementsAsync(string nationId);
    Task<bool> ValidateCrossBorderTransferAsync(CrossBorderValidationRequest request);
    
    // Tax & Reporting
    Task<TaxInfo> GetTaxInfoAsync(string nationId, string taxType);
    Task<IEnumerable<TaxInfo>> GetAllTaxInfoAsync(string nationId);
    Task<TaxCalculation> CalculateTaxAsync(TaxCalculationRequest request);
    Task<ReportingRequirements> GetReportingRequirementsAsync(string nationId);
    
    // Sanctions & Restrictions
    Task<SanctionsInfo> GetSanctionsInfoAsync(string nationId);
    Task<SanctionsCheck> CheckSanctionsAsync(SanctionsCheckRequest request);
    Task<IEnumerable<Restriction>> GetRestrictionsAsync(string nationId);
    
    // Identity & KYC Standards
    Task<KYCStandards> GetKYCStandardsAsync(string nationId);
    Task<IdentityVerificationResult> VerifyIdentityAsync(string nationId, IdentityVerificationRequest request);
}

// Nation Types
public record RegisterNationRequest(string Name, string ISOCode, string Region, string Currency, Dictionary<string, object>? Metadata = null);
public record NationResult(bool Success, string? NationId, string? ErrorMessage);
public record NationInfo(string NationId, string Name, string ISOCode, string Region, string Currency, string Status, DateTime RegisteredAt, Dictionary<string, object> Metadata);
public record NationQueryRequest(string? Region = null, string? Status = null, string? Currency = null, int Limit = 50, int Offset = 0);
public record NationUpdate(string? Name = null, string? Region = null, Dictionary<string, object>? Metadata = null);

// Regulatory Types
public record RegulatoryFramework(string NationId, string FrameworkName, IEnumerable<string> RegulatoryBodies, IEnumerable<Regulation> KeyRegulations, DateTime LastUpdated);
public record RegulatoryFrameworkUpdate(string? FrameworkName = null, IEnumerable<string>? RegulatoryBodies = null);
public record Regulation(string RegulationId, string Name, string Category, string Description, DateTime EffectiveDate, bool IsMandatory);
public record ComplianceCheckRequest(string EntityType, string EntityId, IEnumerable<string>? SpecificRegulations = null);
public record ComplianceCheck(string NationId, string EntityId, bool IsCompliant, IEnumerable<ComplianceIssue> Issues, DateTime CheckedAt);
public record ComplianceIssue(string RegulationId, string Description, string Severity, string? Recommendation);

// Currency Types
public record CurrencyInfo(string Code, string Name, string Symbol, int Decimals, bool IsNational, bool IsSupported);
public record ExchangeRateInfo(string FromCurrency, string ToCurrency, decimal Rate, decimal InverseRate, DateTime Timestamp, string Source);
public record MonetaryPolicy(string NationId, string CentralBank, decimal BaseRate, string PolicyStance, DateTime LastUpdated);

// Financial Institution Types
public record FinancialInstitution(string InstitutionId, string Name, string Type, string NationId, string SwiftCode, string Status, DateTime RegisteredAt);
public record RegisterInstitutionRequest(string Name, string Type, string NationId, string SwiftCode, Dictionary<string, object>? Details = null);
public record FinancialInstitutionResult(bool Success, string? InstitutionId, string? ErrorMessage);
public record InstitutionUpdate(string? Name = null, string? SwiftCode = null, string? Status = null);

// Cross-Border Types
public record CrossBorderRequest(string SourceNationId, string DestinationNationId, decimal Amount, string Currency, string Purpose, Dictionary<string, object>? AdditionalData = null);
public record CrossBorderResult(bool Success, string? TransferId, string Status, decimal? Fee, string? ErrorMessage);
public record CrossBorderStatus(string TransferId, string Status, string SourceNation, string DestinationNation, decimal Amount, string Currency, DateTime InitiatedAt, DateTime? CompletedAt);
public record CrossBorderAgreement(string AgreementId, string PartnerNationId, string AgreementType, DateTime EffectiveDate, DateTime? ExpirationDate, IEnumerable<string> CoveredServices);
public record CrossBorderValidationRequest(string SourceNationId, string DestinationNationId, decimal Amount, string Currency, string Purpose);

// Tax Types
public record TaxInfo(string TaxType, string Name, decimal Rate, string Description, IEnumerable<string> ApplicableTo, DateTime EffectiveDate);
public record TaxCalculationRequest(string NationId, string TaxType, decimal Amount, string TransactionType, Dictionary<string, object>? Context = null);
public record TaxCalculation(string TaxType, decimal GrossAmount, decimal TaxAmount, decimal NetAmount, decimal EffectiveRate, IEnumerable<TaxBreakdown> Breakdown);
public record TaxBreakdown(string Component, decimal Rate, decimal Amount);
public record ReportingRequirements(string NationId, IEnumerable<ReportingRequirement> Requirements);
public record ReportingRequirement(string ReportType, string Frequency, DateTime NextDueDate, IEnumerable<string> RequiredFields);

// Sanctions Types
public record SanctionsInfo(string NationId, bool HasSanctions, IEnumerable<Sanction> ActiveSanctions, DateTime LastUpdated);
public record Sanction(string SanctionId, string Type, string IssuingBody, string Description, DateTime EffectiveDate, DateTime? ExpirationDate);
public record SanctionsCheckRequest(string EntityType, string EntityId, string? NationId = null);
public record SanctionsCheck(bool IsSanctioned, IEnumerable<SanctionMatch> Matches, DateTime CheckedAt);
public record SanctionMatch(string SanctionId, string MatchType, double ConfidenceScore);
public record Restriction(string RestrictionId, string Type, string Description, IEnumerable<string> AffectedServices, DateTime EffectiveDate);

// Identity Types
public record KYCStandards(string NationId, int MinimumKYCLevel, IEnumerable<string> RequiredDocuments, IEnumerable<string> AcceptedIdTypes, Dictionary<string, object> AdditionalRequirements);
public record IdentityVerificationRequest(string DocumentType, string DocumentNumber, string FullName, DateTime DateOfBirth, Dictionary<string, object>? AdditionalData = null);
public record IdentityVerificationResult(bool IsVerified, double ConfidenceScore, IEnumerable<string> VerificationSteps, string? FailureReason);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int RegisteredNations, int ActiveAgreements);

public record ServiceRequest(string Operation, Dictionary<string, object> Parameters);
public record ServiceResult(bool Success, string Message, Dictionary<string, object> Data);
