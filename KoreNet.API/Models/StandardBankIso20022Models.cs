namespace KoreNet.API.Models;

public class StandardBankIso20022InitiationRequest
{
    public string Pain001Xml { get; set; } = string.Empty;
    public string Uetr { get; set; } = string.Empty;
    public string? KoreId { get; set; }
    public string? RunbookId { get; set; }
    public string? TransactionId { get; set; }
    public string? CorrelationId { get; set; }
    public string? IdempotencyKey { get; set; }
    public string? SourceVaultId { get; set; }
    public string OrderingAccountId { get; set; } = "051001645723";
    public string BeneficiaryBic { get; set; } = "SBZAZAJJ";
    public string? SenderAccount { get; set; }
    public string? BeneficiaryAccount { get; set; }
    public string? BeneficiaryName { get; set; }
    public decimal? Amount { get; set; }
    public string Currency { get; set; } = "ZAR";
    public string Channel { get; set; } = "HOST_TO_HOST";
    public string? PaymentType { get; set; } = "INTRA";
}

public class StandardBankIso20022InitiationResult
{
    public bool Success { get; set; }
    /// <summary>True once the instruction reached the bank, false if it provably did not, null when
    /// the outcome is unknown. Never evidence that the bank accepted or posted the payment.</summary>
    public bool? Transmitted { get; set; }
    public string? StandardBankPaymentId { get; set; }
    public string? Uetr { get; set; }
    public string? KoreId { get; set; }
    public string? Status { get; set; }
    public string? Error { get; set; }
    public string Channel { get; set; } = "STANDARD_BANK_H2H";
}

public class StandardBankIso20022InboundAckRequest
{
    public string Uetr { get; set; } = string.Empty;
    public string? RunbookId { get; set; }
    public string? KoreId { get; set; }
    public string MessageType { get; set; } = string.Empty;
    public string? GroupStatus { get; set; }
    public string? TransactionStatus { get; set; }
    public string? StatusReason { get; set; }
    public string? Iso20022Xml { get; set; }
    public string Source { get; set; } = "STANDARD_BANK_WEBHOOK";
}

public class StandardBankIso20022AckState
{
    public string Uetr { get; set; } = string.Empty;
    public string? RunbookId { get; set; }
    public string? StandardBankPaymentId { get; set; }
    public string? ReservationId { get; set; }
    public string InitiationStatus { get; set; } = "PENDING";
    public StandardBankIso20022AckRecord? Pain002 { get; set; }
    public StandardBankIso20022AckRecord? Pacs002 { get; set; }
    public DateTime UpdatedAtUtc { get; set; } = DateTime.UtcNow;

    public bool IsComplete =>
        Pain002 != null && Pacs002 != null
        && string.Equals(Pain002.GroupStatus, "ACCP", StringComparison.OrdinalIgnoreCase)
        && (string.Equals(Pacs002.GroupStatus, "ACCC", StringComparison.OrdinalIgnoreCase)
            || string.Equals(Pacs002.GroupStatus, "ACSC", StringComparison.OrdinalIgnoreCase));

    public bool IsRejected =>
        string.Equals(Pain002?.GroupStatus, "RJCT", StringComparison.OrdinalIgnoreCase)
        || string.Equals(Pacs002?.GroupStatus, "RJCT", StringComparison.OrdinalIgnoreCase);
}

public class StandardBankIso20022AckRecord
{
    public string MessageType { get; set; } = string.Empty;
    public string GroupStatus { get; set; } = string.Empty;
    public string? TransactionStatus { get; set; }
    public string? StatusReason { get; set; }
    public string Source { get; set; } = string.Empty;
    public string? Iso20022Xml { get; set; }
    public DateTime ReceivedAtUtc { get; set; } = DateTime.UtcNow;
}

public class FourOne7StandardBankDispatchRequest
{
    public string RunbookId { get; set; } = string.Empty;
    public string Pain001Xml { get; set; } = string.Empty;
    public string Uetr { get; set; } = string.Empty;
    public string? TransactionId { get; set; }
    public string? CorrelationId { get; set; }
    public string? SourceVaultId { get; set; }
    public decimal? Amount { get; set; }
    public string? Currency { get; set; }
    public bool WaitForAcks { get; set; } = true;
    public int AckTimeoutSeconds { get; set; } = 300;
    public int PollIntervalSeconds { get; set; } = 5;
}

public class FourOne7StandardBankDispatchResult
{
    public bool Success { get; set; }
    public bool Transmitted { get; set; }
    public string Channel { get; set; } = "STANDARD_BANK_H2H";
    public string? RunbookId { get; set; }
    public string? Uetr { get; set; }
    public string? StandardBankPaymentId { get; set; }
    public StandardBankIso20022AckState? AckState { get; set; }
    public string? Error { get; set; }
}

public class StandardBankH2HLiquidityTransferLeg
{
    public int Sequence { get; set; }
    public string BeneficiaryName { get; set; } = string.Empty;
    public string AccountNumber { get; set; } = string.Empty;
    public string Amount { get; set; } = string.Empty;
    public string Currency { get; set; } = "ZAR";
    public string ValueDate { get; set; } = string.Empty;
    public string AccountType { get; set; } = "Cheque";
    public string Purpose { get; set; } = "Intra-company liquidity";
    public string? BranchCode { get; set; }
}

public class StandardBankH2HLiquidityBatchRequest
{
    public string RunbookId { get; set; } = string.Empty;
    public string CorrelationId { get; set; } = string.Empty;
    public string SourceAccount { get; set; } = string.Empty;
    public string SourceAccountName { get; set; } = "Kore Collective Pty Ltd";
    public string? SourceVaultId { get; set; }
    public string FeeBearer { get; set; } = "OUR";
    public List<StandardBankH2HLiquidityTransferLeg> Transfers { get; set; } = new();
    public bool WaitForAcks { get; set; } = true;
    public int AckTimeoutSeconds { get; set; } = 300;
    public int PollIntervalSeconds { get; set; } = 5;
}

public class StandardBankH2HLiquidityLegResult
{
    public int Sequence { get; set; }
    public bool Success { get; set; }
    public string? Uetr { get; set; }
    public string? StandardBankPaymentId { get; set; }
    public StandardBankIso20022AckState? AckState { get; set; }
    public string? Error { get; set; }
}

public class StandardBankH2HLiquidityBatchResult
{
    public bool Success { get; set; }
    public string RunbookId { get; set; } = string.Empty;
    public string CorrelationId { get; set; } = string.Empty;
    public string Channel { get; set; } = "STANDARD_BANK_H2H";
    public int TotalLegs { get; set; }
    public int CompletedLegs { get; set; }
    public int FailedLegs { get; set; }
    public List<StandardBankH2HLiquidityLegResult> Legs { get; set; } = new();
    public string? Error { get; set; }
}
