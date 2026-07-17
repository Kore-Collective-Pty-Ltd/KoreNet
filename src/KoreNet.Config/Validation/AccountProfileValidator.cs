using System.Text.RegularExpressions;
using KoreNet.Shared.Contracts.Models;

namespace KoreNet.Config.Validation;

/// <summary>
/// Validates bank account profiles against the schema.
/// </summary>
public class AccountProfileValidator
{
    private static readonly Regex BankCodePattern = new(@"^[A-Z0-9_]{2,20}$", RegexOptions.Compiled);
    private static readonly Regex SwiftCodePattern = new(@"^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$", RegexOptions.Compiled);
    private static readonly Regex CurrencyCodePattern = new(@"^[A-Z]{3,5}$", RegexOptions.Compiled);

    private static readonly string[] ValidAccountTypes = { "ASSET", "LIABILITY", "EQUITY", "REVENUE", "EXPENSE", "NOSTRO", "VOSTRO", "SUSPENSE", "CONTROL" };
    private static readonly string[] ValidAccountClasses = { "TREASURY", "SETTLEMENT", "OPERATING", "RESERVE", "ESCROW", "COLLATERAL", "FEE", "SUSPENSE", "CUSTODY", "TRADING" };
    private static readonly string[] ValidStatuses = { "ACTIVE", "SUSPENDED", "CLOSED", "FROZEN", "PENDING" };
    private static readonly string[] ValidVisibilityStates = { "VISIBLE", "DEPENDABLE", "AVAILABLE", "SPENDABLE" };
    private static readonly string[] ValidLedgerModelTypes = { "NOSTRO_VOSTRO", "CORRESPONDENT", "DIRECT", "HYBRID" };
    private static readonly string[] ValidKycStatuses = { "VERIFIED", "PENDING", "FAILED" };
    private static readonly string[] ValidAmlStatuses = { "CLEARED", "PENDING", "FLAGGED" };
    private static readonly string[] ValidSanctionsStatuses = { "CLEARED", "PENDING", "FLAGGED" };

    public ValidationResult Validate(BankAccountProfile profile)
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

        if (string.IsNullOrWhiteSpace(profile.BaseCurrency))
        {
            errors.Add("baseCurrency is required");
        }
        else if (!CurrencyCodePattern.IsMatch(profile.BaseCurrency))
        {
            errors.Add($"baseCurrency '{profile.BaseCurrency}' is not a valid ISO 4217 currency code");
        }

        if (!string.IsNullOrEmpty(profile.LedgerModelType) && !ValidLedgerModelTypes.Contains(profile.LedgerModelType))
        {
            errors.Add($"ledgerModelType '{profile.LedgerModelType}' must be one of: {string.Join(", ", ValidLedgerModelTypes)}");
        }

        if (profile.Accounts.Count == 0)
        {
            errors.Add("accounts list must contain at least one account");
        }

        var accountIds = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var account in profile.Accounts)
        {
            ValidateAccount(account, accountIds, errors);
        }

        ValidateComplianceStatus(profile.ComplianceStatus, errors);

        return new ValidationResult
        {
            IsValid = errors.Count == 0,
            Errors = errors
        };
    }

    private void ValidateAccount(LedgerAccountConfig account, HashSet<string> accountIds, List<string> errors)
    {
        if (string.IsNullOrWhiteSpace(account.AccountId))
        {
            errors.Add("accounts contains entry with missing accountId");
            return;
        }

        if (!accountIds.Add(account.AccountId))
        {
            errors.Add($"duplicate accountId: '{account.AccountId}'");
        }

        if (string.IsNullOrWhiteSpace(account.AccountName))
        {
            errors.Add($"accounts[{account.AccountId}].accountName is required");
        }

        if (!string.IsNullOrEmpty(account.AccountType) && !ValidAccountTypes.Contains(account.AccountType))
        {
            errors.Add($"accounts[{account.AccountId}].accountType '{account.AccountType}' must be one of: {string.Join(", ", ValidAccountTypes)}");
        }

        if (!string.IsNullOrEmpty(account.AccountClass) && !ValidAccountClasses.Contains(account.AccountClass))
        {
            errors.Add($"accounts[{account.AccountId}].accountClass '{account.AccountClass}' must be one of: {string.Join(", ", ValidAccountClasses)}");
        }

        if (string.IsNullOrWhiteSpace(account.Currency))
        {
            errors.Add($"accounts[{account.AccountId}].currency is required");
        }
        else if (!CurrencyCodePattern.IsMatch(account.Currency))
        {
            errors.Add($"accounts[{account.AccountId}].currency '{account.Currency}' is not a valid ISO 4217 currency code");
        }

        if (string.IsNullOrWhiteSpace(account.GlCode))
        {
            errors.Add($"accounts[{account.AccountId}].glCode is required");
        }

        if (!string.IsNullOrEmpty(account.Status) && !ValidStatuses.Contains(account.Status))
        {
            errors.Add($"accounts[{account.AccountId}].status '{account.Status}' must be one of: {string.Join(", ", ValidStatuses)}");
        }

        if (!string.IsNullOrEmpty(account.VisibilityState) && !ValidVisibilityStates.Contains(account.VisibilityState))
        {
            errors.Add($"accounts[{account.AccountId}].visibilityState '{account.VisibilityState}' must be one of: {string.Join(", ", ValidVisibilityStates)}");
        }

        if (account.OverdraftLimit < 0)
        {
            errors.Add($"accounts[{account.AccountId}].overdraftLimit cannot be negative");
        }

        if (account.MinimumBalance < 0)
        {
            errors.Add($"accounts[{account.AccountId}].minimumBalance cannot be negative");
        }

        if (account.DailyLimit < 0)
        {
            errors.Add($"accounts[{account.AccountId}].dailyLimit cannot be negative");
        }

        if (!string.IsNullOrEmpty(account.KycStatus) && !ValidKycStatuses.Contains(account.KycStatus))
        {
            errors.Add($"accounts[{account.AccountId}].kycStatus '{account.KycStatus}' must be one of: {string.Join(", ", ValidKycStatuses)}");
        }

        if (!string.IsNullOrEmpty(account.AmlStatus) && !ValidAmlStatuses.Contains(account.AmlStatus))
        {
            errors.Add($"accounts[{account.AccountId}].amlStatus '{account.AmlStatus}' must be one of: {string.Join(", ", ValidAmlStatuses)}");
        }
    }

    private void ValidateComplianceStatus(AccountComplianceStatusConfig compliance, List<string> errors)
    {
        if (!string.IsNullOrEmpty(compliance.KycStatus) && !ValidKycStatuses.Contains(compliance.KycStatus))
        {
            errors.Add($"complianceStatus.kycStatus '{compliance.KycStatus}' must be one of: {string.Join(", ", ValidKycStatuses)}");
        }

        if (!string.IsNullOrEmpty(compliance.AmlStatus) && !ValidAmlStatuses.Contains(compliance.AmlStatus))
        {
            errors.Add($"complianceStatus.amlStatus '{compliance.AmlStatus}' must be one of: {string.Join(", ", ValidAmlStatuses)}");
        }

        if (!string.IsNullOrEmpty(compliance.SanctionsScreening) && !ValidSanctionsStatuses.Contains(compliance.SanctionsScreening))
        {
            errors.Add($"complianceStatus.sanctionsScreening '{compliance.SanctionsScreening}' must be one of: {string.Join(", ", ValidSanctionsStatuses)}");
        }
    }
}
