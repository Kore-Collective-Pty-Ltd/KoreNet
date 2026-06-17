using KoreNet.Bankserv.SA.Core.Enums;

namespace KoreNet.Bankserv.SA.Core.ValueObjects;

public static class BankservReturnCodeMapping
{
    private static readonly Dictionary<string, (string Description, BankservReturnReasonCategory Category)> Codes = new()
    {
        ["00"] = ("Payment successful", BankservReturnReasonCategory.PaymentSuccessful),
        ["01"] = ("Insufficient funds", BankservReturnReasonCategory.InsufficientFunds),
        ["02"] = ("Account closed", BankservReturnReasonCategory.AccountClosed),
        ["03"] = ("Account not found", BankservReturnReasonCategory.AccountNotFound),
        ["04"] = ("Payment stopped", BankservReturnReasonCategory.PaymentStopped),
        ["05"] = ("Refer to drawer", BankservReturnReasonCategory.ReferToDrawer),
        ["06"] = ("Account holder deceased", BankservReturnReasonCategory.BeneficiaryDeceased),
        ["07"] = ("Technical error", BankservReturnReasonCategory.TechnicalError),
        ["08"] = ("Compliance rejection", BankservReturnReasonCategory.ComplianceReject),
        ["09"] = ("Duplicate payment", BankservReturnReasonCategory.DuplicatePayment),
        ["10"] = ("Amount mismatch", BankservReturnReasonCategory.AmountMismatch),
        ["11"] = ("Authority revoked", BankservReturnReasonCategory.AuthorityRevoked),
        ["12"] = ("Bank-specific reason", BankservReturnReasonCategory.BankSpecific),
        ["30"] = ("Not provided for", BankservReturnReasonCategory.AccountNotFound),
        ["36"] = ("Incorrect account number", BankservReturnReasonCategory.AccountNotFound),
        ["40"] = ("Account frozen", BankservReturnReasonCategory.ComplianceReject),
        ["43"] = ("Account restricted", BankservReturnReasonCategory.ComplianceReject),
        ["50"] = ("Payment timeout", BankservReturnReasonCategory.Timeout),
        ["90"] = ("System error", BankservReturnReasonCategory.TechnicalError),
        ["96"] = ("Processing error", BankservReturnReasonCategory.TechnicalError)
    };

    public static (string Description, BankservReturnReasonCategory Category) Resolve(string code)
    {
        return Codes.TryGetValue(code, out var result)
            ? result
            : ($"Unknown return code: {code}", BankservReturnReasonCategory.BankSpecific);
    }
}
