namespace Treasury.Module.Services;

/// <summary>
/// Sovereign treasury bond lifecycle management.
/// Covers issuance, trading, coupon, maturity, and regulatory reporting
/// for all KoreNet treasury instruments including green bonds and sovereign debt.
/// </summary>
public interface ITreasuryBondService
{
    // Bond Issuance
    Task<TreasuryBondResultDto> IssueSovereignBondAsync(IssueSovereignBondRequestDto request, CancellationToken cancellationToken = default);
    Task<TreasuryBondResultDto> IssueGreenBondAsync(IssueGreenBondRequestDto request, CancellationToken cancellationToken = default);
    Task<TreasuryBondResultDto> IssueBullionBackedBondAsync(IssueBullionBondRequestDto request, CancellationToken cancellationToken = default);
    Task<TreasuryBondResultDto> IssueSustainabilityBondAsync(IssueSustainabilityBondRequestDto request, CancellationToken cancellationToken = default);

    // Bond Lifecycle
    Task<TreasuryBondResultDto> ProcessCouponPaymentAsync(string bondId, DateTime paymentDate, CancellationToken cancellationToken = default);
    Task<TreasuryBondResultDto> ProcessMaturityAsync(string bondId, CancellationToken cancellationToken = default);
    Task<TreasuryBondResultDto> BuybackBondAsync(string bondId, decimal amount, string authorizedBy, CancellationToken cancellationToken = default);
    Task<TreasuryBondResultDto> CallBondAsync(string bondId, string callReason, string[] authorizedSigners, CancellationToken cancellationToken = default);

    // Bond Portfolio
    Task<BondPortfolioDto> GetBondPortfolioAsync(string treasuryId, string? bondType = null, CancellationToken cancellationToken = default);
    Task<BondDetailsDto> GetBondDetailsAsync(string bondId, CancellationToken cancellationToken = default);
    Task<BondValuationDto> GetBondValuationAsync(string bondId, DateTime? valuationDate = null, CancellationToken cancellationToken = default);

    // Yield & Analytics
    Task<BondYieldAnalyticsDto> CalculateYieldToMaturityAsync(string bondId, decimal marketPrice, CancellationToken cancellationToken = default);
    Task<BondYieldAnalyticsDto> CalculateDurationAsync(string bondId, CancellationToken cancellationToken = default);
    Task<BondRiskDto> AssessPortfolioRiskAsync(string treasuryId, CancellationToken cancellationToken = default);

    // Regulatory
    Task<BondRegulatoryReportDto> GenerateSarb5Report(string treasuryId, DateTime reportDate, CancellationToken cancellationToken = default);
    Task<BondRegulatoryReportDto> GenerateBisReport(string treasuryId, DateTime reportDate, CancellationToken cancellationToken = default);
}

/// <summary>
/// Bond issuance validator — enforces SARB, BIS, IOSCO, and KoreNet rules
/// before any bond can be issued. Fail explicitly — never round or auto-correct.
/// </summary>
public interface IBondIssuanceValidatorService
{
    Task<BondValidationResultDto> ValidateSovereignBondAsync(IssueSovereignBondRequestDto request, CancellationToken cancellationToken = default);
    Task<BondValidationResultDto> ValidateGreenBondAsync(IssueGreenBondRequestDto request, CancellationToken cancellationToken = default);
    Task<BondValidationResultDto> ValidateBullionBackingAsync(string bullionVaultId, decimal requiredCoverage, CancellationToken cancellationToken = default);
    Task<BondValidationResultDto> ValidateIsinAsync(string isin, CancellationToken cancellationToken = default);
    Task<BondValidationResultDto> ValidateIssuanceLimitsAsync(string issuerId, decimal proposedAmount, string currency, CancellationToken cancellationToken = default);
    Task<RegulatoryApprovalDto> RequestRegulatoryApprovalAsync(string bondType, string issuerId, decimal amount, string currency, CancellationToken cancellationToken = default);
}

/// <summary>
/// Treasury reserve management — maintains strategic reserve ratios
/// and sovereign fund allocation policy.
/// </summary>
public interface ITreasuryReserveService
{
    Task<TreasuryReserveBalanceDto> GetReserveBalanceAsync(string treasuryId, CancellationToken cancellationToken = default);
    Task<ReserveAllocationResultDto> AllocateToStrategicReserveAsync(string treasuryId, decimal amount, string currency, string purpose, string[] authorizedSigners, CancellationToken cancellationToken = default);
    Task<ReserveAllocationResultDto> WithdrawFromReserveAsync(string treasuryId, decimal amount, string currency, string purpose, string[] authorizedSigners, CancellationToken cancellationToken = default);
    Task<ReserveRebalanceResultDto> RebalanceReservesAsync(string treasuryId, Dictionary<string, decimal> targetAllocation, string[] authorizedSigners, CancellationToken cancellationToken = default);
    Task<TreasuryReserveReportDto> GenerateMonthlyReserveReportAsync(string treasuryId, int year, int month, CancellationToken cancellationToken = default);
}

// ── DTOs ──────────────────────────────────────────────────────────────────────

public record IssueSovereignBondRequestDto(string TreasuryId, string IssuingAuthorityId, decimal FaceValue, string Currency,
    decimal CouponRate, string CouponFrequency, DateTime IssueDate, DateTime MaturityDate, string? Isin,
    int? CreditRating, string[] AuthorizedSigners, string CorrelationId);

public record IssueGreenBondRequestDto(string TreasuryId, string IssuerId, decimal FaceValue, string Currency,
    decimal CouponRate, DateTime MaturityDate, string GreenFrameworkRef, string[] GreenProjectIds,
    string VerifierKoreId, string[] AuthorizedSigners, string CorrelationId);

public record IssueBullionBondRequestDto(string TreasuryId, string IssuerId, decimal FaceValue, string Currency,
    decimal CouponRate, DateTime MaturityDate, string BullionVaultId, decimal BullionCoveragePercent,
    string BullionType, string[] AuthorizedSigners, string CorrelationId);

public record IssueSustainabilityBondRequestDto(string TreasuryId, string IssuerId, decimal FaceValue, string Currency,
    decimal CouponRate, DateTime MaturityDate, string SustainabilityFrameworkRef, string[] KpiTargets,
    string[] AuthorizedSigners, string CorrelationId);

public record TreasuryBondResultDto(bool Success, string BondId, string? Isin, string Status, string Message, decimal FaceValue, string Currency, DateTime ProcessedAt, Dictionary<string, object> Details);
public record BondPortfolioDto(string TreasuryId, BondSummaryDto[] Bonds, decimal TotalFaceValue, decimal TotalMarketValue, string Currency, DateTime AsOf);
public record BondSummaryDto(string BondId, string BondType, string? Isin, decimal FaceValue, decimal CouponRate, DateTime MaturityDate, string Status);
public record BondDetailsDto(string BondId, string BondType, string? Isin, decimal FaceValue, string Currency, decimal CouponRate, string CouponFrequency, DateTime IssueDate, DateTime MaturityDate, string Status, string IssuerId, Dictionary<string, object> Metadata);
public record BondValuationDto(string BondId, decimal MarketValue, decimal AccruedInterest, decimal DirtyPrice, decimal CleanPrice, DateTime ValuationDate);
public record BondYieldAnalyticsDto(string BondId, decimal YieldToMaturity, decimal ModifiedDuration, decimal Convexity, decimal Dv01, DateTime CalculatedAt);
public record BondRiskDto(string TreasuryId, decimal PortfolioDuration, decimal InterestRateVar95, decimal CreditVar95, decimal LiquidityRisk, DateTime AssessedAt);
public record BondRegulatoryReportDto(string TreasuryId, string ReportType, DateTime ReportDate, Dictionary<string, object> ReportData, string SubmittedTo, string ReferenceId);
public record BondValidationResultDto(bool IsValid, string BondType, string[] PassedChecks, string[] FailedChecks, string[] Warnings, string? ValidationId);
public record RegulatoryApprovalDto(bool Approved, string ApprovalId, string RegulatoryBody, string Status, string? RejectionReason, DateTime ProcessedAt);
public record TreasuryReserveBalanceDto(string TreasuryId, decimal TotalReserves, decimal StrategicReserves, decimal OperationalReserves, string Currency, decimal ReserveAdequacyRatio, DateTime AsOf);
public record ReserveAllocationResultDto(bool Success, string AllocationId, decimal Amount, string Currency, string Purpose, DateTime ProcessedAt);
public record ReserveRebalanceResultDto(bool Success, string RebalanceId, Dictionary<string, decimal> PreviousAllocation, Dictionary<string, decimal> NewAllocation, DateTime ExecutedAt);
public record TreasuryReserveReportDto(string TreasuryId, int Year, int Month, decimal OpeningReserves, decimal ClosingReserves, decimal NetChange, Dictionary<string, decimal> AllocationBreakdown);
