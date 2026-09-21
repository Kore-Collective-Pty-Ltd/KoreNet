namespace KoreNet.API.Models;

public class FnbIso20022InitiationRequest
{
    public string Pain001Xml { get; set; } = string.Empty;
    public string Uetr { get; set; } = string.Empty;
    public string? KoreId { get; set; }
    public string? RunbookId { get; set; }
    public string? TransactionId { get; set; }
    public string? CorrelationId { get; set; }
    public string? IdempotencyKey { get; set; }
    public string OrderingAccountId { get; set; } = "KORE-FNB-NOSTRO-EUR-001";
    public string BeneficiaryBic { get; set; } = "LOYDGB2L";
    public string? SenderAccount { get; set; }
    public string? BeneficiaryAccount { get; set; }
    public string? BeneficiaryName { get; set; }
    public string? Pacs008MessageId { get; set; }
    public decimal? Amount { get; set; }
    public string Currency { get; set; } = "EUR";

    /// <summary>Vault the funds are reserved against before dispatch.</summary>
    public string? SourceVaultId { get; set; }
}

public class FnbIso20022InitiationContext
{
    public string Uetr { get; set; } = string.Empty;
    public string? RunbookId { get; set; }
    public string? FnbPaymentId { get; set; }
    public string? KoreId { get; set; }
    public decimal? Amount { get; set; }
    public string? Currency { get; set; }
    public string? SourceVaultId { get; set; }
    public string? SenderAccount { get; set; }
    public string? BeneficiaryName { get; set; }
    public string? BeneficiaryAccount { get; set; }
    public string? BeneficiaryBic { get; set; }
    public string? InstructionId { get; set; }
    public string? EndToEndId { get; set; }
    public string? CorrelationId { get; set; }
    public string? ReservationId { get; set; }
}
public class FnbIso20022InitiationResult
{
    public bool Success { get; set; }

    /// <summary>True once the instruction reached FNB, false if it provably did not, null when
    /// the outcome is unknown. Never evidence that FNB accepted or posted the payment.</summary>
    public bool? Transmitted { get; set; }
    public string? FnbPaymentId { get; set; }
    public string? Uetr { get; set; }
    public string? KoreId { get; set; }
    public string? Status { get; set; }
    public string? Error { get; set; }
    public string Channel { get; set; } = "FNB_H2H";
}

public class FnbIso20022InboundAckRequest
{
    public string Uetr { get; set; } = string.Empty;
    public string? RunbookId { get; set; }
    public string? KoreId { get; set; }
    public string MessageType { get; set; } = string.Empty;
    public string? GroupStatus { get; set; }
    public string? TransactionStatus { get; set; }
    public string? StatusReason { get; set; }
    public string? Iso20022Xml { get; set; }
    public string Source { get; set; } = "FNB_WEBHOOK";
}

public class FnbIso20022AckState
{
    public string Uetr { get; set; } = string.Empty;
    public string? RunbookId { get; set; }
    public string? FnbPaymentId { get; set; }
    public string InitiationStatus { get; set; } = "PENDING";
    public string? ReservationId { get; set; }
    public FnbIso20022AckRecord? Pain002 { get; set; }
    public FnbIso20022AckRecord? Pacs002 { get; set; }
    public DateTime UpdatedAtUtc { get; set; } = DateTime.UtcNow;
    public bool IsComplete => Pain002 != null && Pacs002 != null
        && string.Equals(Pain002.GroupStatus, "ACCP", StringComparison.OrdinalIgnoreCase)
        && string.Equals(Pacs002.GroupStatus, "ACCC", StringComparison.OrdinalIgnoreCase);
    public bool IsRejected =>
        string.Equals(Pain002?.GroupStatus, "RJCT", StringComparison.OrdinalIgnoreCase)
        || string.Equals(Pacs002?.GroupStatus, "RJCT", StringComparison.OrdinalIgnoreCase);
}

public class FnbIso20022AckRecord
{
    public string MessageType { get; set; } = string.Empty;
    public string GroupStatus { get; set; } = string.Empty;
    public string? TransactionStatus { get; set; }
    public string? StatusReason { get; set; }
    public string Source { get; set; } = string.Empty;
    public string? Iso20022Xml { get; set; }
    public DateTime ReceivedAtUtc { get; set; } = DateTime.UtcNow;
}

public class FourOne7FnbDispatchRequest
{
    public string RunbookId { get; set; } = string.Empty;
    public string Pain001Xml { get; set; } = string.Empty;
    public string Uetr { get; set; } = string.Empty;
    public string? TransactionId { get; set; }
    public string? CorrelationId { get; set; }
    public bool WaitForAcks { get; set; } = true;
    public int AckTimeoutSeconds { get; set; } = 300;
    public int PollIntervalSeconds { get; set; } = 5;

    /// <summary>Required to reserve funds before the instruction is transmitted.</summary>
    public string? SourceVaultId { get; set; }
    public decimal? Amount { get; set; }
    public string? Currency { get; set; }

    /// <summary>Optional, but enforced when supplied - omitting it keeps existing callers working.</summary>
    public string? Pain001Sha256 { get; set; }
}

public class FourOne7FnbDispatchResult
{
    public bool Success { get; set; }
    public bool Transmitted { get; set; }
    public string Channel { get; set; } = "FNB_H2H";
    public string? RunbookId { get; set; }
    public string? Uetr { get; set; }
    public string? FnbPaymentId { get; set; }
    public FnbIso20022AckState? AckState { get; set; }
    public string? Error { get; set; }
}
