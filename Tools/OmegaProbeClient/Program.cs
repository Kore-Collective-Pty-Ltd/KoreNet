using Grpc.Core;
using Grpc.Net.Client;
using KoreNet.AzureSql.Grpc;
using KoreNet.OmegaEngine.Capabilities;
using KoreNet.OmegaEngine.Extensions;
using Microsoft.Extensions.DependencyInjection;

// Runs every registered Omega capability's self-verification probe and submits
// each committed digest to the certification registry through SubmitOmegaProbe.
//
// Environment:
//   OMEGA_CERTIFICATION_GRPC_ENDPOINT  — required. http://host:8081 for the
//       in-cluster h2c listener, https:// for TLS. Fails closed without it.
//   OMEGA_PROBE_CAPABILITY             — optional single capability id filter.
//   OMEGA_PROBE_PRODUCER               — producer tag (default: this tool).
//
// Exit codes: 0 submitted; 2 configuration missing/invalid; 3 transport or
// server failure. A failing probe is data for the registry, not a run failure.

var endpoint = Environment.GetEnvironmentVariable("OMEGA_CERTIFICATION_GRPC_ENDPOINT");
if (string.IsNullOrWhiteSpace(endpoint))
{
    Console.Error.WriteLine(
        "OMEGA_CERTIFICATION_GRPC_ENDPOINT is required — " +
        "probes must land somewhere; no fallback is assumed");
    return 2;
}

var filter = Environment.GetEnvironmentVariable("OMEGA_PROBE_CAPABILITY");
var producer = Environment.GetEnvironmentVariable("OMEGA_PROBE_PRODUCER")
    ?? "omega-probe-client";

var services = new ServiceCollection();
services.AddOmegaCapabilities();
await using var provider = services.BuildServiceProvider();

var capabilities = provider.GetServices<IOmegaCapabilityService>().ToList();
if (!string.IsNullOrWhiteSpace(filter))
{
    capabilities = capabilities
        .Where(c => string.Equals(c.Descriptor.CapabilityId, filter,
            StringComparison.OrdinalIgnoreCase))
        .ToList();
    if (capabilities.Count == 0)
    {
        Console.Error.WriteLine($"no registered capability matches '{filter}'");
        return 2;
    }
}

var probes = await OmegaProbeRunner.RunAllAsync(capabilities);
Console.WriteLine($"ran {probes.Count} probe(s); submitting to {endpoint}");

using var channel = GrpcChannel.ForAddress(endpoint);
var client = new KoreNet.AzureSql.Grpc.OmegaCertificationService.OmegaCertificationServiceClient(channel);

// Optional bearer for ingress-fronted endpoints (X-Omega-Cert-Token).
var token = Environment.GetEnvironmentVariable("OMEGA_GRPC_TOKEN");
var headers = string.IsNullOrWhiteSpace(token)
    ? null
    : new Metadata { { "x-omega-cert-token", token } };

var failures = 0;
foreach (var probe in probes)
{
    var request = new SubmitOmegaProbeRequest
    {
        CapabilityId = probe.CapabilityId,
        Operational = probe.Operational,
        EvidenceDigest = probe.EvidenceDigest,
        Producer = producer,
        IssuedAt = DateTimeOffset.UtcNow.ToString("O"),
        CorrelationId = $"probe-{probe.CapabilityId}-{Guid.NewGuid():N}",
    };
    foreach (var kv in probe.DataPoints)
    {
        request.DataPoints[kv.Key] = kv.Value;
    }
    request.Findings.Add(probe.Findings);

    try
    {
        var response = await client.SubmitOmegaProbeAsync(request, headers);
        Console.WriteLine(
            $"{probe.CapabilityId}: operational={probe.Operational} " +
            $"status={response.DerivedStatus} dims={response.DimensionsPassing}/16 " +
            $"gates={response.GatesPassing}/8");
    }
    catch (Exception ex)
    {
        failures++;
        Console.Error.WriteLine($"{probe.CapabilityId}: submission failed — {ex.Message}");
    }
}

return failures > 0 ? 3 : 0;
