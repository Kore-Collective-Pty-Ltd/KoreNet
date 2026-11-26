using System.Security.Cryptography;
using System.Text;
using Common.Fabric.ObserverNode.Interfaces;
using Common.Fabric.ObserverNode.Models;

namespace ObserverNode.Module;

/// <summary>
/// Periodic endpoint-attestation collector. Polls each configured probe target,
/// records what it actually observed (response hash, status, reachability) as
/// <see cref="ProvenanceClass.IndependentObserver"/> evidence — the worker
/// attests only to what it witnessed, never to a target's claimed state.
/// </summary>
public sealed class ProbeObserverWorker : BackgroundService
{
    private readonly IObservedEvidenceStore _store;
    private readonly IHttpClientFactory _httpFactory;
    private readonly ILogger<ProbeObserverWorker> _logger;
    private readonly IReadOnlyList<(string SubjectRef, string Url)> _targets;
    private readonly TimeSpan _interval;
    private readonly string _observerId;

    public ProbeObserverWorker(
        IObservedEvidenceStore store,
        IHttpClientFactory httpFactory,
        IConfiguration configuration,
        ILogger<ProbeObserverWorker> logger)
    {
        _store = store;
        _httpFactory = httpFactory;
        _logger = logger;
        _observerId = configuration["OBS_OBSERVER_ID"] ?? "observer-node-probe";
        _interval = TimeSpan.FromSeconds(
            int.TryParse(configuration["OBS_PROBE_INTERVAL"], out var s) && s >= 5 ? s : 60);
        _targets = ParseTargets(configuration["OBS_PROBE_TARGETS"]);
    }

    /// <summary>Parses "subject1|url1,subject2|url2" target config.</summary>
    private static IReadOnlyList<(string SubjectRef, string Url)> ParseTargets(string? config)
    {
        if (string.IsNullOrWhiteSpace(config))
            return Array.Empty<(string, string)>();
        return config.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
            .Select(t => t.Split('|', 2, StringSplitOptions.TrimEntries))
            .Where(p => p.Length == 2 && p[0].Length > 0 && p[1].Length > 0)
            .Select(p => (p[0], p[1]))
            .ToList();
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        if (_targets.Count == 0)
        {
            _logger.LogWarning(
                "Probe observer has no targets (OBS_PROBE_TARGETS unset) — " +
                "collecting nothing rather than fabricating observations.");
            return;
        }

        _logger.LogInformation(
            "Probe observer '{ObserverId}' watching {Count} targets every {Interval}s",
            _observerId, _targets.Count, _interval.TotalSeconds);

        using var timer = new PeriodicTimer(_interval);
        do
        {
            foreach (var (subjectRef, url) in _targets)
            {
                try
                {
                    await ProbeAsync(subjectRef, url, stoppingToken);
                }
                catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
                {
                    return;
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Probe evidence append failed for {SubjectRef}", subjectRef);
                }
            }
        }
        while (await timer.WaitForNextTickAsync(stoppingToken));
    }

    private async Task ProbeAsync(string subjectRef, string url, CancellationToken ct)
    {
        var capturedAt = DateTimeOffset.UtcNow;
        var client = _httpFactory.CreateClient();
        client.Timeout = TimeSpan.FromSeconds(10);

        var facts = new Dictionary<string, string>(StringComparer.Ordinal);
        string payloadHash;
        try
        {
            var response = await client.GetAsync(url, ct);
            var body = await response.Content.ReadAsStringAsync(ct);
            payloadHash = Convert.ToHexString(
                SHA256.HashData(Encoding.UTF8.GetBytes(body))).ToLowerInvariant();
            facts["reachable"] = "true";
            facts["statusCode"] = ((int)response.StatusCode).ToString();
            facts["healthy"] = response.IsSuccessStatusCode ? "true" : "false";
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            // Unreachability is itself witnessed evidence — the observer saw
            // the attempt fail. Recorded honestly, not suppressed.
            payloadHash = Convert.ToHexString(
                SHA256.HashData(Encoding.UTF8.GetBytes(ex.Message))).ToLowerInvariant();
            facts["reachable"] = "false";
            facts["error"] = ex.GetType().Name;
        }

        var evidence = new ObservedEvidence(
            ObservationId: $"probe-{_observerId}-{subjectRef}-{capturedAt:yyyyMMddHHmmss}",
            ObserverId: _observerId,
            SubjectRef: subjectRef,
            Kind: EvidenceKind.EndpointAttestation,
            Source: "endpoint-probe",
            ProvenanceClass: ProvenanceClass.IndependentObserver,
            PayloadHash: payloadHash,
            CapturedAtUtc: capturedAt,
            ReceivedAtUtc: DateTimeOffset.UtcNow,
            Channel: "http",
            RawRef: url)
        {
            Facts = facts,
        };

        await _store.AppendAsync(evidence, ct);
    }
}
