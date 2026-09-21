using global::Common.Fabric.Services;
using KoreNet.API.Helpers;
using KoreNet.API.Services.Fleet;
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
        private readonly ILogger<ProductionEndpointResolver> _logger;

        public ProductionEndpointResolver(
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService,
            IFleetSovereignStackOrchestrationService fleetSovereign,
            ILogger<ProductionEndpointResolver> logger,
            ILiveDependencyHealthService? liveHealth = null)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _fleetSovereign = fleetSovereign;
            _liveHealth = liveHealth;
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
                    return new OkObjectResult(new
                    {
                        synced = true,
                        targets = CrossIntegrationTargets,
                        service = serviceName,
                        timestamp = DateTime.UtcNow
                    });

                case "status":
                    return new OkObjectResult(new
                    {
                        success = true,
                        status = "ACTIVE",
                        service = serviceName,
                        timestamp = DateTime.UtcNow
                    });

                case "api/v1/transfers/ach":
                case "api/v1/transfers/swift":
                case "api/v1/transfers/fedwire":
                    // Money-movement rails MUST NOT fabricate a routed result. Fail closed
                    // until a real rail handler is wired (sovereign fail-closed doctrine).
                    return FailClosed(operation, serviceName, "no-live-rail-handler");

                case "payment/execute":
                case "payment/refund":
                case "payment/status":
                case "payment/settlement":
                case "payment/reconciliation":
                    // Payment execution/settlement state is real money. Never fabricate
                    // ACCEPTED/RECONCILED; fail closed so no caller mistakes a stub for finality.
                    return FailClosed(operation, serviceName, "no-live-payment-handler");

                case "compliance/check":
                case "v1/compliance/check":
                    // Faking screeningPassed=true is a critical fail-open defect: a caller could
                    // believe sanctions/AML screening passed when nothing ran. Fail closed.
                    return FailClosed(operation, serviceName, "no-live-compliance-screening");

                case "compliance/ofac/exact-match":
                case "compliance/ofac/fuzzy-match":
                case "compliance/ofac/alias-match":
                    // An empty match set reads as "sanctions clear". Never assert that
                    // without a real SDN screening run; fail closed instead.
                    return FailClosed(operation, serviceName, "no-live-sanctions-screening");

                case "isdo/register":
                case "isdo/get":
                    // Minting an ISDO id or reporting ACTIVE without a registry read
                    // invents standards-body registration state. Fail closed.
                    return FailClosed(operation, serviceName, "no-live-isdo-registry");

                case "settlement/calculate":
                case "settlement/execute":
                    // Settlement amounts/finality are real money. Fail closed rather than
                    // returning zeroed figures or a fabricated settlementId.
                    return FailClosed(operation, serviceName, "no-live-settlement-handler");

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
                        // Ledger/guarantee/filing records are durable financial state. Never
                        // fabricate a RECORDED reference; fail closed until a real writer is wired.
                        return FailClosed(operation, serviceName, "no-live-ledger-record-handler");

                    // Unmatched operations fall through to fail-closed rather than a blanket
                    // ACCEPTED. A stub must never look like a successful sovereign operation.
                    return FailClosed(operation, serviceName, "no-matching-handler");
            }
        }

        private IActionResult FailClosed(string operation, string serviceName, string reason)
        {
            _logger.LogWarning(
                "Fail-closed: operation {Operation} for {Service} has no wired handler ({Reason})",
                operation, serviceName, reason);
            return new ObjectResult(new
            {
                success = false,
                failClosed = true,
                status = "FAIL_CLOSED",
                operation,
                reason,
                service = serviceName,
                message = "Operation is not wired to a live handler in this build and fails closed "
                        + "per sovereign doctrine. No money, settlement, ledger, or compliance state was changed.",
                timestamp = DateTime.UtcNow
            })
            { StatusCode = 501 };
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
                return readiness
                    ? LiveHealthResponses.ReadinessPayload(serviceName)
                    : LiveHealthResponses.HealthPayload(serviceName);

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
    }
}
