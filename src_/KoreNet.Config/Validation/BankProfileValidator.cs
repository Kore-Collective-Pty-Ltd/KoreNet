using System.Text.RegularExpressions;
using KoreNet.Shared.Contracts.Models;

namespace KoreNet.Config.Validation;

/// <summary>
/// Validates bank profiles against the schema.
/// </summary>
public class BankProfileValidator
{
    private static readonly Regex BankCodePattern = new(@"^[A-Z0-9_]{2,20}$", RegexOptions.Compiled);
    private static readonly Regex SwiftCodePattern = new(@"^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$", RegexOptions.Compiled);
    private static readonly Regex CountryCodePattern = new(@"^[A-Z]{2}$", RegexOptions.Compiled);
    private static readonly Regex CurrencyCodePattern = new(@"^[A-Z]{3}$", RegexOptions.Compiled);

    /// <summary>
    /// Validates a bank profile and returns validation errors.
    /// </summary>
    public ValidationResult Validate(BankProfile profile)
    {
        var errors = new List<string>();

        if (string.IsNullOrWhiteSpace(profile.BankCode))
        {
            errors.Add("bankCode is required");
        }
        else if (!BankCodePattern.IsMatch(profile.BankCode))
        {
            errors.Add($"bankCode '{profile.BankCode}' does not match pattern ^[A-Z0-9_]{{2,20}}$");
        }

        if (string.IsNullOrWhiteSpace(profile.BankName))
        {
            errors.Add("bankName is required");
        }

        if (string.IsNullOrWhiteSpace(profile.SwiftCode))
        {
            errors.Add("swiftCode is required");
        }
        else if (!SwiftCodePattern.IsMatch(profile.SwiftCode))
        {
            errors.Add($"swiftCode '{profile.SwiftCode}' does not match SWIFT/BIC pattern");
        }

        ValidateJurisdiction(profile.Jurisdiction, errors);
        ValidateLedgerModel(profile.LedgerModel, errors);
        ValidateDebitSource(profile.DebitSource, errors);
        ValidateCreditGLGuidance(profile.CreditGLGuidance, errors);
        ValidateProhibitedRoutes(profile.ProhibitedRoutes, errors);
        ValidatePostingSLA(profile.PostingSLA, errors);
        ValidateSentinelThresholds(profile.SentinelThresholds, errors);
        ValidatePaymentRails(profile.PaymentRails, errors);

        return new ValidationResult
        {
            IsValid = errors.Count == 0,
            Errors = errors
        };
    }

    private void ValidateJurisdiction(JurisdictionConfig jurisdiction, List<string> errors)
    {
        if (string.IsNullOrWhiteSpace(jurisdiction.Country))
        {
            errors.Add("jurisdiction.country is required");
        }
        else if (!CountryCodePattern.IsMatch(jurisdiction.Country))
        {
            errors.Add($"jurisdiction.country '{jurisdiction.Country}' is not a valid ISO 3166-1 alpha-2 code");
        }

        var validRegions = new[] { "EMEA", "APAC", "AMERICAS", "AFRICA" };
        if (!string.IsNullOrEmpty(jurisdiction.Region) && !validRegions.Contains(jurisdiction.Region))
        {
            errors.Add($"jurisdiction.region '{jurisdiction.Region}' must be one of: {string.Join(", ", validRegions)}");
        }
    }

    private void ValidateLedgerModel(LedgerModelConfig ledgerModel, List<string> errors)
    {
        var validTypes = new[] { "NOSTRO_VOSTRO", "CORRESPONDENT", "DIRECT", "HYBRID" };
        if (!string.IsNullOrEmpty(ledgerModel.Type) && !validTypes.Contains(ledgerModel.Type))
        {
            errors.Add($"ledgerModel.type '{ledgerModel.Type}' must be one of: {string.Join(", ", validTypes)}");
        }

        var validStandards = new[] { "IFRS", "GAAP", "LOCAL" };
        if (!string.IsNullOrEmpty(ledgerModel.AccountingStandard) && !validStandards.Contains(ledgerModel.AccountingStandard))
        {
            errors.Add($"ledgerModel.accountingStandard '{ledgerModel.AccountingStandard}' must be one of: {string.Join(", ", validStandards)}");
        }

        if (!string.IsNullOrEmpty(ledgerModel.BaseCurrency) && !CurrencyCodePattern.IsMatch(ledgerModel.BaseCurrency))
        {
            errors.Add($"ledgerModel.baseCurrency '{ledgerModel.BaseCurrency}' is not a valid ISO 4217 currency code");
        }

        foreach (var currency in ledgerModel.SupportedCurrencies)
        {
            if (!CurrencyCodePattern.IsMatch(currency))
            {
                errors.Add($"ledgerModel.supportedCurrencies contains invalid currency code: '{currency}'");
            }
        }

        var validReconciliationModes = new[] { "REAL_TIME", "EOD", "T+1", "T+2" };
        if (!string.IsNullOrEmpty(ledgerModel.ReconciliationMode) && !validReconciliationModes.Contains(ledgerModel.ReconciliationMode))
        {
            errors.Add($"ledgerModel.reconciliationMode '{ledgerModel.ReconciliationMode}' must be one of: {string.Join(", ", validReconciliationModes)}");
        }
    }

    private void ValidateDebitSource(DebitSourceConfig debitSource, List<string> errors)
    {
        var validSources = new[] { "VAULT", "NOSTRO", "TREASURY", "CORRESPONDENT" };
        if (!string.IsNullOrEmpty(debitSource.PrimarySource) && !validSources.Contains(debitSource.PrimarySource))
        {
            errors.Add($"debitSource.primarySource '{debitSource.PrimarySource}' must be one of: {string.Join(", ", validSources)}");
        }

        if (debitSource.MinimumBalance < 0)
        {
            errors.Add("debitSource.minimumBalance cannot be negative");
        }

        if (debitSource.OverdraftLimit < 0)
        {
            errors.Add("debitSource.overdraftLimit cannot be negative");
        }
    }

    private void ValidateCreditGLGuidance(CreditGLGuidanceConfig creditGL, List<string> errors)
    {
        foreach (var rule in creditGL.PostingRules)
        {
            if (string.IsNullOrWhiteSpace(rule.TransactionType))
            {
                errors.Add("creditGLGuidance.postingRules contains rule with missing transactionType");
            }

            if (rule.ApprovalThreshold < 0)
            {
                errors.Add($"creditGLGuidance.postingRules[{rule.TransactionType}].approvalThreshold cannot be negative");
            }
        }
    }

    private void ValidateProhibitedRoutes(ProhibitedRoutesConfig prohibitedRoutes, List<string> errors)
    {
        foreach (var country in prohibitedRoutes.BlockedCountries)
        {
            if (!CountryCodePattern.IsMatch(country))
            {
                errors.Add($"prohibitedRoutes.blockedCountries contains invalid country code: '{country}'");
            }
        }

        foreach (var swift in prohibitedRoutes.BlockedBanks)
        {
            if (!SwiftCodePattern.IsMatch(swift))
            {
                errors.Add($"prohibitedRoutes.blockedBanks contains invalid SWIFT code: '{swift}'");
            }
        }
    }

    private void ValidatePostingSLA(PostingSLAConfig postingSLA, List<string> errors)
    {
        foreach (var window in postingSLA.SettlementWindows)
        {
            if (string.IsNullOrWhiteSpace(window.Name))
            {
                errors.Add("postingSLA.settlementWindows contains window with missing name");
            }

            foreach (var day in window.DaysOfWeek)
            {
                if (day < 0 || day > 6)
                {
                    errors.Add($"postingSLA.settlementWindows[{window.Name}].daysOfWeek contains invalid day: {day}");
                }
            }
        }
    }

    private void ValidateSentinelThresholds(SentinelThresholdsConfig thresholds, List<string> errors)
    {
        if (thresholds.TransactionLimits.SingleTransaction < 0)
        {
            errors.Add("sentinelThresholds.transactionLimits.singleTransaction cannot be negative");
        }

        if (thresholds.VelocityLimits.MaxTransactionsPerHour < 0)
        {
            errors.Add("sentinelThresholds.velocityLimits.maxTransactionsPerHour cannot be negative");
        }
    }

    private void ValidatePaymentRails(List<PaymentRailConfig> paymentRails, List<string> errors)
    {
        var validTypes = new[] { "SWIFT", "RTGS", "EFT", "ACH", "SEPA", "FASTER_PAYMENTS", "REAL_TIME", "WIRE" };

        foreach (var rail in paymentRails)
        {
            if (!string.IsNullOrEmpty(rail.Type) && !validTypes.Contains(rail.Type))
            {
                errors.Add($"paymentRails contains invalid type: '{rail.Type}'");
            }

            if (rail.MaxAmount < 0)
            {
                errors.Add($"paymentRails[{rail.Type}].maxAmount cannot be negative");
            }

            if (rail.Fees.Fixed < 0)
            {
                errors.Add($"paymentRails[{rail.Type}].fees.fixed cannot be negative");
            }

            if (rail.Fees.Percentage < 0 || rail.Fees.Percentage > 100)
            {
                errors.Add($"paymentRails[{rail.Type}].fees.percentage must be between 0 and 100");
            }
        }
    }
}

public class ValidationResult
{
    public bool IsValid { get; set; }
    public List<string> Errors { get; set; } = new();
}
