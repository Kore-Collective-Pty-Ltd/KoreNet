using Microsoft.Extensions.Logging;
using KoreNet.SAPaymentVisibility.Module.Models;

namespace KoreNet.SAPaymentVisibility.Module.Services;

public interface IBankservAfricaReturnReasonParser
{
    BankservAfricaReturnCode ParseReturnCode(string code);
    ReturnReasonCategory CategorizeReturnReason(string code);
    bool IsRetriable(string code);
}

public sealed class BankservAfricaReturnReasonParser : IBankservAfricaReturnReasonParser
{
    private readonly ILogger<BankservAfricaReturnReasonParser> _logger;

    private static readonly Dictionary<string, BankservAfricaReturnCode> ReturnCodes = new(StringComparer.OrdinalIgnoreCase)
    {
        ["R01"] = new() { Code = "R01", Description = "Insufficient funds", Category = ReturnReasonCategory.INSUFFICIENT_FUNDS, IsRetriable = true, RetryDelayMinutes = 60 },
        ["R02"] = new() { Code = "R02", Description = "Account closed", Category = ReturnReasonCategory.ACCOUNT_CLOSED, IsRetriable = false },
        ["R03"] = new() { Code = "R03", Description = "No account / unable to locate account", Category = ReturnReasonCategory.ACCOUNT_NOT_FOUND, IsRetriable = false },
        ["R04"] = new() { Code = "R04", Description = "Invalid account number structure", Category = ReturnReasonCategory.ACCOUNT_NOT_FOUND, IsRetriable = false },
        ["R05"] = new() { Code = "R05", Description = "Unauthorized debit to consumer account", Category = ReturnReasonCategory.AUTHORITY_REVOKED, IsRetriable = false },
        ["R06"] = new() { Code = "R06", Description = "Returned per ODFI request", Category = ReturnReasonCategory.REFER_TO_DRAWER, IsRetriable = false },
        ["R07"] = new() { Code = "R07", Description = "Authorization revoked by customer", Category = ReturnReasonCategory.AUTHORITY_REVOKED, IsRetriable = false },
        ["R08"] = new() { Code = "R08", Description = "Payment stopped", Category = ReturnReasonCategory.PAYMENT_STOPPED, IsRetriable = false },
        ["R09"] = new() { Code = "R09", Description = "Uncollected funds", Category = ReturnReasonCategory.INSUFFICIENT_FUNDS, IsRetriable = true, RetryDelayMinutes = 120 },
        ["R10"] = new() { Code = "R10", Description = "Customer advises not authorized", Category = ReturnReasonCategory.AUTHORITY_REVOKED, IsRetriable = false },
        ["R11"] = new() { Code = "R11", Description = "Check truncation entry return", Category = ReturnReasonCategory.REFER_TO_DRAWER, IsRetriable = false },
        ["R12"] = new() { Code = "R12", Description = "Account sold to another DFI", Category = ReturnReasonCategory.ACCOUNT_CLOSED, IsRetriable = false },
        ["R13"] = new() { Code = "R13", Description = "Invalid ACH routing number", Category = ReturnReasonCategory.TECHNICAL_ERROR, IsRetriable = false },
        ["R14"] = new() { Code = "R14", Description = "Representative payee deceased or unable to continue", Category = ReturnReasonCategory.BENEFICIARY_DECEASED, IsRetriable = false },
        ["R15"] = new() { Code = "R15", Description = "Beneficiary or account holder deceased", Category = ReturnReasonCategory.BENEFICIARY_DECEASED, IsRetriable = false },
        ["R16"] = new() { Code = "R16", Description = "Account frozen", Category = ReturnReasonCategory.COMPLIANCE_REJECT, IsRetriable = false },
        ["R17"] = new() { Code = "R17", Description = "File record edit criteria", Category = ReturnReasonCategory.TECHNICAL_ERROR, IsRetriable = true, RetryDelayMinutes = 30 },
        ["R20"] = new() { Code = "R20", Description = "Non-transaction account", Category = ReturnReasonCategory.ACCOUNT_NOT_FOUND, IsRetriable = false },
        ["R21"] = new() { Code = "R21", Description = "Invalid company identification", Category = ReturnReasonCategory.TECHNICAL_ERROR, IsRetriable = false },
        ["R22"] = new() { Code = "R22", Description = "Invalid individual ID number", Category = ReturnReasonCategory.TECHNICAL_ERROR, IsRetriable = false },
        ["R23"] = new() { Code = "R23", Description = "Credit entry refused by receiver", Category = ReturnReasonCategory.REFER_TO_DRAWER, IsRetriable = false },
        ["R24"] = new() { Code = "R24", Description = "Duplicate entry", Category = ReturnReasonCategory.DUPLICATE_PAYMENT, IsRetriable = false },
        ["R29"] = new() { Code = "R29", Description = "Corporate customer advises not authorized", Category = ReturnReasonCategory.AUTHORITY_REVOKED, IsRetriable = false },
        ["R31"] = new() { Code = "R31", Description = "Permissible return entry", Category = ReturnReasonCategory.BANK_SPECIFIC, IsRetriable = false },
        ["R33"] = new() { Code = "R33", Description = "Return of XCK entry", Category = ReturnReasonCategory.REFER_TO_DRAWER, IsRetriable = false },
        ["R61"] = new() { Code = "R61", Description = "Misrouted return", Category = ReturnReasonCategory.TECHNICAL_ERROR, IsRetriable = true, RetryDelayMinutes = 30 },
        ["R67"] = new() { Code = "R67", Description = "Duplicate return", Category = ReturnReasonCategory.DUPLICATE_PAYMENT, IsRetriable = false },
        ["R68"] = new() { Code = "R68", Description = "Untimely return", Category = ReturnReasonCategory.TIMEOUT, IsRetriable = false },
        ["R69"] = new() { Code = "R69", Description = "Field error(s)", Category = ReturnReasonCategory.TECHNICAL_ERROR, IsRetriable = true, RetryDelayMinutes = 15 },
        ["R70"] = new() { Code = "R70", Description = "Permissible return entry not accepted", Category = ReturnReasonCategory.BANK_SPECIFIC, IsRetriable = false },

        ["RC01"] = new() { Code = "RC01", Description = "BankservAfrica: Bank identifier incorrect", Category = ReturnReasonCategory.TECHNICAL_ERROR, IsRetriable = false },
        ["RC02"] = new() { Code = "RC02", Description = "BankservAfrica: Invalid branch code", Category = ReturnReasonCategory.TECHNICAL_ERROR, IsRetriable = false },
        ["RC03"] = new() { Code = "RC03", Description = "BankservAfrica: Account type mismatch", Category = ReturnReasonCategory.ACCOUNT_NOT_FOUND, IsRetriable = false },
        ["RC04"] = new() { Code = "RC04", Description = "BankservAfrica: Account number check digit failed", Category = ReturnReasonCategory.ACCOUNT_NOT_FOUND, IsRetriable = false },
        ["RC05"] = new() { Code = "RC05", Description = "BankservAfrica: Account closed", Category = ReturnReasonCategory.ACCOUNT_CLOSED, IsRetriable = false },
        ["RC06"] = new() { Code = "RC06", Description = "BankservAfrica: Account blocked/frozen by compliance", Category = ReturnReasonCategory.COMPLIANCE_REJECT, IsRetriable = false },
        ["RC07"] = new() { Code = "RC07", Description = "BankservAfrica: Insufficient funds", Category = ReturnReasonCategory.INSUFFICIENT_FUNDS, IsRetriable = true, RetryDelayMinutes = 60 },
        ["RC08"] = new() { Code = "RC08", Description = "BankservAfrica: Amount exceeds limit", Category = ReturnReasonCategory.AMOUNT_MISMATCH, IsRetriable = false },
        ["RC09"] = new() { Code = "RC09", Description = "BankservAfrica: Duplicate transaction detected", Category = ReturnReasonCategory.DUPLICATE_PAYMENT, IsRetriable = false },
        ["RC10"] = new() { Code = "RC10", Description = "BankservAfrica: Beneficiary name mismatch", Category = ReturnReasonCategory.ACCOUNT_NOT_FOUND, IsRetriable = false },
        ["RC11"] = new() { Code = "RC11", Description = "BankservAfrica: Transaction expired (past cutoff)", Category = ReturnReasonCategory.TIMEOUT, IsRetriable = true, RetryDelayMinutes = 1440 },
        ["RC12"] = new() { Code = "RC12", Description = "BankservAfrica: Payment stopped by originator", Category = ReturnReasonCategory.PAYMENT_STOPPED, IsRetriable = false },
        ["RC13"] = new() { Code = "RC13", Description = "BankservAfrica: Regulatory hold / FIC directive", Category = ReturnReasonCategory.COMPLIANCE_REJECT, IsRetriable = false },
        ["RC14"] = new() { Code = "RC14", Description = "BankservAfrica: SARB directive - transaction blocked", Category = ReturnReasonCategory.COMPLIANCE_REJECT, IsRetriable = false },
        ["RC15"] = new() { Code = "RC15", Description = "BankservAfrica: AML screening failure", Category = ReturnReasonCategory.COMPLIANCE_REJECT, IsRetriable = false },
        ["RC99"] = new() { Code = "RC99", Description = "BankservAfrica: General technical error", Category = ReturnReasonCategory.TECHNICAL_ERROR, IsRetriable = true, RetryDelayMinutes = 30 },

        ["RTC01"] = new() { Code = "RTC01", Description = "RTC: Timeout - beneficiary bank did not respond", Category = ReturnReasonCategory.TIMEOUT, IsRetriable = true, RetryDelayMinutes = 5 },
        ["RTC02"] = new() { Code = "RTC02", Description = "RTC: Beneficiary bank rejected", Category = ReturnReasonCategory.REFER_TO_DRAWER, IsRetriable = false },
        ["RTC03"] = new() { Code = "RTC03", Description = "RTC: Account verification failed", Category = ReturnReasonCategory.ACCOUNT_NOT_FOUND, IsRetriable = false },
        ["RTC04"] = new() { Code = "RTC04", Description = "RTC: Amount limit exceeded for instant payment", Category = ReturnReasonCategory.AMOUNT_MISMATCH, IsRetriable = false },
        ["RTC05"] = new() { Code = "RTC05", Description = "RTC: Duplicate transaction", Category = ReturnReasonCategory.DUPLICATE_PAYMENT, IsRetriable = false },
        ["RTC06"] = new() { Code = "RTC06", Description = "RTC: System unavailable", Category = ReturnReasonCategory.TECHNICAL_ERROR, IsRetriable = true, RetryDelayMinutes = 2 },

        ["SAM01"] = new() { Code = "SAM01", Description = "SAMOS: Settlement rejected by SARB", Category = ReturnReasonCategory.COMPLIANCE_REJECT, IsRetriable = false },
        ["SAM02"] = new() { Code = "SAM02", Description = "SAMOS: Insufficient settlement balance", Category = ReturnReasonCategory.INSUFFICIENT_FUNDS, IsRetriable = true, RetryDelayMinutes = 30 },
        ["SAM03"] = new() { Code = "SAM03", Description = "SAMOS: Invalid settlement instruction format", Category = ReturnReasonCategory.TECHNICAL_ERROR, IsRetriable = true, RetryDelayMinutes = 15 },
        ["SAM04"] = new() { Code = "SAM04", Description = "SAMOS: Settlement window closed", Category = ReturnReasonCategory.TIMEOUT, IsRetriable = true, RetryDelayMinutes = 1440 },
        ["SAM05"] = new() { Code = "SAM05", Description = "SAMOS: Counterparty bank not available", Category = ReturnReasonCategory.TECHNICAL_ERROR, IsRetriable = true, RetryDelayMinutes = 60 },
    };

    public BankservAfricaReturnReasonParser(ILogger<BankservAfricaReturnReasonParser> logger)
    {
        _logger = logger;
    }

    public BankservAfricaReturnCode ParseReturnCode(string code)
    {
        if (string.IsNullOrWhiteSpace(code))
        {
            _logger.LogWarning("Empty return code received");
            return new BankservAfricaReturnCode
            {
                Code = "UNKNOWN",
                Description = "No return code provided",
                Category = ReturnReasonCategory.UNKNOWN,
                IsRetriable = false
            };
        }

        var normalizedCode = code.Trim().ToUpperInvariant();

        if (ReturnCodes.TryGetValue(normalizedCode, out var returnCode))
        {
            _logger.LogInformation("Parsed BankservAfrica return code {Code}: {Description} (Category: {Category})",
                returnCode.Code, returnCode.Description, returnCode.Category);
            return returnCode;
        }

        _logger.LogWarning("Unknown BankservAfrica return code: {Code}", normalizedCode);
        return new BankservAfricaReturnCode
        {
            Code = normalizedCode,
            Description = $"Unknown return code: {normalizedCode}",
            Category = ReturnReasonCategory.UNKNOWN,
            IsRetriable = false
        };
    }

    public ReturnReasonCategory CategorizeReturnReason(string code)
    {
        return ParseReturnCode(code).Category;
    }

    public bool IsRetriable(string code)
    {
        return ParseReturnCode(code).IsRetriable;
    }
}
