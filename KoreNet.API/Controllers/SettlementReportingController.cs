using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Messaging;
using KoreNet.API.Services.Settlement;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Real, Fabric/PostgreSQL-backed settlement reporting endpoints.
    ///
    /// These explicit routes replace the previous stub responses (which returned
    /// <c>totalAccounts: 0</c> because <c>/api/settlement/totals</c> collided with a
    /// <c>{institution}</c> wildcard route). Explicit attribute routes take
    /// precedence over wildcard templates in ASP.NET Core routing, so these win.
    ///
    /// Data is read through the Fabric data layer (<see cref="ISettlementQueryService"/>
    /// over <c>FabricDbContext.SettlementTransactions</c>) — no raw Dapper.
    ///
    /// Aliased under both <c>/api/settlement/*</c> and <c>/api/v1/settlement/*</c> to
    /// match what dashboards and the MCP layer call. Anonymous + LICK parity with the
    /// previous public dashboard surface.
    /// </summary>
    [ApiController]
    [Authorize(AuthenticationSchemes = "Bearer,AgentApiKey")]
    public class SettlementReportingController : ControllerBase
    {
        private readonly ISettlementQueryService _settlement;
        private readonly IEventPublisher _eventPublisher;
        private readonly ILogger<SettlementReportingController> _logger;

        public SettlementReportingController(
            ISettlementQueryService settlement,
            IEventPublisher eventPublisher,
            ILogger<SettlementReportingController> logger)
        {
            _settlement = settlement;
            _eventPublisher = eventPublisher;
            _logger = logger;
        }

        // ---- Totals -----------------------------------------------------------
        [HttpGet("api/settlement/totals")]
        [HttpGet("api/v1/settlement/totals")]
        public Task<IActionResult> Totals([FromQuery] string? window = "all", [FromQuery] string? currency = null, [FromQuery] string? corridor = null, CancellationToken ct = default)
            => Run("totals", "korenet-settlement-errors", () => _settlement.GetTotalsAsync(window, currency ?? corridor, ct), ct);

        // ---- Pending ----------------------------------------------------------
        [HttpGet("api/settlement/pending")]
        [HttpGet("api/v1/settlement/pending")]
        public Task<IActionResult> Pending([FromQuery] string? window = "all", CancellationToken ct = default)
            => Run("pending", "korenet-settlement-errors", () => _settlement.GetPendingAsync(window, ct), ct);

        // ---- Exceptions -------------------------------------------------------
        [HttpGet("api/settlement/exceptions")]
        [HttpGet("api/v1/settlement/exceptions")]
        public Task<IActionResult> Exceptions([FromQuery] string? window = "all", CancellationToken ct = default)
            => Run("exceptions", "korenet-settlement-errors", () => _settlement.GetExceptionsAsync(window, ct), ct);

        // ---- Reconciliation ---------------------------------------------------
        [HttpGet("api/settlement/reconciliation")]
        [HttpGet("api/v1/settlement/reconciliation")]
        public Task<IActionResult> Reconciliation([FromQuery] string? window = "all", CancellationToken ct = default)
            => Run("reconciliation", "korenet-settlement-errors", () => _settlement.GetReconciliationAsync(window, ct), ct);

        // ---- SLA --------------------------------------------------------------
        [HttpGet("api/settlement/sla")]
        [HttpGet("api/settlement/sla/status")]
        [HttpGet("api/v1/settlement/sla")]
        [HttpGet("api/v1/settlement/sla/status")]
        public Task<IActionResult> Sla([FromQuery] string? window = "all", CancellationToken ct = default)
            => Run("sla", "korenet-settlement-errors", () => _settlement.GetSlaAsync(window, ct), ct);

        // ---- shared execution wrapper ----------------------------------------
        private async Task<IActionResult> Run(string institution, string errorTopic, Func<Task<object>> query, CancellationToken ct)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            try
            {
                var data = await query();
                return Ok(new
                {
                    status = "success",
                    source = "Settlement",
                    institution,
                    authentication = "LICK",
                    settlementMode = "T+0",
                    correlationId,
                    timestamp = DateTime.UtcNow,
                    data
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} settlement/{Institution} query failed", correlationId, institution);
                await PublishError("SETTLEMENT_QUERY_FAILED", ex.Message, correlationId, errorTopic, ct);
                return StatusCode(500, new
                {
                    status = "error",
                    source = "Settlement",
                    institution,
                    correlationId,
                    error = $"Settlement {institution} query failed. Error event published."
                });
            }
        }

        private async Task PublishError(string code, string message, string correlationId, string topic, CancellationToken ct)
        {
            try
            {
                await _eventPublisher.PublishAsync(topic, new
                {
                    correlationId,
                    severity = "HIGH",
                    source = "settlement-reporting-controller",
                    timestamp = DateTime.UtcNow,
                    error = new { code, message, category = "settlement" }
                }, ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} failed to publish settlement error to {Topic}", correlationId, topic);
            }
        }
    }
}
