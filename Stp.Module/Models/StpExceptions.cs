namespace Stp.Module.Models;

/// <summary>
/// Deterministic exception raised instead of any discretionary hold. Every
/// refusal carries a machine-readable code from the handoff taxonomy, the
/// offending field/rule, and is safe to return verbatim to the caller.
/// </summary>
public sealed class StpException : Exception
{
    public string Code { get; }
    public string? Field { get; }

    public StpException(string code, string message, string? field = null)
        : base($"{code}: {message}")
    {
        Code = code;
        Field = field;
    }

    public static StpException Duplicate(string idempotencyKey) =>
        new(StpExceptionStates.REJECT_DUPLICATE,
            $"idempotencyKey '{idempotencyKey}' already processed", nameof(CanonicalTransfer.IdempotencyKey));

    public static StpException InsufficientFunds(string account, decimal required, decimal available) =>
        new(StpExceptionStates.REJECT_INSUFFICIENT_FUNDS,
            $"funding source '{account}' has {available}, requires {required}", nameof(CanonicalTransfer.Funding));

    public static StpException Beneficiary(string reason) =>
        new(StpExceptionStates.REJECT_BENEFICIARY, reason, nameof(CanonicalTransfer.Beneficiary));

    public static StpException Destination(string reason) =>
        new(StpExceptionStates.REJECT_DESTINATION, reason, nameof(CanonicalTransfer.Destination));

    public static StpException RoutingData(string missing) =>
        new(StpExceptionStates.REJECT_ROUTING_DATA,
            $"mandatory routing field(s) missing: {missing}", nameof(CanonicalTransfer.RoutingAttributes));

    public static StpException Compliance(string reason) =>
        new(StpExceptionStates.COMPLIANCE_EXCEPTION, reason);

    public static StpException ExternalRejected(string reason) =>
        new(StpExceptionStates.FAILED_EXTERNAL, reason);

    public static StpException NetworkFailed(string reason) =>
        new(StpExceptionStates.FAILED_NETWORK, reason);

    public static StpException ReconciliationMismatch(string detail) =>
        new(StpExceptionStates.RECONCILIATION_EXCEPTION, detail);

    public static StpException NoRoute(string detail) =>
        new(StpExceptionStates.REJECT_NO_ROUTE, detail, nameof(CanonicalTransfer.PreferredRail));

    public static StpException Presettlement(string detail) =>
        new(StpExceptionStates.REJECT_PRESERTTLEMENT, detail, nameof(CanonicalTransfer.Funding));
}

/// <summary>Result envelope for an STP execution — never throws for expected exceptions.</summary>
public sealed class StpResult
{
    public bool Executed { get; init; }
    public bool IsDuplicate { get; init; }
    public string? PaymentId { get; init; }
    public string? CorrelationId { get; init; }
    public string? State { get; init; }
    public string? FinalityLevel { get; init; }
    public string? SelectedRail { get; init; }
    public string? SelectedProvider { get; init; }
    public string? ExternalReference { get; init; }
    public string? ExceptionCode { get; init; }
    public string? ExceptionDetail { get; init; }
    public string? SettlementReceiptRef { get; init; }

    public static StpResult FromException(CanonicalTransfer t, StpException ex) => new()
    {
        Executed = false,
        PaymentId = t.PaymentId,
        CorrelationId = t.CorrelationId,
        State = ex.Code,
        ExceptionCode = ex.Code,
        ExceptionDetail = ex.Message
    };
}
