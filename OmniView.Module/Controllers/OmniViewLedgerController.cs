using System;
using System.Collections.Generic;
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
    [Route("api/v1/omniview/ledger")]
    [Produces("application/json")]
    public class OmniViewLedgerController : ControllerBase
    {
        private readonly ILogger<OmniViewLedgerController> _logger;
        private readonly IOmniViewLedgerEventService _ledgerEventService;

        public OmniViewLedgerController(
            ILogger<OmniViewLedgerController> logger,
            IOmniViewLedgerEventService ledgerEventService)
        {
            _logger = logger;
            _ledgerEventService = ledgerEventService;
        }

        /// <summary>
        /// Get Ledger Events.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <param name="fromDate">The date value.</param>
        /// <param name="toDate">The date value.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("events")]
        public async Task<ActionResult<List<LedgerEvent>>> GetLedgerEvents(
            [FromQuery] string vaultId,
            [FromQuery] DateTime fromDate,
            [FromQuery] DateTime toDate,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Getting ledger events for vault {VaultId}", vaultId);
            var events = await _ledgerEventService.GetLedgerEventsAsync(vaultId, fromDate, toDate, ct);
            return Ok(events);
        }

        /// <summary>
        /// Get Ledger Events By Kore Id.
        /// </summary>
        /// <param name="koreId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("events/by-koreid/{koreId}")]
        public async Task<ActionResult<List<LedgerEvent>>> GetLedgerEventsByKoreId(
            string koreId,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Getting ledger events by KoreId {KoreId}", koreId);
            var events = await _ledgerEventService.GetLedgerEventsByKoreIdAsync(koreId, ct);
            return Ok(events);
        }

        /// <summary>
        /// Get Ledger Events By UETR.
        /// </summary>
        /// <param name="uetr">The uetr parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("events/by-uetr/{uetr}")]
        public async Task<ActionResult<List<LedgerEvent>>> GetLedgerEventsByUETR(
            string uetr,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Getting ledger events by UETR {UETR}", uetr);
            var events = await _ledgerEventService.GetLedgerEventsByUETRAsync(uetr, ct);
            return Ok(events);
        }

        /// <summary>
        /// Track Ledger Event.
        /// </summary>
        /// <param name="ledgerEvent">The ledgerEvent parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("events")]
        public async Task<ActionResult<LedgerEvent>> TrackLedgerEvent(
            [FromBody] LedgerEvent ledgerEvent,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Tracking ledger event");
            var result = await _ledgerEventService.TrackLedgerEventAsync(ledgerEvent, ct);
            return Ok(result);
        }

        /// <summary>
        /// Reconcile Ledger Event.
        /// </summary>
        /// <param name="eventId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("events/{eventId}/reconcile")]
        public async Task<ActionResult<bool>> ReconcileLedgerEvent(
            string eventId,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Reconciling ledger event {EventId}", eventId);
            var result = await _ledgerEventService.ReconcileLedgerEventAsync(eventId, ct);
            return Ok(result);
        }

        /// <summary>
        /// Get Unreconciled Events.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("events/unreconciled")]
        public async Task<ActionResult<List<LedgerEvent>>> GetUnreconciledEvents(CancellationToken ct)
        {
            _logger.LogInformation("API: Getting unreconciled ledger events");
            var events = await _ledgerEventService.GetUnreconciledEventsAsync(ct);
            return Ok(events);
        }

        /// <summary>
        /// Get Ledger Visibility Summary.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("summary")]
        public async Task<ActionResult<LedgerVisibilitySummary>> GetLedgerVisibilitySummary(CancellationToken ct)
        {
            _logger.LogInformation("API: Getting ledger visibility summary");
            var summary = await _ledgerEventService.GetLedgerVisibilitySummaryAsync(ct);
            return Ok(summary);
        }
    }
}
