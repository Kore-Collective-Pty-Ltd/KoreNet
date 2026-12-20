using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Live visibility metrics API backed by Fabric DB via <see cref="IVisibilityMetricsDataService"/>.
    /// </summary>
    [ApiController]
    [Route("visibility-metrics")]
    // Live escrow/settlement/payment metrics and per-transaction flow tracing are
    // financial observability data — authenticated. Same scheme pair as the other
    // financial read surfaces (SettlementReporting, VaultBalance, NostroAccount,
    // FnbIso20022). Resolves the prior TODO(owner): dashboard consumers must
    // present a user JWT or agent API key; only the health probe stays anonymous.
    [Authorize(AuthenticationSchemes = "Bearer,AgentApiKey")]
    public class VisibilityMetricsApiController : ControllerBase
    {
        private readonly IVisibilityMetricsDataService _metrics;
        private readonly ILogger<VisibilityMetricsApiController> _logger;

        public VisibilityMetricsApiController(
            IVisibilityMetricsDataService metrics,
            ILogger<VisibilityMetricsApiController> logger)
        {
            _metrics = metrics;
            _logger = logger;
        }
        [HttpGet("metrics/escrow")]
        public Task<ActionResult<EscrowMetrics>> GetEscrowMetrics(CancellationToken ct) =>
            ExecuteAsync(() => _metrics.GetEscrowMetricsAsync(ct));
        [HttpGet("metrics/settlement")]
        public Task<ActionResult<SettlementMetrics>> GetSettlementMetrics(CancellationToken ct) =>
            ExecuteAsync(() => _metrics.GetSettlementMetricsAsync(ct));
        [HttpGet("metrics/payment")]
        public Task<ActionResult<PaymentMetrics>> GetPaymentMetrics(CancellationToken ct) =>
            ExecuteAsync(() => _metrics.GetPaymentMetricsAsync(ct));
        [HttpGet("health")]
        [AllowAnonymous]
        public Task<ActionResult<SystemHealthData>> GetVisibilityHealth(CancellationToken ct) =>
            ExecuteAsync(() => _metrics.GetSystemHealthAsync(ct));
        [HttpGet("alerts")]
        public Task<ActionResult<List<AlertData>>> GetAlerts(
            [FromQuery] AlertSeverity? severity,
            CancellationToken ct) =>
            ExecuteAsync(() => _metrics.GetActiveAlertsAsync(severity, ct));
        [HttpGet("escrow/{escrowId}")]
        public Task<ActionResult<EscrowVisibilityData>> GetEscrowVisibility(string escrowId, CancellationToken ct) =>
            ExecuteAsync(() => _metrics.GetEscrowVisibilityAsync(escrowId, ct));
        [HttpGet("settlement/{settlementId}/track")]
        public Task<ActionResult<SettlementTrackingData>> TrackSettlement(string settlementId, CancellationToken ct) =>
            ExecuteAsync(() => _metrics.TrackSettlementAsync(settlementId, ct));
        [HttpGet("transaction/{transactionId}/flow")]
        public Task<ActionResult<TransactionFlowData>> TraceTransactionFlow(string transactionId, CancellationToken ct) =>
            ExecuteAsync(() => _metrics.TraceTransactionFlowAsync(transactionId, ct));
        [HttpGet("pasa/{transactionId}/status")]
        public Task<ActionResult<string>> GetPasaRailStatus(string transactionId, CancellationToken ct) =>
            ExecuteAsync(async () =>
            {
                var status = await _metrics.GetPasaRailStatusAsync(transactionId, ct);
                if (string.Equals(status, "NOT_FOUND", StringComparison.Ordinal))
                {
                    throw new KeyNotFoundException($"PASA crossing not found: {transactionId}");
                }

                return status;
            });
        [HttpGet("nodedesk/{transactionId}/validate")]
        public Task<ActionResult<bool>> ValidateNodeDesk(string transactionId, CancellationToken ct) =>
            ExecuteAsync(() => _metrics.ValidateNodeDeskAsync(transactionId, ct));

        private async Task<ActionResult<T>> ExecuteAsync<T>(Func<Task<T>> action)
        {
            try
            {
                return Ok(await action());
            }
            catch (KeyNotFoundException ex)
            {
                _logger.LogWarning(ex, "Visibility resource not found");
                return NotFound(new { success = false, error = ex.Message });
            }
            catch (InvalidOperationException ex) when (ex.Message.Contains("database", StringComparison.OrdinalIgnoreCase))
            {
                _logger.LogError(ex, "Visibility database unavailable");
                return StatusCode(503, new { success = false, error = ex.Message });
            }
        }
    }
}
