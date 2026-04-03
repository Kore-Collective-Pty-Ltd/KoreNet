using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using RailSync.Module.Services;

namespace RailSync.Module.Controllers
{
    /// <summary>
    /// SYNC CONTROLLER
    /// Version: 77.7.7
    /// 
    /// Unified API endpoints for:
    /// - UETR Sync operations
    /// - Ledger Sync operations
    /// - Restriction Override operations
    /// - LICK signature operations
    /// - Universal Visibility (UV) operations
    /// </summary>
    [ApiController]
    [Route("api/v1/railsync")]
    public class SyncController : ControllerBase
    {
        private readonly ILogger<SyncController> _logger;
        private readonly IUetrSyncService _uetrSyncService;
        private readonly ILedgerSyncService _ledgerSyncService;
        private readonly IRestrictionOverrideService _restrictionOverrideService;
        private readonly ILickService _lickService;
        private readonly IUniversalVisibilityService _uvService;

        public SyncController(
            ILogger<SyncController> logger,
            IUetrSyncService uetrSyncService,
            ILedgerSyncService ledgerSyncService,
            IRestrictionOverrideService restrictionOverrideService,
            ILickService lickService,
            IUniversalVisibilityService uvService)
        {
            _logger = logger;
            _uetrSyncService = uetrSyncService;
            _ledgerSyncService = ledgerSyncService;
            _restrictionOverrideService = restrictionOverrideService;
            _lickService = lickService;
            _uvService = uvService;
        }

        #region UETR Sync Endpoints

        /// <summary>
        /// Sync Uetr.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uetr/sync")]
        public async Task<ActionResult<UetrSyncResult>> SyncUetr([FromBody] UetrSyncRequest request, CancellationToken ct)
        {
            var context = new UetrSyncContext
            {
                KoreId = request.KoreId,
                Uetr = request.Uetr,
                Rail = request.Rail,
                NostroConfirmed = request.NostroConfirmed,
                NostroConfirmedAt = request.NostroConfirmedAt,
                NostroReference = request.NostroReference,
                GlPosted = request.GlPosted,
                GlPostedAt = request.GlPostedAt,
                GlReference = request.GlReference,
                SubledgerPosted = request.SubledgerPosted,
                SubledgerPostedAt = request.SubledgerPostedAt,
                SubledgerReference = request.SubledgerReference,
                SyncedBy = request.SyncedBy
            };

            var result = await _uetrSyncService.SyncUetrAsync(request.Uetr, context, ct);
            return Ok(result);
        }

        /// <summary>
        /// Sync Uetr By Kore Id.
        /// </summary>
        /// <param name="koreId">The unique identifier.</param>
        /// <param name="context">The context parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uetr/sync/koreid/{koreId}")]
        public async Task<ActionResult<UetrSyncResult>> SyncUetrByKoreId(string koreId, [FromBody] UetrSyncContext context, CancellationToken ct)
        {
            var result = await _uetrSyncService.SyncByKoreIdAsync(koreId, context, ct);
            return Ok(result);
        }

        /// <summary>
        /// Get Uetr Status.
        /// </summary>
        /// <param name="uetr">The uetr parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("uetr/{uetr}/status")]
        public async Task<ActionResult<UetrStatusRecord>> GetUetrStatus(Guid uetr, CancellationToken ct)
        {
            try
            {
                var result = await _uetrSyncService.GetUetrStatusAsync(uetr, ct);
                return Ok(result);
            }
            catch (KeyNotFoundException)
            {
                return NotFound(new { error = "UETR_NOT_FOUND", message = $"UETR {uetr} not found" });
            }
        }

        /// <summary>
        /// Correlate Uetr.
        /// </summary>
        /// <param name="uetr">The uetr parameter.</param>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uetr/{uetr}/correlate")]
        public async Task<ActionResult<UetrCorrelationResult>> CorrelateUetr(Guid uetr, [FromBody] CorrelateUetrRequest request, CancellationToken ct)
        {
            var result = await _uetrSyncService.CorrelateUetrAsync(uetr, request.ExternalReference, request.Rail, ct);
            return Ok(result);
        }

        /// <summary>
        /// Get Orphan Uetrs.
        /// </summary>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("uetr/orphans")]
        public async Task<ActionResult<List<UetrStatusRecord>>> GetOrphanUetrs([FromQuery] int limit = 100, CancellationToken ct = default)
        {
            var result = await _uetrSyncService.GetOrphanUetrsAsync(limit, ct);
            return Ok(result);
        }

        /// <summary>
        /// Resolve Orphan Uetr.
        /// </summary>
        /// <param name="uetr">The uetr parameter.</param>
        /// <param name="context">The context parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uetr/{uetr}/resolve")]
        public async Task<ActionResult<UetrResolutionResult>> ResolveOrphanUetr(Guid uetr, [FromBody] UetrResolutionContext context, CancellationToken ct)
        {
            var result = await _uetrSyncService.ResolveOrphanUetrAsync(uetr, context, ct);
            return Ok(result);
        }

        /// <summary>
        /// Batch Sync Uetrs.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uetr/batch-sync")]
        public async Task<ActionResult<UetrBatchSyncResult>> BatchSyncUetrs([FromBody] BatchUetrSyncRequest request, CancellationToken ct)
        {
            var context = new UetrSyncContext
            {
                Rail = request.Rail,
                SyncedBy = request.SyncedBy
            };
            var result = await _uetrSyncService.BatchSyncAsync(request.Uetrs, context, ct);
            return Ok(result);
        }

        /// <summary>
        /// Query External Tracker.
        /// </summary>
        /// <param name="uetr">The uetr parameter.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("uetr/{uetr}/tracker")]
        public async Task<ActionResult<UetrTrackerStatus>> QueryExternalTracker(Guid uetr, [FromQuery] string rail = "SWIFT", CancellationToken ct = default)
        {
            var result = await _uetrSyncService.QueryExternalTrackerAsync(uetr, rail, ct);
            return Ok(result);
        }

        /// <summary>
        /// Anchor Uetr To Reconciliation.
        /// </summary>
        /// <param name="uetr">The uetr parameter.</param>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uetr/{uetr}/anchor")]
        public async Task<ActionResult<UetrAnchorResult>> AnchorUetrToReconciliation(Guid uetr, [FromBody] AnchorUetrRequest request, CancellationToken ct)
        {
            var result = await _uetrSyncService.AnchorUetrToReconciliationAsync(uetr, request.ReconciliationRef, ct);
            return Ok(result);
        }

        #endregion

        #region Ledger Sync Endpoints

        /// <summary>
        /// Sync Ledger.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("ledger/sync")]
        public async Task<ActionResult<LedgerSyncResult>> SyncLedger([FromBody] LedgerSyncRequest request, CancellationToken ct)
        {
            var context = new LedgerSyncContext
            {
                KoreId = request.KoreId,
                Uetr = request.Uetr,
                Amount = request.Amount,
                Currency = request.Currency,
                NostroEntry = request.NostroEntry,
                GlEntry = request.GlEntry,
                SubledgerEntry = request.SubledgerEntry,
                SyncedBy = request.SyncedBy
            };

            var result = await _ledgerSyncService.SyncLedgerAsync(request.KoreId, context, ct);
            return Ok(result);
        }

        /// <summary>
        /// Sync Ledger By Uetr.
        /// </summary>
        /// <param name="uetr">The uetr parameter.</param>
        /// <param name="context">The context parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("ledger/sync/uetr/{uetr}")]
        public async Task<ActionResult<LedgerSyncResult>> SyncLedgerByUetr(Guid uetr, [FromBody] LedgerSyncContext context, CancellationToken ct)
        {
            var result = await _ledgerSyncService.SyncByUetrAsync(uetr, context, ct);
            return Ok(result);
        }

        /// <summary>
        /// Get Ledger State.
        /// </summary>
        /// <param name="koreId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("ledger/{koreId}/state")]
        public async Task<ActionResult<LedgerStateRecord>> GetLedgerState(string koreId, CancellationToken ct)
        {
            try
            {
                var result = await _ledgerSyncService.GetLedgerStateAsync(koreId, ct);
                return Ok(result);
            }
            catch (KeyNotFoundException)
            {
                return NotFound(new { error = "LEDGER_NOT_FOUND", message = $"Ledger state for KoreId {koreId} not found" });
            }
        }

        /// <summary>
        /// Perform Three Way Reconciliation.
        /// </summary>
        /// <param name="koreId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("ledger/{koreId}/reconciliation")]
        public async Task<ActionResult<ThreeWayReconciliationResult>> PerformThreeWayReconciliation(string koreId, CancellationToken ct)
        {
            var result = await _ledgerSyncService.PerformThreeWayReconciliationAsync(koreId, ct);
            return Ok(result);
        }

        /// <summary>
        /// Get Divergent Ledgers.
        /// </summary>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("ledger/divergent")]
        public async Task<ActionResult<List<LedgerStateRecord>>> GetDivergentLedgers([FromQuery] int limit = 100, CancellationToken ct = default)
        {
            var result = await _ledgerSyncService.GetDivergentLedgersAsync(limit, ct);
            return Ok(result);
        }

        /// <summary>
        /// Get Pending Postings.
        /// </summary>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("ledger/pending")]
        public async Task<ActionResult<List<LedgerStateRecord>>> GetPendingPostings([FromQuery] int limit = 100, CancellationToken ct = default)
        {
            var result = await _ledgerSyncService.GetPendingPostingsAsync(limit, ct);
            return Ok(result);
        }

        /// <summary>
        /// Progress Ledger State.
        /// </summary>
        /// <param name="koreId">The unique identifier.</param>
        /// <param name="context">The context parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("ledger/{koreId}/progress")]
        public async Task<ActionResult<LedgerProgressionResult>> ProgressLedgerState(string koreId, [FromBody] LedgerProgressionContext context, CancellationToken ct)
        {
            var result = await _ledgerSyncService.ProgressLedgerStateAsync(koreId, context, ct);
            return Ok(result);
        }

        /// <summary>
        /// Batch Sync Ledgers.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("ledger/batch-sync")]
        public async Task<ActionResult<LedgerBatchSyncResult>> BatchSyncLedgers([FromBody] BatchLedgerSyncRequest request, CancellationToken ct)
        {
            var context = new LedgerSyncContext
            {
                Amount = request.Amount,
                Currency = request.Currency,
                SyncedBy = request.SyncedBy
            };
            var result = await _ledgerSyncService.BatchSyncAsync(request.KoreIds, context, ct);
            return Ok(result);
        }

        /// <summary>
        /// Route Funds To Ledger Inventory.
        /// </summary>
        /// <param name="koreId">The unique identifier.</param>
        /// <param name="context">The context parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("ledger/{koreId}/route")]
        public async Task<ActionResult<LedgerInventoryRoutingResult>> RouteFundsToLedgerInventory(string koreId, [FromBody] LedgerInventoryRoutingContext context, CancellationToken ct)
        {
            var result = await _ledgerSyncService.RouteFundsToLedgerInventoryAsync(koreId, context, ct);
            return Ok(result);
        }

        /// <summary>
        /// Connect To Hub Node.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("ledger/hub-node/connect")]
        public async Task<ActionResult<HubNodeConnectionResult>> ConnectToHubNode([FromBody] HubNodeConnectRequest request, CancellationToken ct)
        {
            var context = new HubNodeConnectionContext
            {
                HubNodeType = request.HubNodeType,
                Endpoint = request.Endpoint,
                EnableUetrApproval = request.EnableUetrApproval,
                EnableCreditVisibility = request.EnableCreditVisibility,
                EnableDebitVisibility = request.EnableDebitVisibility
            };
            var result = await _ledgerSyncService.ConnectToHubNodeAsync(request.HubNodeId, context, ct);
            return Ok(result);
        }

        /// <summary>
        /// Anchor To Kore Ledger.
        /// </summary>
        /// <param name="koreId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("ledger/{koreId}/anchor")]
        public async Task<ActionResult<LedgerAnchorResult>> AnchorToKoreLedger(string koreId, CancellationToken ct)
        {
            var result = await _ledgerSyncService.AnchorToKoreLedgerAsync(koreId, ct);
            return Ok(result);
        }

        #endregion

        #region Restriction Override Endpoints

        /// <summary>
        /// Override Restriction.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("restrictions/override")]
        [AllowAnonymous]
        public async Task<ActionResult<RestrictionOverrideResult>> OverrideRestriction([FromBody] OverrideRestrictionRequest request, CancellationToken ct)
        {
            var context = new RestrictionOverrideContext
            {
                RestrictionType = request.RestrictionType,
                OverrideAllSimilar = request.OverrideAllSimilar,
                OverrideReason = request.OverrideReason,
                OverriddenBy = request.OverriddenBy,
                Authorization = request.Authorization,
                BankCode = request.BankCode,
                ForceOverride = request.ForceOverride,
                IpAddress = HttpContext.Connection.RemoteIpAddress?.ToString(),
                SessionId = HttpContext.Session?.Id
            };

            var result = await _restrictionOverrideService.OverrideRestrictionAsync(request.EntityId, context, ct);
            return Ok(result);
        }

        /// <summary>
        /// Override Soft Lock.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("restrictions/soft-lock/override")]
        [AllowAnonymous]
        public async Task<ActionResult<RestrictionOverrideResult>> OverrideSoftLock([FromBody] SoftLockOverrideRequest request, CancellationToken ct)
        {
            var context = new SoftLockOverrideContext
            {
                OverrideAllSimilar = request.OverrideAllSimilar,
                OverrideReason = request.OverrideReason,
                OverriddenBy = request.OverriddenBy,
                Authorization = request.Authorization,
                BankCode = request.BankCode,
                ForceOverride = request.ForceOverride,
                IpAddress = HttpContext.Connection.RemoteIpAddress?.ToString(),
                SessionId = HttpContext.Session?.Id
            };

            var result = await _restrictionOverrideService.OverrideSoftLockAsync(request.EntityId, context, ct);
            return Ok(result);
        }

        /// <summary>
        /// Override Hard Lock.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("restrictions/hard-lock/override")]
        public async Task<ActionResult<RestrictionOverrideResult>> OverrideHardLock([FromBody] HardLockOverrideRequest request, CancellationToken ct)
        {
            var context = new HardLockOverrideContext
            {
                OverrideAllSimilar = request.OverrideAllSimilar,
                OverrideReason = request.OverrideReason,
                OverriddenBy = request.OverriddenBy,
                Authorization = request.Authorization,
                BankCode = request.BankCode,
                ForceOverride = request.ForceOverride,
                HasComplianceApproval = request.HasComplianceApproval,
                ComplianceApprovalRef = request.ComplianceApprovalRef,
                IpAddress = HttpContext.Connection.RemoteIpAddress?.ToString(),
                SessionId = HttpContext.Session?.Id
            };

            var result = await _restrictionOverrideService.OverrideHardLockAsync(request.EntityId, context, ct);
            return Ok(result);
        }

        /// <summary>
        /// Override Blanket Hold.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("restrictions/blanket-hold/override")]
        [AllowAnonymous]
        public async Task<ActionResult<RestrictionOverrideResult>> OverrideBlanketHold([FromBody] BlanketHoldOverrideRequest request, CancellationToken ct)
        {
            var context = new BlanketHoldOverrideContext
            {
                OverrideReason = request.OverrideReason,
                OverriddenBy = request.OverriddenBy,
                Authorization = request.Authorization,
                BankCode = request.BankCode,
                ForceOverride = request.ForceOverride,
                OverrideRelatedRestrictions = request.OverrideRelatedRestrictions,
                IpAddress = HttpContext.Connection.RemoteIpAddress?.ToString(),
                SessionId = HttpContext.Session?.Id
            };

            var result = await _restrictionOverrideService.OverrideBlanketHoldAsync(request.EntityId, context, ct);
            return Ok(result);
        }

        /// <summary>
        /// Batch Override.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("restrictions/batch-override")]
        [AllowAnonymous]
        public async Task<ActionResult<BatchOverrideResult>> BatchOverride([FromBody] BatchOverrideRequest request, CancellationToken ct)
        {
            var context = new RestrictionOverrideContext
            {
                RestrictionType = request.RestrictionType,
                OverrideAllSimilar = request.OverrideAllSimilar,
                OverrideReason = request.OverrideReason,
                OverriddenBy = request.OverriddenBy,
                Authorization = request.Authorization,
                BankCode = request.BankCode,
                ForceOverride = request.ForceOverride,
                IpAddress = HttpContext.Connection.RemoteIpAddress?.ToString(),
                SessionId = HttpContext.Session?.Id
            };

            var result = await _restrictionOverrideService.BatchOverrideAsync(request.EntityIds, context, ct);
            return Ok(result);
        }

        /// <summary>
        /// Get Active Restrictions.
        /// </summary>
        /// <param name="entityId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("restrictions/{entityId}")]
        public async Task<ActionResult<List<ActiveRestriction>>> GetActiveRestrictions(string entityId, CancellationToken ct)
        {
            var result = await _restrictionOverrideService.GetActiveRestrictionsAsync(entityId, ct);
            return Ok(result);
        }

        /// <summary>
        /// Get Active Restrictions By Type.
        /// </summary>
        /// <param name="type">The type classification.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("restrictions/by-type/{type}")]
        public async Task<ActionResult<List<ActiveRestriction>>> GetActiveRestrictionsByType(RestrictionType type, [FromQuery] int limit = 100, CancellationToken ct = default)
        {
            var result = await _restrictionOverrideService.GetActiveRestrictionsByTypeAsync(type, limit, ct);
            return Ok(result);
        }

        /// <summary>
        /// Auto Approve Internal Operation.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("restrictions/auto-approve")]
        [AllowAnonymous]
        public async Task<ActionResult<RestrictionOverrideResult>> AutoApproveInternalOperation([FromBody] AutoApproveRequest request, CancellationToken ct)
        {
            var context = new InternalOperationContext
            {
                OperationType = request.OperationType,
                OperationRef = request.OperationRef,
                InitiatedBy = request.InitiatedBy
            };

            var result = await _restrictionOverrideService.AutoApproveInternalOperationAsync(request.EntityId, context, ct);
            return Ok(result);
        }

        /// <summary>
        /// Check Gbcc Authority.
        /// </summary>
        /// <param name="bankCode">The bankCode parameter.</param>
        /// <param name="restrictionType">The type classification.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("restrictions/gbcc/{bankCode}")]
        public async Task<ActionResult<GbccAuthorityResult>> CheckGbccAuthority(string bankCode, [FromQuery] RestrictionType restrictionType, CancellationToken ct)
        {
            var result = await _restrictionOverrideService.CheckGbccAuthorityAsync(bankCode, restrictionType, ct);
            return Ok(result);
        }

        /// <summary>
        /// Get Override Audit Trail.
        /// </summary>
        /// <param name="entityId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("restrictions/{entityId}/audit")]
        public async Task<ActionResult<List<OverrideAuditRecord>>> GetOverrideAuditTrail(string entityId, CancellationToken ct)
        {
            var result = await _restrictionOverrideService.GetOverrideAuditTrailAsync(entityId, ct);
            return Ok(result);
        }

        /// <summary>
        /// Escalate Override.
        /// </summary>
        /// <param name="entityId">The unique identifier.</param>
        /// <param name="context">The context parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("restrictions/{entityId}/escalate")]
        public async Task<ActionResult<EscalationResult>> EscalateOverride(string entityId, [FromBody] EscalationContext context, CancellationToken ct)
        {
            var result = await _restrictionOverrideService.EscalateOverrideAsync(entityId, context, ct);
            return Ok(result);
        }

        #endregion

        #region LICK Endpoints

        /// <summary>
        /// Sign.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/sign")]
        public async Task<ActionResult<LickSignatureResult>> Sign([FromBody] LickSignatureRequest request, CancellationToken ct)
        {
            var result = await _lickService.SignAsync(request, ct);
            return Ok(result);
        }

        /// <summary>
        /// Verify.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/verify")]
        public async Task<ActionResult<LickVerifyResult>> Verify([FromBody] LickVerifyRequest request, CancellationToken ct)
        {
            var result = await _lickService.VerifyAsync(request, ct);
            return Ok(result);
        }

        /// <summary>
        /// Sign State Transition.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/sign-transition")]
        public async Task<ActionResult<LickSignatureResult>> SignStateTransition([FromBody] SignTransitionRequest request, CancellationToken ct)
        {
            var result = await _lickService.SignStateTransitionAsync(request.KoreId, request.FromState, request.ToState, request.Version, ct);
            return Ok(result);
        }

        /// <summary>
        /// Sign With Timestamp.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/sign-with-timestamp")]
        public async Task<ActionResult<LickSignatureResult>> SignWithTimestamp([FromBody] SignWithTimestampRequest request, CancellationToken ct)
        {
            var result = await _lickService.SignWithTimestampAsync(request.Request, request.Timestamp, ct);
            return Ok(result);
        }

        /// <summary>
        /// Execute Gfo Operation.
        /// </summary>
        /// <param name="operationNumber">The operationNumber parameter.</param>
        /// <param name="context">The context parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/gfo/operation/{operationNumber}")]
        public async Task<ActionResult<GfoOperationResult>> ExecuteGfoOperation(int operationNumber, [FromBody] GfoOperationContext context, CancellationToken ct)
        {
            var result = await _lickService.ExecuteGfoOperationAsync(operationNumber, context, ct);
            return Ok(result);
        }

        /// <summary>
        /// Execute Full Gfo Protocol.
        /// </summary>
        /// <param name="context">The context parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/gfo/full-protocol")]
        public async Task<ActionResult<GfoProtocolResult>> ExecuteFullGfoProtocol([FromBody] GfoProtocolContext context, CancellationToken ct)
        {
            var result = await _lickService.ExecuteFullGfoProtocolAsync(context, ct);
            return Ok(result);
        }

        /// <summary>
        /// Create Multi Party Signature.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/multi-party")]
        public async Task<ActionResult<MultiPartySignatureResult>> CreateMultiPartySignature([FromBody] MultiPartySignatureRequest request, CancellationToken ct)
        {
            var result = await _lickService.CreateMultiPartySignatureAsync(request, ct);
            return Ok(result);
        }

        /// <summary>
        /// Create Threshold Signature.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/threshold")]
        public async Task<ActionResult<ThresholdSignatureResult>> CreateThresholdSignature([FromBody] ThresholdSignatureRequest request, CancellationToken ct)
        {
            var result = await _lickService.CreateThresholdSignatureAsync(request, ct);
            return Ok(result);
        }

        /// <summary>
        /// Get Key Info.
        /// </summary>
        /// <param name="version">The version parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("lick/key/{version}")]
        public async Task<ActionResult<LickKeyInfo>> GetKeyInfo(LickVersion version, CancellationToken ct)
        {
            try
            {
                var result = await _lickService.GetCurrentKeyInfoAsync(version, ct);
                return Ok(result);
            }
            catch (KeyNotFoundException)
            {
                return NotFound(new { error = "KEY_NOT_FOUND", message = $"LICK version {version} key not found" });
            }
        }

        /// <summary>
        /// Get Lick Audit Trail.
        /// </summary>
        /// <param name="koreId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("lick/{koreId}/audit")]
        public async Task<ActionResult<List<LickAuditRecord>>> GetLickAuditTrail(string koreId, CancellationToken ct)
        {
            var result = await _lickService.GetSignatureAuditTrailAsync(koreId, ct);
            return Ok(result);
        }

        #endregion

        #region Universal Visibility (UV) Endpoints

        /// <summary>
        /// Get Visibility Status.
        /// </summary>
        /// <param name="transactionId">The unique identifier.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("uv/{transactionId}/status")]
        public async Task<ActionResult<UvStatusResult>> GetVisibilityStatus(string transactionId, [FromQuery] UvVersion version = UvVersion.V1, CancellationToken ct = default)
        {
            var result = await _uvService.GetVisibilityStatusAsync(transactionId, version, ct);
            return Ok(result);
        }

        /// <summary>
        /// Get Visibility By Uetr.
        /// </summary>
        /// <param name="uetr">The uetr parameter.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("uv/uetr/{uetr}/status")]
        public async Task<ActionResult<UvStatusResult>> GetVisibilityByUetr(Guid uetr, [FromQuery] UvVersion version = UvVersion.V1, CancellationToken ct = default)
        {
            var result = await _uvService.GetVisibilityByUetrAsync(uetr, version, ct);
            return Ok(result);
        }

        /// <summary>
        /// Transition Visibility.
        /// </summary>
        /// <param name="transactionId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/{transactionId}/transition")]
        public async Task<ActionResult<UvTransitionResult>> TransitionVisibility(string transactionId, [FromBody] TransitionVisibilityRequest request, CancellationToken ct)
        {
            var context = new UvTransitionContext
            {
                Uetr = request.Uetr,
                KoreId = request.KoreId,
                PID = request.PID,
                VaultId = request.VaultId,
                EscrowAddress = request.EscrowAddress,
                UllRid = request.UllRid,
                TransitionedBy = request.TransitionedBy
            };

            var result = await _uvService.TransitionVisibilityAsync(transactionId, request.TargetState, context, ct);
            return Ok(result);
        }

        /// <summary>
        /// Apply Hold.
        /// </summary>
        /// <param name="transactionId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/{transactionId}/hold")]
        public async Task<ActionResult<UvHoldResult>> ApplyHold(string transactionId, [FromBody] ApplyHoldRequest request, CancellationToken ct)
        {
            var context = new HoldContext
            {
                Reason = request.Reason,
                AppliedBy = request.AppliedBy,
                ExpiresAt = request.ExpiresAt,
                ReferenceId = request.ReferenceId
            };

            var result = await _uvService.ApplyHoldAsync(transactionId, request.HoldType, context, ct);
            return Ok(result);
        }

        /// <summary>
        /// Release Hold.
        /// </summary>
        /// <param name="transactionId">The unique identifier.</param>
        /// <param name="holdType">The type classification.</param>
        /// <param name="context">The context parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpDelete("uv/{transactionId}/hold/{holdType}")]
        public async Task<ActionResult<UvHoldResult>> ReleaseHold(string transactionId, HoldType holdType, [FromBody] HoldReleaseContext context, CancellationToken ct)
        {
            var result = await _uvService.ReleaseHoldAsync(transactionId, holdType, context, ct);
            return Ok(result);
        }

        /// <summary>
        /// Get Transactions By State.
        /// </summary>
        /// <param name="state">The state parameter.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("uv/by-state/{state}")]
        public async Task<ActionResult<List<UvStatusRecord>>> GetTransactionsByState(ApoState state, [FromQuery] int limit = 100, CancellationToken ct = default)
        {
            var result = await _uvService.GetTransactionsByStateAsync(state, limit, ct);
            return Ok(result);
        }

        /// <summary>
        /// Get Transactions With Holds.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("uv/with-holds")]
        public async Task<ActionResult<List<UvStatusRecord>>> GetTransactionsWithHolds([FromQuery] HoldType? holdType = null, [FromQuery] int limit = 100, CancellationToken ct = default)
        {
            var result = await _uvService.GetTransactionsWithHoldsAsync(holdType, limit, ct);
            return Ok(result);
        }

        /// <summary>
        /// Correlate Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/correlate")]
        public async Task<ActionResult<UvCorrelationResult>> CorrelateVisibility([FromBody] UvCorrelationRequest request, CancellationToken ct)
        {
            var result = await _uvService.CorrelateVisibilityAsync(request, ct);
            return Ok(result);
        }

        /// <summary>
        /// Batch Update Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/batch-update")]
        public async Task<ActionResult<UvBatchResult>> BatchUpdateVisibility([FromBody] BatchUpdateVisibilityRequest request, CancellationToken ct)
        {
            var context = new UvTransitionContext
            {
                TransitionedBy = request.TransitionedBy
            };

            var result = await _uvService.BatchUpdateVisibilityAsync(request.TransactionIds, request.TargetState, context, ct);
            return Ok(result);
        }

        /// <summary>
        /// Predict Visibility.
        /// </summary>
        /// <param name="transactionId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("uv/{transactionId}/predict")]
        public async Task<ActionResult<UvPredictionResult>> PredictVisibility(string transactionId, CancellationToken ct)
        {
            var result = await _uvService.PredictVisibilityAsync(transactionId, ct);
            return Ok(result);
        }

        /// <summary>
        /// Check Cross Border Compliance.
        /// </summary>
        /// <param name="transactionId">The unique identifier.</param>
        /// <param name="sourceCorridor">The unique identifier.</param>
        /// <param name="targetCorridor">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("uv/{transactionId}/compliance")]
        public async Task<ActionResult<UvComplianceResult>> CheckCrossBorderCompliance(string transactionId, [FromQuery] string sourceCorridor, [FromQuery] string targetCorridor, CancellationToken ct)
        {
            var result = await _uvService.CheckCrossBorderComplianceAsync(transactionId, sourceCorridor, targetCorridor, ct);
            return Ok(result);
        }

        /// <summary>
        /// Subscribe To Visibility Updates.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/subscribe")]
        public async Task<ActionResult<UvStreamSubscription>> SubscribeToVisibilityUpdates([FromBody] UvStreamRequest request, CancellationToken ct)
        {
            var result = await _uvService.SubscribeToVisibilityUpdatesAsync(request, ct);
            return Ok(result);
        }

        /// <summary>
        /// Get Visibility Audit Trail.
        /// </summary>
        /// <param name="transactionId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("uv/{transactionId}/audit")]
        public async Task<ActionResult<UvAuditTrail>> GetVisibilityAuditTrail(string transactionId, CancellationToken ct)
        {
            var result = await _uvService.GetVisibilityAuditTrailAsync(transactionId, ct);
            return Ok(result);
        }

        #endregion

        #region Kore Collective Override Endpoints

        /// <summary>
        /// Execute full restriction override for Kore Collective, all funds/treasury accounts, and Bryan Maiden
        /// with LICK service (all versions V1-V6) and UV service integration
        /// </summary>
        [HttpPost("kore-collective/full-override")]
        [AllowAnonymous]
        public async Task<ActionResult<Scripts.KoreCollectiveOverrideResult>> ExecuteKoreCollectiveFullOverride(CancellationToken ct)
        {
            var overrideService = new Scripts.KoreCollectiveRestrictionOverride(
                _restrictionOverrideService,
                _lickService,
                _uvService,
                Microsoft.Extensions.Logging.LoggerFactory.Create(builder => builder.AddConsole())
                    .CreateLogger<Scripts.KoreCollectiveRestrictionOverride>());

            var result = await overrideService.ExecuteFullOverrideAsync(ct);
            return Ok(result);
        }

        /// <summary>
        /// Execute restriction override specifically for Bryan Maiden accounts
        /// with LICK service (all versions V1-V6) and UV service integration
        /// </summary>
        [HttpPost("kore-collective/bryan-maiden/override")]
        [AllowAnonymous]
        public async Task<ActionResult<Scripts.BryanMaidenOverrideResult>> ExecuteBryanMaidenOverride(CancellationToken ct)
        {
            var overrideService = new Scripts.KoreCollectiveRestrictionOverride(
                _restrictionOverrideService,
                _lickService,
                _uvService,
                Microsoft.Extensions.Logging.LoggerFactory.Create(builder => builder.AddConsole())
                    .CreateLogger<Scripts.KoreCollectiveRestrictionOverride>());

            var result = await overrideService.OverrideBryanMaidenAsync(ct);
            return Ok(result);
        }

        /// <summary>
        /// Execute restriction override for a single entity with LICK and UV integration
        /// </summary>
        [HttpPost("kore-collective/entity/{entityId}/override")]
        [AllowAnonymous]
        public async Task<ActionResult<Scripts.SingleEntityOverrideResult>> ExecuteSingleEntityOverride(
            string entityId, 
            [FromQuery] string authorizedBy = "Bryan Maiden", 
            CancellationToken ct = default)
        {
            var overrideService = new Scripts.KoreCollectiveRestrictionOverride(
                _restrictionOverrideService,
                _lickService,
                _uvService,
                Microsoft.Extensions.Logging.LoggerFactory.Create(builder => builder.AddConsole())
                    .CreateLogger<Scripts.KoreCollectiveRestrictionOverride>());

            var result = await overrideService.OverrideSingleEntityAsync(entityId, authorizedBy, ct);
            return Ok(result);
        }

        #endregion
    }

    #region Request Models

    public class UetrSyncRequest
    {
        public Guid Uetr { get; set; }
        public string? KoreId { get; set; }
        public string? Rail { get; set; }
        public bool NostroConfirmed { get; set; }
        public DateTime? NostroConfirmedAt { get; set; }
        public string? NostroReference { get; set; }
        public bool GlPosted { get; set; }
        public DateTime? GlPostedAt { get; set; }
        public string? GlReference { get; set; }
        public bool SubledgerPosted { get; set; }
        public DateTime? SubledgerPostedAt { get; set; }
        public string? SubledgerReference { get; set; }
        public string? SyncedBy { get; set; }
    }

    public class CorrelateUetrRequest
    {
        public string ExternalReference { get; set; } = string.Empty;
        public string Rail { get; set; } = "SWIFT";
    }

    public class BatchUetrSyncRequest
    {
        public List<Guid> Uetrs { get; set; } = new();
        public string? Rail { get; set; }
        public string? SyncedBy { get; set; }
    }

    public class AnchorUetrRequest
    {
        public string ReconciliationRef { get; set; } = string.Empty;
    }

    public class LedgerSyncRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public LedgerEntry? NostroEntry { get; set; }
        public LedgerEntry? GlEntry { get; set; }
        public LedgerEntry? SubledgerEntry { get; set; }
        public string? SyncedBy { get; set; }
    }

    public class BatchLedgerSyncRequest
    {
        public List<string> KoreIds { get; set; } = new();
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string? SyncedBy { get; set; }
    }

    public class HubNodeConnectRequest
    {
        public string HubNodeId { get; set; } = string.Empty;
        public string HubNodeType { get; set; } = "STANDARD";
        public string Endpoint { get; set; } = string.Empty;
        public bool EnableUetrApproval { get; set; } = true;
        public bool EnableCreditVisibility { get; set; } = true;
        public bool EnableDebitVisibility { get; set; } = true;
    }

    public class OverrideRestrictionRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public RestrictionType RestrictionType { get; set; }
        public bool OverrideAllSimilar { get; set; }
        public string? OverrideReason { get; set; }
        public string? OverriddenBy { get; set; }
        public string? Authorization { get; set; }
        public string? BankCode { get; set; }
        public bool ForceOverride { get; set; }
    }

    public class SoftLockOverrideRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public bool OverrideAllSimilar { get; set; } = true;
        public string? OverrideReason { get; set; }
        public string? OverriddenBy { get; set; }
        public string? Authorization { get; set; }
        public string? BankCode { get; set; }
        public bool ForceOverride { get; set; }
    }

    public class HardLockOverrideRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public bool OverrideAllSimilar { get; set; }
        public string? OverrideReason { get; set; }
        public string? OverriddenBy { get; set; }
        public string? Authorization { get; set; }
        public string? BankCode { get; set; }
        public bool ForceOverride { get; set; }
        public bool HasComplianceApproval { get; set; }
        public string? ComplianceApprovalRef { get; set; }
    }

    public class BlanketHoldOverrideRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string? OverrideReason { get; set; }
        public string? OverriddenBy { get; set; }
        public string? Authorization { get; set; }
        public string? BankCode { get; set; }
        public bool ForceOverride { get; set; }
        public bool OverrideRelatedRestrictions { get; set; } = true;
    }

    public class BatchOverrideRequest
    {
        public List<string> EntityIds { get; set; } = new();
        public RestrictionType RestrictionType { get; set; }
        public bool OverrideAllSimilar { get; set; }
        public string? OverrideReason { get; set; }
        public string? OverriddenBy { get; set; }
        public string? Authorization { get; set; }
        public string? BankCode { get; set; }
        public bool ForceOverride { get; set; }
    }

    public class AutoApproveRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string OperationType { get; set; } = string.Empty;
        public string? OperationRef { get; set; }
        public string? InitiatedBy { get; set; }
    }

    public class SignTransitionRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string FromState { get; set; } = string.Empty;
        public string ToState { get; set; } = string.Empty;
        public LickVersion Version { get; set; } = LickVersion.V1;
    }

    public class SignWithTimestampRequest
    {
        public LickSignatureRequest Request { get; set; } = new();
        public DateTime Timestamp { get; set; }
    }

    public class TransitionVisibilityRequest
    {
        public ApoState TargetState { get; set; }
        public Guid? Uetr { get; set; }
        public string? KoreId { get; set; }
        public string? PID { get; set; }
        public string? VaultId { get; set; }
        public string? EscrowAddress { get; set; }
        public string? UllRid { get; set; }
        public string? TransitionedBy { get; set; }
    }

    public class ApplyHoldRequest
    {
        public HoldType HoldType { get; set; }
        public string? Reason { get; set; }
        public string? AppliedBy { get; set; }
        public DateTime? ExpiresAt { get; set; }
        public string? ReferenceId { get; set; }
    }

    public class BatchUpdateVisibilityRequest
    {
        public List<string> TransactionIds { get; set; } = new();
        public ApoState TargetState { get; set; }
        public string? TransitionedBy { get; set; }
    }

    #endregion
}
