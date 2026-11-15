using System.Net;
using System.Net.Http.Json;
using KoreNet.OmegaEngine.Cascades;

namespace KoreNet.OmegaEngine.EndState;

/// <summary>
/// §6/§25 integration evidence feed: measures the four runtime criteria the
/// self-probe cannot see, against the live host.
///
///   - apis_functional: the capability's own probe endpoint is invoked over
///     HTTP and must return an operational probe — a 200 that carries a real
///     digest, not a ping.
///   - workflows_execute: the probe run IS the capability's verification
///     workflow — the run artifact is its committed evidence digest.
///   - events_propagate: a probe event is recorded through the registered
///     ICascadeStore and read back via its audit trail — a durable
///     write→read round-trip, not a configured-name assertion.
///   - permissions_enforced: a protected write endpoint is called without an
///     operator identity and must answer 401/403.
///
/// Results are cached briefly because each measurement is a real call; the
/// evidence source names the measurement so a consumer can reproduce it.
/// </summary>
public sealed class OmegaIntegrationProbe
{
    private static readonly TimeSpan CacheTtl = TimeSpan.FromSeconds(60);

    private readonly HttpClient _http;
    private readonly ICascadeStore? _events;
    private readonly string _selfBase;

    private DateTimeOffset _collectedAt = DateTimeOffset.MinValue;
    private IReadOnlyDictionary<string, OmegaEndStateEvidence>? _cache;

    public OmegaIntegrationProbe(HttpClient http, ICascadeStore? events, string selfBase = "http://localhost:8080")
    {
        _http = http;
        _events = events;
        _selfBase = selfBase.TrimEnd('/');
    }

    public async Task<IReadOnlyDictionary<string, OmegaEndStateEvidence>> CollectAsync(
        IReadOnlyList<OmegaCatalogueEntry> catalogue,
        CancellationToken cancellationToken = default)
    {
        if (_cache is not null && DateTimeOffset.UtcNow - _collectedAt < CacheTtl)
            return _cache;

        var permissions = await PermissionsProbeAsync(cancellationToken);
        var events = await EventsProbeAsync(cancellationToken);

        var evidence = new Dictionary<string, OmegaEndStateEvidence>(StringComparer.Ordinal);
        foreach (var entry in catalogue)
        {
            var api = await ApiProbeAsync(entry.CatalogueId, cancellationToken);
            evidence[entry.CatalogueId] = new OmegaEndStateEvidence(
                entry.CatalogueId, Assessed: true, OmegaImplementationStatus.None,
                OmegaAcceptance.None with
                {
                    ApisFunctional = api.Ok,
                    WorkflowsExecute = api.Ok,
                    EventsPropagate = events.Ok,
                    PermissionsEnforced = permissions.Ok,
                },
                [], [], [])
            {
                Source = $"integration-probe:{api.Source}",
                Verification = OmegaEvidenceVerification.Verified,
            };
        }
        _cache = evidence;
        _collectedAt = DateTimeOffset.UtcNow;
        return evidence;
    }

    /// <summary>Invalidates the cache so the next collect re-measures.</summary>
    public void Invalidate() => _cache = null;

    /// <summary>
    /// Invokes the capability's probe endpoint and requires both the HTTP
    /// contract (200 + parseable probe) and an operational self-verification —
    /// an API that answers but reports itself non-operational is not functional.
    /// </summary>
    private async Task<(bool Ok, string Source)> ApiProbeAsync(string catalogueId, CancellationToken ct)
    {
        var url = $"{_selfBase}/omega/capabilities/{catalogueId}/probe";
        try
        {
            using var resp = await _http.GetAsync(url, ct);
            if (!resp.IsSuccessStatusCode)
                return (false, $"api:{catalogueId}:{(int)resp.StatusCode}");
            var probe = await resp.Content.ReadFromJsonAsync<ProbeResponse>(
                System.Text.Json.JsonSerializerOptions.Web, cancellationToken: ct);
            var ok = probe?.Operational == true && probe.EvidenceDigest?.Length == 64;
            return (ok, $"api:{catalogueId}:{probe?.EvidenceDigest?[..12] ?? "no-digest"}");
        }
        catch (Exception ex)
        {
            return (false, $"api:{catalogueId}:{ex.GetType().Name}");
        }
    }

    /// <summary>
    /// Attempts the protected refresh write with no operator identity. A 401 or
    /// 403 is the measured enforcement; any other outcome (including a 2xx)
    /// means the write was admitted unauthenticated — unmet.
    /// </summary>
    private async Task<(bool Ok, string Source)> PermissionsProbeAsync(CancellationToken ct)
    {
        var url = $"{_selfBase}/omega/endstate/refresh";
        try
        {
            using var resp = await _http.PostAsync(url, content: null, ct);
            var enforced = resp.StatusCode is HttpStatusCode.Unauthorized or HttpStatusCode.Forbidden;
            return (enforced, $"permissions:{url}:{(int)resp.StatusCode}");
        }
        catch (Exception ex)
        {
            return (false, $"permissions:{url}:{ex.GetType().Name}");
        }
    }

    /// <summary>
    /// Records a probe event through the registered cascade store and reads it
    /// back from the audit trail — the propagation path is exercised end to
    /// end. No registered store means no propagation channel: unmet, reported.
    /// </summary>
    private async Task<(bool Ok, string Source)> EventsProbeAsync(CancellationToken ct)
    {
        if (_events is null)
            return (false, "events:no-store");
        var eventId = $"endstate-probe-{Guid.NewGuid():N}";
        try
        {
            var recorded = await _events.TryRecordEventAsync(eventId);
            await _events.AppendAuditAsync(new CascadeAuditEntry(
                eventId, "integration-probe", "emit", "omega-integration-probe", DateTimeOffset.UtcNow));
            var trail = await _events.AuditTrailAsync(eventId);
            var roundTripped = trail.Any(a =>
                a.EventId == eventId && a.Action == "emit");
            var store = _events is SqlCascadeStore ? "sql" : "memory";
            return (recorded && roundTripped, $"events:{store}:{eventId[..24]}");
        }
        catch (Exception ex)
        {
            return (false, $"events:{ex.GetType().Name}");
        }
    }

    private sealed record ProbeResponse(bool Operational, string? EvidenceDigest);
}
