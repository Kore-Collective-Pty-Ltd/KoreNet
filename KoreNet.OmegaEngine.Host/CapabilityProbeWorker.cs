using Grpc.Net.Client;
using KoreNet.AzureSql.Grpc;
using KoreNet.OmegaEngine.Capabilities;

namespace KoreNet.OmegaEngine.Host;

/// <summary>
/// Periodically runs every registered Omega capability's self-verification
/// probe and submits each result to the AzureSql certification boundary via
/// OmegaCertificationService.SubmitOmegaProbe (directive section 7 intake).
/// The certification store derives capability status from committed probe
/// evidence — this worker is the recurring producer that keeps that evidence
/// fresh instead of relying on ad-hoc test runs.
/// </summary>
/// <remarks>
/// Fail-closed per probe: a probe or submission failure is logged and counted;
/// it never marks a capability healthy. When no endpoint is configured the
/// worker still runs probes and logs the rollup so probe execution is never
/// silently skipped — submission is reported as BLOCKED, not assumed.
/// </remarks>
public sealed class CapabilityProbeWorker : BackgroundService
{
    private readonly IEnumerable<IOmegaCapabilityService> _capabilities;
    private readonly IConfiguration _configuration;
    private readonly ILogger<CapabilityProbeWorker> _logger;

    public CapabilityProbeWorker(
        IEnumerable<IOmegaCapabilityService> capabilities,
        IConfiguration configuration,
        ILogger<CapabilityProbeWorker> logger)
    {
        _capabilities = capabilities;
        _configuration = configuration;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        var intervalSeconds = _configuration.GetValue("Omega:ProbeSubmission:IntervalSeconds", 3600);
        var interval = TimeSpan.FromSeconds(Math.Max(60, intervalSeconds));
        var endpoint = _configuration["Omega:ProbeSubmission:Endpoint"];
        var producer = _configuration["Omega:ProbeSubmission:Producer"] ?? "omega-engine-host";

        if (string.IsNullOrWhiteSpace(endpoint))
        {
            _logger.LogWarning(
                "Omega probe submission endpoint not configured (Omega:ProbeSubmission:Endpoint). " +
                "Probes will run and log on a {Interval} cadence but certification intake stays BLOCKED.",
                interval);
        }
        else
        {
            _logger.LogInformation(
                "Omega capability probe submission enabled: endpoint={Endpoint} interval={Interval} producer={Producer}",
                endpoint, interval, producer);
        }

        // Stagger the first run so startup probes do not contend with host warmup.
        try { await Task.Delay(TimeSpan.FromSeconds(30), stoppingToken); }
        catch (OperationCanceledException) { return; }

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await RunOnceAsync(endpoint, producer, stoppingToken);
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                return;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Omega capability probe cycle failed");
            }

            try { await Task.Delay(interval, stoppingToken); }
            catch (OperationCanceledException) { return; }
        }
    }

    private async Task RunOnceAsync(string? endpoint, string producer, CancellationToken ct)
    {
        var probes = await OmegaProbeRunner.RunAllAsync(_capabilities, ct);
        var operational = probes.Count(p => p.Operational);
        _logger.LogInformation(
            "Omega probe cycle complete: {Operational}/{Total} operational",
            operational, probes.Count);

        if (string.IsNullOrWhiteSpace(endpoint))
        {
            foreach (var probe in probes.Where(p => !p.Operational))
            {
                _logger.LogWarning(
                    "Omega capability {CapabilityId} probe NOT operational: {Findings}",
                    probe.CapabilityId, string.Join("; ", probe.Findings));
            }
            return;
        }

        using var channel = GrpcChannel.ForAddress(endpoint);
        var client = new KoreNet.AzureSql.Grpc.OmegaCertificationService.OmegaCertificationServiceClient(channel);
        var correlationId = Guid.NewGuid().ToString("N");
        var submitted = 0;
        var failed = 0;

        foreach (var probe in probes)
        {
            ct.ThrowIfCancellationRequested();
            var request = new SubmitOmegaProbeRequest
            {
                CapabilityId = probe.CapabilityId,
                Operational = probe.Operational,
                EvidenceDigest = probe.EvidenceDigest,
                Producer = producer,
                IssuedAt = DateTimeOffset.UtcNow.ToString("O"),
                CorrelationId = $"{correlationId}:{probe.CapabilityId}",
            };
            foreach (var kv in probe.DataPoints)
            {
                request.DataPoints[kv.Key] = kv.Value;
            }
            request.Findings.AddRange(probe.Findings);

            try
            {
                await client.SubmitOmegaProbeAsync(request, cancellationToken: ct);
                submitted++;
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                failed++;
                _logger.LogError(
                    ex,
                    "SubmitOmegaProbe failed for {CapabilityId} (correlation {CorrelationId})",
                    probe.CapabilityId, request.CorrelationId);
            }
        }

        _logger.LogInformation(
            "Omega probe submission cycle: {Submitted} submitted, {Failed} failed of {Total}",
            submitted, failed, probes.Count);
    }
}
