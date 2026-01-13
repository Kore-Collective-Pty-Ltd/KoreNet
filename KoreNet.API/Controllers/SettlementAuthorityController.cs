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
                _logger.LogInformation("DPE: Processing bank ACK - UETR={UETR}", request.UETR);
                var result = await _dpeService.ProcessBankAckAsync(request, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "DPE error"); return StatusCode(500, new { error = ex.Message }); }
        }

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
        public async Task<IActionResult> InferTrapState(string eventId, CancellationToken ct = default)
        {
            try
            {
                var result = await _blemService.InferTrapStateAsync(eventId, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "BLEM error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("blem/exposure-report/{eventId}")]
        public async Task<IActionResult> GenerateExposureReport(string eventId, CancellationToken ct = default)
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

        [HttpPost("repg/generate-pack/{eventId}/{regulator}")]
        public async Task<IActionResult> GeneratePackForEvent(string eventId, string regulator, CancellationToken ct = default)
        {
            try
            {
                var result = await _repgService.GeneratePackForEventAsync(eventId, regulator, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "REPG error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpPost("repg/generate-bulk-pack")]
        public async Task<IActionResult> GenerateBulkEvidencePack([FromBody] List<string> eventIds, [FromQuery] string regulator, CancellationToken ct = default)
        {
            try
            {
                var result = await _repgService.GenerateBulkEvidencePackAsync(eventIds, regulator, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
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

        #region Sentinel - Auto-Escalation

        [HttpPost("sentinel/create-escalation")]
        public async Task<IActionResult> CreateEscalation([FromBody] EscalationInput request, CancellationToken ct = default)
        {
            try
            {
                var result = await _escalationService.CreateEscalationAsync(request, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "Sentinel error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpPost("sentinel/trigger/{eventId}/{trigger}")]
        public async Task<IActionResult> TriggerEscalation(string eventId, string trigger, CancellationToken ct = default)
        {
            try
            {
                var result = await _escalationService.TriggerEscalationAsync(eventId, trigger, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "Sentinel error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpPost("sentinel/process-event")]
        public async Task<IActionResult> ProcessEventForEscalation([FromBody] EscalationTriggerInput request, CancellationToken ct = default)
        {
            try
            {
                var result = await _escalationService.ProcessEventForEscalationAsync(request, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "Sentinel error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpPost("sentinel/advance-tier/{escalationId}")]
        public async Task<IActionResult> AdvanceTier(string escalationId, CancellationToken ct = default)
        {
            try
            {
                var result = await _escalationService.AdvanceTierAsync(escalationId, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "Sentinel error"); return StatusCode(500, new { error = ex.Message }); }
        }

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

        [HttpPost("sentinel/acknowledge-human-gate/{escalationId}")]
        public async Task<IActionResult> AcknowledgeHumanGate(string escalationId, [FromQuery] string approver, CancellationToken ct = default)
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

        [HttpPost("usa/generate-withdrawal-confirmation/{eventId}")]
        public async Task<IActionResult> GenerateWithdrawalReadyConfirmation(string eventId, CancellationToken ct = default)
        {
            try
            {
                var result = await _usaService.GenerateWithdrawalReadyConfirmationAsync(eventId, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "USA error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpPost("usa/generate-treasury-booking/{eventId}")]
        public async Task<IActionResult> GenerateTreasuryBookingInstruction(string eventId, CancellationToken ct = default)
        {
            try
            {
                var result = await _usaService.GenerateTreasuryBookingInstructionAsync(eventId, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "USA error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpGet("usa/assertions/by-event/{eventId}")]
        public async Task<IActionResult> GetAssertionsByEvent(string eventId, CancellationToken ct = default)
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

        [HttpPost("frne/generate-notice/{eventId}/{bankName}")]
        public async Task<IActionResult> GenerateNoticeForEvent(string eventId, string bankName, CancellationToken ct = default)
        {
            try
            {
                var result = await _frnService.GenerateNoticeForEventAsync(eventId, bankName, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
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
                var result = await _rasService.SubmitToRegulatorAsync(request, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "RAS error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpPost("ras/submit-pack/{packId}")]
        public async Task<IActionResult> SubmitPack(string packId, CancellationToken ct = default)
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

        [HttpPost("wce/execute-plan/{planId}")]
        public async Task<IActionResult> ExecuteWithdrawalPlan(string planId, CancellationToken ct = default)
        {
            try
            {
                var result = await _wceService.ExecuteWithdrawalPlanAsync(planId, ct);
                return result.Success ? Ok(new { success = true, data = result }) : BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex) { _logger.LogError(ex, "WCE error"); return StatusCode(500, new { error = ex.Message }); }
        }

        [HttpPost("wce/execute-step/{planId}/{stepNumber}")]
        public async Task<IActionResult> ExecuteWithdrawalStep(string planId, int stepNumber, CancellationToken ct = default)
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
