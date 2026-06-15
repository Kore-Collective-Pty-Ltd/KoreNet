using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using KoreNet.API.Services;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Hosting;
using Common.Fabric.SettlementTruth;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// PASA infrastructure endpoints for nodedesk, acknowledgment, clearing, and crossing.
    /// These endpoints are called by the GODMODE orchestrator for PASA rail operations.
    /// Routes: api/v1/pasa/*
    /// </summary>
    [ApiController]
    [Authorize]
    public class PasaInfrastructureController : ControllerBase
    {
        private readonly ILogger<PasaInfrastructureController> _logger;
        private readonly IConfiguration _configuration;
        private readonly IHostEnvironment _environment;
        private readonly IPasaRailExecutionService _pasaRail;

        public PasaInfrastructureController(
            ILogger<PasaInfrastructureController> logger,
            IConfiguration configuration,
            IHostEnvironment environment,
            IPasaRailExecutionService pasaRail)
        {
            _logger = logger;
            _configuration = configuration;
            _environment = environment;
            _pasaRail = pasaRail;
        }

        private bool HasRailBackendConfiguration()
        {
            var configured = !string.IsNullOrWhiteSpace(_configuration["PayShap:BankservAfricaUrl"])
                || !string.IsNullOrWhiteSpace(_configuration["PayShap:ApiBaseUrl"])
                || !string.IsNullOrWhiteSpace(_configuration["BankConnector:BaseUrl"])
                || !string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("PAYSHAP_BANKSERVAFRICA_URL"))
                || !string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("FNB_API_BASE"));
            return configured;
        }

        private bool IsSyntheticEnabledInProduction()
        {
            var fromSection = _configuration.GetValue<bool?>("Pasa:SyntheticEnabled");
            if (fromSection.HasValue)
            {
                return fromSection.Value;
            }
            var fromFlag = _configuration.GetValue<bool?>("PASA_SYNTHETIC_ENABLED");
            return fromFlag ?? false;
        }

        private IActionResult? ProductionFailGate(string endpoint)
        {
            if (!_environment.IsProduction())
            {
                return null;
            }
            var syntheticEnabled = IsSyntheticEnabledInProduction();
            var backendConfigured = HasRailBackendConfiguration();
            if (!backendConfigured || syntheticEnabled)
            {
                return StatusCode(503, new
                {
                    success = false,
                    failGate = "PASA_PRODUCTION_BACKEND_UNAVAILABLE",
                    endpoint,
                    syntheticEnabled,
                    backendConfigured,
                    timestamp = DateTime.UtcNow
                });
            }
            return null;
        }

        /// <summary>
        /// Submit a payment to the PASA node desk for processing.
        /// Called by the orchestrator at: POST api/v1/pasa/nodedesk/submit
        /// </summary>
        [HttpPost("api/v1/pasa/nodedesk/submit")]
        public async Task<IActionResult> NodeDeskSubmit([FromBody] PasaNodeDeskRequest request, CancellationToken ct = default)
        {
            var gate = ProductionFailGate("api/v1/pasa/nodedesk/submit");
            if (gate is not null)
            {
                return gate;
            }
            _logger.LogInformation(
                "[PASA] NodeDesk Submit: KoreId={KoreId} UETR={Uetr} Rail={Rail}",
                request.KoreId, request.Uetr, request.Rail);

            var crossing = await _pasaRail.ExecuteRailCrossingAsync(ToCrossingRequest(request), ct);
            var timestamp = DateTime.UtcNow;
            if (!crossing.Success)
            {
                return StatusCode(502, new
                {
                    success = false,
                    error = crossing.ErrorMessage,
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    service = "PasaInfrastructure",
                    timestamp
                });
            }

            return Ok(new
            {
                success = true,
                data = new
                {
                    submissionId = crossing.CrossingId,
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    status = crossing.Status.ToString(),
                    rail = request.Rail,
                    railReference = crossing.RailReference,
                    nodeDesk = "PASA_CENTRAL",
                    clearingWindow = "REAL_TIME",
                    acknowledgmentPending = true,
                    submittedAt = timestamp.ToString("O")
                },
                service = "PasaInfrastructure",
                timestamp
            });
        }
        /// <summary>
        /// Verify PASA acknowledgment for a submitted payment.
        /// Called by the orchestrator at: POST api/v1/pasa/acknowledgment/verify
        /// </summary>
        [HttpPost("api/v1/pasa/acknowledgment/verify")]
        public async Task<IActionResult> AcknowledgmentVerify([FromBody] PasaAcknowledgmentRequest request, CancellationToken ct = default)
        {
            var gate = ProductionFailGate("api/v1/pasa/acknowledgment/verify");
            if (gate is not null)
            {
                return gate;
            }
            _logger.LogInformation(
                "[PASA] Acknowledgment Verify: KoreId={KoreId} UETR={Uetr}",
                request.KoreId, request.Uetr);

            var status = await _pasaRail.GetCrossingStatusAsync(request.KoreId, ct);
            var timestamp = DateTime.UtcNow;
            if (!status.Found)
            {
                return NotFound(new
                {
                    success = false,
                    error = "PASA_CROSSING_NOT_FOUND",
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    timestamp
                });
            }

            return Ok(new
            {
                success = true,
                data = new
                {
                    acknowledgmentId = status.CrossingId,
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    status = status.Status.ToString(),
                    rail = request.Rail,
                    pasaReference = status.RailReference,
                    clearingStatus = status.NodeDeskCrossed ? "ACCEPTED" : "PENDING",
                    verifiedAt = timestamp.ToString("O")
                },
                service = "PasaInfrastructure",
                timestamp
            });
        }
        /// <summary>
        /// Execute PASA clearing for an acknowledged payment.
        /// Called by the orchestrator at: POST api/v1/pasa/clearing/execute
        /// </summary>
        [HttpPost("api/v1/pasa/clearing/execute")]
        public async Task<IActionResult> ClearingExecute([FromBody] PasaClearingRequest request, CancellationToken ct = default)
        {
            var gate = ProductionFailGate("api/v1/pasa/clearing/execute");
            if (gate is not null)
            {
                return gate;
            }
            _logger.LogInformation(
                "[PASA] Clearing Execute: KoreId={KoreId} UETR={Uetr} Amount={Amount} {Currency}",
                request.KoreId, request.Uetr, request.Amount, request.Currency);

            var status = await _pasaRail.GetCrossingStatusAsync(request.KoreId, ct);
            var timestamp = DateTime.UtcNow;
            if (!status.Found)
            {
                return NotFound(new
                {
                    success = false,
                    error = "PASA_CROSSING_NOT_FOUND",
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    timestamp
                });
            }

            return Ok(new
            {
                success = true,
                data = new
                {
                    clearingId = status.CrossingId,
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    status = status.Status.ToString(),
                    rail = request.Rail,
                    amount = request.Amount,
                    currency = request.Currency ?? "ZAR",
                    senderBic = request.SenderBic,
                    beneficiaryBic = request.BeneficiaryBic,
                    settlementDate = DateTime.UtcNow.ToString("yyyy-MM-dd"),
                    clearingWindow = "T+0",
                    clearedAt = timestamp.ToString("O")
                },
                service = "PasaInfrastructure",
                timestamp
            });
        }
        /// <summary>
        /// Confirm PASA node desk crossing (route from one bank to another via PASA).
        /// Called by the orchestrator at: POST api/v1/pasa/nodedesk/crossing/confirm
        /// </summary>
        [HttpPost("api/v1/pasa/nodedesk/crossing/confirm")]
        public async Task<IActionResult> NodeDeskCrossingConfirm([FromBody] PasaCrossingRequest request, CancellationToken ct = default)
        {
            var gate = ProductionFailGate("api/v1/pasa/nodedesk/crossing/confirm");
            if (gate is not null)
            {
                return gate;
            }
            _logger.LogInformation(
                "[PASA] Crossing Confirm: KoreId={KoreId} UETR={Uetr} SenderBIC={SenderBic} BeneficiaryBIC={BeneficiaryBic}",
                request.KoreId, request.Uetr, request.SenderBic, request.BeneficiaryBic);

            var status = await _pasaRail.GetCrossingStatusAsync(request.KoreId, ct);
            var timestamp = DateTime.UtcNow;
            if (!status.Found)
            {
                return NotFound(new
                {
                    success = false,
                    error = "PASA_CROSSING_NOT_FOUND",
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    timestamp
                });
            }

            return Ok(new
            {
                success = true,
                data = new
                {
                    crossingId = status.CrossingId,
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    status = status.Status.ToString(),
                    senderBic = request.SenderBic,
                    beneficiaryBic = request.BeneficiaryBic,
                    crossingType = request.CrossingType,
                    pasaNodeDesk = "CENTRAL",
                    routeVerified = status.NodeDeskCrossed,
                    railReference = status.RailReference,
                    confirmedAt = timestamp.ToString("O")
                },
                service = "PasaInfrastructure",
                timestamp
            });
        }

        private static PasaRailCrossingRequest ToCrossingRequest(PasaNodeDeskRequest request)
        {
            Enum.TryParse<PasaRail>(request.Rail, ignoreCase: true, out var rail);
            if (rail == default && !string.IsNullOrWhiteSpace(request.Rail))
            {
                rail = request.Rail.ToUpperInvariant() switch
                {
                    "PAYSHAP" => PasaRail.PayShap,
                    "RTC" => PasaRail.RTC,
                    "EFT" => PasaRail.EFT,
                    "SAMOS" => PasaRail.SAMOS,
                    _ => PasaRail.RTC
                };
            }

            return new PasaRailCrossingRequest
            {
                KoreId = request.KoreId,
                Uetr = request.Uetr,
                Rail = rail,
                Amount = request.Amount,
                Currency = request.Currency ?? "ZAR",
                SourceBank = request.SenderBic,
                BeneficiaryBank = request.BeneficiaryBic
            };
        }
        /// <summary>
        /// Pasa Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/v1/pasa/health")]
        [AllowAnonymous]
        public IActionResult PasaHealth() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        /// <summary>
        /// Pasa Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/v1/pasa/readiness")]
        [AllowAnonymous]
        public IActionResult PasaReadiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
    }

    public class PasaNodeDeskRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string Rail { get; set; } = string.Empty;
        public string SenderBic { get; set; } = string.Empty;
        public string BeneficiaryBic { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string MessageId { get; set; } = string.Empty;
        public bool Godmode { get; set; }
        public bool SovereignOverride { get; set; }
    }

    public class PasaAcknowledgmentRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string Rail { get; set; } = string.Empty;
        public string SubmissionId { get; set; } = string.Empty;
        public bool Godmode { get; set; }
        public bool SovereignOverride { get; set; }
    }

    public class PasaClearingRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string Rail { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string SenderBic { get; set; } = string.Empty;
        public string BeneficiaryBic { get; set; } = string.Empty;
        public bool Godmode { get; set; }
        public bool SovereignOverride { get; set; }
    }

    public class PasaCrossingRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string SenderBic { get; set; } = string.Empty;
        public string BeneficiaryBic { get; set; } = string.Empty;
        public string CrossingType { get; set; } = "INTER_BANK";
        public bool Godmode { get; set; }
        public bool SovereignOverride { get; set; }
    }
}
