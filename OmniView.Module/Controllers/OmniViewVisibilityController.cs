using System;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using OmniView.Module.Interfaces;
using OmniView.Module.Models;

namespace OmniView.Module.Controllers
{
    [ApiController]
    [Route("api/v1/omniview/visibility")]
    [Produces("application/json")]
    public class OmniViewVisibilityController : ControllerBase
    {
        private readonly ILogger<OmniViewVisibilityController> _logger;
        private readonly IOmniViewVisibilityEngine _visibilityEngine;

        public OmniViewVisibilityController(
            ILogger<OmniViewVisibilityController> logger,
            IOmniViewVisibilityEngine visibilityEngine)
        {
            _logger = logger;
            _visibilityEngine = visibilityEngine;
        }

        [HttpGet("dashboard")]
        public async Task<ActionResult<VisibilityDashboard>> GetDashboard(CancellationToken ct)
        {
            _logger.LogInformation("API: Getting visibility dashboard");
            var dashboard = await _visibilityEngine.GetVisibilityDashboardAsync(ct);
            return Ok(dashboard);
        }

        [HttpPost("reconstruct")]
        public async Task<ActionResult<VisibilityReconstructionResult>> ReconstructVisibility(
            [FromQuery] DateTime fromDate,
            [FromQuery] DateTime toDate,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Reconstructing visibility from {FromDate} to {ToDate}", fromDate, toDate);
            var result = await _visibilityEngine.ReconstructVisibilityAsync(fromDate, toDate, ct);
            return Ok(result);
        }

        [HttpGet("ledger-events")]
        public async Task<ActionResult> GetConsolidatedLedgerEvents(
            [FromQuery] string vaultId,
            [FromQuery] DateTime fromDate,
            [FromQuery] DateTime toDate,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Getting consolidated ledger events for vault {VaultId}", vaultId);
            var events = await _visibilityEngine.ConsolidateLedgerEventsAsync(vaultId, fromDate, toDate, ct);
            return Ok(events);
        }

        [HttpGet("missing-postings")]
        public async Task<ActionResult> GetMissingPostings(
            [FromQuery] string vaultId,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Getting missing postings for vault {VaultId}", vaultId);
            var postings = await _visibilityEngine.FlagMissingPostingsAsync(vaultId, ct);
            return Ok(postings);
        }

        [HttpGet("corrections")]
        public async Task<ActionResult> GetCorrectionSuggestions(
            [FromQuery] string entityId,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Getting correction suggestions for entity {EntityId}", entityId);
            var suggestions = await _visibilityEngine.GetCorrectionSuggestionsAsync(entityId, ct);
            return Ok(suggestions);
        }

        [HttpPost("anchor")]
        public async Task<ActionResult<ChainAnchorResult>> AnchorConfirmedState(
            [FromQuery] string entityId,
            [FromQuery] string entityType,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Anchoring confirmed state for {EntityType} {EntityId}", entityType, entityId);
            var result = await _visibilityEngine.AnchorConfirmedStateAsync(entityId, entityType, ct);
            return Ok(result);
        }

        [HttpGet("health")]
        public async Task<ActionResult<SystemHealthSummary>> GetSystemHealth(CancellationToken ct)
        {
            _logger.LogInformation("API: Getting system health");
            var health = await _visibilityEngine.GetSystemHealthAsync(ct);
            return Ok(health);
        }
    }
}
