using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using Fabric.Data.Services.SettlementAuthority;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/settlement-authority")]
    [AllowAnonymous]
    public class SettlementAuthorityController : ControllerBase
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
            ILogger<SettlementAuthorityController> logger)
        {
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

        #region DPE - Deterministic Posting Engine

        [HttpPost("dpe/process-bank-ack")]
        public async Task<IActionResult> ProcessBankAck([FromBody] BankAckInput request, CancellationToken ct = default)
        {
            try
            {
                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = $"Bank ACK processed - PostingStatus: {result.PostingStatus}",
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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
            }
        }

        /// <summary>
        /// Process MT103 message and trigger deterministic posting
        /// </summary>
        [HttpPost("dpe/process-mt103")]
        public async Task<IActionResult> ProcessMT103([FromBody] MT103Input request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("DPE: Processing MT103 - UETR={UETR}", request.UETR);
                var result = await _dpeService.ProcessMT103Async(request, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "DPE error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpPost("dpe/process-fedwire")]
        public async Task<IActionResult> ProcessFedwire([FromBody] FedwireInput request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("DPE: Processing Fedwire - IMAD={IMAD}", request.IMAD);
                var result = await _dpeService.ProcessFedwireAsync(request, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "DPE error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpPost("dpe/process-sepa")]
        public async Task<IActionResult> ProcessSEPA([FromBody] SEPAInput request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("DPE: Processing SEPA - UETR={UETR}", request.UETR);
                var result = await _dpeService.ProcessSEPAAsync(request, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "DPE error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpPost("dpe/process-target2")]
        public async Task<IActionResult> ProcessTARGET2([FromBody] TARGET2Input request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("DPE: Processing TARGET2 - UETR={UETR}", request.UETR);
                var result = await _dpeService.ProcessTARGET2Async(request, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "DPE error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpPost("dpe/post-internally/{eventId}")]
        public async Task<IActionResult> PostInternally(string eventId, CancellationToken ct = default)
        {
            try
            {
                var result = await _dpeService.PostInternallyAsync(eventId, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "DPE error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpPost("dpe/generate-synthetic-mt910/{eventId}")]
        public async Task<IActionResult> GenerateSyntheticMT910(string eventId, CancellationToken ct = default)
        {
            try
            {
                var result = await _dpeService.GenerateSyntheticMT910Async(eventId, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "DPE error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpPost("dpe/generate-synthetic-camt/{eventId}")]
        public async Task<IActionResult> GenerateSyntheticCAMT(string eventId, CancellationToken ct = default)
        {
            try
            {
                var result = await _dpeService.GenerateSyntheticCamtAsync(eventId, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "DPE error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpPost("dpe/emit-posting-demand/{eventId}")]
        public async Task<IActionResult> EmitPostingDemand(string eventId, CancellationToken ct = default)
        {
            try
            {
                var result = await _dpeService.EmitPostingDemandAsync(eventId, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "DPE error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpPost("dpe/generate-posting-demand/{eventId}")]
        public async Task<IActionResult> GeneratePostingDemand(string eventId, CancellationToken ct = default)
        {
            try
            {
                var result = await _dpeService.GeneratePostingDemandAsync(eventId, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "DPE error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("dpe/pending-events")]
        public async Task<IActionResult> GetPendingEvents(CancellationToken ct = default)
        {
            try
            {
                var result = await _dpeService.GetPendingEventsAsync(ct);
                return Ok(new { success = true, count = result.Count, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "DPE error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("dpe/pending-postings")]
        public async Task<IActionResult> GetPendingPostings(CancellationToken ct = default)
        {
            try
            {
                var result = await _dpeService.GetPendingPostingsAsync(ct);
                return Ok(new { success = true, count = result.Count, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "DPE error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("dpe/summary")]
        public async Task<IActionResult> GetDPESummary(CancellationToken ct = default)
        {
            try
            {
                var result = await _dpeService.GetEngineSummaryAsync(ct);
                return Ok(new { success = true, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "DPE error"); return StatusCode(500, new { error = ex.Message }); }
        }

        #endregion

        #region BLEM - Bank Ledger Exposure Mapper

        [HttpPost("blem/map-exposure")]
        public async Task<IActionResult> MapExposure([FromBody] ExposureInput request, CancellationToken ct = default)
        {
            try
            {
                var result = await _blemService.MapExposureAsync(request, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "BLEM error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpPost("blem/map-ledger-exposure")]
        public async Task<IActionResult> MapLedgerExposure([FromBody] LedgerExposureInput request, CancellationToken ct = default)
        {
            try
            {
                var result = await _blemService.MapLedgerExposureAsync(request, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "BLEM error"); return StatusCode(500, new { error = ex.Message }); }
        }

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
                var result = await _blemService.InferTrapStateAsync(eventId, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "BLEM error"); return StatusCode(500, new { error = ex.Message }); }
        }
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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
            }
        }

        /// <summary>
        /// Generate exposure report for an event
        /// </summary>
        [HttpGet("blem/exposure-report/{eventId}")]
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

                var result = await _blemService.GetExposureReportAsync(eventId, ct);

                return Ok(new
                {
                    success = true,
                    data = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "BLEM API: Exposure report generation error");
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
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
                var result = await _blemService.GenerateExposureReportAsync(eventId, ct);
                return Ok(new { success = true, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "BLEM error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpPost("blem/analyze-contradiction/{eventId}")]
        public async Task<IActionResult> AnalyzeNarrativeContradiction(string eventId, CancellationToken ct = default)
        {
            try
            {
                var result = await _blemService.AnalyzeNarrativeContradictionAsync(eventId, ct);
                return Ok(new { success = true, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "BLEM error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("blem/active-exposures")]
        public async Task<IActionResult> GetActiveExposures(CancellationToken ct = default)
        {
            try
            {
                var result = await _blemService.GetActiveExposuresAsync(ct);
                return Ok(new { success = true, count = result.Count, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "BLEM error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("blem/exposures-by-bank/{bankName}")]
        public async Task<IActionResult> GetExposuresByBank(string bankName, CancellationToken ct = default)
        {
            try
            {
                var result = await _blemService.GetExposuresByBankAsync(bankName, ct);
                return Ok(new { success = true, count = result.Count, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "BLEM error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("blem/summary")]
        public async Task<IActionResult> GetBLEMSummary(CancellationToken ct = default)
        {
            try
            {
                var result = await _blemService.GetMapperSummaryAsync(ct);
                return Ok(new { success = true, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "BLEM error"); return StatusCode(500, new { error = ex.Message }); }
        }

        #endregion

        #region REPG - Regulator Evidence Pack Generator

        [HttpPost("repg/generate-pack")]
        public async Task<IActionResult> GenerateEvidencePack([FromBody] EvidencePackInput request, CancellationToken ct = default)
        {
            try
            {
                var result = await _repgService.GeneratePackAsync(request, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "REPG error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpPost("repg/generate-pack-request")]
        public async Task<IActionResult> GenerateEvidencePackRequest([FromBody] EvidencePackRequest request, CancellationToken ct = default)
        {
            try
            {
                var result = await _repgService.GenerateEvidencePackAsync(request, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "REPG error"); return StatusCode(500, new { error = ex.Message }); }
        }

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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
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

                var result = await _repgService.GeneratePackForRegulatorAsync(eventId, regulator, ct);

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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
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

                var result = await _repgService.GenerateBulkEvidencePackAsync(
                    request.EventIds?.Select(g => g.ToString()).ToList() ?? new List<string>(), request.Regulator ?? "SARB", ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = $"Bulk evidence pack generated - PackId: {result.PackId}",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Bulk evidence pack generation failed",
                        error = result.Error
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "R-EPG API: Bulk evidence pack generation error");
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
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
            CancellationToken ct = default)
        {
            try
            {
                var result = await _repgService.GetEvidencePacksAsync(regulator, ct);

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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
            }
            catch (Exception ex) { _logger.LogError(ex, "REPG error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("repg/packs/by-event/{eventId}")]
        public async Task<IActionResult> GetPacksByEvent(string eventId, CancellationToken ct = default)
        {
            try
            {
                var result = await _repgService.GetPacksByEventAsync(eventId, ct);
                return Ok(new { success = true, count = result.Count, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "REPG error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("repg/packs/by-regulator/{regulator}")]
        public async Task<IActionResult> GetPacksByRegulator(string regulator, CancellationToken ct = default)
        {
            try
            {
                var result = await _repgService.GetPacksByRegulatorAsync(regulator, ct);
                return Ok(new { success = true, count = result.Count, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "REPG error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("repg/summary")]
        public async Task<IActionResult> GetREPGSummary(CancellationToken ct = default)
        {
            try
            {
                var result = await _repgService.GetGeneratorSummaryAsync(ct);
                return Ok(new { success = true, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "REPG error"); return StatusCode(500, new { error = ex.Message }); }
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
                    "ESCALATION API: Triggering escalation - EventId={EventId}, Trigger={Trigger}",
                    request.EventId, request.Trigger);

                var result = await _escalationService.TriggerEscalationAsync(request.EventId ?? "", request.Trigger ?? "", ct);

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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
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

                var input = new EscalationTriggerInput { EventId = eventId };
                var result = await _escalationService.ProcessEventForEscalationAsync(input, ct);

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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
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

        [HttpPost("sentinel/advance-escalation-tier/{escalationId}")]
        public async Task<IActionResult> AdvanceEscalationTier(string escalationId, CancellationToken ct = default)
        {
            try
            {
                var result = await _escalationService.AdvanceEscalationTierAsync(escalationId, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "Sentinel error"); return StatusCode(500, new { error = ex.Message }); }
        }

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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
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

                var result = await _escalationService.AcknowledgeHumanGateAsync(
                    request.EscalationId.ToString(), request.Actor ?? "", ct);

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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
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
            [FromQuery] string? bankName,
            CancellationToken ct = default)
        {
            try
            {
                var result = await _escalationService.GetActiveEscalationsAsync(ct);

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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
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
                var result = await _escalationService.AcknowledgeHumanGateAsync(escalationId, approver, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "Sentinel error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("sentinel/active-escalations")]
        public async Task<IActionResult> GetActiveEscalations(CancellationToken ct = default)
        {
            try
            {
                var result = await _escalationService.GetActiveEscalationsAsync(ct);
                return Ok(new { success = true, count = result.Count, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "Sentinel error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("sentinel/escalations/by-event/{eventId}")]
        public async Task<IActionResult> GetEscalationsByEvent(string eventId, CancellationToken ct = default)
        {
            try
            {
                var result = await _escalationService.GetEscalationsByEventAsync(eventId, ct);
                return Ok(new { success = true, count = result.Count, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "Sentinel error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpPost("sentinel/process-sla-breaches")]
        public async Task<IActionResult> ProcessSlaBreaches(CancellationToken ct = default)
        {
            try
            {
                await _escalationService.ProcessSlaBreachesAsync(ct);
                return Ok(new { success = true, message = "SLA breaches processed" });
            }
            catch (Exception ex) { _logger.LogError(ex, "Sentinel error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpPost("sentinel/process-pending")]
        public async Task<IActionResult> ProcessPendingEscalations(CancellationToken ct = default)
        {
            try
            {
                await _escalationService.ProcessPendingEscalationsAsync(ct);
                return Ok(new { success = true, message = "Pending escalations processed" });
            }
            catch (Exception ex) { _logger.LogError(ex, "Sentinel error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("sentinel/summary")]
        public async Task<IActionResult> GetSentinelSummary(CancellationToken ct = default)
        {
            try
            {
                var result = await _escalationService.GetSentinelSummaryAsync(ct);
                return Ok(new { success = true, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "Sentinel error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("sentinel/escalation-summary")]
        public async Task<IActionResult> GetEscalationSummary(CancellationToken ct = default)
        {
            try
            {
                var result = await _escalationService.GetEscalationSummaryAsync(ct);
                return Ok(new { success = true, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "Sentinel error"); return StatusCode(500, new { error = ex.Message }); }
        }

        #endregion

        #region USA - Universal Settlement Assertion

        [HttpPost("usa/generate-assertion")]
        public async Task<IActionResult> GenerateSettlementAssertion([FromBody] SettlementAssertionRequest request, CancellationToken ct = default)
        {
            try
            {
                var result = await _usaService.GenerateSettlementAssertionAsync(request, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "USA error"); return StatusCode(500, new { error = ex.Message }); }
        }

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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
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
            string eventId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("USA API: Generating withdrawal-ready confirmation - EventId={EventId}", eventId);

                var result = await _usaService.GenerateWithdrawalReadyConfirmationAsync(eventId, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "USA error"); return StatusCode(500, new { error = ex.Message }); }
        }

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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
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
            string eventId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("USA API: Generating treasury booking instruction - EventId={EventId}", eventId);

                var result = await _usaService.GenerateTreasuryBookingInstructionAsync(eventId, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "USA error"); return StatusCode(500, new { error = ex.Message }); }
        }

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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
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
            string eventId,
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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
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
                var result = await _usaService.GetAssertionsByEventAsync(eventId, ct);
                return Ok(new { success = true, count = result.Count, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "USA error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("usa/summary")]
        public async Task<IActionResult> GetUSASummary(CancellationToken ct = default)
        {
            try
            {
                var result = await _usaService.GetAssertionSummaryAsync(ct);
                return Ok(new { success = true, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "USA error"); return StatusCode(500, new { error = ex.Message }); }
        }

        #endregion

        #region FRNE - Force Release Notice Engine

        [HttpPost("frne/generate-notice")]
        public async Task<IActionResult> GenerateNotice([FromBody] ForceReleaseInput request, CancellationToken ct = default)
        {
            try
            {
                var result = await _frnService.GenerateNoticeAsync(request, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "FRNE error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpPost("frne/generate-notice-request")]
        public async Task<IActionResult> GenerateForceReleaseNotice([FromBody] ForceReleaseNoticeRequest request, CancellationToken ct = default)
        {
            try
            {
                var result = await _frnService.GenerateForceReleaseNoticeAsync(request, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "FRNE error"); return StatusCode(500, new { error = ex.Message }); }
        }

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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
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
            string eventId,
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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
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

                var results = await _frnService.GenerateBulkNoticesAsync(request.EventIds?.Select(g => g.ToString()).ToList() ?? new List<string>(), ct);

                return Ok(new
                {
                    success = true,
                    message = results.Success ? "Bulk notices generated" : "Bulk notice generation failed",
                    data = results
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "FRN API: Bulk notice generation error");
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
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
            catch (Exception ex) { _logger.LogError(ex, "FRNE error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpPost("frne/generate-bulk-notices")]
        public async Task<IActionResult> GenerateBulkNotices([FromBody] List<string> eventIds, CancellationToken ct = default)
        {
            try
            {
                var result = await _frnService.GenerateBulkNoticesAsync(eventIds, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "FRNE error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpPost("frne/mark-delivered/{noticeId}")]
        public async Task<IActionResult> MarkNoticeDelivered(string noticeId, CancellationToken ct = default)
        {
            try
            {
                var result = await _frnService.MarkNoticeDeliveredAsync(noticeId, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "FRNE error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("frne/notices/by-event/{eventId}")]
        public async Task<IActionResult> GetNoticesByEvent(string eventId, CancellationToken ct = default)
        {
            try
            {
                var result = await _frnService.GetNoticesByEventAsync(eventId, ct);
                return Ok(new { success = true, count = result.Count, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "FRNE error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("frne/notices/by-bank/{bankName}")]
        public async Task<IActionResult> GetNoticesByBank(string bankName, CancellationToken ct = default)
        {
            try
            {
                var result = await _frnService.GetNoticesByBankAsync(bankName, ct);
                return Ok(new { success = true, count = result.Count, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "FRNE error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("frne/pending-notices")]
        public async Task<IActionResult> GetPendingNotices(CancellationToken ct = default)
        {
            try
            {
                var result = await _frnService.GetPendingNoticesAsync(ct);
                return Ok(new { success = true, count = result.Count, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "FRNE error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("frne/summary")]
        public async Task<IActionResult> GetFRNESummary(CancellationToken ct = default)
        {
            try
            {
                var result = await _frnService.GetEngineSummaryAsync(ct);
                return Ok(new { success = true, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "FRNE error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("frne/notice-summary")]
        public async Task<IActionResult> GetNoticeSummary(CancellationToken ct = default)
        {
            try
            {
                var result = await _frnService.GetNoticeSummaryAsync(ct);
                return Ok(new { success = true, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "FRNE error"); return StatusCode(500, new { error = ex.Message }); }
        }

        #endregion

        #region RAS - Regulator Auto-Submission

        [HttpPost("ras/submit")]
        public async Task<IActionResult> SubmitToRegulator([FromBody] SubmissionInput request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "RAS API: Submitting to regulator - PackId={PackId}, Regulator={Regulator}",
                    request.PackId, request.Regulator);

                var input = new SubmissionInput { PackId = request.PackId, Regulator = request.Regulator };
                var result = await _rasService.SubmitToRegulatorAsync(input, ct);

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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
            }
        }

        /// <summary>
        /// Process auto-submission for a pack
        /// </summary>
        [HttpPost("ras/process-auto")]
        [AllowAnonymous]
        [ProducesResponseType(200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ProcessAutoSubmission(
            [FromBody] SubmissionRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("RAS API: Processing auto-submission - PackId={PackId}", request.PackId);

                await _rasService.ProcessAutoSubmissionAsync(request, ct);

                return Ok(new
                {
                    success = true,
                    message = "Auto-submission processed"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "RAS API: Auto-submission processing error");
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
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

                var result = await _rasService.ApproveManualSubmissionAsync(
                    request.CaseId.ToString(), request.Approver ?? "", ct);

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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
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
                var result = await _rasService.SubmitPackAsync(packId, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "RAS error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpPost("ras/approve/{caseId}")]
        public async Task<IActionResult> ApproveSubmission(string caseId, [FromQuery] string approver, CancellationToken ct = default)
        {
            try
            {
                var result = await _rasService.ApproveSubmissionAsync(caseId, approver, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "RAS error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpPost("ras/approve-manual/{caseId}")]
        public async Task<IActionResult> ApproveManualSubmission(string caseId, [FromQuery] string approver, CancellationToken ct = default)
        {
            try
            {
                var result = await _rasService.ApproveManualSubmissionAsync(caseId, approver, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "RAS error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("ras/pending-cases")]
        public async Task<IActionResult> GetPendingCases(CancellationToken ct = default)
        {
            try
            {
                var result = await _rasService.GetPendingCasesAsync(ct);
                return Ok(new { success = true, count = result.Count, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "RAS error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("ras/pending-submissions")]
        public async Task<IActionResult> GetPendingSubmissions(CancellationToken ct = default)
        {
            try
            {
                var result = await _rasService.GetPendingSubmissionsAsync(ct);
                return Ok(new { success = true, count = result.Count, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "RAS error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("ras/submitted-cases")]
        public async Task<IActionResult> GetSubmittedCases(CancellationToken ct = default)
        {
            try
            {
                var result = await _rasService.GetSubmittedCasesAsync(ct);
                return Ok(new { success = true, count = result.Count, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "RAS error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("ras/cases/by-regulator/{regulator}")]
        public async Task<IActionResult> GetCasesByRegulator(string regulator, CancellationToken ct = default)
        {
            try
            {
                var result = await _rasService.GetCasesByRegulatorAsync(regulator, ct);
                return Ok(new { success = true, count = result.Count, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "RAS error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpPost("ras/process-auto-submissions")]
        public async Task<IActionResult> ProcessAutoSubmissions(CancellationToken ct = default)
        {
            try
            {
                await _rasService.ProcessAutoSubmissionsAsync(ct);
                return Ok(new { success = true, message = "Auto-submissions processed" });
            }
            catch (Exception ex) { _logger.LogError(ex, "RAS error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpPost("ras/process-auto-submission-queue")]
        public async Task<IActionResult> ProcessAutoSubmissionQueue(CancellationToken ct = default)
        {
            try
            {
                await _rasService.ProcessAutoSubmissionQueueAsync(ct);
                return Ok(new { success = true, message = "Auto-submission queue processed" });
            }
            catch (Exception ex) { _logger.LogError(ex, "RAS error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("ras/summary")]
        public async Task<IActionResult> GetRASSummary(CancellationToken ct = default)
        {
            try
            {
                var result = await _rasService.GetServiceSummaryAsync(ct);
                return Ok(new { success = true, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "RAS error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("ras/policy-summary")]
        public async Task<IActionResult> GetSubmissionPolicySummary(CancellationToken ct = default)
        {
            try
            {
                var result = await _rasService.GetSubmissionPolicySummaryAsync(ct);
                return Ok(new { success = true, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "RAS error"); return StatusCode(500, new { error = ex.Message }); }
        }

        #endregion

        #region Dashboard - Sentinel War Room

        [HttpGet("dashboard")]
        public async Task<IActionResult> GetDashboard(CancellationToken ct = default)
        {
            try
            {
                var result = await _dashboardService.GetDashboardAsync(ct);
                return Ok(new { success = true, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "Dashboard error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("dashboard/heatmap")]
        public async Task<IActionResult> GetSettlementHeatmap(CancellationToken ct = default)
        {
            try
            {
                var result = await _dashboardService.GetSettlementHeatmapAsync(ct);
                return Ok(new { success = true, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "Dashboard error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("dashboard/ack-posting-gaps")]
        public async Task<IActionResult> GetAckPostingGaps(CancellationToken ct = default)
        {
            try
            {
                var result = await _dashboardService.GetAckPostingGapsAsync(ct);
                return Ok(new { success = true, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "Dashboard error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("dashboard/active-escalations")]
        public async Task<IActionResult> GetActiveEscalationsView(CancellationToken ct = default)
        {
            try
            {
                var result = await _dashboardService.GetActiveEscalationsAsync(ct);
                return Ok(new { success = true, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "Dashboard error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("dashboard/evidence-pack-registry")]
        public async Task<IActionResult> GetEvidencePackRegistry(CancellationToken ct = default)
        {
            try
            {
                var result = await _dashboardService.GetEvidencePackRegistryAsync(ct);
                return Ok(new { success = true, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "Dashboard error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("dashboard/ledger-exposure-map")]
        public async Task<IActionResult> GetLedgerExposureMap(CancellationToken ct = default)
        {
            try
            {
                var result = await _dashboardService.GetLedgerExposureMapAsync(ct);
                return Ok(new { success = true, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "Dashboard error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("dashboard/withdrawal-choreography")]
        public async Task<IActionResult> GetWithdrawalChoreographyStatus(CancellationToken ct = default)
        {
            try
            {
                var result = await _dashboardService.GetWithdrawalChoreographyStatusAsync(ct);
                return Ok(new { success = true, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "Dashboard error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpPost("dashboard/control-action")]
        public async Task<IActionResult> ExecuteControlAction([FromBody] ControlActionRequest request, CancellationToken ct = default)
        {
            try
            {
                var result = await _dashboardService.ExecuteControlActionAsync(request, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, message = result.Message });
            }
            catch (Exception ex) { _logger.LogError(ex, "Dashboard error"); return StatusCode(500, new { error = ex.Message }); }
        }

        #endregion

        #region WCE - Withdrawal Choreography Engine

        [HttpPost("wce/create-plan")]
        public async Task<IActionResult> CreateWithdrawalPlan([FromBody] WithdrawalPlanRequest request, CancellationToken ct = default)
        {
            try
            {
                var result = await _wceService.CreateWithdrawalPlanAsync(request, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "WCE error"); return StatusCode(500, new { error = ex.Message }); }
        }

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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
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
            string planId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("WCE API: Executing withdrawal plan - PlanId={PlanId}", planId);

                var result = await _wceService.ExecuteWithdrawalPlanAsync(planId, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "WCE error"); return StatusCode(500, new { error = ex.Message }); }
        }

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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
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
            string stepId,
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
                        message = $"Withdrawal step executed - StepId: {result.StepId}",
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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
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
            string planId,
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
                        message = $"Adapted to block - Status: {result.PlanStatus}",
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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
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
            string planId,
            CancellationToken ct = default)
        {
            try
            {
                var result = await _wceService.ExecuteWithdrawalStepAsync(planId.ToString(), ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "WCE error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpPost("wce/adapt-to-block/{planId}")]
        public async Task<IActionResult> AdaptToBlock(string planId, [FromQuery] string blockReason, CancellationToken ct = default)
        {
            try
            {
                var result = await _wceService.AdaptToBlockAsync(planId, blockReason, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "WCE error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("wce/active-plans")]
        public async Task<IActionResult> GetActivePlans(CancellationToken ct = default)
        {
            try
            {
                var result = await _wceService.GetWithdrawalPlansAsync(null, ct);
                return Ok(new { success = true, count = result.Count, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "WCE error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("wce/playbook/{planId}")]
        public async Task<IActionResult> GeneratePlaybook(string planId, CancellationToken ct = default)
        {
            try
            {
                var result = await _wceService.GeneratePlaybookAsync(planId, ct);
                return Ok(new { success = true, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "WCE error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("wce/summary")]
        public async Task<IActionResult> GetWCESummary(CancellationToken ct = default)
        {
            try
            {
                var result = await _wceService.GetChoreographySummaryAsync(ct);
                return Ok(new { success = true, data = result });
            }
            catch (Exception ex) { _logger.LogError(ex, "WCE error"); return StatusCode(500, new { error = ex.Message }); }
        }

        #endregion
    }
}
