using System.Text.Json.Serialization;
using Fabric.Data.Entities.Teams;

namespace KoreNet.Teams.CardProgramGates;

/// <summary>
/// Evidence register for the card-program gates (spec §18 EVIDENCE_UPLOADED →
/// VALIDATE_EVIDENCE → UPDATE_REGISTER → RECONCILE). Implementations must
/// return only validated, reconciled evidence; they never grant approval.
/// </summary>
public interface ICardProgramEvidenceProvider
{
    Task<BinGoLiveEvidence> GetBinGoLiveEvidenceAsync(string programId, CancellationToken cancellationToken);

    Task<CardActivationEvidence> GetCardActivationEvidenceAsync(string programId, CancellationToken cancellationToken);
}

/// <summary>BIN go-live instruction sent to the authorized production deployment route.</summary>
public sealed record BinGoLiveExecutionRequest(
    string ProgramId,
    string BinReference,
    string ConfigurationId,
    string ConfigurationSha256,
    string ApprovalReference,
    string IdempotencyKey,
    Guid CorrelationId);

/// <summary>Runtime receipt returned by an authorized production route.</summary>
public sealed class ProductionExecutionReceipt
{
    [JsonPropertyName("receiptId")] public string ReceiptId { get; init; } = string.Empty;
    [JsonPropertyName("route")] public string Route { get; init; } = string.Empty;
    [JsonPropertyName("idempotencyKey")] public string IdempotencyKey { get; init; } = string.Empty;
    [JsonPropertyName("accepted")] public bool Accepted { get; init; }
    [JsonPropertyName("configurationSha256")] public string? ConfigurationSha256 { get; init; }
    [JsonPropertyName("approvalReference")] public string? ApprovalReference { get; init; }
    [JsonPropertyName("issuedAtUtc")] public DateTime IssuedAtUtc { get; init; }
    [JsonPropertyName("detail")] public string? Detail { get; init; }
    [JsonPropertyName("verified")] public bool Verified { get; init; }
    [JsonPropertyName("verificationDetail")] public string? VerificationDetail { get; init; }
    [JsonPropertyName("verifiedAtUtc")] public DateTime? VerifiedAtUtc { get; init; }
}

/// <summary>Outcome of verifying a receipt against the authoritative runtime.</summary>
public sealed record ReceiptVerification(bool Verified, string? Detail);

/// <summary>
/// Bryan Maiden's authorized production deployment route for BIN go-live. An
/// implementation must traverse the governed execution path (runbook executor
/// confirmation gate, PNR preflight and kill-switch) and must be idempotent on
/// <see cref="BinGoLiveExecutionRequest.IdempotencyKey"/>.
/// </summary>
public interface IBinProductionDeploymentRoute
{
    Task<ProductionExecutionReceipt> ExecuteGoLiveAsync(BinGoLiveExecutionRequest request, CancellationToken cancellationToken);

    /// <summary>Looks up a prior execution by idempotency key; null when the route has no record of it.</summary>
    Task<ProductionExecutionReceipt?> FindReceiptAsync(string idempotencyKey, CancellationToken cancellationToken);

    /// <summary>Verifies the receipt against the authoritative production runtime.</summary>
    Task<ReceiptVerification> VerifyReceiptAsync(ProductionExecutionReceipt receipt, Guid correlationId, CancellationToken cancellationToken);
}

/// <summary>Activation instruction for one card (token reference only).</summary>
public sealed record CardActivationInstruction(
    string ProgramId,
    string BatchId,
    string BinReference,
    string CardReference,
    string FundingSourceReference,
    string ApprovalReference,
    string IdempotencyKey,
    Guid CorrelationId);

/// <summary>Processor receipt for one card activation.</summary>
public sealed class CardActivationReceipt
{
    [JsonPropertyName("receiptId")] public string ReceiptId { get; init; } = string.Empty;
    [JsonPropertyName("cardReference")] public string CardReference { get; init; } = string.Empty;
    [JsonPropertyName("idempotencyKey")] public string IdempotencyKey { get; init; } = string.Empty;
    [JsonPropertyName("success")] public bool Success { get; init; }
    [JsonPropertyName("processorReference")] public string? ProcessorReference { get; init; }
    [JsonPropertyName("failureCode")] public string? FailureCode { get; init; }
    [JsonPropertyName("detail")] public string? Detail { get; init; }
    [JsonPropertyName("issuedAtUtc")] public DateTime IssuedAtUtc { get; init; }
}

/// <summary>Approved issuer/processor activation interface. Must be idempotent on the instruction key.</summary>
public interface ICardActivationProcessor
{
    Task<CardActivationReceipt> ActivateCardAsync(CardActivationInstruction instruction, CancellationToken cancellationToken);

    Task<CardActivationReceipt?> FindReceiptAsync(string idempotencyKey, CancellationToken cancellationToken);

    Task<ReceiptVerification> VerifyReceiptAsync(CardActivationReceipt receipt, Guid correlationId, CancellationToken cancellationToken);
}

/// <summary>KoreOne card lifecycle register — updated only for verified activations.</summary>
public interface ICardLifecycleRegister
{
    Task MarkActivatedAsync(string programId, string cardReference, CardActivationReceipt receipt,
        string approvalReference, Guid correlationId, CancellationToken cancellationToken);
}

/// <summary>Durable gate state and audit emission.</summary>
public interface ICardProgramGateStore
{
    Task<TeamsCardProgramGateEntity> GetOrCreateAsync(CardProgramGateKind kind, string programId, CancellationToken cancellationToken);

    Task<TeamsCardProgramGateEntity?> FindAsync(CardProgramGateKind kind, string programId, CancellationToken cancellationToken);

    /// <summary>Persists the row; throws <see cref="CardProgramGateConcurrencyException"/> when another writer won.</summary>
    Task SaveAsync(TeamsCardProgramGateEntity gate, CancellationToken cancellationToken);

    /// <summary>
    /// Writes a structured audit event to the Teams audit log; the outbox fans
    /// it out to Service Bus. Failures (<paramref name="success"/> = false) are
    /// routed as error events.
    /// </summary>
    Task AuditAsync(string action, Guid correlationId, bool success, string? actor, object payload,
        string? errorCode, CancellationToken cancellationToken);
}

public sealed class CardProgramGateConcurrencyException(string message) : InvalidOperationException(message);

/// <summary>Configuration for the card-program approval gates (section <c>CardProgramGates</c>).</summary>
public sealed class CardProgramGateOptions
{
    public const string SectionName = "CardProgramGates";

    /// <summary>Entra object id of the accountable approver (Bryan Maiden). Required — gates fail closed without it.</summary>
    public string AuthorizedApproverAadId { get; set; } = string.Empty;

    public string AuthorizedApproverDisplayName { get; set; } = "Bryan Maiden";

    public string RequestingAgentId { get; set; } = "koreone-card-program-gates";

    public string RequestingAgentName { get; set; } = "KoreOne Card Program Approval Gates";

    /// <summary>Entra object id the gate raises requests as; must differ from the approver (separation of duties).</summary>
    public string RequestedByAadId { get; set; } = string.Empty;

    public string RequestedByDisplayName { get; set; } = "KoreOne Card Program Gate Orchestrator";

    public int BinApprovalValidityMinutes { get; set; } = 72 * 60;

    public int CardApprovalValidityMinutes { get; set; } = 24 * 60;

    /// <summary>BIN configuration setting keys that may change without invalidating an approval.</summary>
    public List<string> BinApprovedChangeScope { get; set; } = new();

    /// <summary>Card programs watched by the automated workflow monitor.</summary>
    public List<string> ProgramIds { get; set; } = new();

    public bool MonitorEnabled { get; set; } = true;

    public int MonitorIntervalSeconds { get; set; } = 300;

    /// <summary>Raise the M365 approval request automatically once a gate is READY.</summary>
    public bool AutoRequestApproval { get; set; } = true;

    /// <summary>Trigger the authorized production route automatically once an approval verifies.</summary>
    public bool AutoExecuteOnApproval { get; set; } = true;
}

/// <summary>Fail-closed default: no production route bound — execution is refused.</summary>
public sealed class UnconfiguredBinProductionDeploymentRoute : IBinProductionDeploymentRoute
{
    public Task<ProductionExecutionReceipt> ExecuteGoLiveAsync(BinGoLiveExecutionRequest request, CancellationToken cancellationToken)
        => throw new CardProgramRouteUnavailableException("No authorized BIN production deployment route is configured");

    public Task<ProductionExecutionReceipt?> FindReceiptAsync(string idempotencyKey, CancellationToken cancellationToken)
        => throw new CardProgramRouteUnavailableException("No authorized BIN production deployment route is configured");

    public Task<ReceiptVerification> VerifyReceiptAsync(ProductionExecutionReceipt receipt, Guid correlationId, CancellationToken cancellationToken)
        => Task.FromResult(new ReceiptVerification(false, "No authoritative runtime verifier is configured"));
}

/// <summary>Fail-closed default: no issuer/processor interface bound — activation is refused.</summary>
public sealed class UnconfiguredCardActivationProcessor : ICardActivationProcessor
{
    public Task<CardActivationReceipt> ActivateCardAsync(CardActivationInstruction instruction, CancellationToken cancellationToken)
        => throw new CardProgramRouteUnavailableException("No approved issuer/processor activation interface is configured");

    public Task<CardActivationReceipt?> FindReceiptAsync(string idempotencyKey, CancellationToken cancellationToken)
        => throw new CardProgramRouteUnavailableException("No approved issuer/processor activation interface is configured");

    public Task<ReceiptVerification> VerifyReceiptAsync(CardActivationReceipt receipt, Guid correlationId, CancellationToken cancellationToken)
        => Task.FromResult(new ReceiptVerification(false, "No authoritative processor verifier is configured"));
}

/// <summary>Fail-closed default: no lifecycle register bound.</summary>
public sealed class UnconfiguredCardLifecycleRegister : ICardLifecycleRegister
{
    public Task MarkActivatedAsync(string programId, string cardReference, CardActivationReceipt receipt,
        string approvalReference, Guid correlationId, CancellationToken cancellationToken)
        => throw new CardProgramRouteUnavailableException("No KoreOne card lifecycle register is configured");
}

/// <summary>The authorized execution route is not reachable or not configured. Never treated as success.</summary>
public sealed class CardProgramRouteUnavailableException(string message) : InvalidOperationException(message);
