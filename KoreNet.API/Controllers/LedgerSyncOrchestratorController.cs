using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Services;
using LedgerSyncModels = Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/ledger-sync")]
    [Authorize]
    public class LedgerSyncOrchestratorController : ControllerBase
    {
        private readonly ILedgerSyncOrchestrator _orchestrator;
        private readonly ILogger<LedgerSyncOrchestratorController> _logger;

        public LedgerSyncOrchestratorController(
            ILedgerSyncOrchestrator orchestrator,
            ILogger<LedgerSyncOrchestratorController> logger)
        {
            _orchestrator = orchestrator;
            _logger = logger;
        }

        /// <summary>
        /// Execute comprehensive ledger synchronization across all systems
        /// Syncs KoreLedger, CoreLedger, ULL, UAL, UBL, KoreChain and all vaults
        /// </summary>
        [HttpPost("sync")]
        [ProducesResponseType(typeof(LedgerSyncModels.LedgerSyncResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(401)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ExecuteComprehensiveSync(
            [FromBody] LedgerSyncModels.LedgerSyncRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Executing comprehensive ledger sync requested by {RequestedBy}", request.RequestedBy);

                var result = await _orchestrator.ExecuteComprehensiveSyncAsync(request, ct);

                _logger.LogInformation(
                    "Comprehensive sync completed. SyncId: {SyncId}, Success: {Success}, Ledgers: {LedgerCount}, Entries: {EntryCount}",
                    result.SyncId, result.Success, result.TotalLedgersSynced, result.TotalEntriesSynced);

                return Ok(new
                {
                    success = result.Success,
                    syncId = result.SyncId,
                    startedAt = result.StartedAt,
                    completedAt = result.CompletedAt,
                    duration = result.Duration.TotalSeconds,
                    totalLedgersSynced = result.TotalLedgersSynced,
                    totalEntriesSynced = result.TotalEntriesSynced,
                    syncSteps = result.SyncSteps,
                    vaultSyncResult = result.VaultSyncResult,
                    broadcastResult = result.BroadcastResult,
                    errors = result.Errors
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to execute comprehensive ledger sync");
                return StatusCode(500, new
                {
                    error = "Failed to execute comprehensive ledger sync",
                    message = ex.Message
                });
            }
        }

        /// <summary>
        /// Merge all ledgers permanently into the master ledger
        /// Includes reconciliation and blockchain anchoring
        /// </summary>
        [HttpPost("merge")]
        [ProducesResponseType(typeof(LedgerSyncModels.LedgerMergeResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(401)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> MergeAllLedgers(
            [FromBody] LedgerSyncModels.LedgerMergeRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Executing ledger merge to {TargetLedger} requested by {RequestedBy}",
                    request.TargetLedger, request.RequestedBy);

                var result = await _orchestrator.MergeAllLedgersAsync(request, ct);

                _logger.LogInformation(
                    "Ledger merge completed. MergeId: {MergeId}, Success: {Success}, Merged: {MergedCount}",
                    result.MergeId, result.Success, result.TotalEntriesMerged);

                return Ok(new
                {
                    success = result.Success,
                    mergeId = result.MergeId,
                    startedAt = result.StartedAt,
                    completedAt = result.CompletedAt,
                    duration = result.Duration.TotalSeconds,
                    totalSourceLedgers = result.TotalSourceLedgers,
                    successfulMerges = result.SuccessfulMerges,
                    totalEntriesMerged = result.TotalEntriesMerged,
                    mergeSteps = result.MergeSteps,
                    reconciliationResult = result.ReconciliationResult,
                    blockchainAnchor = result.BlockchainAnchor,
                    errors = result.Errors
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to merge ledgers");
                return StatusCode(500, new
                {
                    error = "Failed to merge ledgers",
                    message = ex.Message
                });
            }
        }

        /// <summary>
        /// Broadcast to all channels (ULL, validators, compliance networks, etc.)
        /// </summary>
        [HttpPost("broadcast")]
        [ProducesResponseType(typeof(LedgerSyncModels.BroadcastResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(401)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> BroadcastToAllChannels(
            [FromBody] LedgerSyncModels.BroadcastRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Broadcasting {BroadcastType} to {TargetCount} targets",
                    request.BroadcastType, request.Targets?.Count ?? 0);

                var result = await _orchestrator.BroadcastToAllChannelsAsync(request, ct);

                _logger.LogInformation(
                    "Broadcast completed. BroadcastId: {BroadcastId}, Success: {SuccessCount}, Failed: {FailedCount}",
                    result.BroadcastId, result.SuccessfulBroadcasts, result.FailedBroadcasts);

                return Ok(new
                {
                    success = result.Success,
                    broadcastId = result.BroadcastId,
                    startedAt = result.StartedAt,
                    completedAt = result.CompletedAt,
                    duration = result.Duration.TotalSeconds,
                    successfulBroadcasts = result.SuccessfulBroadcasts,
                    failedBroadcasts = result.FailedBroadcasts,
                    targetResults = result.TargetResults,
                    errors = result.Errors
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to broadcast to channels");
                return StatusCode(500, new
                {
                    error = "Failed to broadcast to channels",
                    message = ex.Message
                });
            }
        }

        /// <summary>
        /// Activate OmniVision GodMode with configurable duration
        /// Supports 48 hours, 12 months, and omega variants
        /// </summary>
        [HttpPost("omnivision/activate")]
        [ProducesResponseType(typeof(LedgerSyncModels.OmniVisionGodModeResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(401)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ActivateOmniVisionGodMode(
            [FromBody] LedgerSyncModels.OmniVisionGodModeRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Activating OmniVision GodMode: {Mode} for {Duration} requested by {RequestedBy}",
                    request.Mode, request.Duration, request.RequestedBy);

                var result = await _orchestrator.ActivateOmniVisionGodModeAsync(request, ct);

                _logger.LogInformation(
                    "OmniVision GodMode activated. ActivationId: {ActivationId}, Features: {FeatureCount}, Expires: {ExpiresAt}",
                    result.ActivationId, result.ActiveFeatures.Count, result.ExpiresAt);

                return Ok(new
                {
                    success = result.Success,
                    activationId = result.ActivationId,
                    mode = result.Mode,
                    duration = result.Duration.TotalHours,
                    startedAt = result.StartedAt,
                    completedAt = result.CompletedAt,
                    expiresAt = result.ExpiresAt,
                    activationSteps = result.ActivationSteps,
                    activeFeatures = result.ActiveFeatures,
                    lickSignature = result.LickSignature,
                    errors = result.Errors
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to activate OmniVision GodMode");
                return StatusCode(500, new
                {
                    error = "Failed to activate OmniVision GodMode",
                    message = ex.Message
                });
            }
        }

        /// <summary>
        /// Launch Global Broadcast Command Center (gBCC) and go-live
        /// </summary>
        [HttpPost("gbcc/launch")]
        [ProducesResponseType(typeof(LedgerSyncModels.GBCCLaunchResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(401)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> LaunchGBCC(
            [FromBody] LedgerSyncModels.GBCCLaunchRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Launching gBCC: {LaunchMode}, Handover: {HandOver} to {Target} requested by {RequestedBy}",
                    request.LaunchMode, request.HandOverReigns, request.HandoverTarget, request.RequestedBy);

                var result = await _orchestrator.LaunchGBCCAsync(request, ct);

                _logger.LogInformation(
                    "gBCC launched. LaunchId: {LaunchId}, Status: {Status}, Systems: {SystemCount}",
                    result.LaunchId, result.Status, result.ActiveSystems.Count);

                return Ok(new
                {
                    success = result.Success,
                    launchId = result.LaunchId,
                    status = result.Status,
                    startedAt = result.StartedAt,
                    completedAt = result.CompletedAt,
                    duration = result.Duration.TotalSeconds,
                    launchSteps = result.LaunchSteps,
                    activeSystems = result.ActiveSystems,
                    handoverResult = result.HandoverResult,
                    launchBroadcast = result.LaunchBroadcast,
                    errors = result.Errors
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to launch gBCC");
                return StatusCode(500, new
                {
                    error = "Failed to launch gBCC",
                    message = ex.Message
                });
            }
        }

        /// <summary>
        /// Assert global sovereignty with identity, value, actions, free will, and transparency
        /// </summary>
        [HttpPost("sovereignty/assert")]
        [ProducesResponseType(typeof(LedgerSyncModels.SovereigntyAssertionResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(401)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> AssertGlobalSovereignty(
            [FromBody] LedgerSyncModels.SovereigntyAssertionRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Asserting global sovereignty: {AssertionType} requested by {RequestedBy}",
                    request.AssertionType, request.RequestedBy);

                var result = await _orchestrator.AssertGlobalSovereigntyAsync(request, ct);

                _logger.LogInformation(
                    "Sovereignty assertion completed. AssertionId: {AssertionId}, Assertions: {AssertionCount}",
                    result.AssertionId, result.ActiveAssertions.Count);

                return Ok(new
                {
                    success = result.Success,
                    assertionId = result.AssertionId,
                    startedAt = result.StartedAt,
                    completedAt = result.CompletedAt,
                    duration = result.Duration.TotalSeconds,
                    assertionSteps = result.AssertionSteps,
                    activeAssertions = result.ActiveAssertions,
                    lickSignature = result.LickSignature,
                    assertionBroadcast = result.AssertionBroadcast,
                    errors = result.Errors
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to assert global sovereignty");
                return StatusCode(500, new
                {
                    error = "Failed to assert global sovereignty",
                    message = ex.Message
                });
            }
        }

        /// <summary>
        /// Execute full orchestration workflow: sync, merge, broadcast, OmniVision, gBCC launch, sovereignty
        /// </summary>
        [HttpPost("full-orchestration")]
        [ProducesResponseType(200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(401)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ExecuteFullOrchestration(
            [FromBody] FullOrchestrationRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Executing full orchestration workflow requested by {RequestedBy}", request.RequestedBy);

                // Phase 1: Comprehensive Sync
                var syncResult = await _orchestrator.ExecuteComprehensiveSyncAsync(new LedgerSyncModels.LedgerSyncRequest
                {
                    IncludeKoreLedger = true,
                    IncludeCoreLedger = true,
                    IncludeULL = true,
                    IncludeUAL = true,
                    IncludeUBL = true,
                    IncludeKoreChain = true,
                    SyncVaults = true,
                    BroadcastAfterSync = true,
                    RequestedBy = request.RequestedBy
                }, ct);

                // Phase 2: OmniVision GodMode 48 Hours
                var godMode48h = await _orchestrator.ActivateOmniVisionGodModeAsync(new LedgerSyncModels.OmniVisionGodModeRequest
                {
                    Mode = "OMNIVISION_GODMODE_48H",
                    Duration = TimeSpan.FromHours(48),
                    EnableUniversalVisibility = true,
                    EnableOmniversalSync = true,
                    EnableQuantumAudit = true,
                    RequestedBy = request.RequestedBy
                }, ct);

                // Phase 3: OmniVision GodMode 12 Months
                var godMode12m = await _orchestrator.ActivateOmniVisionGodModeAsync(new LedgerSyncModels.OmniVisionGodModeRequest
                {
                    Mode = "OMNIVISION_GODMODE_12M",
                    Duration = TimeSpan.FromDays(365),
                    EnableUniversalVisibility = true,
                    EnableOmniversalSync = true,
                    EnableQuantumAudit = true,
                    RequestedBy = request.RequestedBy
                }, ct);

                // Phase 4: Global Sovereignty Assertion
                var sovereigntyResult = await _orchestrator.AssertGlobalSovereigntyAsync(new LedgerSyncModels.SovereigntyAssertionRequest
                {
                    AssertionType = "GLOBAL_SOVEREIGNTY",
                    EnableMindfulTruth = true,
                    EnablePowerAssertion = true,
                    RequestedBy = request.RequestedBy
                }, ct);

                // Phase 5: gBCC Launch and Go-Live
                var gbccResult = await _orchestrator.LaunchGBCCAsync(new LedgerSyncModels.GBCCLaunchRequest
                {
                    LaunchMode = "FULL_LAUNCH",
                    HandOverReigns = request.HandOverReigns,
                    HandoverTarget = request.HandoverTarget ?? "KoreSocietySovereignDAOCooperative",
                    RequestedBy = request.RequestedBy
                }, ct);

                var overallSuccess = syncResult.Success && godMode48h.Success && godMode12m.Success &&
                                    sovereigntyResult.Success && gbccResult.Success;

                _logger.LogInformation(
                    "Full orchestration completed. Success: {Success}, SyncId: {SyncId}, LaunchId: {LaunchId}",
                    overallSuccess, syncResult.SyncId, gbccResult.LaunchId);

                return Ok(new
                {
                    success = overallSuccess,
                    phases = new
                    {
                        comprehensiveSync = new { success = syncResult.Success, syncId = syncResult.SyncId },
                        omniVisionGodMode48h = new { success = godMode48h.Success, activationId = godMode48h.ActivationId },
                        omniVisionGodMode12m = new { success = godMode12m.Success, activationId = godMode12m.ActivationId },
                        sovereigntyAssertion = new { success = sovereigntyResult.Success, assertionId = sovereigntyResult.AssertionId },
                        gbccLaunch = new { success = gbccResult.Success, launchId = gbccResult.LaunchId, status = gbccResult.Status }
                    },
                    summary = new
                    {
                        totalLedgersSynced = syncResult.TotalLedgersSynced,
                        totalEntriesSynced = syncResult.TotalEntriesSynced,
                        activeFeatures = godMode48h.ActiveFeatures.Count + godMode12m.ActiveFeatures.Count,
                        activeAssertions = sovereigntyResult.ActiveAssertions.Count,
                        activeSystems = gbccResult.ActiveSystems.Count
                    }
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to execute full orchestration");
                return StatusCode(500, new
                {
                    error = "Failed to execute full orchestration",
                    message = ex.Message
                });
            }
        }
    }

    public class FullOrchestrationRequest
    {
        public string RequestedBy { get; set; } = string.Empty;
        public bool HandOverReigns { get; set; } = true;
        public string? HandoverTarget { get; set; }
    }
}
