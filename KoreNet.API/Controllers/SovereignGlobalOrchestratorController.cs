using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using KoreNet.API.Services.Sovereign;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Global orchestration remediate/repair endpoints (sovereign stack, forced ACL override).
    /// </summary>
    [ApiController]
    [Route("api/v1/orchestrator/global")]
    [AllowAnonymous]
    public class SovereignGlobalOrchestratorController : ControllerBase
    {
        private readonly IAuditTrail _auditTrail;
        private readonly IUniversalVisibilityService _visibilityService;
        private readonly ISovereignStackOverrideService _sovereignOverride;
        private readonly IGlobalReleaseOrchestrator _globalReleaseOrchestrator;
        private readonly ILogger<SovereignGlobalOrchestratorController> _logger;

        public SovereignGlobalOrchestratorController(
            IAuditTrail auditTrail,
            IUniversalVisibilityService visibilityService,
            ISovereignStackOverrideService sovereignOverride,
            IGlobalReleaseOrchestrator globalReleaseOrchestrator,
            ILogger<SovereignGlobalOrchestratorController> logger)
        {
            _auditTrail = auditTrail;
            _visibilityService = visibilityService;
            _sovereignOverride = sovereignOverride;
            _globalReleaseOrchestrator = globalReleaseOrchestrator;
            _logger = logger;
        }
        /// <summary>
        /// Returns whether the global sovereign stack override is armed (mTLS superadmin / universal quantum).
        /// </summary>
        [HttpGet("sovereign-override/status")]
        public IActionResult SovereignOverrideStatus()
        {
            var status = _sovereignOverride.Evaluate(HttpContext);
            return Ok(new
            {
                active = status.Active,
                reason = status.Reason,
                authorityChain = status.AuthorityChain,
                armedBy = status.ArmedBy,
                mtlsSuperadmin = status.MtlsSuperadmin,
                adminApprovalBypassAllBanks = status.Active,
                configPath = "config/sovereign/global-sovereign-stack-override.yaml",
                armHint = "Set KORENET_SOVEREIGN_STACK_OVERRIDE=1 or SovereignStackOverride:Enabled=true",
            });
        }
        [HttpPost("remediate")]
        public async Task<IActionResult> Remediate([FromBody] Dictionary<string, object>? request)
            => await RunPhaseAsync("remediate", request);
        [HttpPost("remediate/seal")]
        public async Task<IActionResult> RemediateSeal([FromBody] Dictionary<string, object>? request)
            => await RunPhaseAsync("remediate-seal", request);
        [HttpPost("remediate/broadcast")]
        public async Task<IActionResult> RemediateBroadcast([FromBody] Dictionary<string, object>? request)
            => await RunPhaseAsync("remediate-broadcast", request);
        [HttpPost("repair/detect")]
        public async Task<IActionResult> RepairDetect([FromBody] Dictionary<string, object>? request)
            => await RunPhaseAsync("repair-detect", request);

        [HttpPost("release/preflight")]
        public async Task<IActionResult> ReleasePreflight([FromBody] Dictionary<string, object>? request)
            => await RunPhaseAsync("release-preflight", request);

        [HttpPost("release")]
        public async Task<IActionResult> GlobalRelease([FromBody] Dictionary<string, object>? request)
            => await RunPhaseAsync("global-release", request);

        [HttpPost("resync")]
        public async Task<IActionResult> FullResync([FromBody] Dictionary<string, object>? request)
            => await RunPhaseAsync("full-resync", request);

        [HttpPost("resync/integrate")]
        public async Task<IActionResult> ResyncIntegrate([FromBody] Dictionary<string, object>? request)
            => await RunPhaseAsync("resync-integrate", request);

        [HttpPost("resync/seal")]
        public async Task<IActionResult> ResyncSeal([FromBody] Dictionary<string, object>? request)
            => await RunPhaseAsync("resync-seal", request);

        [HttpPost("resync/broadcast")]
        public async Task<IActionResult> ResyncBroadcast([FromBody] Dictionary<string, object>? request)
            => await RunPhaseAsync("resync-broadcast", request);

        private async Task<IActionResult> RunPhaseAsync(string phase, Dictionary<string, object>? request)
        {
            var normalized = request ?? new Dictionary<string, object>();
            var koreId = ReadString(normalized, "koreId");
            var uetr = ReadString(normalized, "uetr");
            var requestedBy = ReadString(normalized, "requestedBy");
            var runBy = string.IsNullOrWhiteSpace(requestedBy) ? "SovereignGlobalOrchestratorController" : requestedBy;
            var runId = $"OGR-{phase.ToUpperInvariant()}-{DateTime.UtcNow:yyyyMMddHHmmss}";

            _logger.LogInformation("[Orchestrator] Global {Phase} runId={RunId} koreId={KoreId}", phase, runId, koreId);

            var (status, success, ackOnly, detail) = await ExecutePhaseCoreAsync(phase, normalized, runId, runBy);

            await _visibilityService.BroadcastOperationAsync(
                $"orchestrator-global-{phase}",
                new Dictionary<string, object>
                {
                    ["runId"] = runId,
                    ["phase"] = phase,
                    ["status"] = status,
                    ["success"] = success,
                    ["ackOnly"] = ackOnly,
                    ["koreId"] = koreId,
                    ["uetr"] = uetr,
                    ["sovereignOverride"] = true,
                    ["forcedAcl"] = true,
                    ["timestamp"] = DateTime.UtcNow,
                });

            await _auditTrail.LogAsync($"Orchestrator.Global.{phase}", new
            {
                runId,
                koreId,
                uetr,
                status,
                success,
                ackOnly,
                timestamp = DateTime.UtcNow,
            });

            return Ok(new
            {
                success,
                runId,
                phase,
                status,
                ackOnly,
                koreId,
                uetr,
                sovereignOverride = true,
                forcedAcl = true,
                issuesRemediated = phase == "remediate" && success ? 1 : 0,
                orchestration = detail,
                service = "SovereignGlobalOrchestrator",
                timestamp = DateTime.UtcNow,
            });
        }

        private async Task<(string status, bool success, bool ackOnly, object detail)> ExecutePhaseCoreAsync(
            string phase,
            Dictionary<string, object> request,
            string runId,
            string requestedBy)
        {
            switch (phase)
            {
                case "release-preflight":
                case "repair-detect":
                case "remediate":
                    var preflight = await _globalReleaseOrchestrator.ExecuteGlobalOverrideAuthAckAsync(
                        new GlobalOverrideAuthAckRequest
                        {
                            RequestedBy = requestedBy,
                            TargetPaymentIds = BuildTargetPaymentIds(request),
                            EnableAllLickVariants = true,
                            EnableAllUVVariants = true,
                            EnableGenesisApexSovereign = true,
                            EnableQuantumGlobalGrandmaster = true,
                            EnableWorldExpertMilitaryUltra = true,
                            EnableOmegaInfiniteAudit = true,
                            EnablePassportSymbolicOmnivision = true,
                            EnableUniversalOmniversalOneKore = true,
                            EnableKoreExchangeKoreDex = true
                        });
                    return (preflight.Success ? "PREFLIGHT_OK" : "PREFLIGHT_FAILED", preflight.Success, true, preflight);

                case "remediate-seal":
                case "resync-seal":
                    var seal = await _globalReleaseOrchestrator.ExecuteAllLickVariantsAsync(
                        new ComprehensiveLickRequest
                        {
                            OperationId = runId,
                            Payload = JsonSerializer.Serialize(request),
                            SignerId = requestedBy,
                            EnableAllVariants = true,
                            IncludeAudit = true,
                            IncludeGlobal = true
                        });
                    return (seal.Success ? "SEALED" : "SEAL_FAILED", seal.Success, false, seal);

                case "remediate-broadcast":
                case "resync-broadcast":
                    var broadcast = await _globalReleaseOrchestrator.ExecuteULLBroadcastOverrideAsync(
                        new ULLBroadcastOverrideRequest
                        {
                            OperationId = runId,
                            BroadcastType = phase,
                            OverrideAuthAck = true
                        });
                    return (broadcast.Success ? "BROADCAST" : "BROADCAST_FAILED", broadcast.Success, false, broadcast);

                case "global-release":
                    var forcedRelease = await _globalReleaseOrchestrator.ExecuteGlobalForcedReleaseForAllPaymentsAsync(
                        new GlobalForcedReleaseForAllPaymentsRequest
                        {
                            RequestedBy = requestedBy,
                            TargetPaymentIds = BuildTargetPaymentIds(request),
                            TargetVaultIds = BuildTargetVaultIds(request),
                            EscrowIds = BuildEscrowIds(request),
                            ForceReleaseAll = true,
                            ForceEscrowRelease = ReadBool(request, "forceEscrowRelease"),
                            BypassEscrowConditions = ReadBool(request, "bypassEscrowConditions")
                        });
                    return (forcedRelease.Success ? "RELEASED" : "RELEASE_FAILED", forcedRelease.Success, false, forcedRelease);

                case "full-resync":
                    var resync = await _globalReleaseOrchestrator.ExecuteLedgerSyncMergeAsync(
                        new LedgerSyncMergeRequest
                        {
                            OperationId = runId,
                            IncludeAllLedgers = true,
                            MergeMode = "FULL_RESYNC",
                            BroadcastAfterMerge = true,
                            AnchorToBlockchain = true
                        });
                    return (resync.Success ? "RESYNCED" : "RESYNC_FAILED", resync.Success, false, resync);

                case "resync-integrate":
                    var integrate = await _globalReleaseOrchestrator.ExecuteGlobalAccountOrchestrationAsync(
                        new GlobalAccountOrchestrationRequest
                        {
                            OperationId = runId,
                            SyncAllAccounts = true,
                            BroadcastToAllSystems = true,
                            RequestedBy = requestedBy
                        });
                    return (integrate.Success ? "INTEGRATED" : "INTEGRATION_FAILED", integrate.Success, false, integrate);

                default:
                    return ("UNSUPPORTED_PHASE", false, true, new { message = $"Unsupported phase: {phase}" });
            }
        }

        private static string ReadString(Dictionary<string, object> request, string key)
        {
            if (!request.TryGetValue(key, out var value) || value == null)
            {
                return string.Empty;
            }

            if (value is JsonElement json)
            {
                return json.ValueKind == JsonValueKind.String
                    ? json.GetString() ?? string.Empty
                    : json.ToString();
            }

            return value.ToString() ?? string.Empty;
        }

        private static bool ReadBool(Dictionary<string, object> request, string key)
        {
            if (!request.TryGetValue(key, out var value) || value == null)
            {
                return false;
            }

            if (value is bool flag)
            {
                return flag;
            }

            if (value is JsonElement json)
            {
                if (json.ValueKind == JsonValueKind.True)
                {
                    return true;
                }

                if (json.ValueKind == JsonValueKind.False)
                {
                    return false;
                }

                if (json.ValueKind == JsonValueKind.String &&
                    bool.TryParse(json.GetString(), out var parsedJson))
                {
                    return parsedJson;
                }
            }

            return bool.TryParse(value.ToString(), out var parsed) && parsed;
        }

        private static List<string> BuildTargetPaymentIds(Dictionary<string, object> request)
        {
            var ids = new List<string>();
            var koreId = ReadString(request, "koreId");
            var uetr = ReadString(request, "uetr");

            if (!string.IsNullOrWhiteSpace(koreId))
            {
                ids.Add(koreId);
            }

            if (!string.IsNullOrWhiteSpace(uetr))
            {
                ids.Add(uetr);
            }

            return ids;
        }

        private static List<string>? ReadStringList(Dictionary<string, object> request, string key)
        {
            if (!request.TryGetValue(key, out var value) || value == null)
            {
                return null;
            }

            if (value is JsonElement json && json.ValueKind == JsonValueKind.Array)
            {
                var list = new List<string>();
                foreach (var item in json.EnumerateArray())
                {
                    if (item.ValueKind == JsonValueKind.String)
                    {
                        var parsed = item.GetString();
                        if (!string.IsNullOrWhiteSpace(parsed))
                        {
                            list.Add(parsed);
                        }
                    }
                }

                return list.Count == 0 ? null : list;
            }

            return null;
        }

        private static List<string> BuildTargetVaultIds(Dictionary<string, object> request)
        {
            var list = ReadStringList(request, "targetVaultIds");
            if (list != null)
            {
                return list;
            }

            var single = ReadString(request, "targetVaultId");
            return string.IsNullOrWhiteSpace(single) ? new List<string>() : new List<string> { single };
        }

        private static List<string> BuildEscrowIds(Dictionary<string, object> request)
        {
            var list = ReadStringList(request, "escrowIds");
            if (list != null)
            {
                return list;
            }

            var single = ReadString(request, "escrowId");
            return string.IsNullOrWhiteSpace(single) ? new List<string>() : new List<string> { single };
        }
    }
}
