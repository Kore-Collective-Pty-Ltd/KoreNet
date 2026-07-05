namespace KoreNet.Payments.SA.Core.ValueObjects;

public sealed record BankAccount
{
    public string AccountNumber { get; }
    public string BranchCode { get; }
    public string BankName { get; }
    public string? SwiftBic { get; }
    public string AccountHolder { get; }
    public string? AccountType { get; }

    public BankAccount(
        string accountNumber,
        string branchCode,
        string bankName,
        string accountHolder,
        string? swiftBic = null,
        string? accountType = null)
    {
        if (string.IsNullOrWhiteSpace(accountNumber))
            throw new ArgumentException("Account number is required.", nameof(accountNumber));
        if (string.IsNullOrWhiteSpace(branchCode))
            throw new ArgumentException("Branch code is required.", nameof(branchCode));
        if (string.IsNullOrWhiteSpace(bankName))
            throw new ArgumentException("Bank name is required.", nameof(bankName));
        if (string.IsNullOrWhiteSpace(accountHolder))
            throw new ArgumentException("Account holder is required.", nameof(accountHolder));

        AccountNumber = accountNumber;
        BranchCode = branchCode;
        BankName = bankName;
        AccountHolder = accountHolder;
        SwiftBic = swiftBic;
        AccountType = accountType;
    }

    public bool IsDomestic => !string.IsNullOrEmpty(BranchCode) && BranchCode.Length <= 6;
}

public sealed record ExternalReference
{
    public string Value { get; }
    public string ReferenceType { get; }

    public ExternalReference(string value, string referenceType)
    {
        if (string.IsNullOrWhiteSpace(value))
            throw new ArgumentException("Reference value is required.", nameof(value));

        Value = value;
        ReferenceType = referenceType;
    }

    public static ExternalReference Uetr(string uetr) => new(uetr, "UETR");
    public static ExternalReference KoreId(string koreId) => new(koreId, "KORE_ID");
    public static ExternalReference SwiftRef(string swiftRef) => new(swiftRef, "SWIFT_REF");
    public static ExternalReference BankservRef(string bankservRef) => new(bankservRef, "BANKSERV_REF");
}
