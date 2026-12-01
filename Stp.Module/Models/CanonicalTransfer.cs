namespace Stp.Module.Models;

/// <summary>
/// Canonical Kore transfer instruction. Every Kore-originated transfer flows
/// through this shape. Required fields per handoff:
/// paymentId, correlationId, idempotencyKey, beneficialHolderKoreId,
/// legalBeneficiary, approvedDestination, amount, currency, fundingSource.
///
/// The economic instruction (beneficiary + approved destination + amount +
/// currency) is immutable after authorization: failover may change rail or
/// provider, never beneficiary or destination. A destination change is a NEW
/// transfer requiring new validation.
/// </summary>
public sealed class CanonicalTransfer
{
    /// <summary>Unique economic-transfer identifier.</summary>
    public required string PaymentId { get; init; }

    /// <summary>End-to-end trace identifier, propagated to every event and adapter call.</summary>
    public required string CorrelationId { get; init; }

    /// <summary>Deduplication key. Persisted before any external submission.</summary>
    public required string IdempotencyKey { get; init; }

    /// <summary>KoreID of the beneficial holder, resolved before routing.</summary>
    public required string BeneficialHolderKoreId { get; init; }

    /// <summary>Legal beneficiary — the party the funds legally belong to.</summary>
    public required LegalBeneficiary Beneficiary { get; init; }

    /// <summary>Pre-approved destination (bank account or DLT wallet). Locked after validation.</summary>
    public required ApprovedDestination Destination { get; init; }

    /// <summary>Amount. Decimal only — never float/double for money.</summary>
    public required decimal Amount { get; init; }

    /// <summary>ISO 4217 currency, or approved asset code for DLT rails.</summary>
    public required string Currency { get; init; }

    /// <summary>Source of the funds (vault/account/funding identity).</summary>
    public required FundingSource Funding { get; init; }

    /// <summary>Requested rail. Null → route engine selects automatically.</summary>
    public string? PreferredRail { get; init; }

    /// <summary>Optional source-of-funds evidence reference where required by policy.</summary>
    public string? SourceOfFundsEvidenceRef { get; init; }

    /// <summary>Optional rail-specific routing attributes (BIC, IBAN, wallet network, etc.).</summary>
    public Dictionary<string, string> RoutingAttributes { get; init; } = new();

    /// <summary>State at creation. Always RECEIVED — intake never skips validation.</summary>
    public string State { get; internal set; } = StpStates.RECEIVED;

    public DateTimeOffset CreatedAtUtc { get; init; } = DateTimeOffset.UtcNow;

    /// <summary>Rail actually used (set by routing; may differ from PreferredRail on failover).</summary>
    public string? SelectedRail { get; internal set; }

    /// <summary>Provider inside the selected rail (may change on failover).</summary>
    public string? SelectedProvider { get; internal set; }

    /// <summary>Attempt ledger — one entry per rail/provider tried, for failover evidence.</summary>
    public List<RouteAttempt> RouteAttempts { get; } = new();

    /// <summary>External reference (UETR, provider id, tx hash) captured at submission.</summary>
    public string? ExternalReference { get; internal set; }
}

public sealed class LegalBeneficiary
{
    /// <summary>Registered beneficiary identifier.</summary>
    public required string BeneficiaryId { get; init; }

    /// <summary>Full legal name.</summary>
    public required string LegalName { get; init; }

    /// <summary>Beneficiary's own KoreID where applicable (internal transfers).</summary>
    public string? KoreId { get; init; }
}

/// <summary>
/// A destination approved by beneficiary-control validation. Once locked, neither
/// failover nor retries may substitute it; a new destination requires new validation.
/// </summary>
public sealed class ApprovedDestination
{
    /// <summary>Destination kind: BANK_ACCOUNT or DLT_WALLET.</summary>
    public required string Kind { get; init; }

    /// <summary>Opaque destination identifier (account number, IBAN, wallet address).</summary>
    public required string Address { get; init; }

    /// <summary>Bank routing identifiers (BIC, sort code, ABA, branch code) where applicable.</summary>
    public Dictionary<string, string> BankIdentifiers { get; init; } = new();

    /// <summary>DLT network (e.g. ETHEREUM, BITCOIN) where applicable.</summary>
    public string? DltNetwork { get; init; }

    /// <summary>DLT asset (e.g. USDT-ERC20) where applicable.</summary>
    public string? DltAsset { get; init; }

    /// <summary>True once beneficiary-control validation has approved this destination.</summary>
    public bool IsApproved { get; init; }

    public static class Kinds
    {
        public const string BankAccount = "BANK_ACCOUNT";
        public const string DltWallet = "DLT_WALLET";
    }
}

public sealed class FundingSource
{
    /// <summary>Vault/account supplying the funds.</summary>
    public required string SourceAccountId { get; init; }

    /// <summary>Funding kind: VAULT, NOSTRO, LEDGER, CARD_FUNDING.</summary>
    public required string Kind { get; init; } = "VAULT";

    /// <summary>Whether source-of-funds evidence is mandated for this funding kind.</summary>
    public bool RequiresSourceOfFundsEvidence { get; init; }
}

/// <summary>One routing attempt — rail/provider pair actually tried.</summary>
public sealed class RouteAttempt
{
    public required string Rail { get; init; }
    public required string Provider { get; init; }
    public DateTimeOffset AttemptedAtUtc { get; init; } = DateTimeOffset.UtcNow;
    public string? Outcome { get; set; }
    public string? ExternalReference { get; set; }
}
