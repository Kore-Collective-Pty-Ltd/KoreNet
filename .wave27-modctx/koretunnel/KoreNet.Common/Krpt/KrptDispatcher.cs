using System.Collections.Concurrent;
using System.Diagnostics;
using System.Diagnostics.Metrics;

namespace KoreNet.Common.Krpt;

/// <summary>
/// Why a dispatch did not execute. Distinguishing these matters: "nobody wrote it yet" and
/// "you are not allowed" are different facts, and collapsing them into one silent no-op is
/// how a catalog starts lying about what the system does.
/// </summary>
public enum KrptRefusalReason
{
    None = 0,
    NotImplemented,
    NotAuthorized,
    ObserveMode,
    UnknownTrigger,
    EvidenceMismatch,
}

public sealed record KrptDispatchResult
{
    public required string TriggerId { get; init; }
    public required string CorrelationId { get; init; }
    public required bool Executed { get; init; }
    public required KrptRefusalReason Refusal { get; init; }
    public string? Detail { get; init; }

    public static KrptDispatchResult Refuse(
        string triggerId, string correlationId, KrptRefusalReason reason, string detail) => new()
    {
        TriggerId = triggerId,
        CorrelationId = correlationId,
        Executed = false,
        Refusal = reason,
        Detail = detail,
    };

    public static KrptDispatchResult Ran(string triggerId, string correlationId) => new()
    {
        TriggerId = triggerId,
        CorrelationId = correlationId,
        Executed = true,
        Refusal = KrptRefusalReason.None,
    };
}

/// <summary>
/// A handler for exactly one trigger. Implementing this is an assertion that the work is real;
/// there is deliberately no base class that returns success, because that is the shape that
/// produced fabricated confirmations elsewhere in this repository.
/// </summary>
public interface IKrptTriggerHandler
{
    string TriggerId { get; }

    Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default);
}

public sealed record KrptApprover
{
    public required string Identity { get; init; }

    /// <summary>Roles held by this approver, matched against the trigger's declared rbacRoles.</summary>
    public IReadOnlyList<string> Roles { get; init; } = [];
}

/// <summary>
/// Evidence that an authorized human or quorum approved this specific envelope. Authenticity is
/// the approval service's job; what is enforced here is that the shape of the approval matches
/// the tier the catalog declares - a single signature must never satisfy maker-checker.
/// </summary>
public sealed record KrptAuthorizationGrant
{
    public required string TriggerId { get; init; }
    public required string CorrelationId { get; init; }
    public required string ApprovalReference { get; init; }
    public required IReadOnlyList<KrptApprover> Approvers { get; init; }

    /// <summary>The maker. Required for MAKER_CHECKER, and excluded from approving anywhere.</summary>
    public string? RequestedBy { get; init; }
}

/// <summary>
/// How many distinct approvers a QUORUM trigger needs. Explicit rather than a literal in the
/// dispatcher, because the number is a policy decision and should be visible as one.
/// </summary>
public sealed record KrptApprovalPolicy
{
    public int QuorumSize { get; init; } = 3;

    /// <summary>Roles that satisfy LEGAL_AUTHORITY. Matched case-insensitively.</summary>
    public IReadOnlyList<string> LegalRoles { get; init; } = ["legal", "general-counsel", "legal-authority"];

    /// <summary>Roles that satisfy REGULATORY_AUTHORITY.</summary>
    public IReadOnlyList<string> RegulatoryRoles { get; init; } = ["regulator", "compliance", "regulatory-authority"];

    public static KrptApprovalPolicy Default { get; } = new();
}

/// <summary>
/// Resolves a trigger to its handler, or refuses with a reason. Every trigger in the catalog
/// resolves to something: a registered handler, or an explicit NotImplemented refusal. Silence
/// is not a possible outcome.
/// </summary>
public sealed class KrptDispatcher
{
    public const string MeterName = "KoreNet.Krpt.Dispatcher";
    private static readonly Meter DispatchMeter = new(MeterName, "1.0.0");
    private static readonly Counter<long> TriggerCount = DispatchMeter.CreateCounter<long>("krpt.trigger.count");
    private static readonly Counter<long> SuccessCount = DispatchMeter.CreateCounter<long>("krpt.success.count");
    private static readonly Counter<long> RefusalCount = DispatchMeter.CreateCounter<long>("krpt.blocked.count");
    private static readonly Counter<long> FailureCount = DispatchMeter.CreateCounter<long>("krpt.failure.count");
    private static readonly Histogram<double> Duration = DispatchMeter.CreateHistogram<double>("krpt.duration", "s");
    private readonly KrptTriggerRegistry _registry;
    private readonly KrptApprovalPolicy _policy;
    private readonly KrptApprovalGate? _approvalGate;
    private readonly ConcurrentDictionary<string, IKrptTriggerHandler> _handlers = new(StringComparer.Ordinal);

    public KrptDispatcher(
        KrptTriggerRegistry registry,
        IEnumerable<IKrptTriggerHandler>? handlers = null,
        KrptApprovalPolicy? policy = null,
        KrptApprovalGate? approvalGate = null)
    {
        _registry = registry;
        _policy = policy ?? KrptApprovalPolicy.Default;
        _approvalGate = approvalGate;

        foreach (var handler in handlers ?? [])
        {
            Register(handler);
        }
    }

    /// <summary>A handler for a trigger the catalog does not declare is a drift bug, not a feature.</summary>
    public void Register(IKrptTriggerHandler handler)
    {
        if (!_registry.TryGet(handler.TriggerId, out _))
        {
            throw new KrptRegistryException(
                $"Handler registered for '{handler.TriggerId}', which is not in the canonical catalog. " +
                "Add the trigger to config/krpt/canonical-trigger-catalog.json first.");
        }

        if (!_handlers.TryAdd(handler.TriggerId, handler))
        {
            throw new KrptRegistryException($"Duplicate handler for trigger '{handler.TriggerId}'.");
        }
    }

    public bool HasHandler(string triggerId) => _handlers.ContainsKey(triggerId);

    public IReadOnlyCollection<string> ImplementedTriggerIds => _handlers.Keys.ToArray();

    public IReadOnlyCollection<string> UnimplementedTriggerIds =>
        _registry.All.Where(s => !_handlers.ContainsKey(s.Id)).Select(s => s.Id).ToArray();

    public async Task<KrptDispatchResult> DispatchAsync(
        KrptEnvelope envelope,
        KrptAuthorizationGrant? grant = null,
        CancellationToken ct = default)
        => await DispatchAsync(envelope, grant, null, "{}", ct);

    public async Task<KrptDispatchResult> DispatchAsync(
        KrptEnvelope envelope,
        KrptAuthorizationGrant? grant,
        KrptApprovalEnvelope? approval,
        string parametersJson,
        CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var tag = new KeyValuePair<string, object?>("trigger.id",
            _registry.TryGet(envelope.TriggerId, out _) ? envelope.TriggerId : "unknown");
        var started = Stopwatch.GetTimestamp();
        KrptDispatchResult? result = null;
        TriggerCount.Add(1, tag);
        try
        {
            result = await DispatchCoreAsync(envelope, grant, approval, parametersJson, ct);
            return result;
        }
        finally
        {
            if (result is null) FailureCount.Add(1, tag);
            else if (result.Executed) SuccessCount.Add(1, tag);
            else RefusalCount.Add(1, tag,
                new KeyValuePair<string, object?>("refusal.reason", result.Refusal.ToString()));
            Duration.Record(Stopwatch.GetElapsedTime(started).TotalSeconds, tag);
        }
    }

    private async Task<KrptDispatchResult> DispatchCoreAsync(
        KrptEnvelope envelope, KrptAuthorizationGrant? grant, KrptApprovalEnvelope? approval,
        string parametersJson, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var correlationId = envelope.CorrelationId;

        if (!_registry.TryGet(envelope.TriggerId, out var spec))
        {
            return KrptDispatchResult.Refuse(
                envelope.TriggerId, correlationId, KrptRefusalReason.UnknownTrigger,
                "Trigger is not in the canonical catalog.");
        }

        // The catalog's explicit disabled state overrides handler presence, grants and
        // approval gates. No future registration can accidentally arm an unverified bank hold.
        if (!spec.Enabled)
        {
            return KrptDispatchResult.Refuse(
                spec.Id, correlationId, KrptRefusalReason.NotAuthorized,
                "TRIGGER_DISABLED_BY_CATALOG");
        }

        if (spec.IsGated)
        {
            // Signature first: an unsigned approval should never reach the tier rules, or a
            // forged grant with the right shape would look like a satisfied control.
            if (_approvalGate is not null)
            {
                if (grant is not null && approval is not null &&
                    (string.IsNullOrWhiteSpace(grant.ApprovalReference) ||
                     !string.Equals(grant.CorrelationId, correlationId, StringComparison.Ordinal) ||
                     !string.Equals(approval.CorrelationId, correlationId, StringComparison.Ordinal)))
                {
                    return KrptDispatchResult.Refuse(spec.Id, correlationId, KrptRefusalReason.NotAuthorized,
                        "Approval reference and correlation must bind to this dispatch.");
                }
                var envelopeRefusal = _approvalGate.Inspect(approval, spec, parametersJson);
                if (envelopeRefusal is not null)
                {
                    return KrptDispatchResult.Refuse(
                        spec.Id, correlationId, KrptRefusalReason.NotAuthorized, envelopeRefusal);
                }
            }

            var refusal = CheckAuthorization(spec, grant);
            if (refusal is not null)
            {
                return KrptDispatchResult.Refuse(
                    spec.Id, correlationId, KrptRefusalReason.NotAuthorized, refusal);
            }

            if (_approvalGate is null)
            {
                return KrptDispatchResult.Refuse(spec.Id, correlationId, KrptRefusalReason.NotAuthorized,
                    "No approval gate is configured; an unverified approval record cannot authorize execution.");
            }

        }
        else if (grant is not null && !string.Equals(grant.TriggerId, spec.Id, StringComparison.Ordinal))
        {
            return KrptDispatchResult.Refuse(
                spec.Id, correlationId, KrptRefusalReason.NotAuthorized,
                $"Approval was issued for '{grant.TriggerId}' and cannot authorize '{spec.Id}'.");
        }

        // Checked before the handler lookup: an unapproved gated trigger must report "not
        // authorized" whether or not someone has written the handler yet.
        if (!_handlers.TryGetValue(spec.Id, out var handler))
        {
            return KrptDispatchResult.Refuse(
                spec.Id, correlationId, KrptRefusalReason.NotImplemented,
                "Declared in the canonical catalog but no handler is registered. Failing closed.");
        }

        if (envelope.ExecutionMode == KrptExecutionMode.Observe)
        {
            return KrptDispatchResult.Refuse(
                spec.Id, correlationId, KrptRefusalReason.ObserveMode,
                "Execution mode is Observe; the handler was resolved but not run.");
        }

        // An OBSERVE-declared COMMAND is a state change the catalog has not authorised. Read-only
        // assertions on OBSERVE triggers stay permitted; taking the mode from the caller's envelope
        // alone would let any caller escalate one of those commands by asking for LiveExecution.
        if (spec.Kind == KrptKind.Command && spec.Mode == KrptExecutionMode.Observe)
        {
            return KrptDispatchResult.Refuse(
                spec.Id, correlationId, KrptRefusalReason.ObserveMode,
                $"The canonical catalog declares the command '{spec.Id}' as OBSERVE; a caller-selected " +
                "execution mode cannot escalate it.");
        }

        ct.ThrowIfCancellationRequested();
        if (spec.IsGated)
        {
            var refusal = _approvalGate!.Validate(approval, spec, parametersJson);
            if (refusal is not null)
                return KrptDispatchResult.Refuse(spec.Id, correlationId, KrptRefusalReason.NotAuthorized, refusal);
        }

        return await handler.HandleAsync(envelope, ct);
    }

    /// <summary>
    /// Returns a refusal reason, or null if the approval satisfies the declared tier. The tier
    /// determines the shape: one signature is enough for HUMAN_APPROVAL and is never enough for
    /// MAKER_CHECKER or QUORUM. Self-approval is refused everywhere.
    /// </summary>
    private string? CheckAuthorization(KrptTriggerSpec spec, KrptAuthorizationGrant? grant)
    {
        if (grant is null)
        {
            return $"Trigger requires {spec.Authorization} authorization and no approval was supplied.";
        }

        if (!string.Equals(grant.TriggerId, spec.Id, StringComparison.Ordinal))
        {
            return $"Approval was issued for '{grant.TriggerId}' and cannot authorize '{spec.Id}'.";
        }

        var approvers = grant.Approvers ?? [];

        if (approvers.Any(a => string.IsNullOrWhiteSpace(a.Identity)))
        {
            return "An approver has no identity; an anonymous approval is not an approval.";
        }

        var distinct = approvers
            .Select(a => a.Identity.Trim())
            .Where(i => i.Length > 0)
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .ToArray();

        if (distinct.Length == 0)
        {
            return "No approvers were supplied.";
        }

        // Counting signatures rather than people is how a single person approving twice passes
        // a two-signature control.
        if (distinct.Length != approvers.Count)
        {
            return "The same identity appears more than once; duplicate signatures do not add approvals.";
        }

        if (!string.IsNullOrWhiteSpace(grant.RequestedBy) &&
            distinct.Contains(grant.RequestedBy.Trim(), StringComparer.OrdinalIgnoreCase))
        {
            return $"'{grant.RequestedBy}' raised this request and cannot also approve it.";
        }

        switch (spec.Authorization)
        {
            case KrptAuthorization.MakerChecker:
                if (string.IsNullOrWhiteSpace(grant.RequestedBy))
                {
                    return "MAKER_CHECKER requires the maker to be recorded; without it there is " +
                           "nobody for the checker to be distinct from.";
                }

                if (distinct.Length < 1)
                {
                    return "MAKER_CHECKER requires a checker distinct from the maker.";
                }

                break;

            case KrptAuthorization.Quorum:
                if (distinct.Length < _policy.QuorumSize)
                {
                    return $"QUORUM requires {_policy.QuorumSize} distinct approvers; {distinct.Length} supplied.";
                }

                break;

            case KrptAuthorization.LegalAuthority:
                var hasLegal = approvers.Any(a =>
                    a.Roles.Any(r => _policy.LegalRoles.Contains(r, StringComparer.OrdinalIgnoreCase)));

                if (!hasLegal)
                {
                    return "LEGAL_AUTHORITY requires an approver holding a legal role; none of the " +
                           "supplied approvers does.";
                }

                break;

            case KrptAuthorization.RegulatoryAuthority:
                var hasRegulator = approvers.Any(a =>
                    a.Roles.Any(r => _policy.RegulatoryRoles.Contains(r, StringComparer.OrdinalIgnoreCase)));

                if (!hasRegulator)
                {
                    return "REGULATORY_AUTHORITY requires an approver holding a regulatory role; " +
                           "none of the supplied approvers does.";
                }

                break;
        }

        // A declared rbacRoles list is a requirement, not documentation.
        if (spec.RbacRoles.Count > 0)
        {
            var satisfied = approvers.Any(a =>
                a.Roles.Any(r => spec.RbacRoles.Contains(r, StringComparer.OrdinalIgnoreCase)));

            if (!satisfied)
            {
                return $"Trigger requires one of [{string.Join(", ", spec.RbacRoles)}]; no approver holds any.";
            }
        }

        return null;
    }
}
