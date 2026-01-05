using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using Grpc.Net.Client;
using Fabric.Data.Protos;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Read-only Ops API endpoints for transaction state visibility.
    /// Per Section L of the KoreNet Ops Control Plane specification.
    /// </summary>
    [ApiController]
    [Route("ops")]
    [Authorize]
    public class OpsController : ControllerBase
    {
        private readonly ILogger<OpsController> _logger;
        private readonly IConfiguration _configuration;
        private readonly string _fabricGrpcEndpoint;

        public OpsController(ILogger<OpsController> logger, IConfiguration configuration)
        {
            _logger = logger;
            _configuration = configuration;
            _fabricGrpcEndpoint = configuration["FabricGrpc:Endpoint"] ?? "http://fabric-grpc.korenet-prod.svc.cluster.local:50051";
        }

        /// <summary>
        /// Get the current state of a transaction by KoreId.
        /// </summary>
        /// <param name="koreId">The KoreId of the transaction.</param>
        /// <returns>Current transaction state.</returns>
        [HttpGet("state/{koreId}")]
        [ProducesResponseType(typeof(TxnStateResponse), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status404NotFound)]
        public async Task<IActionResult> GetState(string koreId)
        {
            _logger.LogInformation("GetState called for KoreId: {KoreId}", koreId);

            try
            {
                using var channel = GrpcChannel.ForAddress(_fabricGrpcEndpoint);
                var client = new OpsControlPlane.OpsControlPlaneClient(channel);

                var response = await client.GetTxnStateAsync(new GetTxnStateRequest { KoreId = koreId });

                if (!response.Found)
                {
                    return NotFound(new { message = $"Transaction state not found for KoreId: {koreId}" });
                }

                return Ok(new TxnStateResponse
                {
                    KoreId = response.KoreId,
                    State = response.State,
                    EscalationLevel = response.EscalationLevel,
                    StateEnteredAt = response.StateEnteredAt,
                    SlaDeadline = response.SlaDeadline,
                    BankCode = response.BankCode,
                    ProviderId = response.ProviderId,
                    Amount = response.Amount,
                    Currency = response.Currency,
                    IsFrozen = response.IsFrozen,
                    IsKillSwitched = response.IsKillSwitched
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting state for KoreId: {KoreId}", koreId);
                return StatusCode(500, new { message = "Error retrieving transaction state", error = ex.Message });
            }
        }

        /// <summary>
        /// Get the full timeline of state transitions for a transaction.
        /// </summary>
        /// <param name="koreId">The KoreId of the transaction.</param>
        /// <returns>Timeline of state transitions.</returns>
        [HttpGet("timeline/{koreId}")]
        [ProducesResponseType(typeof(TimelineResponse), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status404NotFound)]
        public async Task<IActionResult> GetTimeline(string koreId)
        {
            _logger.LogInformation("GetTimeline called for KoreId: {KoreId}", koreId);

            try
            {
                using var channel = GrpcChannel.ForAddress(_fabricGrpcEndpoint);
                var client = new OpsControlPlane.OpsControlPlaneClient(channel);

                var response = await client.GetTxnTimelineAsync(new GetTxnTimelineRequest { KoreId = koreId });

                if (response.Entries.Count == 0)
                {
                    return NotFound(new { message = $"No timeline found for KoreId: {koreId}" });
                }

                return Ok(new TimelineResponse
                {
                    KoreId = koreId,
                    Entries = response.Entries.Select(e => new TimelineEntry
                    {
                        FromState = e.FromState,
                        ToState = e.ToState,
                        TriggerEventId = e.TriggerEventId,
                        TransitionAt = e.TransitionAt,
                        Reason = e.Reason
                    }).ToList()
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting timeline for KoreId: {KoreId}", koreId);
                return StatusCode(500, new { message = "Error retrieving timeline", error = ex.Message });
            }
        }

        /// <summary>
        /// Get all transactions in exception states (ESCALATED, MISMATCH, FROZEN, KILL_SWITCHED).
        /// </summary>
        /// <param name="state">Optional filter by specific exception state.</param>
        /// <param name="limit">Maximum number of results (default 100).</param>
        /// <param name="offset">Offset for pagination (default 0).</param>
        /// <returns>List of transactions in exception states.</returns>
        [HttpGet("exceptions")]
        [ProducesResponseType(typeof(ExceptionsResponse), StatusCodes.Status200OK)]
        public async Task<IActionResult> GetExceptions(
            [FromQuery] string? state = null,
            [FromQuery] int limit = 100,
            [FromQuery] int offset = 0)
        {
            _logger.LogInformation("GetExceptions called with state: {State}, limit: {Limit}, offset: {Offset}", state, limit, offset);

            try
            {
                using var channel = GrpcChannel.ForAddress(_fabricGrpcEndpoint);
                var client = new OpsControlPlane.OpsControlPlaneClient(channel);

                var request = new GetExceptionsRequest
                {
                    Limit = limit,
                    Offset = offset
                };

                if (!string.IsNullOrEmpty(state))
                {
                    request.StateFilter = state;
                }

                var response = await client.GetExceptionsAsync(request);

                return Ok(new ExceptionsResponse
                {
                    TotalCount = response.TotalCount,
                    Exceptions = response.Exceptions.Select(e => new ExceptionItem
                    {
                        KoreId = e.KoreId,
                        State = e.State,
                        EscalationLevel = e.EscalationLevel,
                        StateEnteredAt = e.StateEnteredAt,
                        SlaDeadline = e.SlaDeadline,
                        Amount = e.Amount,
                        Currency = e.Currency,
                        BankCode = e.BankCode,
                        Reason = e.Reason
                    }).ToList()
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting exceptions");
                return StatusCode(500, new { message = "Error retrieving exceptions", error = ex.Message });
            }
        }

        /// <summary>
        /// Get SLA status and pending breaches.
        /// </summary>
        /// <param name="bankCode">Optional filter by bank code.</param>
        /// <param name="limit">Maximum number of results (default 100).</param>
        /// <returns>SLA status information.</returns>
        [HttpGet("sla")]
        [ProducesResponseType(typeof(SlaStatusResponse), StatusCodes.Status200OK)]
        public async Task<IActionResult> GetSlaStatus(
            [FromQuery] string? bankCode = null,
            [FromQuery] int limit = 100)
        {
            _logger.LogInformation("GetSlaStatus called with bankCode: {BankCode}, limit: {Limit}", bankCode, limit);

            try
            {
                using var channel = GrpcChannel.ForAddress(_fabricGrpcEndpoint);
                var client = new OpsControlPlane.OpsControlPlaneClient(channel);

                var breachesResponse = await client.GetPendingSlaBreachesAsync(new GetPendingSlaBreachesRequest { Limit = limit });

                var breaches = breachesResponse.Breaches
                    .Where(b => string.IsNullOrEmpty(bankCode) || b.BankCode == bankCode)
                    .Select(b => new SlaBreachItem
                    {
                        KoreId = b.KoreId,
                        BreachType = b.BreachType,
                        Deadline = b.Deadline,
                        CurrentState = b.CurrentState,
                        BankCode = b.BankCode,
                        Amount = b.Amount,
                        Currency = b.Currency
                    })
                    .ToList();

                return Ok(new SlaStatusResponse
                {
                    TotalPendingBreaches = breaches.Count,
                    Breaches = breaches,
                    Summary = new SlaSummary
                    {
                        ProviderAckBreaches = breaches.Count(b => b.BreachType == "PROVIDER_ACK"),
                        BankCreditBreaches = breaches.Count(b => b.BreachType == "BANK_CREDIT"),
                        StatementBreaches = breaches.Count(b => b.BreachType == "STATEMENT"),
                        ResolutionBreaches = breaches.Count(b => b.BreachType == "RESOLUTION")
                    }
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting SLA status");
                return StatusCode(500, new { message = "Error retrieving SLA status", error = ex.Message });
            }
        }
    }

    #region Response DTOs

    public class TxnStateResponse
    {
        public string KoreId { get; set; } = string.Empty;
        public string State { get; set; } = string.Empty;
        public int EscalationLevel { get; set; }
        public string StateEnteredAt { get; set; } = string.Empty;
        public string? SlaDeadline { get; set; }
        public string? BankCode { get; set; }
        public string? ProviderId { get; set; }
        public string? Amount { get; set; }
        public string? Currency { get; set; }
        public bool IsFrozen { get; set; }
        public bool IsKillSwitched { get; set; }
    }

    public class TimelineResponse
    {
        public string KoreId { get; set; } = string.Empty;
        public List<TimelineEntry> Entries { get; set; } = new();
    }

    public class TimelineEntry
    {
        public string FromState { get; set; } = string.Empty;
        public string ToState { get; set; } = string.Empty;
        public string TriggerEventId { get; set; } = string.Empty;
        public string TransitionAt { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
    }

    public class ExceptionsResponse
    {
        public int TotalCount { get; set; }
        public List<ExceptionItem> Exceptions { get; set; } = new();
    }

    public class ExceptionItem
    {
        public string KoreId { get; set; } = string.Empty;
        public string State { get; set; } = string.Empty;
        public int EscalationLevel { get; set; }
        public string StateEnteredAt { get; set; } = string.Empty;
        public string? SlaDeadline { get; set; }
        public string? Amount { get; set; }
        public string? Currency { get; set; }
        public string? BankCode { get; set; }
        public string? Reason { get; set; }
    }

    public class SlaStatusResponse
    {
        public int TotalPendingBreaches { get; set; }
        public List<SlaBreachItem> Breaches { get; set; } = new();
        public SlaSummary Summary { get; set; } = new();
    }

    public class SlaBreachItem
    {
        public string KoreId { get; set; } = string.Empty;
        public string BreachType { get; set; } = string.Empty;
        public string Deadline { get; set; } = string.Empty;
        public string CurrentState { get; set; } = string.Empty;
        public string? BankCode { get; set; }
        public string? Amount { get; set; }
        public string? Currency { get; set; }
    }

    public class SlaSummary
    {
        public int ProviderAckBreaches { get; set; }
        public int BankCreditBreaches { get; set; }
        public int StatementBreaches { get; set; }
        public int ResolutionBreaches { get; set; }
    }

    #endregion
}
