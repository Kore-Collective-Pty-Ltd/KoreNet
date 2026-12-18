using System.Collections.Concurrent;
using System.Text.Json;
using Azure.Messaging.ServiceBus;

namespace KoreNet.OmegaEngine.Omega777;

/// <summary>Route-critical conditions already defined for route approval.</summary>
public enum RouteCondition { CertificateIdentity, HostKeyIdentity, MandateStatus, RouteHealth }

/// <summary>A continuous observation of one route condition, with its evidence reference.</summary>
public sealed record RouteObservation(
    string RouteId,
    RouteCondition Condition,
    string ObservedValue,
    DateTimeOffset ObservedAtUtc,
    string EvidenceRef,
    string? SubjectRef = null);

/// <summary>
/// A failed approval condition. Carries the route, the failed condition, the
/// observation time and the evidence reference — never the certificate or key.
/// </summary>
public sealed record RouteAssuranceFinding(
    string FindingId,
    string RouteId,
    RouteCondition FailedCondition,
    string Expected,
    string Observed,
    DateTimeOffset ObservedAtUtc,
    string EvidenceRef,
    DateTimeOffset? ClearedAtUtc = null,
    string? ClearingEvidenceRef = null)
{
    public bool IsOpen => ClearedAtUtc is null;
}

public interface IRouteFindingStore
{
    Task AddAsync(RouteAssuranceFinding finding, CancellationToken ct = default);
    Task<IReadOnlyList<RouteAssuranceFinding>> GetOpenAsync(string routeId, CancellationToken ct = default);
    Task<IReadOnlyList<RouteAssuranceFinding>> GetAllAsync(string routeId, CancellationToken ct = default);
    Task ClearAsync(string findingId, DateTimeOffset clearedAtUtc, string evidenceRef, CancellationToken ct = default);
}

public sealed class InMemoryRouteFindingStore : IRouteFindingStore
{
    private readonly ConcurrentDictionary<string, RouteAssuranceFinding> _findings = new(StringComparer.Ordinal);

    public Task AddAsync(RouteAssuranceFinding finding, CancellationToken ct = default)
    {
        if (!_findings.TryAdd(finding.FindingId, finding))
            throw new InvalidOperationException($"finding {finding.FindingId} already recorded");
        return Task.CompletedTask;
    }

    public Task<IReadOnlyList<RouteAssuranceFinding>> GetOpenAsync(string routeId, CancellationToken ct = default) =>
        Task.FromResult<IReadOnlyList<RouteAssuranceFinding>>(
            _findings.Values.Where(f => f.RouteId == routeId && f.IsOpen).OrderBy(f => f.ObservedAtUtc).ToList());

    public Task<IReadOnlyList<RouteAssuranceFinding>> GetAllAsync(string routeId, CancellationToken ct = default) =>
        Task.FromResult<IReadOnlyList<RouteAssuranceFinding>>(
            _findings.Values.Where(f => f.RouteId == routeId).OrderBy(f => f.ObservedAtUtc).ToList());

    public Task ClearAsync(string findingId, DateTimeOffset clearedAtUtc, string evidenceRef, CancellationToken ct = default)
    {
        _findings.AddOrUpdate(findingId,
            _ => throw new KeyNotFoundException(findingId),
            (_, f) => f.IsOpen ? f with { ClearedAtUtc = clearedAtUtc, ClearingEvidenceRef = evidenceRef } : f);
        return Task.CompletedTask;
    }
}

/// <summary>Publishes route findings to Sentinel.</summary>
public interface ISentinelFindingSink
{
    Task PublishAsync(RouteAssuranceFinding finding, string correlationId, CancellationToken ct = default);
}

public sealed class InMemorySentinelFindingSink : ISentinelFindingSink
{
    private readonly ConcurrentQueue<RouteAssuranceFinding> _published = new();

    public IReadOnlyList<RouteAssuranceFinding> Published => _published.ToArray();

    public Task PublishAsync(RouteAssuranceFinding finding, string correlationId, CancellationToken ct = default)
    {
        _published.Enqueue(finding);
        return Task.CompletedTask;
    }
}

/// <summary>
/// Publishes to the same <c>sentinel-escalations</c> topic the existing
/// <see cref="Services.SentinelEscalationHandler"/> uses.
/// </summary>
public sealed class ServiceBusSentinelFindingSink(ServiceBusClient client) : ISentinelFindingSink
{
    public const string Topic = "sentinel-escalations";
    public const string Subject = "omega-assurance.route-finding";

    public async Task PublishAsync(RouteAssuranceFinding finding, string correlationId, CancellationToken ct = default)
    {
        await using var sender = client.CreateSender(Topic);
        var body = JsonSerializer.Serialize(new
        {
            Type = "RouteAssuranceFinding",
            finding.FindingId,
            finding.RouteId,
            FailedCondition = finding.FailedCondition.ToString(),
            finding.ObservedAtUtc,
            finding.EvidenceRef,
            Severity = "CRITICAL",
            CorrelationId = correlationId,
            Effect = "new outbound instructions blocked; inbound evidence and reconciliation continue",
        });
        await sender.SendMessageAsync(new ServiceBusMessage(body)
        {
            Subject = Subject,
            CorrelationId = correlationId,
            MessageId = finding.FindingId,
            ContentType = "application/json",
        }, ct);
    }
}

public enum ObservationOutcome { NoActiveApproval, ConditionHolds, FindingRecorded, FindingAlreadyOpen, FindingCleared }

/// <summary>
/// OmegaAssurance — continuous verification after release. Compares each
/// observation with the conditions recorded when the route was approved. A
/// failure suspends only that route for new outbound instructions and
/// records a Sentinel finding. Inbound evidence and reconciliation are never
/// gated by route state. A suspended route returns only through the governed
/// OmegaSupreme activation path, after fresh evidence clears every finding.
/// </summary>
public sealed class RouteAssuranceMonitor(
    IRouteRegistry routes,
    IRouteFindingStore findings,
    ISentinelFindingSink sentinel,
    IOmega777AuditSink audit)
{
    public async Task<ObservationOutcome> ObserveAsync(
        RouteObservation observation, string correlationId, CancellationToken ct = default)
    {
        var route = await routes.GetAsync(observation.RouteId, ct);
        if (route is null || route.State == RouteState.Inactive)
            return ObservationOutcome.NoActiveApproval;

        var expected = Expected(route.Conditions, observation);
        if (expected is null)
            return ObservationOutcome.NoActiveApproval;

        var open = (await findings.GetOpenAsync(observation.RouteId, ct))
            .Where(f => f.FailedCondition == observation.Condition)
            .ToList();

        if (Matches(expected, observation.ObservedValue))
        {
            var cleared = false;
            foreach (var f in open.Where(f => observation.ObservedAtUtc > f.ObservedAtUtc))
            {
                await findings.ClearAsync(f.FindingId, observation.ObservedAtUtc, observation.EvidenceRef, ct);
                cleared = true;
            }
            return cleared ? ObservationOutcome.FindingCleared : ObservationOutcome.ConditionHolds;
        }

        if (open.Count > 0)
            return ObservationOutcome.FindingAlreadyOpen;

        var finding = new RouteAssuranceFinding(
            $"ra-{observation.RouteId}-{observation.Condition}-{observation.ObservedAtUtc.UtcTicks}",
            observation.RouteId, observation.Condition, expected, observation.ObservedValue,
            observation.ObservedAtUtc, observation.EvidenceRef);
        await findings.AddAsync(finding, ct);

        await routes.SaveAsync(route with
        {
            State = RouteState.Suspended,
            ChangedAtUtc = observation.ObservedAtUtc,
            ChangedBy = "omega-assurance",
            SuspensionReason = $"{observation.Condition} failed ({observation.EvidenceRef})",
        }, ct);

        await sentinel.PublishAsync(finding, correlationId, ct);
        await audit.RecordAsync(new Omega777AuditRecord(
            $"route-assurance:{observation.RouteId}", correlationId, ExecutionPath.Scheduled, observation.RouteId,
            false, Omega777Controls.AssuranceRouteCondition,
            $"{observation.Condition} failed; evidence {observation.EvidenceRef}",
            observation.ObservedAtUtc, "korenet-infrastructure-errors"), ct);
        return ObservationOutcome.FindingRecorded;
    }

    /// <summary>Converts a mandate's current status into a route observation.</summary>
    public Task<ObservationOutcome> ObserveMandateAsync(
        string routeId, InstitutionMandate mandate, DateTimeOffset observedAtUtc, string evidenceRef,
        string correlationId, CancellationToken ct = default) =>
        ObserveAsync(new RouteObservation(routeId, RouteCondition.MandateStatus, mandate.Status.ToString(),
            observedAtUtc, evidenceRef, mandate.MandateId), correlationId, ct);

    /// <summary>What must hold before the route can be reactivated.</summary>
    public async Task<IReadOnlyList<string>> ReactivationRequirementsAsync(string routeId, CancellationToken ct = default)
    {
        var requirements = (await findings.GetOpenAsync(routeId, ct))
            .Select(f => $"clear {f.FailedCondition} finding {f.FindingId} with fresh evidence matching '{f.Expected}'")
            .ToList();
        requirements.Add("present a verified scoped GO covering this route, release digest and environment");
        return requirements;
    }

    private static string? Expected(RouteApprovalConditions c, RouteObservation o) => o.Condition switch
    {
        RouteCondition.CertificateIdentity => c.ExpectedCertificateSha256,
        RouteCondition.HostKeyIdentity => c.ExpectedHostKeySha256,
        RouteCondition.MandateStatus when o.SubjectRef is null || c.MandateIds.Contains(o.SubjectRef, StringComparer.Ordinal)
            => nameof(MandateStatus.Active),
        RouteCondition.RouteHealth => "Healthy",
        _ => null,
    };

    private static bool Matches(string expected, string observed) =>
        string.Equals(expected.Trim(), observed.Trim(), StringComparison.OrdinalIgnoreCase);
}
