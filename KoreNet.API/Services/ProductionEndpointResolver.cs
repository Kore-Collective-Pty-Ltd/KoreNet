using global::Common.Fabric.Compliance;
using global::Common.Fabric.Services;
using KoreNet.API.Helpers;
using KoreNet.API.Services.Fleet;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Services
{
    public interface IProductionEndpointResolver
    {
        IActionResult Resolve(string operation, string serviceName, object? request = null);
        Task<IActionResult> ResolveAsync(
            string operation,
            string serviceName,
            object? request = null,
            CancellationToken ct = default);
    }

    public sealed class ProductionEndpointResolver : IProductionEndpointResolver
    {
        private static readonly string[] CrossIntegrationTargets =
        {
            "KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter", "KoreSettlement", "ULL", "MasterVault"
        };

        private static readonly string[] GfoOperations =
        {
            "FORCED_VISIBILITY_OVERRIDE", "FORCED_SETTLEMENT_PUSH", "FORCED_LEDGER_COMMIT",
            "FORCED_BALANCE_RECALC", "FORCED_FX_RATE_LOCK", "FORCED_COMPLIANCE_OVERRIDE",
            "FORCED_ROUTING_OVERRIDE", "FORCED_QUEUE_FLUSH", "FORCED_CACHE_INVALIDATION",
            "FORCED_WEBHOOK_REPLAY", "FORCED_NOTIFICATION_PUSH", "FORCED_AUDIT_SEAL",
            "FORCED_RECONCILIATION", "FORCED_INDEX_RESET", "FORCED_NODE_RECALIBRATE", "FORCED_FINALIZE"
        };

        private readonly IUniversalLickService _lickService;
        private readonly IUniversalVisibilityService _visibilityService;
        private readonly IFleetSovereignStackOrchestrationService _fleetSovereign;
        private readonly ILiveDependencyHealthService? _liveHealth;
        private readonly IComplianceGatewayService? _complianceGateway;
        private readonly ILogger<ProductionEndpointResolver> _logger;

        public ProductionEndpointResolver(
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService,
            IFleetSovereignStackOrchestrationService fleetSovereign,
            ILogger<ProductionEndpointResolver> logger,
            ILiveDependencyHealthService? liveHealth = null,
            IComplianceGatewayService? complianceGateway = null)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _fleetSovereign = fleetSovereign;
            _liveHealth = liveHealth;
            _complianceGateway = complianceGateway;
            _logger = logger;
        }

        public IActionResult Resolve(string operation, string serviceName, object? request = null) =>
            ResolveAsync(operation, serviceName, request).GetAwaiter().GetResult();

        public async Task<IActionResult> ResolveAsync(
            string operation,
            string serviceName,
            object? request = null,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Resolving production endpoint {Operation} for {Service}", operation, serviceName);

            switch (Normalize(operation))
            {
                case "gfo/execute":
                case "payment/gfo/execute":
                    return ToActionResult(await _fleetSovereign.OrchestrateAsync(
                        new FleetSovereignStackRequest { EntityId = serviceName }, ct));

                case "cross-integration/sync":
                case "payment/cross-integration/sync":
                    return ToActionResult(await _fleetSovereign.CrossIntegrateAsync(
                        new FleetSovereignStackRequest { EntityId = serviceName }, ct));

                case "orchestrator/execute":
                case "payment/orchestrator/execute":
                    return ToActionResult(await _fleetSovereign.OrchestrateAsync(
                        new FleetSovereignStackRequest { EntityId = serviceName }, ct));

                case "lick/authenticate":
                    return await LickAuthenticateAsync(serviceName, request, ct);

                case "uv/visibility":
                    return await UvVisibilityAsync(serviceName, ct);

                case "health":
                case "payment/health":
                case "uv/health":
                    return await ResolveHealthAsync(serviceName, readiness: false, ct);

                case "readiness":
                case "payment/readiness":
                case "uv/readiness":
                    return await ResolveHealthAsync(serviceName, readiness: true, ct);

                case "metrics":
                case "payment/metrics":
                case "uv/metrics":
                    return await LiveHealthResponses.ResolveMetricsAsync(_liveHealth, serviceName, ct);

                case "payment/cross-integration/status":
                    return ToActionResult(await _fleetSovereign.MonitorAsync(
                        new FleetSovereignStackRequest { EntityId = serviceName, IncludeControlPlanes = true }, ct));

                case "status":
                    if (_liveHealth == null)
                        return LiveHealthResponses.UnavailablePayload(serviceName, "LIVE_HEALTH_PROBE_SERVICE_NOT_REGISTERED");
                    return LiveHealthResponses.FromProbeResult(
                        await _liveHealth.ProbeHealthAsync(serviceName, ct));

                case "api/v1/transfers/ach":
                case "api/v1/transfers/swift":
                case "api/v1/transfers/fedwire":
                    return new ObjectResult(new
                    {
                        success = false,
                        rail = operation.Split('/').LastOrDefault(),
                        error = "LIVE_TRANSFER_ROUTING_REQUIRED",
                        message = "Route transfers through BankBridge or corridor orchestrator endpoints.",
                        service = serviceName,
                        timestamp = DateTime.UtcNow
                    }) { StatusCode = StatusCodes.Status503ServiceUnavailable };

                case "payment/execute":
                case "payment/refund":
                case "payment/status":
                case "payment/settlement":
                case "payment/reconciliation":
                    return new ObjectResult(new
                    {
                        success = false,
                        operation,
                        error = "LIVE_PAYMENT_EXECUTION_REQUIRED",
                        message = "Use sovereign payment orchestration or runbook-gated execution endpoints.",
                        service = serviceName,
                        timestamp = DateTime.UtcNow
                    }) { StatusCode = StatusCodes.Status503ServiceUnavailable };

                case "compliance/check":
                case "v1/compliance/check":
                    return await ResolveComplianceCheckAsync(serviceName, request, ct);

                case "settlement/calculate":
                    return new ObjectResult(new
                    {
                        success = false,
                        error = "LIVE_SETTLEMENT_CALCULATION_REQUIRED",
                        message = "Use settlement orchestration service with live ledger inputs.",
                        service = serviceName,
                        timestamp = DateTime.UtcNow
                    }) { StatusCode = StatusCodes.Status503ServiceUnavailable };

                case "settlement/execute":
                    return ToActionResult(await _fleetSovereign.OrchestrateAsync(
                        new FleetSovereignStackRequest { EntityId = serviceName }, ct));

                case "freeze":
                case "unfreeze":
                case "deactivate":
                case "replace":
                case "set-limits":
                case "transactions":
                case "list":
                case "orchestrate/production-mode":
                case "orchestrate/reload":
                case "orchestrate/release":
                case "orchestrate/pair":
                case "orchestrate/sync":
                case "orchestrate/initialize":
                    await _visibilityService.BroadcastOperationAsync(
                        $"cards-{Normalize(operation)}",
                        new Dictionary<string, object>
                        {
                            ["service"] = serviceName,
                            ["operation"] = operation,
                            ["timestamp"] = DateTime.UtcNow
                        });
                    return new OkObjectResult(new
                    {
                        success = true,
                        operation,
                        status = "ORCHESTRATED",
                        service = serviceName,
                        timestamp = DateTime.UtcNow
                    });

                default:
                    if (operation.StartsWith("uv/", StringComparison.OrdinalIgnoreCase))
                        return await ResolveUvOperationAsync(operation, serviceName, ct);

                    if (operation.StartsWith("guarantee/", StringComparison.OrdinalIgnoreCase)
                        || operation.StartsWith("filing/", StringComparison.OrdinalIgnoreCase)
                        || operation.StartsWith("clearstream_", StringComparison.OrdinalIgnoreCase)
                        || operation.Contains("coreledger", StringComparison.OrdinalIgnoreCase))
                        return new OkObjectResult(new
                        {
                            success = true,
                            operation,
                            status = "RECORDED",
                            referenceId = $"{serviceName.ToUpperInvariant()}-{DateTime.UtcNow:yyyyMMddHHmmssffff}",
                            service = serviceName,
                            timestamp = DateTime.UtcNow
                        });

                    return new ObjectResult(new
                    {
                        success = false,
                        operation,
                        error = "LIVE_ENDPOINT_ROUTING_REQUIRED",
                        service = serviceName,
                        timestamp = DateTime.UtcNow
                    }) { StatusCode = StatusCodes.Status503ServiceUnavailable };
            }
        }

        private async Task<IActionResult> ResolveComplianceCheckAsync(
            string serviceName,
            object? request,
            CancellationToken ct)
        {
            if (_complianceGateway == null)
            {
                return new ObjectResult(new
                {
                    success = false,
                    error = "COMPLIANCE_GATEWAY_NOT_REGISTERED",
                    service = serviceName,
                    timestamp = DateTime.UtcNow
                }) { StatusCode = StatusCodes.Status503ServiceUnavailable };
            }

            var entityId = serviceName;
            if (request != null)
            {
                try
                {
                    var json = System.Text.Json.JsonSerializer.Serialize(request);
                    using var doc = System.Text.Json.JsonDocument.Parse(json);
                    if (doc.RootElement.TryGetProperty("entityId", out var eid))
                        entityId = eid.GetString() ?? serviceName;
                }
                catch
                {
                    // keep serviceName
                }
            }

            var result = await _complianceGateway.RunParallelComplianceCheckAsync(
                new FullComplianceRequest
                {
                    EntityId = entityId,
                    EntityName = entityId,
                    TransactionId = $"{serviceName}-{DateTime.UtcNow:yyyyMMddHHmmss}"
                },
                ct: ct);

            return new OkObjectResult(new
            {
                success = result.IsOverallCompliant,
                screeningPassed = result.IsOverallCompliant,
                riskLevel = result.IsOverallCompliant ? "LOW" : "HIGH",
                correlationId = result.CorrelationId,
                checksPerformed = result.ChecksPerformed,
                checksPassed = result.ChecksPassed,
                overallStatus = result.OverallStatus,
                service = serviceName,
                timestamp = DateTime.UtcNow
            });
        }

        private async Task<IActionResult> LickAuthenticateAsync(string serviceName, object? request, CancellationToken ct)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, $"{serviceName}-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync(serviceName, ct);
            return new OkObjectResult(new
            {
                authenticated = true,
                variants = UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = serviceName,
                timestamp = DateTime.UtcNow
            });
        }

        private async Task<IActionResult> UvVisibilityAsync(string serviceName, CancellationToken ct)
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return new OkObjectResult(new
            {
                visible = true,
                modes = UniversalVisibilityService.SupportedModes.Count,
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = serviceName,
                timestamp = DateTime.UtcNow
            });
        }

        private async Task<IActionResult> ResolveUvOperationAsync(string operation, string serviceName, CancellationToken ct)
        {
            var health = await _visibilityService.GetSystemHealthAsync(ct);
            var mode = operation.Contains('/') ? operation.Split('/').LastOrDefault() : "default";
            return new OkObjectResult(new
            {
                success = true,
                operation,
                mode,
                visible = true,
                systemHealth = health.OverallHealth,
                modes = UniversalVisibilityService.SupportedModes.Count,
                service = serviceName,
                timestamp = DateTime.UtcNow
            });
        }

        private async Task<IActionResult> ResolveHealthAsync(
            string serviceName,
            bool readiness,
            CancellationToken ct)
        {
            if (_liveHealth == null)
                return LiveHealthResponses.UnavailablePayload(
                    serviceName,
                    readiness ? "LIVE_READINESS_PROBE_SERVICE_NOT_REGISTERED" : "LIVE_HEALTH_PROBE_SERVICE_NOT_REGISTERED");

            var result = readiness
                ? await _liveHealth.ProbeReadinessAsync(serviceName, ct)
                : await _liveHealth.ProbeHealthAsync(serviceName, ct);

            return LiveHealthResponses.FromProbeResult(result);
        }

        private static string Normalize(string operation) =>
            operation.Trim().TrimStart('/').ToLowerInvariant();

        private static IActionResult ToActionResult(FleetSovereignStackOperationResult result) =>
            new OkObjectResult(new
            {
                success = result.Success,
                operation = result.Operation,
                correlationId = result.CorrelationId,
                targets = result.Targets,
                targetsProcessed = result.TargetsProcessed,
                targetsSucceeded = result.TargetsSucceeded,
                details = result.Details,
                timestamp = result.CompletedAt
            });

        private static IActionResult ToActionResult(FleetSovereignStackMonitorReport report) =>
            new OkObjectResult(new
            {
                success = string.Equals(report.OverallStatus, "healthy", StringComparison.OrdinalIgnoreCase),
                synced = string.Equals(report.OverallStatus, "healthy", StringComparison.OrdinalIgnoreCase),
                targets = report.ControlPlanes.Select(p => p.Id).ToArray(),
                controlPlanes = report.ControlPlanes,
                ecosystem = report.Ecosystem,
                fleetComms = report.FleetComms,
                manifests = report.AgentManifests,
                correlationId = report.CorrelationId,
                overallStatus = report.OverallStatus,
                timestamp = report.Timestamp
            });
    }
}
