namespace Stp.Module.Models;

/// <summary>
/// Settlement event normalized across all execution rails and submitted to
/// USETTLE — the common settlement-finality controller. Every field below is
/// mandatory per the handoff; the controller refuses evidence missing any of
/// paymentId, correlationId, KoreID, destination, or route evidence.
/// </summary>
public sealed class NormalizedSettlementEvent
{
    public required string PaymentId { get; init; }
    public required string CorrelationId { get; init; }
    public required string BeneficialHolderKoreId { get; init; }
    public required string Rail { get; init; }
    public required string Provider { get; init; }
    public required decimal Amount { get; init; }
    public required string Currency { get; init; }

    /// <summary>Approved economic destination as validated — never a failover substitute.</summary>
    public required string DestinationAddress { get; init; }

    /// <summary>Legal beneficiary id as validated.</summary>
    public required string BeneficiaryId { get; init; }

    /// <summary>Route evidence: external reference, UETR or transaction hash.</summary>
    public required string ExternalReference { get; init; }

    /// <summary>Kind of external reference: UETR, PROVIDER_REF, TX_HASH.</summary>
    public required string ExternalReferenceKind { get; init; }

    /// <summary>Rail-declared settled timestamp (authenticated external evidence).</summary>
    public DateTimeOffset? ExternallySettledAtUtc { get; init; }

    /// <summary>Raw authenticated external artifact hash, where applicable.</summary>
    public string? ExternalEvidenceHash { get; init; }

    public DateTimeOffset ReceivedAtUtc { get; init; } = DateTimeOffset.UtcNow;
}

/// <summary>External finality evidence — bank side.</summary>
public sealed class BankFinalityEvidence
{
    /// <summary>Authenticated external settlement evidence received (not just internal posting).</summary>
    public bool AuthenticatedExternalEvidence { get; init; }
    public bool BeneficiaryMatch { get; init; }
    public bool DestinationMatch { get; init; }
    public bool AmountMatch { get; init; }
    public bool CurrencyMatch { get; init; }

    public bool Complete =>
        AuthenticatedExternalEvidence && BeneficiaryMatch && DestinationMatch &&
        AmountMatch && CurrencyMatch;
}

/// <summary>External finality evidence — DLT side.</summary>
public sealed class DltFinalityEvidence
{
    public bool ExpectedNetwork { get; init; }
    public bool ExpectedAsset { get; init; }
    public bool ExpectedDestination { get; init; }
    public bool TransactionHashCaptured { get; init; }
    public bool NetworkFinalityConfirmed { get; init; }

    public bool Complete =>
        ExpectedNetwork && ExpectedAsset && ExpectedDestination &&
        TransactionHashCaptured && NetworkFinalityConfirmed;
}

/// <summary>KoreLedger posting record written by USETTLE.</summary>
public sealed class KoreLedgerEntry
{
    public required string EntryId { get; init; }
    public required string PaymentId { get; init; }
    public required string CorrelationId { get; init; }
    public required string BeneficialHolderKoreId { get; init; }
    public required decimal Amount { get; init; }
    public required string Currency { get; init; }
    public required string DestinationAddress { get; init; }
    public required string Rail { get; init; }
    public required string ExternalReference { get; init; }
    public DateTimeOffset PostedAtUtc { get; init; } = DateTimeOffset.UtcNow;
}

/// <summary>Immutable settlement receipt generated on internal finality.</summary>
public sealed class SettlementReceipt
{
    public required string ReceiptId { get; init; }
    public required string PaymentId { get; init; }
    public required string CorrelationId { get; init; }
    public required string Rail { get; init; }
    public required string Provider { get; init; }
    public required string ExternalReference { get; init; }
    public required string KoreLedgerEntryId { get; init; }
    public string? DltAnchor { get; init; }

    /// <summary>
    /// Bank-side credit posting id — set when a verified bank-issued ack
    /// promoted the payment and the bank credit was posted to the
    /// beneficiary GL/account. Null when no bank credit posting exists.
    /// </summary>
    public string? BankCreditPostingId { get; set; }

    public required string FinalityLevel { get; set; }
    public DateTimeOffset IssuedAtUtc { get; init; } = DateTimeOffset.UtcNow;
}

/// <summary>Reconciliation outcome for one payment.</summary>
public sealed class ReconciliationOutcome
{
    public required string PaymentId { get; init; }
    public required string CorrelationId { get; init; }

    public bool PaymentIdMatch { get; set; }
    public bool CorrelationMatch { get; set; }
    public bool BeneficiaryMatch { get; set; }
    public bool DestinationMatch { get; set; }
    public bool AmountMatch { get; set; }
    public bool CurrencyMatch { get; set; }
    public bool ExternalReferenceMatch { get; set; }
    public bool KoreLedgerMatch { get; set; }

    /// <summary>Unexplained residual variance — must be exactly zero for FINAL.</summary>
    public decimal UnexplainedVariance { get; set; }

    public List<string> Mismatches { get; } = new();

    public bool Passed =>
        PaymentIdMatch && CorrelationMatch && BeneficiaryMatch && DestinationMatch &&
        AmountMatch && CurrencyMatch && ExternalReferenceMatch && KoreLedgerMatch &&
        UnexplainedVariance == 0m;
}
