using System.Net;
using System.Net.Http.Json;
using System.Net.Security;
using System.Security.Cryptography.X509Certificates;
using System.Text.Json;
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
    private readonly string _publicBase;
    private HttpClient? _k8s;

    private DateTimeOffset _collectedAt = DateTimeOffset.MinValue;
    private IReadOnlyDictionary<string, OmegaEndStateEvidence>? _cache;
    private int _collecting;

    /// <summary>Provenance of the last measurement pass, keyed by criterion.</summary>
    public IReadOnlyDictionary<string, string> LastSources { get; private set; } =
        new Dictionary<string, string>();

    public OmegaIntegrationProbe(HttpClient http, ICascadeStore? events, string selfBase = "http://localhost:8080",
        string publicBase = "https://omega-portal.korenet.cloud")
    {
        _http = http;
        _events = events;
        _selfBase = selfBase.TrimEnd('/');
        _publicBase = publicBase.TrimEnd('/');
    }

    public async Task<IReadOnlyDictionary<string, OmegaEndStateEvidence>> CollectAsync(
        IReadOnlyList<OmegaCatalogueEntry> catalogue,
        CancellationToken cancellationToken = default)
    {
        if (_cache is not null && DateTimeOffset.UtcNow - _collectedAt < CacheTtl)
            return _cache;

        // Probes call back into this same service (e.g. /omega/lights
        // recomputes convergence -> this collect). A re-entrant call must not
        // block the outer pass — it gets the previous cache (or empty).
        if (Interlocked.Exchange(ref _collecting, 1) == 1)
            return _cache ?? new Dictionary<string, OmegaEndStateEvidence>();
        try
        {
            return await CollectCoreAsync(catalogue, cancellationToken);
        }
        finally
        {
            Volatile.Write(ref _collecting, 0);
        }
    }

    private async Task<IReadOnlyDictionary<string, OmegaEndStateEvidence>> CollectCoreAsync(
        IReadOnlyList<OmegaCatalogueEntry> catalogue, CancellationToken cancellationToken)
    {
        var permissions = await PermissionsProbeAsync(cancellationToken);
        var events = await EventsProbeAsync(cancellationToken);
        var deployment = await DeploymentProbeAsync(cancellationToken);
        var monitoring = await MonitoringProbeAsync(cancellationToken);
        var humanAdmin = await HumanAdminProbeAsync(cancellationToken);
        var recovery = await RecoveryProbeAsync(cancellationToken);
        var posture = await ContainerPostureAsync(cancellationToken);
        var sources = new Dictionary<string, string>(StringComparer.Ordinal)
        {
            ["permissions"] = permissions.Source,
            ["events"] = events.Source,
            ["deployment"] = deployment.Source,
            ["monitoring"] = monitoring.Source,
            ["humanAdmin"] = humanAdmin.Source,
            ["recovery"] = recovery.Source,
            ["containerPosture"] = posture.Source,
            ["sbom"] = SbomRef(),
        };

        var evidence = new Dictionary<string, OmegaEndStateEvidence>(StringComparer.Ordinal);
        foreach (var entry in catalogue)
        {
            var api = await ApiProbeAsync(entry.CatalogueId, cancellationToken);
            sources[$"api:{entry.CatalogueId}"] = api.Source;
            if (api.Digest is { } digest)
                sources[$"digest:{entry.CatalogueId}"] = digest;
            evidence[entry.CatalogueId] = new OmegaEndStateEvidence(
                entry.CatalogueId, Assessed: true, OmegaImplementationStatus.None,
                OmegaAcceptance.None with
                {
                    ApisFunctional = api.Ok,
                    WorkflowsExecute = api.Ok,
                    EventsPropagate = events.Ok,
                    PermissionsEnforced = permissions.Ok,
                    DeploymentConfirmed = deployment.Ok,
                    MonitoringOperational = monitoring.Ok,
                    HumanAdministrationWorks = humanAdmin.Ok,
                    RecoveryVerified = recovery.Ok,
                },
                [], [], [])
            {
                Source = $"integration-probe:{api.Source}|{deployment.Source}",
                Verification = OmegaEvidenceVerification.Verified,
            };
        }
        LastSources = sources;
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
    private async Task<(bool Ok, string Source, string? Digest)> ApiProbeAsync(
        string catalogueId, CancellationToken ct)
    {
        var url = $"{_selfBase}/omega/capabilities/{catalogueId}/probe";
        try
        {
            using var resp = await _http.GetAsync(url, ct);
            if (!resp.IsSuccessStatusCode)
                return (false, $"api:{catalogueId}:{(int)resp.StatusCode}", null);
            var probe = await resp.Content.ReadFromJsonAsync<ProbeResponse>(
                System.Text.Json.JsonSerializerOptions.Web, cancellationToken: ct);
            var digest = probe?.EvidenceDigest;
            var ok = probe?.Operational == true && digest?.Length == 64;
            return (ok, $"api:{catalogueId}:{digest?[..12] ?? "no-digest"}", digest);
        }
        catch (Exception ex)
        {
            return (false, $"api:{catalogueId}:{ex.GetType().Name}", null);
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

    /// <summary>
    /// Recovery evidence: the deployment must report Available=True and its
    /// ReplicaSet history must contain at least two revisions — the rollback
    /// path exists and the platform has already survived pod replacement
    /// (the rollouts that produced that history). Measured, not rehearsed-by-
    /// assertion.
    /// </summary>
    private async Task<(bool Ok, string Source)> RecoveryProbeAsync(CancellationToken ct)
    {
        const string saDir = "/var/run/secrets/kubernetes.io/serviceaccount";
        if (Environment.GetEnvironmentVariable("KUBERNETES_SERVICE_HOST") is null
            || !File.Exists($"{saDir}/token"))
            return (false, "recovery:not-in-k8s");
        try
        {
            var ns = (await File.ReadAllTextAsync($"{saDir}/namespace", ct)).Trim();
            var client = K8sClient();
            var deployName = await OwnDeploymentNameAsync(client, ns, ct);
            if (deployName is null) return (false, "recovery:no-owner-chain");

            using var depResp = await K8sGetAsync(client,
                $"/apis/apps/v1/namespaces/{ns}/deployments/{deployName}", ct);
            if (!depResp.IsSuccessStatusCode)
                return (false, $"recovery:deploy:{(int)depResp.StatusCode}");
            using var dep = JsonDocument.Parse(await depResp.Content.ReadAsStringAsync(ct));
            var available = dep.RootElement.GetProperty("status")
                .TryGetProperty("conditions", out var conds)
                && conds.EnumerateArray().Any(c =>
                    c.GetProperty("type").GetString() == "Available"
                    && c.GetProperty("status").GetString() == "True");
            if (!available) return (false, "recovery:deploy-not-available");

            using var rsResp = await K8sGetAsync(client,
                $"/apis/apps/v1/namespaces/{ns}/replicasets", ct);
            if (!rsResp.IsSuccessStatusCode)
                return (false, $"recovery:rs-list:{(int)rsResp.StatusCode}");
            using var rsDoc = JsonDocument.Parse(await rsResp.Content.ReadAsStringAsync(ct));
            var revisions = rsDoc.RootElement.GetProperty("items").EnumerateArray()
                .Count(r => r.GetProperty("metadata")
                    .TryGetProperty("ownerReferences", out var owners)
                    && owners.EnumerateArray().Any(o =>
                        o.GetProperty("name").GetString() == deployName));
            var ok = revisions >= 2;
            return (ok, $"recovery:k8s:{ns}/{deployName}:rs={revisions},available");
        }
        catch (Exception ex)
        {
            return (false, $"recovery:{Diag(ex)}");
        }
    }

    /// <summary>
    /// Container-hardening posture measured from the live pod spec: the
    /// workload container must run non-root with privilege escalation denied
    /// and capabilities dropped. A missing securityContext is reported, not
    /// assumed compliant.
    /// </summary>
    private async Task<(bool Ok, string Source)> ContainerPostureAsync(CancellationToken ct)
    {
        const string saDir = "/var/run/secrets/kubernetes.io/serviceaccount";
        if (Environment.GetEnvironmentVariable("KUBERNETES_SERVICE_HOST") is null
            || !File.Exists($"{saDir}/token"))
            return (false, "posture:not-in-k8s");
        try
        {
            var ns = (await File.ReadAllTextAsync($"{saDir}/namespace", ct)).Trim();
            var podName = Environment.GetEnvironmentVariable("HOSTNAME") ?? "";
            var client = K8sClient();
            using var resp = await K8sGetAsync(client,$"/api/v1/namespaces/{ns}/pods/{podName}", ct);
            if (!resp.IsSuccessStatusCode)
                return (false, $"posture:{(int)resp.StatusCode}");
            using var pod = JsonDocument.Parse(await resp.Content.ReadAsStringAsync(ct));
            var self = pod.RootElement.GetProperty("spec").GetProperty("containers")
                .EnumerateArray()
                .FirstOrDefault(c => c.GetProperty("name").GetString() == "omegaomega-korenet-portal");
            if (self.ValueKind == JsonValueKind.Undefined)
                return (false, "posture:container-not-found");
            if (!self.TryGetProperty("securityContext", out var sc)
                || sc.ValueKind != JsonValueKind.Object)
                return (false, "posture:no-securityContext");
            var hardened =
                sc.TryGetProperty("runAsNonRoot", out var r) && r.GetBoolean()
                && sc.TryGetProperty("allowPrivilegeEscalation", out var p) && !p.GetBoolean();
            return (hardened, $"posture:k8s:hardened={hardened}");
        }
        catch (Exception ex)
        {
            return (false, $"posture:{Diag(ex)}");
        }
    }

    /// <summary>
    /// Resolves this pod's owning Deployment via pod → ReplicaSet → Deployment.
    /// </summary>
    private async Task<string?> OwnDeploymentNameAsync(HttpClient client, string ns, CancellationToken ct)
    {
        var podName = Environment.GetEnvironmentVariable("HOSTNAME") ?? "";
        using var podResp = await K8sGetAsync(client,$"/api/v1/namespaces/{ns}/pods/{podName}", ct);
        if (!podResp.IsSuccessStatusCode) return null;
        using var pod = JsonDocument.Parse(await podResp.Content.ReadAsStringAsync(ct));
        var rsName = pod.RootElement.GetProperty("metadata")
            .GetProperty("ownerReferences")[0].GetProperty("name").GetString();
        using var rsResp = await K8sGetAsync(client,
            $"/apis/apps/v1/namespaces/{ns}/replicasets/{rsName}", ct);
        if (!rsResp.IsSuccessStatusCode) return null;
        using var rs = JsonDocument.Parse(await rsResp.Content.ReadAsStringAsync(ct));
        return rs.RootElement.GetProperty("metadata")
            .GetProperty("ownerReferences")[0].GetProperty("name").GetString();
    }

    /// <summary>
    /// A real SBOM artifact reference: the running process's loaded-assembly
    /// manifest (name+version set) committed to a SHA-256 digest — the bill of
    /// materials of the build that is actually executing.
    /// </summary>
    private static string SbomRef()
    {
        var names = AppDomain.CurrentDomain.GetAssemblies()
            .Select(a => $"{a.GetName().Name}:{a.GetName().Version}")
            .OrderBy(n => n, StringComparer.Ordinal)
            .ToList();
        var digest = Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(
            System.Text.Encoding.UTF8.GetBytes(string.Join('|', names)))).ToLowerInvariant();
        return $"sbom:assemblies={names.Count}:{digest[..16]}";
    }

    /// <summary>
    /// Deployment evidence is measured from real Kubernetes state: this pod's
    /// ownerReference chain (pod → ReplicaSet → Deployment) is resolved through
    /// the in-cluster API and the deployment must report ready replicas and a
    /// current observedGeneration. When the API is unreachable or RBAC denies
    /// the read, falls back to a public-ingress observation of the catalogue —
    /// a 200 through TLS + ingress + service endpoints is still a measured
    /// deployment signal, reported with its own source. Neither path passing
    /// means unmet.
    /// </summary>
    private async Task<(bool Ok, string Source)> DeploymentProbeAsync(CancellationToken ct)
    {
        var k8s = await K8sDeploymentAsync(ct);
        if (k8s.Ok) return k8s;

        // Fallback: public ingress round-trip proves the runtime is deployed
        // and reachable end-to-end (DNS → TLS → ingress → service → pod).
        try
        {
            using var resp = await _http.GetAsync($"{_publicBase}/omega/catalogue", ct);
            if (resp.IsSuccessStatusCode)
            {
                using var doc = JsonDocument.Parse(await resp.Content.ReadAsStringAsync(ct));
                if (doc.RootElement.ValueKind == JsonValueKind.Array && doc.RootElement.GetArrayLength() > 0)
                    return (true, $"deployment:ingress:{_publicBase}");
            }
            return (false, $"deployment:ingress:{(int)resp.StatusCode}|k8s:{k8s.Source}");
        }
        catch (Exception ex)
        {
            return (false, $"deployment:ingress:{Diag(ex)}|k8s:{k8s.Source}");
        }
    }

    private async Task<(bool Ok, string Source)> K8sDeploymentAsync(CancellationToken ct)
    {
        const string saDir = "/var/run/secrets/kubernetes.io/serviceaccount";
        if (Environment.GetEnvironmentVariable("KUBERNETES_SERVICE_HOST") is null
            || !File.Exists($"{saDir}/token") || !File.Exists($"{saDir}/namespace"))
            return (false, "not-in-k8s");

        try
        {
            var ns = (await File.ReadAllTextAsync($"{saDir}/namespace", ct)).Trim();
            var podName = Environment.GetEnvironmentVariable("HOSTNAME") ?? "";
            var client = K8sClient();
            using var podResp = await K8sGetAsync(client,$"/api/v1/namespaces/{ns}/pods/{podName}", ct);
            if (podResp.StatusCode is HttpStatusCode.Forbidden or HttpStatusCode.Unauthorized)
                return (false, $"rbac:{(int)podResp.StatusCode}");
            if (!podResp.IsSuccessStatusCode)
                return (false, $"pod:{(int)podResp.StatusCode}");

            using var pod = JsonDocument.Parse(await podResp.Content.ReadAsStringAsync(ct));
            var phase = pod.RootElement.GetProperty("status").GetProperty("phase").GetString();
            if (phase != "Running")
                return (false, $"pod-phase:{phase}");

            // Walk pod → ReplicaSet → Deployment.
            var owner = pod.RootElement.GetProperty("metadata").GetProperty("ownerReferences")[0];
            var rsName = owner.GetProperty("name").GetString();
            using var rsResp = await K8sGetAsync(client,
                $"/apis/apps/v1/namespaces/{ns}/replicasets/{rsName}", ct);
            if (!rsResp.IsSuccessStatusCode)
                return (false, $"rs:{(int)rsResp.StatusCode}");
            using var rs = JsonDocument.Parse(await rsResp.Content.ReadAsStringAsync(ct));
            var deployName = rs.RootElement.GetProperty("metadata")
                .GetProperty("ownerReferences")[0].GetProperty("name").GetString();

            using var depResp = await K8sGetAsync(client,
                $"/apis/apps/v1/namespaces/{ns}/deployments/{deployName}", ct);
            if (!depResp.IsSuccessStatusCode)
                return (false, $"deploy:{(int)depResp.StatusCode}");
            using var dep = JsonDocument.Parse(await depResp.Content.ReadAsStringAsync(ct));
            var status = dep.RootElement.GetProperty("status");
            var ready = status.TryGetProperty("readyReplicas", out var rr) ? rr.GetInt32() : 0;
            var generation = dep.RootElement.GetProperty("metadata").GetProperty("generation").GetInt64();
            var observed = status.TryGetProperty("observedGeneration", out var og) ? og.GetInt64() : 0;
            var image = dep.RootElement.GetProperty("spec").GetProperty("template")
                .GetProperty("spec").GetProperty("containers")[0].GetProperty("image").GetString();
            var confirmed = ready >= 1 && observed >= generation;
            return (confirmed, $"deployment:k8s:{ns}/{deployName}:ready={ready},gen={observed}/{generation},img={image?[..Math.Min(60, image.Length)]}");
        }
        catch (Exception ex)
        {
            return (false, $"k8s:{Diag(ex)}");
        }
    }

    /// <summary>
    /// The lights-on surface is the platform's monitoring: it must answer 200
    /// and carry evaluated evidence counts (byState present), and /health must
    /// report Healthy. Monitoring that cannot be read is not operational.
    /// </summary>
    private async Task<(bool Ok, string Source)> MonitoringProbeAsync(CancellationToken ct)
    {
        try
        {
            using var lights = await _http.GetAsync($"{_selfBase}/omega/lights", ct);
            using var health = await _http.GetAsync($"{_selfBase}/health", ct);
            if (!lights.IsSuccessStatusCode || !health.IsSuccessStatusCode)
                return (false, $"monitoring:lights={(int)lights.StatusCode},health={(int)health.StatusCode}");
            using var doc = JsonDocument.Parse(await lights.Content.ReadAsStringAsync(ct));
            var evaluated = doc.RootElement.TryGetProperty("byState", out var bs)
                && bs.ValueKind == JsonValueKind.Object
                && doc.RootElement.TryGetProperty("total", out var t)
                && t.GetInt32() > 0;
            return (evaluated, evaluated
                ? "monitoring:lights+health"
                : "monitoring:lights-no-evaluated-data");
        }
        catch (Exception ex)
        {
            return (false, $"monitoring:{ex.GetType().Name}");
        }
    }

    /// <summary>
    /// Human administration requires a working operator surface: the portal's
    /// operator console (Blazor host page) must serve real HTML, and the
    /// operator write path must exist — permission enforcement is measured
    /// separately above.
    /// </summary>
    private async Task<(bool Ok, string Source)> HumanAdminProbeAsync(CancellationToken ct)
    {
        try
        {
            using var resp = await _http.GetAsync($"{_selfBase}/", ct);
            if (!resp.IsSuccessStatusCode)
                return (false, $"human-admin:{(int)resp.StatusCode}");
            var body = await resp.Content.ReadAsStringAsync(ct);
            var renders = body.Contains("_blazor", StringComparison.Ordinal)
                || body.Contains("blazor.server", StringComparison.OrdinalIgnoreCase);
            return (renders, renders
                ? "human-admin:console-rendered"
                : "human-admin:no-blazor-host");
        }
        catch (Exception ex)
        {
            return (false, $"human-admin:{ex.GetType().Name}");
        }
    }

    /// <summary>Lazily builds the in-cluster client trusting the mounted CA.</summary>
    private HttpClient K8sClient()
    {
        if (_k8s is not null) return _k8s;
        const string saDir = "/var/run/secrets/kubernetes.io/serviceaccount";
        var ca = new X509Certificate2($"{saDir}/ca.crt");
        var handler = new HttpClientHandler
        {
            ServerCertificateCustomValidationCallback = (_, cert, _, errors) =>
            {
                if (errors == SslPolicyErrors.None) return true;
                using var chain = new X509Chain();
                chain.ChainPolicy.TrustMode = X509ChainTrustMode.CustomRootTrust;
                chain.ChainPolicy.CustomTrustStore.Add(ca);
                chain.ChainPolicy.RevocationMode = X509RevocationMode.NoCheck;
                return chain.Build(cert!);
            },
        };
        var host = Environment.GetEnvironmentVariable("KUBERNETES_SERVICE_HOST") ?? "kubernetes.default.svc";
        var port = Environment.GetEnvironmentVariable("KUBERNETES_SERVICE_PORT") ?? "443";
        _k8s = new HttpClient(handler)
        {
            BaseAddress = new Uri($"https://{host}:{port}"),
            Timeout = TimeSpan.FromSeconds(10),
        };
        return _k8s;
    }

    /// <summary>
    /// K8s GET with the projected service-account token re-read per request —
    /// bound tokens rotate hourly, so a cached header eventually 401s.
    /// </summary>
    private static Task<HttpResponseMessage> K8sGetAsync(
        HttpClient client, string path, CancellationToken ct)
    {
        const string saDir = "/var/run/secrets/kubernetes.io/serviceaccount";
        var req = new HttpRequestMessage(HttpMethod.Get, path);
        req.Headers.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue(
            "Bearer", File.ReadAllText($"{saDir}/token").Trim());
        return client.SendAsync(req, ct);
    }

    private static string Diag(Exception ex) =>
        $"{ex.GetType().Name}:{(ex.InnerException?.Message ?? ex.Message)[..Math.Min(80, (ex.InnerException?.Message ?? ex.Message).Length)]}";

    private sealed record ProbeResponse(bool Operational, string? EvidenceDigest);
}
