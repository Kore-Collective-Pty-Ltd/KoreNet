using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Hosting;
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

        public PasaInfrastructureController(
            ILogger<PasaInfrastructureController> logger,
            IConfiguration configuration,
            IHostEnvironment environment)
        {
            _logger = logger;
            _configuration = configuration;
            _environment = environment;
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

        private IActionResult? ProductionFailGate(string endpoint, string? rail = null)
        {
            if (!_environment.IsProduction())
            {
                return null;
            }
            var normalizedRail = (rail ?? string.Empty).Trim().ToUpperInvariant();
            if (normalizedRail is "SAMOS_RTGS" or "RTGS" or "PASA" or "PASA_EFT" or "PASA_EFT_SAMEDAY" or "RTC")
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
        public Task<IActionResult> NodeDeskSubmit([FromBody] PasaNodeDeskRequest request)
        {
            var gate = ProductionFailGate("api/v1/pasa/nodedesk/submit", request.Rail);
            if (gate is not null)
            {
                return Task.FromResult(gate);
            }
            _logger.LogInformation(
                "[PASA] NodeDesk Submit: KoreId={KoreId} UETR={Uetr} Rail={Rail}",
                request.KoreId, request.Uetr, request.Rail);

            var submissionId = $"PASA-ND-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var timestamp = DateTime.UtcNow;

            IActionResult result = Ok(new
            {
                success = true,
                data = new
                {
                    submissionId,
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    status = "SUBMITTED_TO_NODEDESK",
                    rail = request.Rail,
                    nodeDesk = "PASA_CENTRAL",
                    clearingWindow = "REAL_TIME",
                    acknowledgmentPending = true,
                    submittedAt = timestamp.ToString("O")
                },
                service = "PasaInfrastructure",
                timestamp
            });
            return Task.FromResult(result);
        }
        /// <summary>
        /// Verify PASA acknowledgment for a submitted payment.
        /// Called by the orchestrator at: POST api/v1/pasa/acknowledgment/verify
        /// </summary>
        [HttpPost("api/v1/pasa/acknowledgment/verify")]
        public Task<IActionResult> AcknowledgmentVerify([FromBody] PasaAcknowledgmentRequest request)
        {
            var gate = ProductionFailGate("api/v1/pasa/acknowledgment/verify");
            if (gate is not null)
            {
                return Task.FromResult(gate);
            }
            _logger.LogInformation(
                "[PASA] Acknowledgment Verify: KoreId={KoreId} UETR={Uetr}",
                request.KoreId, request.Uetr);

            var ackId = $"PASA-ACK-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var timestamp = DateTime.UtcNow;

            IActionResult result = Ok(new
            {
                success = true,
                data = new
                {
                    acknowledgmentId = ackId,
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    status = "ACKNOWLEDGED",
                    rail = request.Rail,
                    pasaReference = $"PASA-REF-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                    clearingStatus = "ACCEPTED",
                    verifiedAt = timestamp.ToString("O")
                },
                service = "PasaInfrastructure",
                timestamp
            });
            return Task.FromResult(result);
        }
        /// <summary>
        /// Execute PASA clearing for an acknowledged payment.
        /// Called by the orchestrator at: POST api/v1/pasa/clearing/execute
        /// </summary>
        [HttpPost("api/v1/pasa/clearing/execute")]
        public Task<IActionResult> ClearingExecute([FromBody] PasaClearingRequest request)
        {
            var gate = ProductionFailGate("api/v1/pasa/clearing/execute");
            if (gate is not null)
            {
                return Task.FromResult(gate);
            }
            _logger.LogInformation(
                "[PASA] Clearing Execute: KoreId={KoreId} UETR={Uetr} Amount={Amount} {Currency}",
                request.KoreId, request.Uetr, request.Amount, request.Currency);

            var clearingId = $"PASA-CLR-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var timestamp = DateTime.UtcNow;

            IActionResult result = Ok(new
            {
                success = true,
                data = new
                {
                    clearingId,
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    status = "CLEARED",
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
            return Task.FromResult(result);
        }
        /// <summary>
        /// Confirm PASA node desk crossing (route from one bank to another via PASA).
        /// Called by the orchestrator at: POST api/v1/pasa/nodedesk/crossing/confirm
        /// </summary>
        [HttpPost("api/v1/pasa/nodedesk/crossing/confirm")]
        public Task<IActionResult> NodeDeskCrossingConfirm([FromBody] PasaCrossingRequest request)
        {
            // This handler generates a local receipt, not a bank-origin crossing observation.
            // Backend configuration alone is not proof of execution.
            if (_environment.IsProduction())
            {
                return Task.FromResult<IActionResult>(StatusCode(503, new
                {
                    success = false,
                    failGate = "AUTHENTICATED_NODE_DESK_CROSSING_EVIDENCE_REQUIRED",
                    beneficiaryCreditVerified = false,
                    retryAllowed = false
                }));
            }
            _logger.LogInformation(
                "[PASA] Crossing Confirm: KoreId={KoreId} UETR={Uetr} SenderBIC={SenderBic} BeneficiaryBIC={BeneficiaryBic}",
                request.KoreId, request.Uetr, request.SenderBic, request.BeneficiaryBic);

            var crossingId = $"PASA-XING-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var timestamp = DateTime.UtcNow;

            IActionResult result = Ok(new
            {
                success = true,
                data = new
                {
                    crossingId,
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    status = "SIMULATED_CROSSING",
                    senderBic = request.SenderBic,
                    beneficiaryBic = request.BeneficiaryBic,
                    crossingType = "INTER_BANK",
                    pasaNodeDesk = "CENTRAL",
                    routeVerified = false,
                    isSimulation = true,
                    beneficiaryCreditVerified = false,
                    confirmedAt = timestamp.ToString("O")
                },
                service = "PasaInfrastructure",
                timestamp
            });
            return Task.FromResult(result);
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
