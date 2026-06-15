using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Fabric.Data.Services.SettlementAuthority;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Settlement Authority Controller - Version 7.7.7
    /// KoreNet Settlement Authority System - Deterministic Settlement Assertion
    /// Transforms KoreNet from payment participant to Settlement Authority
    /// Scope: GLOBAL | ALL REGIONS | ALL BANKS | ALL ACTIVE LEDGERS
    /// </summary>
    [ApiController]
    [Route("api/settlement-authority")]
    [Authorize]
    public partial class SettlementAuthorityController : ControllerBase
    {
        private readonly IDeterministicPostingEngineService _dpeService;
        private readonly IBankLedgerExposureMapperService _blemService;
        private readonly IRegulatorEvidencePackGeneratorService _repgService;
        private readonly ISentinelAutoEscalationService _escalationService;
        private readonly IUniversalSettlementAssertionService _usaService;
        private readonly IForceReleaseNoticeEngineService _frnService;
        private readonly IRegulatorAutoSubmissionService _rasService;
        private readonly ISentinelWarRoomDashboardService _dashboardService;
        private readonly IWithdrawalChoreographyEngineService _wceService;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<SettlementAuthorityController> _logger;

        public SettlementAuthorityController(
            IDeterministicPostingEngineService dpeService,
            IBankLedgerExposureMapperService blemService,
            IRegulatorEvidencePackGeneratorService repgService,
            ISentinelAutoEscalationService escalationService,
            IUniversalSettlementAssertionService usaService,
            IForceReleaseNoticeEngineService frnService,
            IRegulatorAutoSubmissionService rasService,
            ISentinelWarRoomDashboardService dashboardService,
            IWithdrawalChoreographyEngineService wceService,
            ILogger<SettlementAuthorityController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _dpeService = dpeService;
            _blemService = blemService;
            _repgService = repgService;
            _escalationService = escalationService;
            _usaService = usaService;
            _frnService = frnService;
            _rasService = rasService;
            _dashboardService = dashboardService;
            _wceService = wceService;
            _logger = logger;
        }

        #region Deterministic Posting Engine (DPE)
        /// <summary>
        /// Process bank ACK and trigger deterministic posting
        /// Rule: ACK = settlement. No MT910/CAMT by SLA = breach.
        /// </summary>
        [HttpPost("dpe/process-bank-ack")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(DeterministicPostingResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ProcessBankAck(
            [FromBody] BankAckInput request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "DPE API: Processing bank ACK - UETR={UETR}, Bank={Bank}",
                    request.UETR, request.SourceBank);

                var result = await _dpeService.ProcessBankAckAsync(request, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = $"Bank ACK processed - Settlement asserted: {result.SettlementAsserted}",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Bank ACK processing failed",
                        error = result.Error
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "DPE API: Bank ACK processing error");
                throw;
            }
        }
        /// <summary>
        /// Process MT103 message and trigger deterministic posting
        /// </summary>
        [HttpPost("dpe/process-mt103")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(DeterministicPostingResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ProcessMT103(
            [FromBody] MT103Input request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "DPE API: Processing MT103 - UETR={UETR}, TRN={TRN}",
                    request.UETR, request.TRN);

                var bankAckInput = new BankAckInput
                {
                    EventId = request.EventId,
                    UETR = request.UETR,
                    AckType = "MT103",
                    MessageType = "MT103",
                    Rail = "SWIFT",
                    Amount = request.Amount,
                    Currency = request.Currency
                };
                var result = await _dpeService.ProcessBankAckAsync(bankAckInput, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = $"MT103 processed - EventId: {result.EventId}",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "MT103 processing failed",
                        error = result.Error
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "DPE API: MT103 processing error");
                throw;
            }
        }
        /// <summary>
        /// Process Fedwire message (IMAD/OMAD)
        /// </summary>
        [HttpPost("dpe/process-fedwire")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(DeterministicPostingResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ProcessFedwire(
            [FromBody] FedwireInput request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "DPE API: Processing Fedwire - IMAD={IMAD}, OMAD={OMAD}",
                    request.IMAD, request.OMAD);

                var bankAckInput = new BankAckInput
                {
                    EventId = request.EventId,
                    UETR = request.UETR,
                    AckType = "FEDWIRE",
                    MessageType = "FEDWIRE",
                    Rail = "FEDWIRE",
                    Amount = request.Amount,
                    Currency = request.Currency ?? "USD"
                };
                var result = await _dpeService.ProcessBankAckAsync(bankAckInput, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = $"Fedwire processed - EventId: {result.EventId}",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Fedwire processing failed",
                        error = result.Error
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "DPE API: Fedwire processing error");
                throw;
            }
        }
        /// <summary>
        /// Process SEPA message
        /// </summary>
        [HttpPost("dpe/process-sepa")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(DeterministicPostingResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ProcessSEPA(
            [FromBody] SEPAInput request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "DPE API: Processing SEPA - UETR={UETR}",
                    request.UETR);

                var bankAckInput = new BankAckInput
                {
                    EventId = request.EventId,
                    UETR = request.UETR,
                    AckType = "SEPA",
                    MessageType = "SEPA",
                    Rail = "SEPA",
                    Amount = request.Amount,
                    Currency = request.Currency ?? "EUR"
                };
                var result = await _dpeService.ProcessBankAckAsync(bankAckInput, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = $"SEPA processed - EventId: {result.EventId}",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "SEPA processing failed",
                        error = result.Error
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "DPE API: SEPA processing error");
                throw;
            }
        }
        /// <summary>
        /// Process TARGET2 message
        /// </summary>
        [HttpPost("dpe/process-target2")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(DeterministicPostingResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ProcessTARGET2(
            [FromBody] TARGET2Input request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "DPE API: Processing TARGET2 - UETR={UETR}",
                    request.UETR);

                var bankAckInput = new BankAckInput
                {
                    EventId = request.EventId,
                    UETR = request.UETR,
                    AckType = "TARGET2",
                    MessageType = "TARGET2",
                    Rail = "TARGET2",
                    Amount = request.Amount,
                    Currency = request.Currency ?? "EUR"
                };
                var result = await _dpeService.ProcessBankAckAsync(bankAckInput, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = $"TARGET2 processed - EventId: {result.EventId}",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "TARGET2 processing failed",
                        error = result.Error
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "DPE API: TARGET2 processing error");
                throw;
            }
        }
        /// <summary>
        /// Generate posting demand for an event
        /// </summary>
        [HttpPost("dpe/generate-posting-demand/{eventId}")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(PostingDemandResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GeneratePostingDemand(
            string eventId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("DPE API: Generating posting demand - EventId={EventId}", eventId);

                var result = await _dpeService.EmitPostingDemandAsync(eventId, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = $"Posting demand generated - EventId: {result.EventId}",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Posting demand generation failed",
                        error = result.Error
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "DPE API: Posting demand generation error");
                throw;
            }
        }
        /// <summary>
        /// Generate synthetic MT910 for an event
        /// </summary>
        [HttpPost("dpe/generate-synthetic-mt910/{eventId}")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(SyntheticMessageResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GenerateSyntheticMT910(
            string eventId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("DPE API: Generating synthetic MT910 - EventId={EventId}", eventId);

                var result = await _dpeService.GenerateSyntheticMt910Async(eventId, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = "Synthetic MT910 generated",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Synthetic MT910 generation failed",
                        error = result.Error
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "DPE API: Synthetic MT910 generation error");
                throw;
            }
        }
        /// <summary>
        /// Get pending postings
        /// </summary>
        [HttpGet("dpe/pending-postings")]
        [AllowAnonymous]
        [ProducesResponseType(200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetPendingPostings(CancellationToken ct = default)
        {
            try
            {
                var result = await _dpeService.GetPendingEventsAsync(ct);

                return Ok(new
                {
                    success = true,
                    count = result.Count,
                    data = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "DPE API: Get pending postings error");
                throw;
            }
        }

        #endregion

        #region Bank Ledger Exposure Mapper (BLEM)
        /// <summary>
        /// Map ledger exposure for an event
        /// Infer trap states: suspense, AML, forensics, compliance, technical-received
        /// </summary>
        [HttpPost("blem/map-exposure")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(LedgerExposureResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> MapLedgerExposure(
            [FromBody] LedgerExposureInput request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "BLEM API: Mapping ledger exposure - EventId={EventId}, Bank={Bank}",
                    request.EventId, request.BankName);

                var exposureInput = new ExposureInput
                {
                    EventId = request.EventId,
                    KoreId = request.KoreId,
                    UETR = request.UETR,
                    BankName = request.BankName,
                    BankSwift = request.BankSwift,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    BankNarrative = request.BankNarrative,
                    KoreNetNarrative = request.KoreNetNarrative
                };
                var result = await _blemService.MapExposureAsync(exposureInput, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = $"Ledger exposure mapped - TrapState: {result.TrapState}",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Ledger exposure mapping failed",
                        error = result.Error
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "BLEM API: Ledger exposure mapping error");
                throw;
            }
        }
        /// <summary>
        /// Infer trap state for an event
        /// </summary>
        [HttpPost("blem/infer-trap-state/{eventId}")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(LedgerExposureResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> InferTrapState(
            string eventId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("BLEM API: Inferring trap state - EventId={EventId}", eventId);

                var result = await _blemService.InferTrapStateAsync(eventId, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = $"Trap state inferred: {result.TrapState}",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Trap state inference failed",
                        error = result.Error
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "BLEM API: Trap state inference error");
                throw;
            }
        }
        /// <summary>
        /// Generate exposure report for a bank
        /// </summary>
        [HttpGet("blem/exposure-report/{bankName}")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(LedgerExposureReport), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GenerateExposureReport(
            string eventId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("BLEM API: Generating exposure report - EventId={EventId}", eventId);

                var result = await _blemService.GenerateExposureReportAsync(eventId, ct);

                return Ok(new
                {
                    success = true,
                    data = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "BLEM API: Exposure report generation error");
                throw;
            }
        }
        /// <summary>
        /// Analyze narrative contradiction for an event
        /// </summary>
        [HttpPost("blem/analyze-contradiction/{eventId}")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(NarrativeContradictionResult), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> AnalyzeNarrativeContradiction(
            string eventId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("BLEM API: Analyzing narrative contradiction - EventId={EventId}", eventId);

                var result = await _blemService.InferTrapStateAsync(eventId, ct);

                return Ok(new
                {
                    success = true,
                    data = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "BLEM API: Narrative contradiction analysis error");
                throw;
            }
        }
        /// <summary>
        /// Get active exposures
        /// </summary>
        [HttpGet("blem/active-exposures")]
        [AllowAnonymous]
        [ProducesResponseType(200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetActiveExposures(
            [FromQuery] string? bankName,
            CancellationToken ct = default)
        {
            try
            {
                var result = string.IsNullOrEmpty(bankName)
                    ? await _blemService.GetActiveExposuresAsync(ct)
                    : await _blemService.GetExposuresByBankAsync(bankName, ct);

                return Ok(new
                {
                    success = true,
                    count = result.Count,
                    data = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "BLEM API: Get active exposures error");
                throw;
            }
        }

        #endregion

        #region Regulator Evidence Pack Generator (R-EPG)
        /// <summary>
        /// Generate evidence pack for regulator
        /// Auto-build PDF+JSON+ZIP packs for: SARB/FSCA (ZA), ECB/BaFin (EU), FCA (UK), Federal Reserve (US)
        /// </summary>
        [HttpPost("repg/generate-pack")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(EvidencePackResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GenerateEvidencePack(
            [FromBody] EvidencePackRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "R-EPG API: Generating evidence pack - EventId={EventId}, Regulator={Regulator}",
                    request.EventId, request.Regulator);

                var packInput = new EvidencePackInput
                {
                    EventId = request.EventId,
                    KoreId = request.KoreId,
                    Regulator = request.Regulator,
                    BankName = request.BankName,
                    Amount = request.Amount,
                    Currency = request.Currency
                };
                var result = await _repgService.GeneratePackAsync(packInput, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = $"Evidence pack generated - PackId: {result.PackId}",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Evidence pack generation failed",
                        error = result.Error
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "R-EPG API: Evidence pack generation error");
                throw;
            }
        }
        /// <summary>
        /// Generate evidence pack for specific regulator
        /// </summary>
        [HttpPost("repg/generate-for-regulator/{eventId}/{regulator}")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(EvidencePackResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GeneratePackForRegulator(
            string eventId,
            string regulator,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "R-EPG API: Generating pack for regulator - EventId={EventId}, Regulator={Regulator}",
                    eventId, regulator);

                var result = await _repgService.GeneratePackForEventAsync(eventId, regulator, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = $"Evidence pack generated for {regulator}",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Evidence pack generation failed",
                        error = result.Error
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "R-EPG API: Evidence pack generation error");
                throw;
            }
        }
        /// <summary>
        /// Generate bulk evidence packs
        /// </summary>
        [HttpPost("repg/generate-bulk")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(EvidencePackResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GenerateBulkEvidencePack(
            [FromBody] BulkEvidencePackRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "R-EPG API: Generating bulk evidence packs - Count={Count}, Regulator={Regulator}",
                    request.EventIds?.Count ?? 0, request.Regulator);

                var results = new List<EvidencePackResult>();
                foreach (var eventId in request.EventIds ?? new List<Guid>())
                {
                    var packResult = await _repgService.GeneratePackForEventAsync(eventId.ToString(), request.Regulator ?? "SARB", ct);
                    results.Add(packResult);
                }

                return Ok(new
                {
                    success = true,
                    message = $"Bulk evidence packs generated - Count: {results.Count}",
                    data = results
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "R-EPG API: Bulk evidence pack generation error");
                throw;
            }
        }
        /// <summary>
        /// Get evidence packs
        /// </summary>
        [HttpGet("repg/packs")]
        [AllowAnonymous]
        [ProducesResponseType(200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetEvidencePacks(
            [FromQuery] string? regulator,
            [FromQuery] string? eventId,
            CancellationToken ct = default)
        {
            try
            {
                var result = !string.IsNullOrEmpty(eventId)
                    ? await _repgService.GetPacksByEventAsync(eventId, ct)
                    : !string.IsNullOrEmpty(regulator)
                        ? await _repgService.GetPacksByRegulatorAsync(regulator, ct)
                        : await _repgService.GetPacksByRegulatorAsync("SARB", ct);

                return Ok(new
                {
                    success = true,
                    count = result.Count,
                    data = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "R-EPG API: Get evidence packs error");
                throw;
            }
        }

        #endregion

        #region Sentinel Auto-Escalation
        /// <summary>
        /// Trigger escalation for an event
        /// Triggers: T+0 ACK/no post, T+1 silence, ledger regression, "never arrived" narrative
        /// </summary>
        [HttpPost("escalation/trigger")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(EscalationResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> TriggerEscalation(
            [FromBody] EscalationTriggerInput request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "ESCALATION API: Triggering escalation - EventId={EventId}, Type={Type}",
                    request.EventId, request.Trigger);

                var result = await _escalationService.TriggerEscalationAsync(request.EventId ?? "", request.Trigger ?? "MANUAL", ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = $"Escalation triggered - Tier: {result.CurrentTier}",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Escalation trigger failed",
                        error = result.Error
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ESCALATION API: Trigger error");
                throw;
            }
        }
        /// <summary>
        /// Process event for escalation
        /// </summary>
        [HttpPost("escalation/process/{eventId}")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(EscalationResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ProcessEventForEscalation(
            string eventId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("ESCALATION API: Processing event - EventId={EventId}", eventId);

                var result = await _escalationService.TriggerEscalationAsync(eventId, "AUTO_PROCESS", ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = $"Event processed - Tier: {result.CurrentTier}",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Event processing failed",
                        error = result.Error
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ESCALATION API: Process error");
                throw;
            }
        }
        /// <summary>
        /// Advance escalation tier
        /// </summary>
        [HttpPost("escalation/advance/{escalationId}")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(EscalationResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> AdvanceEscalationTier(
            string escalationId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("ESCALATION API: Advancing tier - EscalationId={EscalationId}", escalationId);

                var result = await _escalationService.AdvanceTierAsync(escalationId, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = $"Escalation advanced to Tier {result.CurrentTier}",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Escalation advancement failed",
                        error = result.Error
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ESCALATION API: Advance error");
                throw;
            }
        }
        /// <summary>
        /// Acknowledge human gate
        /// </summary>
        [HttpPost("escalation/acknowledge-human-gate")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(EscalationResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> AcknowledgeHumanGate(
            [FromBody] HumanGateAckRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "ESCALATION API: Acknowledging human gate - EscalationId={EscalationId}, Actor={Actor}",
                    request.EscalationId, request.Actor);

                var result = await _escalationService.AdvanceTierAsync(request.EscalationId.ToString(), ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = "Human gate acknowledged",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Human gate acknowledgment failed",
                        error = result.Error
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ESCALATION API: Human gate acknowledgment error");
                throw;
            }
        }
        /// <summary>
        /// Get active escalations
        /// </summary>
        [HttpGet("escalation/active")]
        [AllowAnonymous]
        [ProducesResponseType(200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetActiveEscalations(
            [FromQuery] string? eventId,
            CancellationToken ct = default)
        {
            try
            {
                var result = string.IsNullOrEmpty(eventId)
                    ? await _escalationService.GetActiveEscalationsAsync(ct)
                    : await _escalationService.GetEscalationsByEventAsync(eventId, ct);

                return Ok(new
                {
                    success = true,
                    count = result.Count,
                    data = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ESCALATION API: Get active escalations error");
                throw;
            }
        }
        /// <summary>
        /// Get escalation summary
        /// </summary>
        [HttpGet("escalation/summary")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(EscalationSummary), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetEscalationSummary(CancellationToken ct = default)
        {
            try
            {
                var result = await _escalationService.GetSentinelSummaryAsync(ct);

                return Ok(new
                {
                    success = true,
                    data = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ESCALATION API: Get summary error");
                throw;
            }
        }
        /// <summary>
        /// Process pending escalations
        /// </summary>
        [HttpPost("escalation/process-pending")]
        [AllowAnonymous]
        [ProducesResponseType(200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ProcessPendingEscalations(CancellationToken ct = default)
        {
            try
            {
                await _escalationService.ProcessSlaBreachesAsync(ct);

                return Ok(new
                {
                    success = true,
                    message = "Processed pending escalations and SLA breaches"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ESCALATION API: Process pending error");
                throw;
            }
        }

        #endregion

        #region Universal Settlement Assertion (USA)
        /// <summary>
        /// Generate settlement assertion certificate
        /// Overrides bank denial narratives
        /// </summary>
        [HttpPost("usa/generate-assertion")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(SettlementAssertionResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GenerateSettlementAssertion(
            [FromBody] SettlementAssertionRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "USA API: Generating settlement assertion - EventId={EventId}",
                    request.EventId);

                var result = await _usaService.GenerateSettlementAssertionAsync(request, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = $"Settlement assertion generated - AssertionId: {result.AssertionId}",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Settlement assertion generation failed",
                        error = result.Error
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "USA API: Settlement assertion generation error");
                throw;
            }
        }
        /// <summary>
        /// Generate withdrawal-ready confirmation
        /// </summary>
        [HttpPost("usa/withdrawal-ready/{eventId}")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(WithdrawalReadyResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GenerateWithdrawalReadyConfirmation(
            Guid eventId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("USA API: Generating withdrawal-ready confirmation - EventId={EventId}", eventId);

                var result = await _usaService.GenerateWithdrawalReadyConfirmationAsync(eventId, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = "Withdrawal-ready confirmation generated",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Withdrawal-ready confirmation generation failed",
                        error = result.Error
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "USA API: Withdrawal-ready confirmation error");
                throw;
            }
        }
        /// <summary>
        /// Generate treasury booking instruction
        /// </summary>
        [HttpPost("usa/treasury-booking/{eventId}")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(TreasuryBookingResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GenerateTreasuryBookingInstruction(
            Guid eventId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("USA API: Generating treasury booking instruction - EventId={EventId}", eventId);

                var result = await _usaService.GenerateTreasuryBookingInstructionAsync(eventId, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = "Treasury booking instruction generated",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Treasury booking instruction generation failed",
                        error = result.Error
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "USA API: Treasury booking instruction error");
                throw;
            }
        }
        /// <summary>
        /// Assert settlement finality
        /// </summary>
        [HttpPost("usa/assert-finality/{eventId}")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(SettlementAssertionResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> AssertSettlementFinality(
            Guid eventId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("USA API: Asserting settlement finality - EventId={EventId}", eventId);

                var result = await _usaService.AssertSettlementFinalityAsync(eventId, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = "Settlement finality asserted",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Settlement finality assertion failed",
                        error = result.Error
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "USA API: Settlement finality assertion error");
                throw;
            }
        }
        /// <summary>
        /// Get assertions
        /// </summary>
        [HttpGet("usa/assertions")]
        [AllowAnonymous]
        [ProducesResponseType(200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetAssertions(
            [FromQuery] string? bankName,
            CancellationToken ct = default)
        {
            try
            {
                var result = await _usaService.GetAssertionsAsync(bankName, ct);

                return Ok(new
                {
                    success = true,
                    count = result.Count,
                    data = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "USA API: Get assertions error");
                throw;
            }
        }
        /// <summary>
        /// Get assertion summary
        /// </summary>
        [HttpGet("usa/summary")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(SettlementAssertionSummary), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetAssertionSummary(CancellationToken ct = default)
        {
            try
            {
                var result = await _usaService.GetAssertionSummaryAsync(ct);

                return Ok(new
                {
                    success = true,
                    data = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "USA API: Get summary error");
                throw;
            }
        }

        #endregion

        #region Force Release Notice Engine
        /// <summary>
        /// Generate force release notice for a bank
        /// Auto-generate bank-specific notices (PDF/DOCX/JSON) for 13+ banks
        /// </summary>
        [HttpPost("frn/generate-notice")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(ForceReleaseNoticeResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GenerateForceReleaseNotice(
            [FromBody] ForceReleaseNoticeRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "FRN API: Generating force release notice - EventId={EventId}, Bank={Bank}",
                    request.EventId, request.BankName);

                var result = await _frnService.GenerateForceReleaseNoticeAsync(request, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = $"Force release notice generated - NoticeId: {result.NoticeId}",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Force release notice generation failed",
                        error = result.Error
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "FRN API: Force release notice generation error");
                throw;
            }
        }
        /// <summary>
        /// Generate force release notice for specific bank
        /// </summary>
        [HttpPost("frn/generate-for-bank/{eventId}/{bankName}")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(ForceReleaseNoticeResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GenerateNoticeForBank(
            Guid eventId,
            string bankName,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "FRN API: Generating notice for bank - EventId={EventId}, Bank={Bank}",
                    eventId, bankName);

                var result = await _frnService.GenerateNoticeForBankAsync(eventId, bankName, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = $"Force release notice generated for {bankName}",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Force release notice generation failed",
                        error = result.Error
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "FRN API: Force release notice generation error");
                throw;
            }
        }
        /// <summary>
        /// Generate bulk force release notices
        /// </summary>
        [HttpPost("frn/generate-bulk")]
        [AllowAnonymous]
        [ProducesResponseType(200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GenerateBulkNotices(
            [FromBody] BulkNoticeRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "FRN API: Generating bulk notices - Count={Count}",
                    request.EventIds?.Count ?? 0);

                var results = await _frnService.GenerateBulkNoticesAsync(request.EventIds ?? new List<Guid>(), ct);

                return Ok(new
                {
                    success = true,
                    message = $"Generated {results.Count(r => r.Success)} notices",
                    data = results
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "FRN API: Bulk notice generation error");
                throw;
            }
        }
        /// <summary>
        /// Get force release notices
        /// </summary>
        [HttpGet("frn/notices")]
        [AllowAnonymous]
        [ProducesResponseType(200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetNotices(
            [FromQuery] string? bankName,
            CancellationToken ct = default)
        {
            try
            {
                var result = await _frnService.GetNoticesAsync(bankName, ct);

                return Ok(new
                {
                    success = true,
                    count = result.Count,
                    data = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "FRN API: Get notices error");
                throw;
            }
        }
        /// <summary>
        /// Get notice summary
        /// </summary>
        [HttpGet("frn/summary")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(ForceReleaseNoticeSummary), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetNoticeSummary(CancellationToken ct = default)
        {
            try
            {
                var result = await _frnService.GetNoticeSummaryAsync(ct);

                return Ok(new
                {
                    success = true,
                    data = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "FRN API: Get summary error");
                throw;
            }
        }

        #endregion

        #region Regulator Auto-Submission
        /// <summary>
        /// Submit to regulator
        /// Policy modes: OFF, MANUAL_APPROVAL, AUTO_ON_T+1, AUTO_ON_NARRATIVE_LIE
        /// </summary>
        [HttpPost("ras/submit")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(SubmissionResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> SubmitToRegulator(
            [FromBody] SubmissionRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "RAS API: Submitting to regulator - PackId={PackId}, Regulator={Regulator}",
                    request.PackId, request.Regulator);

                var submissionInput = new SubmissionInput
                {
                    PackId = request.PackId,
                    Regulator = request.Regulator
                };
                var result = await _rasService.SubmitToRegulatorAsync(submissionInput, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = $"Submission completed - CaseId: {result.CaseId}",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Submission failed",
                        error = result.Error
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "RAS API: Submission error");
                throw;
            }
        }
        /// <summary>
        /// Process auto-submission for an event
        /// </summary>
        [HttpPost("ras/process-auto/{eventId}")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(SubmissionResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ProcessAutoSubmission(
            string packId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("RAS API: Processing auto-submission - PackId={PackId}", packId);

                var result = await _rasService.SubmitPackAsync(packId, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = result.Message ?? "Auto-submission processed",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Auto-submission processing failed",
                        error = result.Error
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "RAS API: Auto-submission processing error");
                throw;
            }
        }
        /// <summary>
        /// Approve manual submission
        /// </summary>
        [HttpPost("ras/approve")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(SubmissionResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ApproveManualSubmission(
            [FromBody] ManualApprovalRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "RAS API: Approving manual submission - CaseId={CaseId}, Approver={Approver}",
                    request.CaseId, request.Approver);

                var result = await _rasService.ApproveSubmissionAsync(
                    request.CaseId.ToString(), request.Approver, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = "Manual submission approved",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Manual submission approval failed",
                        error = result.Error
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "RAS API: Manual submission approval error");
                throw;
            }
        }
        /// <summary>
        /// Get pending submissions
        /// </summary>
        [HttpGet("ras/pending")]
        [AllowAnonymous]
        [ProducesResponseType(200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetPendingSubmissions(CancellationToken ct = default)
        {
            try
            {
                var result = await _rasService.GetPendingCasesAsync(ct);

                return Ok(new
                {
                    success = true,
                    count = result.Count,
                    data = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "RAS API: Get pending submissions error");
                throw;
            }
        }
        /// <summary>
        /// Get submitted cases
        /// </summary>
        [HttpGet("ras/submitted")]
        [AllowAnonymous]
        [ProducesResponseType(200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetSubmittedCases(
            [FromQuery] string? regulator,
            CancellationToken ct = default)
        {
            try
            {
                var result = string.IsNullOrEmpty(regulator)
                    ? await _rasService.GetPendingCasesAsync(ct)
                    : await _rasService.GetCasesByRegulatorAsync(regulator, ct);

                return Ok(new
                {
                    success = true,
                    count = result.Count,
                    data = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "RAS API: Get submitted cases error");
                throw;
            }
        }
        /// <summary>
        /// Get submission policy summary
        /// </summary>
        [HttpGet("ras/policy-summary")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(SubmissionPolicySummary), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetSubmissionPolicySummary(CancellationToken ct = default)
        {
            try
            {
                var result = await _rasService.GetServiceSummaryAsync(ct);

                return Ok(new
                {
                    success = true,
                    data = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "RAS API: Get policy summary error");
                throw;
            }
        }
        /// <summary>
        /// Process auto-submission queue
        /// </summary>
        [HttpPost("ras/process-queue")]
        [AllowAnonymous]
        [ProducesResponseType(200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ProcessAutoSubmissionQueue(CancellationToken ct = default)
        {
            try
            {
                await _rasService.ProcessAutoSubmissionsAsync(ct);

                return Ok(new
                {
                    success = true,
                    message = "Processed auto-submissions queue"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "RAS API: Process queue error");
                throw;
            }
        }

        #endregion

        #region Sentinel War-Room Dashboard
        /// <summary>
        /// Get war-room dashboard
        /// Live views: Settlement heatmap, ACK vs posting gaps, Active escalations, Evidence pack registry
        /// </summary>
        [HttpGet("dashboard")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(WarRoomDashboard), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetDashboard(CancellationToken ct = default)
        {
            try
            {
                var result = await _dashboardService.GetDashboardAsync(ct);

                return Ok(new
                {
                    success = true,
                    data = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "DASHBOARD API: Get dashboard error");
                throw;
            }
        }
        /// <summary>
        /// Get settlement heatmap
        /// </summary>
        [HttpGet("dashboard/heatmap")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(SettlementHeatmap), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetSettlementHeatmap(CancellationToken ct = default)
        {
            try
            {
                var result = await _dashboardService.GetSettlementHeatmapAsync(ct);

                return Ok(new
                {
                    success = true,
                    data = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "DASHBOARD API: Get heatmap error");
                throw;
            }
        }
        /// <summary>
        /// Get ACK vs posting gaps
        /// </summary>
        [HttpGet("dashboard/ack-gaps")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(AckPostingGapReport), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetAckPostingGaps(CancellationToken ct = default)
        {
            try
            {
                var result = await _dashboardService.GetAckPostingGapsAsync(ct);

                return Ok(new
                {
                    success = true,
                    data = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "DASHBOARD API: Get ACK gaps error");
                throw;
            }
        }
        /// <summary>
        /// Get active escalations view
        /// </summary>
        [HttpGet("dashboard/escalations")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(ActiveEscalationsView), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetActiveEscalationsView(CancellationToken ct = default)
        {
            try
            {
                var result = await _dashboardService.GetActiveEscalationsAsync(ct);

                return Ok(new
                {
                    success = true,
                    data = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "DASHBOARD API: Get escalations error");
                throw;
            }
        }
        /// <summary>
        /// Get evidence pack registry
        /// </summary>
        [HttpGet("dashboard/evidence-packs")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(EvidencePackRegistry), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetEvidencePackRegistry(CancellationToken ct = default)
        {
            try
            {
                var result = await _dashboardService.GetEvidencePackRegistryAsync(ct);

                return Ok(new
                {
                    success = true,
                    data = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "DASHBOARD API: Get evidence packs error");
                throw;
            }
        }
        /// <summary>
        /// Get ledger exposure map
        /// </summary>
        [HttpGet("dashboard/exposure-map")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(LedgerExposureMap), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetLedgerExposureMap(CancellationToken ct = default)
        {
            try
            {
                var result = await _dashboardService.GetLedgerExposureMapAsync(ct);

                return Ok(new
                {
                    success = true,
                    data = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "DASHBOARD API: Get exposure map error");
                throw;
            }
        }
        /// <summary>
        /// Get withdrawal choreography status
        /// </summary>
        [HttpGet("dashboard/withdrawal-status")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(WithdrawalChoreographyStatus), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetWithdrawalChoreographyStatus(CancellationToken ct = default)
        {
            try
            {
                var result = await _dashboardService.GetWithdrawalChoreographyStatusAsync(ct);

                return Ok(new
                {
                    success = true,
                    data = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "DASHBOARD API: Get withdrawal status error");
                throw;
            }
        }
        /// <summary>
        /// Execute control action
        /// Controls: Generate notice, Generate pack, Arm auto-submit
        /// </summary>
        [HttpPost("dashboard/control")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(ControlActionResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ExecuteControlAction(
            [FromBody] ControlActionRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "DASHBOARD API: Executing control action - Action={Action}, EventId={EventId}",
                    request.Action, request.EventId);

                var result = await _dashboardService.ExecuteControlActionAsync(request, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = result.Message,
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = result.Message
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "DASHBOARD API: Control action error");
                throw;
            }
        }

        #endregion

        #region Withdrawal Choreography Engine
        /// <summary>
        /// Create withdrawal plan
        /// Strategies: simultaneous, staggered, low-noise, decoy-then-main
        /// </summary>
        [HttpPost("wce/create-plan")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(WithdrawalPlanResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> CreateWithdrawalPlan(
            [FromBody] WithdrawalPlanRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "WCE API: Creating withdrawal plan - Strategy={Strategy}, Amount={Amount}",
                    request.Strategy, request.TotalAmount);

                var result = await _wceService.CreateWithdrawalPlanAsync(request, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = $"Withdrawal plan created - PlanId: {result.PlanId}",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Withdrawal plan creation failed",
                        error = result.Error
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "WCE API: Create plan error");
                throw;
            }
        }
        /// <summary>
        /// Execute withdrawal plan
        /// </summary>
        [HttpPost("wce/execute/{planId}")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(WithdrawalExecutionResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ExecuteWithdrawalPlan(
            Guid planId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("WCE API: Executing withdrawal plan - PlanId={PlanId}", planId);

                var result = await _wceService.ExecuteWithdrawalPlanAsync(planId, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = $"Withdrawal plan executed - Status: {result.PlanStatus}",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Withdrawal plan execution failed",
                        error = result.Error
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "WCE API: Execute plan error");
                throw;
            }
        }
        /// <summary>
        /// Execute withdrawal step
        /// </summary>
        [HttpPost("wce/execute-step/{stepId}")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(WithdrawalStepResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ExecuteWithdrawalStep(
            Guid stepId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("WCE API: Executing withdrawal step - StepId={StepId}", stepId);

                var result = await _wceService.ExecuteWithdrawalStepAsync(stepId, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = $"Withdrawal step executed - Reference: {result.WithdrawalReference}",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Withdrawal step execution failed",
                        error = result.Error
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "WCE API: Execute step error");
                throw;
            }
        }
        /// <summary>
        /// Adapt to block
        /// </summary>
        [HttpPost("wce/adapt/{planId}")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(WithdrawalPlanResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> AdaptToBlock(
            Guid planId,
            [FromBody] AdaptToBlockRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "WCE API: Adapting to block - PlanId={PlanId}, Reason={Reason}",
                    planId, request.BlockReason);

                var result = await _wceService.AdaptToBlockAsync(planId, request.BlockReason, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = result.Message,
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Adaptation failed",
                        error = result.Error
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "WCE API: Adapt to block error");
                throw;
            }
        }
        /// <summary>
        /// Get withdrawal plans
        /// </summary>
        [HttpGet("wce/plans")]
        [AllowAnonymous]
        [ProducesResponseType(200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetWithdrawalPlans(
            [FromQuery] string? status,
            CancellationToken ct = default)
        {
            try
            {
                var result = await _wceService.GetWithdrawalPlansAsync(status, ct);

                return Ok(new
                {
                    success = true,
                    count = result.Count,
                    data = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "WCE API: Get plans error");
                throw;
            }
        }
        /// <summary>
        /// Generate playbook for a plan
        /// </summary>
        [HttpGet("wce/playbook/{planId}")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(WithdrawalPlaybook), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GeneratePlaybook(
            Guid planId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("WCE API: Generating playbook - PlanId={PlanId}", planId);

                var result = await _wceService.GeneratePlaybookAsync(planId, ct);

                return Ok(new
                {
                    success = true,
                    data = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "WCE API: Generate playbook error");
                throw;
            }
        }
        /// <summary>
        /// Get choreography summary
        /// </summary>
        [HttpGet("wce/summary")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(WithdrawalChoreographySummary), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetChoreographySummary(CancellationToken ct = default)
        {
            try
            {
                var result = await _wceService.GetChoreographySummaryAsync(ct);

                return Ok(new
                {
                    success = true,
                    data = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "WCE API: Get summary error");
                throw;
            }
        }

        #endregion
        /// <summary>
        /// Lick Authenticate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "SettlementAuthority-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("SettlementAuthority", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "SettlementAuthority",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Uv Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/visibility")]
        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "SettlementAuthority",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Gfo Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("gfo/execute")]
<<<<<<< HEAD
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);
        /// <summary>
        /// Cross Integration Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cross-integration/sync")]
<<<<<<< HEAD
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);
        /// <summary>
        /// Orchestrator Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrator/execute")]
<<<<<<< HEAD
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
        /// <summary>
        /// Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        /// <summary>
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics() => Ok(new { service = "SettlementAuthority", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });

}

    #region Request Models

    public class BulkEvidencePackRequest
    {
        public List<Guid>? EventIds { get; set; }
        public string? Regulator { get; set; }
    }

    public class HumanGateAckRequest
    {
        public Guid EscalationId { get; set; }
        public string Actor { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
    }

    public class BulkNoticeRequest
    {
        public List<Guid>? EventIds { get; set; }
    }

    public class ManualApprovalRequest
    {
        public Guid CaseId { get; set; }
        public string Approver { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
    }

    public class AdaptToBlockRequest
    {
        public string BlockReason { get; set; } = string.Empty;
    }
#endregion
}
