using System.Text.Json.Serialization;

namespace KoreNet.Governance.Models;

/// <summary>
/// Full transaction context passed through the governance pipeline.
/// Every financial operation must have a populated TransactionContext before evaluation.
/// </summary>
public sealed class TransactionContext
{
    /// <summary>Unique transaction identifier.</summary>
    public string TransactionId { get; set; } = string.Empty;

    /// <summary>Distributed tracing correlation identifier.</summary>
    public string CorrelationId { get; set; } = string.Empty;

    /// <summary>Idempotency key to prevent duplicate processing.</summary>
    public string IdempotencyKey { get; set; } = string.Empty;

    /// <summary>Type of operation (Transfer, Settlement, VaultRelease, TreasuryMovement, etc.).</summary>
    public string OperationType { get; set; } = string.Empty;

    /// <summary>Channel through which the request originated (API, Mobile, Internal, Scheduler, etc.).</summary>
    public string Channel { get; set; } = string.Empty;

    /// <summary>Source system that initiated the transaction.</summary>
    public string SourceSystem { get; set; } = string.Empty;

    // --- Account/Vault/Wallet/Ledger References ---

    /// <summary>Source account identifier.</summary>
    public string? SourceAccountId { get; set; }

    /// <summary>Source vault identifier.</summary>
    public string? SourceVaultId { get; set; }

    /// <summary>Source wallet address.</summary>
    public string? SourceWalletAddress { get; set; }

    /// <summary>Source ledger identifier.</summary>
    public string? SourceLedgerId { get; set; }

    /// <summary>Destination account identifier.</summary>
    public string? DestinationAccountId { get; set; }

    /// <summary>Destination vault identifier.</summary>
    public string? DestinationVaultId { get; set; }

    /// <summary>Destination wallet address.</summary>
    public string? DestinationWalletAddress { get; set; }

    /// <summary>Destination ledger identifier.</summary>
    public string? DestinationLedgerId { get; set; }

    // --- Counterparty ---

    /// <summary>Counterparty institution or entity identifier.</summary>
    public string? CounterpartyId { get; set; }

    /// <summary>Counterparty name.</summary>
    public string? CounterpartyName { get; set; }

    /// <summary>Counterparty SWIFT BIC.</summary>
    public string? CounterpartyBic { get; set; }

    /// <summary>Counterparty jurisdiction/country code (ISO 3166).</summary>
    public string? CounterpartyCountry { get; set; }

    // --- Financial Details ---

    /// <summary>ISO 4217 currency code.</summary>
    public string Currency { get; set; } = string.Empty;

    /// <summary>Transaction amount.</summary>
    public decimal Amount { get; set; }

    /// <summary>Settlement currency if different from transaction currency.</summary>
    public string? SettlementCurrency { get; set; }

    /// <summary>Settlement amount if different from transaction amount.</summary>
    public decimal? SettlementAmount { get; set; }

    // --- Corridor / Rail ---

    /// <summary>Corridor code (e.g., ZA-US, ZA-GB, INTERNAL).</summary>
    public string? CorridorCode { get; set; }

    /// <summary>Payment rail (SWIFT, ACH, RTC, Blockchain, Internal, etc.).</summary>
    public string? PaymentRail { get; set; }

    // --- Treasury Context ---

    /// <summary>Treasury pool identifier if applicable.</summary>
    public string? TreasuryPoolId { get; set; }

    /// <summary>Treasury operation type.</summary>
    public string? TreasuryOperationType { get; set; }

    // --- Settlement ---

    /// <summary>Settlement method (Gross, Net, DVP, PVP, etc.).</summary>
    public string? SettlementMethod { get; set; }

    /// <summary>UETR (Unique End-to-End Transaction Reference) for SWIFT.</summary>
    public string? Uetr { get; set; }

    // --- Collateral / Reserve ---

    /// <summary>Collateral vault identifier.</summary>
    public string? CollateralVaultId { get; set; }

    /// <summary>Required collateral amount.</summary>
    public decimal? CollateralAmount { get; set; }

    /// <summary>Reserve pool identifier.</summary>
    public string? ReservePoolId { get; set; }

    // --- Policy ---

    /// <summary>Policy context identifier for rule evaluation.</summary>
    public string? PolicyContextId { get; set; }

    /// <summary>Specific policy overrides requested.</summary>
    public List<string> PolicyOverrides { get; set; } = new();

    // --- Actor / Identity ---

    /// <summary>Actor user identifier.</summary>
    public string? ActorUserId { get; set; }

    /// <summary>Actor service identity (for service-to-service calls).</summary>
    public string? ActorServiceId { get; set; }

    /// <summary>KoreID of the initiating party.</summary>
    public string? KoreId { get; set; }

    /// <summary>KorePassport identifier.</summary>
    public string? KorePassportId { get; set; }

    // --- Timestamps ---

    /// <summary>When the transaction was initiated.</summary>
    public DateTimeOffset InitiatedAtUtc { get; set; } = DateTimeOffset.UtcNow;

    /// <summary>When the context was built for governance evaluation.</summary>
    public DateTimeOffset ContextBuiltAtUtc { get; set; } = DateTimeOffset.UtcNow;

    // --- State ---

    /// <summary>Current transaction state.</summary>
    public string CurrentState { get; set; } = "Initiated";

    /// <summary>Whether this is a revalidation pass (settlement release gate).</summary>
    public bool IsRevalidation { get; set; }

    /// <summary>Previous governance evaluation ID if this is a revalidation.</summary>
    public string? PreviousEvaluationId { get; set; }

    // --- Risk Markers ---

    /// <summary>Risk markers attached to this transaction by upstream systems.</summary>
    public List<string> RiskMarkers { get; set; } = new();

    /// <summary>Sanctions screening status from upstream compliance.</summary>
    public string? SanctionsScreeningStatus { get; set; }

    /// <summary>AML risk score if available.</summary>
    public decimal? AmlRiskScore { get; set; }

    // --- Metadata ---

    /// <summary>Additional metadata key-value pairs.</summary>
    public Dictionary<string, string> Metadata { get; set; } = new();

    /// <summary>Execution host identity for audit purposes.</summary>
    public string? ExecutionHost { get; set; }
}
