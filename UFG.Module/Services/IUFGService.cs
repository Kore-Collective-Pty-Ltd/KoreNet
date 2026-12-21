namespace UFG.Module.Services;

public interface IUFGService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Universal Financial Gateway Operations
    Task<GatewayResult> ProcessTransactionAsync(GatewayTransactionRequest request);
    Task<GatewayStatus> GetTransactionStatusAsync(string transactionId);
    Task<IEnumerable<GatewayTransaction>> GetTransactionHistoryAsync(TransactionQueryRequest query);
    
    // Payment Rail Management
    Task<IEnumerable<PaymentRail>> GetAvailableRailsAsync(RailQueryRequest query);
    Task<PaymentRail> GetRailAsync(string railId);
    Task<RailStatus> GetRailStatusAsync(string railId);
    Task<RailSelection> SelectOptimalRailAsync(RailSelectionRequest request);
    
    // Multi-Currency Operations
    Task<CurrencyConversion> ConvertCurrencyAsync(ConversionRequest request);
    Task<ExchangeRate> GetExchangeRateAsync(string fromCurrency, string toCurrency);
    Task<IEnumerable<ExchangeRate>> GetExchangeRatesAsync(string baseCurrency);
    Task<FXQuote> GetFXQuoteAsync(FXQuoteRequest request);
    Task<FXExecutionResult> ExecuteFXTradeAsync(FXExecutionRequest request);
    
    // Cross-Border Payments
    Task<CrossBorderResult> InitiateCrossBorderPaymentAsync(CrossBorderPaymentRequest request);
    Task<CrossBorderStatus> GetCrossBorderStatusAsync(string paymentId);
    Task<IEnumerable<CorrespondentBank>> GetCorrespondentBanksAsync(string currency, string country);
    Task<RoutingInfo> GetPaymentRoutingAsync(RoutingRequest request);
    
    // Settlement Operations
    Task<SettlementResult> InitiateSettlementAsync(SettlementRequest request);
    Task<SettlementStatus> GetSettlementStatusAsync(string settlementId);
    Task<IEnumerable<SettlementWindow>> GetSettlementWindowsAsync(string railId);
    Task<NetSettlementResult> CalculateNetSettlementAsync(NetSettlementRequest request);
    
    // Compliance & Screening
    Task<ScreeningResult> ScreenTransactionAsync(ScreeningRequest request);
    Task<ComplianceCheck> CheckComplianceAsync(ComplianceCheckRequest request);
    Task<IEnumerable<ComplianceRule>> GetComplianceRulesAsync(string jurisdiction);
    
    // Fee Management
    Task<FeeCalculation> CalculateFeesAsync(FeeCalculationRequest request);
    Task<IEnumerable<FeeSchedule>> GetFeeSchedulesAsync(string railId);
    Task<FeeBreakdown> GetFeeBreakdownAsync(string transactionId);
    
    // Reporting & Analytics
    Task<GatewayReport> GenerateReportAsync(ReportRequest request);
    Task<GatewayMetrics> GetMetricsAsync(MetricsRequest request);
    Task<IEnumerable<GatewayAlert>> GetAlertsAsync(AlertQueryRequest query);
}

// Gateway Types
public record GatewayTransactionRequest(string SourceAccount, string DestinationAccount, decimal Amount, string Currency, string PaymentType, string? PreferredRail = null, Dictionary<string, object>? Metadata = null);
public record GatewayResult(bool Success, string? TransactionId, string? RailUsed, decimal? Fee, string Status, DateTime? EstimatedCompletion, string? ErrorMessage);
public record GatewayStatus(string TransactionId, string Status, string Rail, decimal Amount, string Currency, decimal Fee, DateTime InitiatedAt, DateTime? CompletedAt, IEnumerable<StatusUpdate> Updates);
public record StatusUpdate(DateTime Timestamp, string Status, string Description);
public record GatewayTransaction(string TransactionId, string SourceAccount, string DestinationAccount, decimal Amount, string Currency, string Rail, string Status, DateTime Timestamp);
public record TransactionQueryRequest(string? SourceAccount = null, string? DestinationAccount = null, string? Currency = null, string? Rail = null, DateTime? From = null, DateTime? To = null, int Limit = 50);

// Payment Rail Types
public record PaymentRail(string RailId, string Name, string Type, IEnumerable<string> SupportedCurrencies, IEnumerable<string> SupportedCountries, decimal MinAmount, decimal MaxAmount, TimeSpan TypicalSettlementTime, bool IsActive);
public record RailQueryRequest(string? Currency = null, string? Country = null, string? Type = null, decimal? Amount = null);
public record RailStatus(string RailId, bool IsOperational, string? MaintenanceMessage, DateTime? NextMaintenanceWindow, double CurrentLatencyMs);
public record RailSelectionRequest(string SourceCountry, string DestinationCountry, string Currency, decimal Amount, string Priority = "balanced");
public record RailSelection(string RecommendedRailId, string Reason, decimal EstimatedFee, TimeSpan EstimatedTime, IEnumerable<RailAlternative> Alternatives);
public record RailAlternative(string RailId, decimal Fee, TimeSpan Time, string TradeOff);

// Currency Types
public record ConversionRequest(string FromCurrency, string ToCurrency, decimal Amount, string? RateType = "spot");
public record CurrencyConversion(string FromCurrency, string ToCurrency, decimal FromAmount, decimal ToAmount, decimal Rate, decimal Fee, DateTime Timestamp);
public record ExchangeRate(string FromCurrency, string ToCurrency, decimal Bid, decimal Ask, decimal Mid, DateTime Timestamp, string Source);
public record FXQuoteRequest(string FromCurrency, string ToCurrency, decimal Amount, string Side, int ValiditySeconds = 30);
public record FXQuote(string QuoteId, string FromCurrency, string ToCurrency, decimal Amount, decimal Rate, decimal Fee, DateTime ExpiresAt);
public record FXExecutionRequest(string QuoteId, string AccountId);
public record FXExecutionResult(bool Success, string? TradeId, decimal ExecutedRate, decimal FromAmount, decimal ToAmount, string? ErrorMessage);

// Cross-Border Types
public record CrossBorderPaymentRequest(string SourceAccount, string SourceCountry, string DestinationAccount, string DestinationCountry, decimal Amount, string Currency, string Purpose, string BeneficiaryName, Dictionary<string, object>? AdditionalInfo = null);
public record CrossBorderResult(bool Success, string? PaymentId, string? UETR, decimal? Fee, string Status, DateTime? EstimatedArrival, string? ErrorMessage);
public record CrossBorderStatus(string PaymentId, string UETR, string Status, decimal Amount, string Currency, string SourceCountry, string DestinationCountry, IEnumerable<PaymentLeg> Legs, DateTime InitiatedAt, DateTime? CompletedAt);
public record PaymentLeg(string LegId, string FromBank, string ToBank, string Status, DateTime? CompletedAt);
public record CorrespondentBank(string BankId, string Name, string SwiftCode, string Country, IEnumerable<string> SupportedCurrencies);
public record RoutingRequest(string SourceCountry, string DestinationCountry, string Currency, decimal Amount);
public record RoutingInfo(IEnumerable<RoutingHop> Route, decimal TotalFee, TimeSpan EstimatedTime);
public record RoutingHop(string BankName, string SwiftCode, string Country, decimal Fee, TimeSpan Time);

// Settlement Types
public record SettlementRequest(IEnumerable<string> TransactionIds, string SettlementType = "gross");
public record SettlementResult(bool Success, string? SettlementId, decimal TotalAmount, int TransactionCount, DateTime? SettlementTime, string? ErrorMessage);
public record SettlementStatus(string SettlementId, string Status, decimal TotalAmount, int TransactionCount, DateTime InitiatedAt, DateTime? CompletedAt);
public record SettlementWindow(string WindowId, string RailId, DateTime OpenTime, DateTime CloseTime, string Status);
public record NetSettlementRequest(IEnumerable<string> TransactionIds, string Currency);
public record NetSettlementResult(decimal GrossCredits, decimal GrossDebits, decimal NetAmount, int TransactionCount);

// Compliance Types
public record ScreeningRequest(string TransactionId, string SourceAccount, string DestinationAccount, decimal Amount, string Currency);
public record ScreeningResult(bool Passed, IEnumerable<ScreeningAlert> Alerts, DateTime ScreenedAt);
public record ScreeningAlert(string AlertType, string Severity, string Description, string? RecommendedAction);
public record ComplianceCheckRequest(string TransactionId, string Jurisdiction, IEnumerable<string>? SpecificChecks = null);
public record ComplianceCheck(bool IsCompliant, IEnumerable<ComplianceIssue> Issues, DateTime CheckedAt);
public record ComplianceIssue(string CheckType, string Description, string Severity);
public record ComplianceRule(string RuleId, string Name, string Jurisdiction, string Description, bool IsMandatory);

// Fee Types
public record FeeCalculationRequest(string RailId, decimal Amount, string Currency, string TransactionType);
public record FeeCalculation(decimal TotalFee, IEnumerable<FeeComponent> Components, string Currency);
public record FeeComponent(string Name, decimal Amount, string Type);
public record FeeSchedule(string ScheduleId, string RailId, string TransactionType, decimal FixedFee, decimal PercentageFee, decimal MinFee, decimal MaxFee);
public record FeeBreakdown(string TransactionId, decimal TotalFee, IEnumerable<FeeComponent> Components);

// Reporting Types
public record ReportRequest(string ReportType, DateTime From, DateTime To, string? RailId = null, string? Currency = null, string Format = "pdf");
public record GatewayReport(string ReportId, byte[] Content, string Format, DateTime GeneratedAt);
public record MetricsRequest(DateTime From, DateTime To, string? RailId = null, string Granularity = "hourly");
public record GatewayMetrics(long TotalTransactions, decimal TotalVolume, double AvgLatencyMs, double SuccessRate, IEnumerable<RailMetrics> ByRail);
public record RailMetrics(string RailId, long Transactions, decimal Volume, double AvgLatencyMs, double SuccessRate);
public record AlertQueryRequest(string? Severity = null, string? Type = null, bool? Acknowledged = null, int Limit = 50);
public record GatewayAlert(string AlertId, string Type, string Severity, string Message, DateTime CreatedAt, bool IsAcknowledged);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int ActiveRails, long TransactionsToday);
public record ServiceRequest(string Operation, Dictionary<string, object> Parameters);
public record ServiceResult(bool Success, string Message, Dictionary<string, object> Data);
