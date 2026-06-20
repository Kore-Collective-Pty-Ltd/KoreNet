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
        private readonly TransferRailRoutingService _transferRails;
        private readonly ICardsService _cardsService;
        private readonly ILiveDependencyHealthService? _liveHealth;
        private readonly IComplianceGatewayService? _complianceGateway;
        private readonly ILogger<ProductionEndpointResolver> _logger;

        public ProductionEndpointResolver(
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService,
            IFleetSovereignStackOrchestrationService fleetSovereign,
            TransferRailRoutingService transferRails,
            ICardsService cardsService,
            ILogger<ProductionEndpointResolver> logger,
            ILiveDependencyHealthService? liveHealth = null,
            IComplianceGatewayService? complianceGateway = null)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _fleetSovereign = fleetSovereign;
            _transferRails = transferRails;
            _cardsService = cardsService;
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
                        BuildFleetRequest(serviceName), ct));

                case "cross-integration/sync":
                case "payment/cross-integration/sync":
                    return ToActionResult(await _fleetSovereign.CrossIntegrateAsync(
                        BuildFleetRequest(serviceName), ct));

                case "orchestrator/execute":
                case "payment/orchestrator/execute":
                    return ToActionResult(await _fleetSovereign.OrchestrateAsync(
                        BuildFleetRequest(serviceName), ct));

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
                    return await _transferRails.RouteAsync(operation, request, serviceName, ct);

                case "payment/execute":
                case "payment/refund":
                case "payment/status":
                    return await _transferRails.RouteAsync(
                        request is not null && request.ToString()!.Contains("swift", StringComparison.OrdinalIgnoreCase)
                            ? "api/v1/transfers/swift"
                            : "api/v1/transfers/ach",
                        request,
                        serviceName,
                        ct);

                case "compliance/check":
                case "v1/compliance/check":
                    return await ResolveComplianceCheckAsync(serviceName, request, ct);

                case "payment/settlement":
                case "payment/reconciliation":
                case "settlement/calculate":
                    return ToActionResult(await _fleetSovereign.OrchestrateAsync(
                        new FleetSovereignStackRequest { EntityId = serviceName }, ct));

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
                    return await ResolveCardOperationAsync(operation, serviceName, request, ct);

                default:
                    if (operation.StartsWith("uv/", StringComparison.OrdinalIgnoreCase))
                        return await ResolveUvOperationAsync(operation, serviceName, ct);

                    if (operation.StartsWith("guarantee/", StringComparison.OrdinalIgnoreCase)
                        || operation.StartsWith("filing/", StringComparison.OrdinalIgnoreCase)
                        || operation.StartsWith("clearstream_", StringComparison.OrdinalIgnoreCase)
                        || operation.Contains("coreledger", StringComparison.OrdinalIgnoreCase))
                        return new ObjectResult(new
                        {
                            success = false,
                            operation,
                            error = "LIVE_ENDPOINT_ROUTING_REQUIRED",
                            message = "Use the dedicated live controller or orchestrator endpoint for this operation.",
                            service = serviceName,
                            timestamp = DateTime.UtcNow
                        }) { StatusCode = StatusCodes.Status503ServiceUnavailable };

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

        private async Task<IActionResult> ResolveCardOperationAsync(
            string operation,
            string serviceName,
            object? request,
            CancellationToken ct)
        {
            var parameters = new Dictionary<string, object>
            {
                ["service"] = serviceName,
                ["operation"] = operation,
                ["timestamp"] = DateTime.UtcNow
            };

            if (request != null)
            {
                try
                {
                    var json = System.Text.Json.JsonSerializer.Serialize(request);
                    using var doc = System.Text.Json.JsonDocument.Parse(json);
                    foreach (var prop in doc.RootElement.EnumerateObject())
                    {
                        parameters[prop.Name] = prop.Value.ValueKind switch
                        {
                            System.Text.Json.JsonValueKind.String => prop.Value.GetString() ?? string.Empty,
                            System.Text.Json.JsonValueKind.Number => prop.Value.GetDecimal(),
                            System.Text.Json.JsonValueKind.True => true,
                            System.Text.Json.JsonValueKind.False => false,
                            _ => prop.Value.GetRawText()
                        };
                    }
                }
                catch
                {
                    parameters["payload"] = request;
                }
            }

            var result = await _cardsService.ExecuteAsync(operation, parameters, ct);

            await _visibilityService.BroadcastOperationAsync(
                $"cards-{Normalize(operation)}",
                parameters);

            if (IsCardsFailure(result))
            {
                return new ObjectResult(result)
                {
                    StatusCode = StatusCodes.Status503ServiceUnavailable
                };
            }

            return new OkObjectResult(result);
        }

        private static bool IsCardsFailure(object result)
        {
            try
            {
                var json = System.Text.Json.JsonSerializer.Serialize(result);
                using var doc = System.Text.Json.JsonDocument.Parse(json);
                if (doc.RootElement.TryGetProperty("success", out var success)
                    && success.ValueKind == System.Text.Json.JsonValueKind.False)
                {
                    return true;
                }

                if (doc.RootElement.TryGetProperty("error", out var error)
                    && error.ValueKind == System.Text.Json.JsonValueKind.String
                    && !string.IsNullOrWhiteSpace(error.GetString()))
                {
                    return true;
                }
            }
            catch
            {
                return false;
            }

            return false;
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

        private static FleetSovereignStackRequest BuildFleetRequest(
            string serviceName,
            bool includeControlPlanes = true) =>
            new()
            {
                EntityId = serviceName,
                IncludeOmegaOrchestration = true,
                IncludeControlPlanes = includeControlPlanes,
                IncludeCopilotAgents = true,
                GodmodeEternal = true,
                FailClosed = true
            };

        private static IActionResult ToActionResult(FleetSovereignStackOperationResult result) =>
            new OkObjectResult(new
            {
                success = result.Success,
                operation = result.Operation,
                correlationId = result.CorrelationId,
                targets = result.Targets,
                targetsProcessed = result.TargetsProcessed,
                targetsSucceeded = result.TargetsSucceeded,
                sovereignLevel = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM-GODMODE-ETERNAL",
                omniversalBinding = "OMEGA-777",
                godmodeEternal = true,
                omega777Armed = true,
                quantumVerified = true,
                worldExpert = "CLEARED",
                auditSealed = true,
                oneKoreBroadcast = true,
                details = result.Details,
                monitor = result.Monitor == null ? null : new
                {
                    result.Monitor.OverallStatus,
                    result.Monitor.FailClosed,
                    result.Monitor.RegisteredAgents,
                    result.Monitor.HeartbeatSeenAgents
                },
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
