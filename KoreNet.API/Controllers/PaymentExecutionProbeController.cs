using System;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Helpers;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers;

// Probes should still report dependency failures if the write graph cannot activate.
[ApiController]
[Route("api/v1/payment")]
[ResponseCache(NoStore = true, Location = ResponseCacheLocation.None)]
public sealed class PaymentExecutionProbeController(ILogger<PaymentExecutionProbeController> logger)
    : ControllerBase
{
    private const string Service = "PaymentExecution";
    private enum ProbeKind { Health, Readiness, Metrics }

    [HttpGet("health")]
    [AllowAnonymous]
    public Task<IActionResult> HealthCheck(CancellationToken ct) => Probe(ProbeKind.Health, ct);

    [HttpGet("readiness")]
    [AllowAnonymous]
    public Task<IActionResult> Readiness(CancellationToken ct) => Probe(ProbeKind.Readiness, ct);

    [HttpGet("metrics")]
    [AllowAnonymous]
    public Task<IActionResult> Metrics(CancellationToken ct) => Probe(ProbeKind.Metrics, ct);

    private async Task<IActionResult> Probe(ProbeKind kind, CancellationToken ct)
    {
        try
        {
            var probe = HttpContext.RequestServices.GetRequiredService<ILiveDependencyHealthService>();
            if (kind == ProbeKind.Metrics)
                return await LiveHealthResponses.ResolveMetricsAsync(probe, Service, ct);
            var result = kind == ProbeKind.Readiness
                ? await probe.ProbeReadinessAsync(Service, ct)
                : await probe.ProbeHealthAsync(Service, ct);
            if (kind == ProbeKind.Readiness && !result.Ready)
                return LiveHealthResponses.UnavailableReadinessPayload(Service, "DEPENDENCIES_NOT_READY");
            return LiveHealthResponses.FromProbeResult(result);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested) { throw; }
        catch (Exception error)
        {
            logger.LogError("Payment probe {Probe} unavailable {Type} {CorrelationId}",
                kind, error.GetType().Name, HttpContext.TraceIdentifier);
            return kind == ProbeKind.Readiness
                ? LiveHealthResponses.UnavailableReadinessPayload(Service, "PROBE_UNAVAILABLE")
                : LiveHealthResponses.UnavailablePayload(Service, "PROBE_UNAVAILABLE");
        }
    }
}
