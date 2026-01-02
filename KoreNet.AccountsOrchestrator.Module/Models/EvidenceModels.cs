namespace KoreNet.AccountsOrchestrator.Module.Models;

public class ParsedEvidence
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public EvidenceSourceType SourceType { get; set; }
    public string RawHash { get; set; } = string.Empty;
    public string Provenance { get; set; } = string.Empty;
    public DateTime ParsedAt { get; set; } = DateTime.UtcNow;
    public bool IsValid { get; set; }
    public string? ValidationError { get; set; }
    public ExtractedIdentifiers Identifiers { get; set; } = new();
    public List<ExtractedTransaction> Transactions { get; set; } = new();
    public ExtractedBalance? Balance { get; set; }
}

public class ExtractedIdentifiers
{
    public string? CIF { get; set; }
    public string? CustomerProfileId { get; set; }
    public List<string> AccountNumbers { get; set; } = new();
    public List<string> IBANs { get; set; } = new();
    public List<string> MandateIds { get; set; } = new();
    public List<string> BeneficiaryIds { get; set; } = new();
    public List<string> FacilityIds { get; set; } = new();
}

public class ExtractedTransaction
{
    public string TransactionId { get; set; } = string.Empty;
    public DateTime ValueDate { get; set; }
    public DateTime? BookingDate { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string? DebitCredit { get; set; }
    public string? Reference { get; set; }
    public string? Description { get; set; }
    public string? CounterpartyName { get; set; }
    public string? CounterpartyAccount { get; set; }
}

public class ExtractedBalance
{
    public decimal OpeningBalance { get; set; }
    public decimal ClosingBalance { get; set; }
    public decimal? AvailableBalance { get; set; }
    public string Currency { get; set; } = string.Empty;
    public DateTime AsOfDate { get; set; }
}

public class MT940Statement
{
    public string TransactionReferenceNumber { get; set; } = string.Empty;
    public string? RelatedReference { get; set; }
    public string AccountIdentification { get; set; } = string.Empty;
    public string StatementNumber { get; set; } = string.Empty;
    public MT940Balance OpeningBalance { get; set; } = new();
    public List<MT940Transaction> Transactions { get; set; } = new();
    public MT940Balance ClosingBalance { get; set; } = new();
    public MT940Balance? ClosingAvailableBalance { get; set; }
    public string? RawMessage { get; set; }
}

public class MT940Balance
{
    public string DebitCredit { get; set; } = string.Empty;
    public DateTime Date { get; set; }
    public string Currency { get; set; } = string.Empty;
    public decimal Amount { get; set; }
}

public class MT940Transaction
{
    public DateTime ValueDate { get; set; }
    public DateTime? EntryDate { get; set; }
    public string DebitCredit { get; set; } = string.Empty;
    public string? FundsCode { get; set; }
    public decimal Amount { get; set; }
    public string TransactionType { get; set; } = string.Empty;
    public string Reference { get; set; } = string.Empty;
    public string? BankReference { get; set; }
    public string? SupplementaryDetails { get; set; }
    public string? InformationToAccountOwner { get; set; }
}

public class MT950Statement
{
    public string TransactionReferenceNumber { get; set; } = string.Empty;
    public string AccountIdentification { get; set; } = string.Empty;
    public string StatementNumber { get; set; } = string.Empty;
    public MT940Balance OpeningBalance { get; set; } = new();
    public List<MT940Transaction> Transactions { get; set; } = new();
    public MT940Balance ClosingBalance { get; set; } = new();
    public string? RawMessage { get; set; }
}

public class Camt053Document
{
    public string MessageId { get; set; } = string.Empty;
    public DateTime CreationDateTime { get; set; }
    public List<Camt053Statement> Statements { get; set; } = new();
    public string? RawXml { get; set; }
}

public class Camt053Statement
{
    public string StatementId { get; set; } = string.Empty;
    public string? ElectronicSequenceNumber { get; set; }
    public DateTime CreationDateTime { get; set; }
    public Camt053Account Account { get; set; } = new();
    public List<Camt053Balance> Balances { get; set; } = new();
    public List<Camt053Entry> Entries { get; set; } = new();
}

public class Camt053Account
{
    public string? IBAN { get; set; }
    public string? OtherId { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string? OwnerName { get; set; }
    public string? ServicerBIC { get; set; }
}

public class Camt053Balance
{
    public string Type { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string CreditDebitIndicator { get; set; } = string.Empty;
    public DateTime Date { get; set; }
}

public class Camt053Entry
{
    public string? EntryReference { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string CreditDebitIndicator { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public DateTime BookingDate { get; set; }
    public DateTime ValueDate { get; set; }
    public string? BankTransactionCode { get; set; }
    public List<Camt053TransactionDetails> TransactionDetails { get; set; } = new();
}

public class Camt053TransactionDetails
{
    public string? EndToEndId { get; set; }
    public string? InstructionId { get; set; }
    public string? TransactionId { get; set; }
    public decimal? Amount { get; set; }
    public string? Currency { get; set; }
    public Camt053Party? Debtor { get; set; }
    public Camt053Party? Creditor { get; set; }
    public string? RemittanceInformation { get; set; }
}

public class Camt053Party
{
    public string? Name { get; set; }
    public string? IBAN { get; set; }
    public string? OtherId { get; set; }
    public string? BIC { get; set; }
}

public class Camt054Document
{
    public string MessageId { get; set; } = string.Empty;
    public DateTime CreationDateTime { get; set; }
    public List<Camt054Notification> Notifications { get; set; } = new();
    public string? RawXml { get; set; }
}

public class Camt054Notification
{
    public string NotificationId { get; set; } = string.Empty;
    public DateTime CreationDateTime { get; set; }
    public Camt053Account Account { get; set; } = new();
    public List<Camt053Entry> Entries { get; set; } = new();
}
