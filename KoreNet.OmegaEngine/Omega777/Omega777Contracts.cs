using System.Collections.Concurrent;
using Microsoft.Extensions.Logging;

namespace KoreNet.OmegaEngine.Omega777;

/// <summary>Which path caused the outbound instruction. Every path traverses the same gate.</summary>
public enum ExecutionPath { Operator, Api, Scheduled, Retry, Recovery }

/// <summary>
/// One outbound payment instruction as it reaches the final execution boundary.
/// <see cref="InstructionId"/> is the TRN: it is minted once and stays stable
/// across dispatch, restart, failover and replay. <see cref="VerifiedSigners"/>
/// holds only signer identities whose signatures were verified upstream — the
/// gate never accepts self-asserted signers and never infers one.
/// </summary>
public sealed record OutboundInstruction(
    string InstructionId,
    string CorrelationId,
    string? AuthenticatedInstitutionId,
    string RouteId,
    string Rail,
    string Currency,
    decimal Amount,
    string BeneficiaryAccount,
    IReadOnlyList<string> VerifiedSigners,
    ExecutionPath Path,
    string? Uetr = null)
{
    /// <summary>Stable idempotency key presented to the bank on every attempt.</summary>
    public string IdempotencyKey => $"omega777:{InstructionId}";
}

/// <summary>Canonical control names recorded on every audit entry.</summary>
public static class Omega777Controls
{
    public const string InstructionValidity = "Omega777.InstructionValidity";
    public const string SupremeRouteActivation = "OmegaSupreme.RouteActivation";
    public const string SupremeReleaseBinding = "OmegaSupreme.ReleaseBinding";
    public const string AssuranceRouteCondition = "OmegaAssurance.RouteCondition";
    public const string SovereignMandate = "OmegaSovereign.Mandate";
    public const string SovereignCumulativeLimit = "OmegaSovereign.CumulativeLimit";
    public const string EternalJournal = "OmegaEternal.InstructionJournal";
}

/// <summary>Outcome of one control. Reasons name the failed condition, never credentials or signatures.</summary>
public sealed record ControlDecision(bool Allowed, string Control, string Reason)
{
    public static ControlDecision Allow(string control) => new(true, control, "satisfied");
    public static ControlDecision Deny(string control, string reason) => new(false, control, reason);
}

/// <summary>Composite authorization at the outbound boundary.</summary>
public sealed record OutboundAuthorization(bool Allowed, IReadOnlyList<ControlDecision> Decisions, string? MandateId)
{
    public ControlDecision? FailedControl => Decisions.FirstOrDefault(d => !d.Allowed);
}

/// <summary>
/// Audit record for a control decision. Carries identifiers and the failed
/// condition only — no signatures, keys, tokens or account credentials.
/// </summary>
public sealed record Omega777AuditRecord(
    string InstructionId,
    string CorrelationId,
    ExecutionPath Path,
    string RouteId,
    bool Allowed,
    string Control,
    string Reason,
    DateTimeOffset RecordedAtUtc,
    string? ErrorTopic);

public interface IOmega777AuditSink
{
    Task RecordAsync(Omega777AuditRecord record, CancellationToken ct = default);
}

/// <summary>Thread-safe in-memory audit sink (hosts without a durable sink, and tests).</summary>
public sealed class InMemoryOmega777AuditSink : IOmega777AuditSink
{
    private readonly ConcurrentQueue<Omega777AuditRecord> _records = new();

    public IReadOnlyList<Omega777AuditRecord> Records => _records.ToArray();

    public Task RecordAsync(Omega777AuditRecord record, CancellationToken ct = default)
    {
        _records.Enqueue(record);
        return Task.CompletedTask;
    }
}

/// <summary>
/// Structured-log audit sink. Denials are logged at HIGH severity with the
/// mapped error topic so the existing log→EventBus forwarding routes them.
/// </summary>
public sealed class LoggingOmega777AuditSink(ILogger<LoggingOmega777AuditSink> logger) : IOmega777AuditSink
{
    public Task RecordAsync(Omega777AuditRecord r, CancellationToken ct = default)
    {
        if (r.Allowed)
        {
            logger.LogInformation(
                "omega777.control.allowed instructionId={InstructionId} correlationId={CorrelationId} path={Path} route={RouteId} control={Control}",
                r.InstructionId, r.CorrelationId, r.Path, r.RouteId, r.Control);
        }
        else
        {
            logger.LogError(
                "HIGH omega777.control.denied instructionId={InstructionId} correlationId={CorrelationId} path={Path} route={RouteId} control={Control} reason={Reason} errorTopic={ErrorTopic}",
                r.InstructionId, r.CorrelationId, r.Path, r.RouteId, r.Control, r.Reason, r.ErrorTopic);
        }
        return Task.CompletedTask;
    }
}

/// <summary>
/// The release actually running in this process. Supplied by the host from
/// deployment metadata — a caller can never claim a different digest.
/// </summary>
public interface IRuntimeReleaseIdentity
{
    string ReleaseDigest { get; }
    string Environment { get; }
}

public sealed record RuntimeReleaseIdentity(string ReleaseDigest, string Environment) : IRuntimeReleaseIdentity;
