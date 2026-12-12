using KoreNet.Common.Interfaces;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.TransactionGate.Connectors;

/// <summary>
/// Feature flag for the Quant settlement connector. Disabled is the only safe
/// production posture until vendor connectivity, institutional approval,
/// contract tests, and external finality evidence exist.
/// </summary>
public sealed class QuantConnectorOptions
{
    public const string SectionName = "SettlementConnectors:Quant";

    public bool Enabled { get; set; }
}

/// <summary>Canonical identifiers supplied before a connector admission decision.</summary>
public sealed record QuantConnectorRequest(
    string? KoreId,
    string? Uetr,
    string? CorrelationId,
    string? CausationId = null);

/// <summary>Fail-closed connector admission outcome. This type never represents settlement finality.</summary>
public sealed record QuantConnectorAdmissionResult(
    bool Allowed,
    string Code,
    string Reason,
    string CorrelationId)
{
    public static QuantConnectorAdmissionResult Reject(string code, string reason, string correlationId) =>
        new(false, code, reason, correlationId);
}

/// <summary>
/// Admission boundary for a future Quant/Overledger connector. Implementations
/// may classify and refuse traffic; they must never move money or mark settlement.
/// </summary>
public interface IQuantConnectorAdapter
{
    Task<QuantConnectorAdmissionResult> AdmitAsync(
        QuantConnectorRequest request,
        CancellationToken cancellationToken = default);
}

/// <summary>
/// Feature-flagged Quant adapter shell. It is deliberately fail-closed in both
/// states: disabled traffic is refused, and enabled traffic is refused because
/// no reviewed execution implementation or external finality evidence is wired.
/// </summary>
public sealed class FeatureFlaggedQuantConnectorAdapter : IQuantConnectorAdapter
{
    private const string ServiceName = "KoreNet.QuantConnectorAdapter";

    private readonly IOptionsMonitor<QuantConnectorOptions> _options;
    private readonly IErrorEventBus _errorBus;
    private readonly ILogger<FeatureFlaggedQuantConnectorAdapter> _logger;

    public FeatureFlaggedQuantConnectorAdapter(
        IOptionsMonitor<QuantConnectorOptions> options,
        IErrorEventBus errorBus,
        ILogger<FeatureFlaggedQuantConnectorAdapter> logger)
    {
        _options = options;
        _errorBus = errorBus;
        _logger = logger;
    }

    public Task<QuantConnectorAdmissionResult> AdmitAsync(
        QuantConnectorRequest request,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        var correlationId = string.IsNullOrWhiteSpace(request.CorrelationId) ? "missing-correlation-id" : request.CorrelationId;

        if (string.IsNullOrWhiteSpace(request.KoreId) && string.IsNullOrWhiteSpace(request.Uetr))
        {
            return RejectAsync(
                "QUANT_CANONICAL_IDENTITY_REQUIRED",
                "A KoreId or UETR is required before any settlement connector admission decision.",
                request,
                correlationId,
                cancellationToken);
        }

        if (string.IsNullOrWhiteSpace(request.CorrelationId))
        {
            return RejectAsync(
                "QUANT_CORRELATION_ID_REQUIRED",
                "A correlationId is required for connector audit evidence.",
                request,
                correlationId,
                cancellationToken);
        }

        if (!_options.CurrentValue.Enabled)
        {
            return RejectAsync(
                "QUANT_CONNECTOR_DISABLED",
                "Quant connector is feature-flagged disabled; no admission or execution is permitted.",
                request,
                correlationId,
                cancellationToken);
        }

        return RejectAsync(
            "QUANT_CONNECTOR_NOT_IMPLEMENTED",
            "Quant execution is not implemented or independently evidenced; enabled configuration cannot authorize settlement.",
            request,
            correlationId,
            cancellationToken);
    }

    /// <summary>
    /// Refuse admission and emit the declared audit event. Event publication is
    /// best-effort because the decision is already fail-closed; publication failure
    /// is logged critically rather than silently swallowed or converted into approval.
    /// </summary>
    private async Task<QuantConnectorAdmissionResult> RejectAsync(
        string code,
        string reason,
        QuantConnectorRequest request,
        string correlationId,
        CancellationToken cancellationToken)
    {
        var result = QuantConnectorAdmissionResult.Reject(code, reason, correlationId);
        var errorEvent = new ErrorEvent
        {
            ServiceName = ServiceName,
            Operation = "QuantConnectorAdmission",
            ErrorMessage = $"{code}: {reason}",
            Severity = "Warning",
            CorrelationId = correlationId,
            CausationId = string.IsNullOrWhiteSpace(request.CausationId) ? correlationId : request.CausationId,
            TransactionId = request.Uetr,
            KoreId = request.KoreId,
            Timestamp = DateTime.UtcNow
        };
        errorEvent.Metadata["eventType"] = "settlement.connector.admission.refused";
        errorEvent.Metadata["connectorId"] = "QUANT";
        errorEvent.Metadata["code"] = code;
        errorEvent.Metadata["executionAuthority"] = "NONE";
        errorEvent.Metadata["movesMoney"] = "false";
        errorEvent.Metadata["mutatesLedger"] = "false";
        errorEvent.Metadata["shadowModeOnly"] = "true";
        errorEvent.Metadata["featureFlagEnabled"] = _options.CurrentValue.Enabled ? "true" : "false";

        try
        {
            await _errorBus.PublishErrorAsync(errorEvent, cancellationToken);
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            _logger.LogCritical(ex,
                "Failed to publish Quant connector admission refusal {Code} for correlation {CorrelationId}",
                code,
                correlationId);
        }

        return result;
    }
}
