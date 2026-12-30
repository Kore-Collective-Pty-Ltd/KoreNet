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
[Authorize]
[Route("api/v1/payment")]
[ResponseCache(NoStore = true, Location = ResponseCacheLocation.None)]
public sealed class PaymentExecutionProbeController(ILogger<PaymentExecutionProbeController> logger)
    : ControllerBase
{
    private enum ProbeKind { Health, Readiness, Metrics }

    [HttpGet("health")]
    [AllowAnonymous]
    public Task<IActionResult> HealthCheck(CancellationToken ct) => Probe("PaymentExecution", ProbeKind.Health, ct);

    [HttpGet("readiness")]
    [AllowAnonymous]
    public Task<IActionResult> Readiness(CancellationToken ct) => Probe("PaymentExecution", ProbeKind.Readiness, ct);

    [HttpGet("metrics")]
    [AllowAnonymous]
    public Task<IActionResult> Metrics(CancellationToken ct) => Probe("PaymentExecution", ProbeKind.Metrics, ct);

    // ASP.NET matches literal paths without regard to case. The legacy
    // /api/Payments paths belong to Payments only, never to PostSettlement.
    [HttpGet("/api/Payments/health")]
    [AllowAnonymous]
    public Task<IActionResult> LegacyPaymentsHealth(CancellationToken ct) => PaymentsHealth(ct);

    [HttpGet("probes/payments/health")]
    public Task<IActionResult> PaymentsHealth(CancellationToken ct) => Probe("Payments", ProbeKind.Health, ct);

    [HttpGet("/api/Payments/readiness")]
    [AllowAnonymous]
    public Task<IActionResult> LegacyPaymentsReadiness(CancellationToken ct) => PaymentsReadiness(ct);

    [HttpGet("probes/payments/readiness")]
    public Task<IActionResult> PaymentsReadiness(CancellationToken ct) => Probe("Payments", ProbeKind.Readiness, ct);

    [HttpGet("/api/Payments/metrics")]
    [AllowAnonymous]
    public Task<IActionResult> LegacyPaymentsMetrics(CancellationToken ct) => PaymentsMetrics(ct);

    [HttpGet("probes/payments/metrics")]
    public Task<IActionResult> PaymentsMetrics(CancellationToken ct) => Probe("Payments", ProbeKind.Metrics, ct);

    [HttpGet("probes/post-settlement/health")]
    public Task<IActionResult> PostSettlementHealth(CancellationToken ct) => Probe("PostSettlement", ProbeKind.Health, ct);

    [HttpGet("probes/post-settlement/readiness")]
    public Task<IActionResult> PostSettlementReadiness(CancellationToken ct) => Probe("PostSettlement", ProbeKind.Readiness, ct);

    [HttpGet("probes/post-settlement/metrics")]
    public Task<IActionResult> PostSettlementMetrics(CancellationToken ct) => Probe("PostSettlement", ProbeKind.Metrics, ct);

    [HttpGet("probes/mt199-nudge/health")]
    public Task<IActionResult> NudgeHealth(CancellationToken ct) => Probe("MT199Nudge", ProbeKind.Health, ct);

    [HttpGet("probes/mt199-nudge/readiness")]
    public Task<IActionResult> NudgeReadiness(CancellationToken ct) => Probe("MT199Nudge", ProbeKind.Readiness, ct);

    [HttpGet("probes/mt199-nudge/metrics")]
    public Task<IActionResult> NudgeMetrics(CancellationToken ct) => Probe("MT199Nudge", ProbeKind.Metrics, ct);

    private async Task<IActionResult> Probe(string service, ProbeKind kind, CancellationToken ct)
    {
        try
        {
            var probe = HttpContext.RequestServices.GetRequiredService<ILiveDependencyHealthService>();
            if (kind == ProbeKind.Metrics)
                return await LiveHealthResponses.ResolveMetricsAsync(probe, service, ct);
            var result = kind == ProbeKind.Readiness
                ? await probe.ProbeReadinessAsync(service, ct)
                : await probe.ProbeHealthAsync(service, ct);
            if (kind == ProbeKind.Readiness && !result.Ready)
                return LiveHealthResponses.UnavailableReadinessPayload(service, "DEPENDENCIES_NOT_READY");
            return LiveHealthResponses.FromProbeResult(result);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested) { throw; }
        catch (Exception error)
        {
            logger.LogError("Payment probe {Service} {Probe} unavailable {Type} {CorrelationId}",
                service, kind, error.GetType().Name, HttpContext.TraceIdentifier);
            return kind == ProbeKind.Readiness
                ? LiveHealthResponses.UnavailableReadinessPayload(service, "PROBE_UNAVAILABLE")
                : LiveHealthResponses.UnavailablePayload(service, "PROBE_UNAVAILABLE");
        }
    }
}
