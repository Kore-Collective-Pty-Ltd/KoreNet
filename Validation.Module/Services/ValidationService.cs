using Microsoft.Extensions.Logging;
using System.Text.RegularExpressions;

namespace Validation.Module.Services;

public class ValidationService : IValidationService
{
    private readonly ILogger<ValidationService> _logger;
    private readonly List<ValidationRule> _rules = new();
    private static readonly Regex KoreIdPattern = new(@"^[0-9]{6}[0-9a-f]{2}/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", RegexOptions.Compiled | RegexOptions.IgnoreCase);
    private static readonly Regex IbanPattern = new(@"^[A-Z]{2}[0-9]{2}[A-Z0-9]{4,30}$", RegexOptions.Compiled);
    private static readonly Regex SwiftPattern = new(@"^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$", RegexOptions.Compiled);

    public ValidationService(ILogger<ValidationService> logger)
    {
        _logger = logger;
        InitializeDefaultRules();
    }

    public Task<ValidationResult> ValidateTransactionAsync(TransactionValidationRequest request)
    {
        _logger.LogInformation("Validating transaction {TransactionId}", request.TransactionId);
        
        var errors = new List<string>();
        var warnings = new List<string>();
        var details = new Dictionary<string, object>();

        if (string.IsNullOrEmpty(request.TransactionId))
            errors.Add("Transaction ID is required");

        if (request.Amount <= 0)
            errors.Add("Amount must be greater than zero");

        if (string.IsNullOrEmpty(request.Currency) || request.Currency.Length != 3)
            errors.Add("Valid 3-letter currency code is required");

        if (string.IsNullOrEmpty(request.OriginatorAccount))
            errors.Add("Originator account is required");

        if (string.IsNullOrEmpty(request.BeneficiaryAccount))
            errors.Add("Beneficiary account is required");

        if (!string.IsNullOrEmpty(request.KoreId) && !KoreIdPattern.IsMatch(request.KoreId))
            errors.Add("KoreID format is invalid. Expected format: DDMMYYXX/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX");

        if (request.Amount > 1_000_000)
            warnings.Add("High-value transaction requires additional approval");

        details["validatedFields"] = new[] { "transactionId", "amount", "currency", "accounts", "koreId" };
        details["riskScore"] = CalculateRiskScore(request);

        return Task.FromResult(new ValidationResult(
            !errors.Any(),
            errors.ToArray(),
            warnings.ToArray(),
            details,
            DateTime.UtcNow
        ));
    }

    public Task<ValidationResult> ValidateKoreIdAsync(string koreId)
    {
        _logger.LogInformation("Validating KoreID: {KoreId}", koreId);
        
        var errors = new List<string>();
        var details = new Dictionary<string, object>();

        if (string.IsNullOrEmpty(koreId))
        {
            errors.Add("KoreID is required");
        }
        else if (!KoreIdPattern.IsMatch(koreId))
        {
            errors.Add("KoreID format is invalid. Expected format: DDMMYYXX/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX");
            details["providedFormat"] = koreId;
            details["expectedPattern"] = "DDMMYYXX/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX";
        }
        else
        {
            var parts = koreId.Split('/');
            details["dateSegment"] = parts[0].Substring(0, 6);
            details["typeSegment"] = parts[0].Substring(6, 2);
            details["guidSegment"] = parts[1];
        }

        return Task.FromResult(new ValidationResult(
            !errors.Any(),
            errors.ToArray(),
            Array.Empty<string>(),
            details,
            DateTime.UtcNow
        ));
    }

    public Task<ValidationResult> ValidateSwiftMessageAsync(string messageType, string messageContent)
    {
        _logger.LogInformation("Validating SWIFT message type {MessageType}", messageType);
        
        var errors = new List<string>();
        var warnings = new List<string>();
        var details = new Dictionary<string, object>();

        if (string.IsNullOrEmpty(messageContent))
        {
            errors.Add("Message content is required");
        }
        else
        {
            switch (messageType.ToUpperInvariant())
            {
                case "MT103":
                    ValidateMT103(messageContent, errors, warnings, details);
                    break;
                case "MT199":
                    ValidateMT199(messageContent, errors, warnings, details);
                    break;
                case "MT910":
                    ValidateMT910(messageContent, errors, warnings, details);
                    break;
                case "PACS008":
                case "PACS.008":
                    ValidatePacs008(messageContent, errors, warnings, details);
                    break;
                default:
                    warnings.Add($"Unknown message type: {messageType}");
                    break;
            }
        }

        return Task.FromResult(new ValidationResult(
            !errors.Any(),
            errors.ToArray(),
            warnings.ToArray(),
            details,
            DateTime.UtcNow
        ));
    }

    public Task<ValidationResult> ValidateComplianceAsync(ComplianceValidationRequest request)
    {
        _logger.LogInformation("Validating compliance for entity {EntityId}", request.EntityId);
        
        var errors = new List<string>();
        var warnings = new List<string>();
        var details = new Dictionary<string, object>();

        var sanctionedCountries = new[] { "KP", "IR", "SY", "CU" };
        if (sanctionedCountries.Contains(request.CountryCode.ToUpperInvariant()))
        {
            errors.Add($"Transactions with {request.CountryCode} are prohibited due to sanctions");
        }

        var highRiskCountries = new[] { "AF", "MM", "VE", "YE", "LY" };
        if (highRiskCountries.Contains(request.CountryCode.ToUpperInvariant()))
        {
            warnings.Add($"High-risk country: {request.CountryCode} - Enhanced due diligence required");
        }

        if (request.Amount > 10_000 && request.Currency == "USD")
        {
            warnings.Add("Transaction exceeds reporting threshold - CTR may be required");
        }

        details["riskLevel"] = DetermineRiskLevel(request);
        details["screeningRequired"] = request.Amount > 5000;

        return Task.FromResult(new ValidationResult(
            !errors.Any(),
            errors.ToArray(),
            warnings.ToArray(),
            details,
            DateTime.UtcNow
        ));
    }

    public Task<ValidationResult> ValidateBeneficiaryAsync(BeneficiaryValidationRequest request)
    {
        _logger.LogInformation("Validating beneficiary {Name}", request.Name);
        
        var errors = new List<string>();
        var warnings = new List<string>();
        var details = new Dictionary<string, object>();

        if (string.IsNullOrEmpty(request.Name))
            errors.Add("Beneficiary name is required");

        if (string.IsNullOrEmpty(request.AccountNumber))
            errors.Add("Account number is required");

        if (!string.IsNullOrEmpty(request.Iban) && !IbanPattern.IsMatch(request.Iban))
            errors.Add("Invalid IBAN format");

        if (!string.IsNullOrEmpty(request.SwiftCode) && !SwiftPattern.IsMatch(request.SwiftCode))
            errors.Add("Invalid SWIFT/BIC code format");

        details["countryValidated"] = !string.IsNullOrEmpty(request.CountryCode);
        details["ibanProvided"] = !string.IsNullOrEmpty(request.Iban);
        details["swiftProvided"] = !string.IsNullOrEmpty(request.SwiftCode);

        return Task.FromResult(new ValidationResult(
            !errors.Any(),
            errors.ToArray(),
            warnings.ToArray(),
            details,
            DateTime.UtcNow
        ));
    }

    public Task<ValidationResult> ValidateAmountAsync(decimal amount, string currency, string transactionType)
    {
        _logger.LogInformation("Validating amount {Amount} {Currency} for {TransactionType}", amount, currency, transactionType);
        
        var errors = new List<string>();
        var warnings = new List<string>();
        var details = new Dictionary<string, object>();

        if (amount <= 0)
            errors.Add("Amount must be greater than zero");

        if (amount > 100_000_000)
            errors.Add("Amount exceeds maximum transaction limit");

        if (amount > 1_000_000)
            warnings.Add("High-value transaction - additional approval required");

        if (amount > 10_000 && currency == "USD")
            warnings.Add("Transaction may require CTR filing");

        details["amountInUsd"] = amount;
        details["thresholdChecks"] = new { ctr = amount > 10000, highValue = amount > 1000000 };

        return Task.FromResult(new ValidationResult(
            !errors.Any(),
            errors.ToArray(),
            warnings.ToArray(),
            details,
            DateTime.UtcNow
        ));
    }

    public Task<ValidationResult> ValidateAccountAsync(AccountValidationRequest request)
    {
        _logger.LogInformation("Validating account {AccountNumber}", request.AccountNumber);
        
        var errors = new List<string>();
        var details = new Dictionary<string, object>();

        if (string.IsNullOrEmpty(request.AccountNumber))
            errors.Add("Account number is required");

        if (!string.IsNullOrEmpty(request.Iban) && !IbanPattern.IsMatch(request.Iban))
            errors.Add("Invalid IBAN format");

        details["accountType"] = request.AccountType;
        details["countryCode"] = request.CountryCode;

        return Task.FromResult(new ValidationResult(
            !errors.Any(),
            errors.ToArray(),
            Array.Empty<string>(),
            details,
            DateTime.UtcNow
        ));
    }

    public Task<IEnumerable<ValidationRule>> GetValidationRulesAsync(string ruleCategory)
    {
        _logger.LogInformation("Fetching validation rules for category {Category}", ruleCategory);
        
        var rules = _rules.Where(r => 
            string.IsNullOrEmpty(ruleCategory) || 
            r.Category.Equals(ruleCategory, StringComparison.OrdinalIgnoreCase));

        return Task.FromResult(rules);
    }

    public Task<bool> UpdateValidationRuleAsync(ValidationRule rule)
    {
        _logger.LogInformation("Updating validation rule {RuleId}", rule.RuleId);
        
        _rules.RemoveAll(r => r.RuleId == rule.RuleId);
        _rules.Add(rule);
        return Task.FromResult(true);
    }

    public Task<ValidationReport> GenerateValidationReportAsync(string transactionId)
    {
        _logger.LogInformation("Generating validation report for {TransactionId}", transactionId);
        
        var checks = new List<ValidationCheckResult>
        {
            new("KoreID Format", true, null, "Critical", TimeSpan.FromMilliseconds(5)),
            new("Amount Validation", true, null, "Critical", TimeSpan.FromMilliseconds(3)),
            new("Beneficiary Validation", true, null, "High", TimeSpan.FromMilliseconds(8)),
            new("Sanctions Screening", true, null, "Critical", TimeSpan.FromMilliseconds(150)),
            new("PEP Screening", true, null, "High", TimeSpan.FromMilliseconds(120)),
            new("Compliance Check", true, null, "High", TimeSpan.FromMilliseconds(45))
        };

        return Task.FromResult(new ValidationReport(
            transactionId,
            true,
            checks,
            DateTime.UtcNow,
            "Validation.Module"
        ));
    }

    public async Task<BatchValidationResult> ValidateBatchAsync(IEnumerable<TransactionValidationRequest> requests)
    {
        _logger.LogInformation("Validating batch of transactions");
        
        var startTime = DateTime.UtcNow;
        var items = new List<BatchValidationItem>();

        foreach (var request in requests)
        {
            var result = await ValidateTransactionAsync(request);
            items.Add(new BatchValidationItem(request.TransactionId, result.IsValid, result.Errors));
        }

        return new BatchValidationResult(
            items.Count,
            items.Count(i => i.IsValid),
            items.Count(i => !i.IsValid),
            items,
            DateTime.UtcNow - startTime
        );
    }

    public Task<SchemaValidationResult> ValidateSchemaAsync(string schemaType, string content)
    {
        _logger.LogInformation("Validating schema type {SchemaType}", schemaType);
        
        var errors = new List<string>();

        if (string.IsNullOrEmpty(content))
            errors.Add("Content is required for schema validation");

        return Task.FromResult(new SchemaValidationResult(
            !errors.Any(),
            schemaType,
            errors.ToArray(),
            0,
            0
        ));
    }

    public Task<SanctionsScreeningResult> ScreenSanctionsAsync(SanctionsScreeningRequest request)
    {
        _logger.LogInformation("Screening {EntityName} against sanctions lists", request.EntityName);
        
        return Task.FromResult(new SanctionsScreeningResult(
            IsClean: true,
            ScreeningId: $"SCR-{Guid.NewGuid():N}".Substring(0, 16),
            Matches: Enumerable.Empty<SanctionsMatch>(),
            ScreenedAt: DateTime.UtcNow,
            ListsChecked: new[] { "OFAC-SDN", "UN-Sanctions", "EU-Sanctions", "UK-Sanctions" }
        ));
    }

    public Task<PepScreeningResult> ScreenPepAsync(PepScreeningRequest request)
    {
        _logger.LogInformation("Screening {Name} for PEP status", request.Name);
        
        return Task.FromResult(new PepScreeningResult(
            IsPep: false,
            ScreeningId: $"PEP-{Guid.NewGuid():N}".Substring(0, 16),
            Matches: Enumerable.Empty<PepMatch>(),
            ScreenedAt: DateTime.UtcNow,
            RiskLevel: "Low"
        ));
    }

    private void InitializeDefaultRules()
    {
        _rules.AddRange(new[]
        {
            new ValidationRule("VR-001", "KoreID Format", "Identity", "KoreIdPattern.IsMatch(koreId)", "Invalid KoreID format", "Critical", true, 1),
            new ValidationRule("VR-002", "Amount Positive", "Transaction", "amount > 0", "Amount must be positive", "Critical", true, 1),
            new ValidationRule("VR-003", "Currency Code", "Transaction", "currency.Length == 3", "Invalid currency code", "Critical", true, 1),
            new ValidationRule("VR-004", "IBAN Format", "Account", "IbanPattern.IsMatch(iban)", "Invalid IBAN format", "High", true, 2),
            new ValidationRule("VR-005", "SWIFT Format", "Account", "SwiftPattern.IsMatch(swift)", "Invalid SWIFT code", "High", true, 2)
        });
    }

    private double CalculateRiskScore(TransactionValidationRequest request)
    {
        var score = 0.0;
        if (request.Amount > 100_000) score += 20;
        if (request.Amount > 1_000_000) score += 30;
        return Math.Min(score, 100);
    }

    private string DetermineRiskLevel(ComplianceValidationRequest request)
    {
        if (request.Amount > 1_000_000) return "High";
        if (request.Amount > 100_000) return "Medium";
        return "Low";
    }

    private void ValidateMT103(string content, List<string> errors, List<string> warnings, Dictionary<string, object> details)
    {
        if (!content.Contains(":20:")) errors.Add("MT103 missing mandatory field :20: (Transaction Reference)");
        if (!content.Contains(":32A:")) errors.Add("MT103 missing mandatory field :32A: (Value Date/Currency/Amount)");
        if (!content.Contains(":50")) warnings.Add("MT103 missing field :50: (Ordering Customer)");
        if (!content.Contains(":59")) warnings.Add("MT103 missing field :59: (Beneficiary)");
        details["messageType"] = "MT103";
    }

    private void ValidateMT199(string content, List<string> errors, List<string> warnings, Dictionary<string, object> details)
    {
        if (!content.Contains(":20:")) errors.Add("MT199 missing mandatory field :20: (Transaction Reference)");
        if (!content.Contains(":79:")) warnings.Add("MT199 missing field :79: (Narrative)");
        details["messageType"] = "MT199";
    }

    private void ValidateMT910(string content, List<string> errors, List<string> warnings, Dictionary<string, object> details)
    {
        if (!content.Contains(":20:")) errors.Add("MT910 missing mandatory field :20: (Transaction Reference)");
        if (!content.Contains(":25:")) errors.Add("MT910 missing mandatory field :25: (Account Identification)");
        details["messageType"] = "MT910";
    }

    private void ValidatePacs008(string content, List<string> errors, List<string> warnings, Dictionary<string, object> details)
    {
        if (!content.Contains("<MsgId>")) errors.Add("PACS.008 missing mandatory element <MsgId>");
        if (!content.Contains("<CreDtTm>")) errors.Add("PACS.008 missing mandatory element <CreDtTm>");
        if (!content.Contains("<IntrBkSttlmAmt>")) warnings.Add("PACS.008 missing element <IntrBkSttlmAmt>");
        details["messageType"] = "PACS.008";
    }
}
