namespace Validation.Module.Services;

public interface IValidationService
{
    Task<ValidationResult> ValidateTransactionAsync(TransactionValidationRequest request);
    Task<ValidationResult> ValidateKoreIdAsync(string koreId);
    Task<ValidationResult> ValidateSwiftMessageAsync(string messageType, string messageContent);
    Task<ValidationResult> ValidateComplianceAsync(ComplianceValidationRequest request);
    Task<ValidationResult> ValidateBeneficiaryAsync(BeneficiaryValidationRequest request);
    Task<ValidationResult> ValidateAmountAsync(decimal amount, string currency, string transactionType);
    Task<ValidationResult> ValidateAccountAsync(AccountValidationRequest request);
    Task<IEnumerable<ValidationRule>> GetValidationRulesAsync(string ruleCategory);
    Task<bool> UpdateValidationRuleAsync(ValidationRule rule);
    Task<ValidationReport> GenerateValidationReportAsync(string transactionId);
    Task<BatchValidationResult> ValidateBatchAsync(IEnumerable<TransactionValidationRequest> requests);
    Task<SchemaValidationResult> ValidateSchemaAsync(string schemaType, string content);
    Task<SanctionsScreeningResult> ScreenSanctionsAsync(SanctionsScreeningRequest request);
    Task<PepScreeningResult> ScreenPepAsync(PepScreeningRequest request);
}

public record TransactionValidationRequest(
    string TransactionId, string KoreId, string TransactionType,
    decimal Amount, string Currency, string OriginatorAccount,
    string BeneficiaryAccount, string OriginatorName, string BeneficiaryName,
    string? SwiftCode, string? Iban, Dictionary<string, string>? Metadata);

public record ValidationResult(
    bool IsValid, string[] Errors, string[] Warnings,
    Dictionary<string, object> Details, DateTime ValidatedAt);

public record ComplianceValidationRequest(
    string EntityId, string EntityType, string CountryCode,
    string TransactionPurpose, decimal Amount, string Currency);

public record BeneficiaryValidationRequest(
    string Name, string AccountNumber, string BankCode,
    string CountryCode, string? Iban, string? SwiftCode);

public record AccountValidationRequest(
    string AccountNumber, string AccountType, string BankCode,
    string CountryCode, string? Iban, string? RoutingNumber);

public record ValidationRule(
    string RuleId, string Name, string Category,
    string Expression, string ErrorMessage, string Severity,
    bool IsEnabled, int Priority);

public record ValidationReport(
    string TransactionId, bool OverallValid,
    IEnumerable<ValidationCheckResult> Checks,
    DateTime GeneratedAt, string GeneratedBy);

public record ValidationCheckResult(
    string CheckName, bool Passed, string? ErrorMessage,
    string Severity, TimeSpan Duration);

public record BatchValidationResult(
    int TotalCount, int ValidCount, int InvalidCount,
    IEnumerable<BatchValidationItem> Items, TimeSpan TotalDuration);

public record BatchValidationItem(
    string TransactionId, bool IsValid, string[] Errors);

public record SchemaValidationResult(
    bool IsValid, string SchemaType, string[] Errors,
    int LineNumber, int ColumnNumber);

public record SanctionsScreeningRequest(
    string EntityName, string EntityType, string CountryCode,
    string? DateOfBirth, string? NationalId, string[]? Aliases);

public record SanctionsScreeningResult(
    bool IsClean, string ScreeningId, IEnumerable<SanctionsMatch> Matches,
    DateTime ScreenedAt, string[] ListsChecked);

public record SanctionsMatch(
    string ListName, string MatchedName, double MatchScore,
    string MatchType, Dictionary<string, string> Details);

public record PepScreeningRequest(
    string Name, string CountryCode, string? Position,
    string? DateOfBirth, bool IncludeRelatives);

public record PepScreeningResult(
    bool IsPep, string ScreeningId, IEnumerable<PepMatch> Matches,
    DateTime ScreenedAt, string RiskLevel);

public record PepMatch(
    string Name, string Position, string Country,
    string RelationType, double MatchScore);
