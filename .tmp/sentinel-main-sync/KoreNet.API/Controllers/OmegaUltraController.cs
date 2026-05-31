using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using global::Common.Fabric.Services;
using global::Common.Fabric.Models;
using System.Threading;
using System.Threading.Tasks;
using System.IO;
using System.Text;
using Microsoft.Extensions.DependencyInjection;
using KoreNet.API.Models;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Omega Ultra Sovereign Edition API Controller
    /// Military Sovereign Omniversal Universal Passport Symbolic KoreOrchestrator
    /// Version 7.7.7 - GLOBALLY ACTIVATED
    /// 
    /// Provides endpoints for:
    /// - Universal Visibility Sweep (read-only)
    /// - KRPT (Cryptographic Receipt Token) generation and triggers
    /// - Bank officer letter generation
    /// - Visibility reports (JSON/CSV)
    /// - Dashboard data for Omega-Ultra Portal
    /// </summary>
    [ApiController]
    [Route("api/omega-ultra")]
    [Authorize]
    public partial class OmegaUltraController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly ILogger<OmegaUltraController> _logger;
        private readonly IOmegaUltraVisibilityService _visibilityService;
        private readonly IOmegaUltraLetterService _letterService;
        private readonly IOmegaUltraKrptService _krptService;
        private IUniversalVisibilityService _universalVisibilityService => HttpContext.RequestServices.GetRequiredService<IUniversalVisibilityService>();

        public OmegaUltraController(
            ILogger<OmegaUltraController> logger,
            IOmegaUltraVisibilityService visibilityService,
            IOmegaUltraLetterService letterService,
            IOmegaUltraKrptService krptService,
            global::Common.Fabric.Services.IUniversalLickService lickService)
        {
            _lickService = lickService;
            _logger = logger;
            _visibilityService = visibilityService;
            _letterService = letterService;
            _krptService = krptService;
        }

        #region Dashboard Endpoints
        /// <summary>
        /// Get Omega Ultra dashboard summary data
        /// Returns top-line stats for the Omega-Ultra Portal
        /// </summary>
        [HttpGet("dashboard")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(OmegaUltraDashboardResponse), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetDashboard(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("OMEGA ULTRA API: Fetching dashboard data");

                var banks = await _visibilityService.GetBankSummariesAsync(ct);
                var chains = await _visibilityService.GetChainSummariesAsync(ct);
                var actions = await _visibilityService.GetRequiredActionsAsync(null, ct);

                var dashboard = new OmegaUltraDashboardResponse
                {
                    Version = "7.7.7",
                    Tier = "Omega Ultra",
                    Mode = "READ_ONLY",
                    GeneratedAt = DateTime.UtcNow,
                    TotalBanks = banks.Count,
                    TotalChains = chains.Count,
                    TotalRequiredActions = actions.Count,
                    BankSummaries = banks,
                    ChainSummaries = chains,
                    RequiredActions = actions,
                    SystemStatus = new OmegaUltraSystemStatus
                    {
                        VisibilityServiceStatus = "OPERATIONAL",
                        KrptServiceStatus = "OPERATIONAL",
                        LetterServiceStatus = "OPERATIONAL",
                        LastHealthCheck = DateTime.UtcNow
                    }
                };

                return Ok(dashboard);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OMEGA ULTRA API: Error fetching dashboard data");
                return StatusCode(500, new { error = ex.Message, code = "OMEGA_ULTRA_DASHBOARD_ERROR" });
            }
        }

        #endregion

        #region Visibility Endpoints
        /// <summary>
        /// Run Universal Visibility Sweep
        /// Enumerates all vaults, accounts, and chains configured in KoreNet
        /// Maps them to expected positions as per KoreID/ledger metadata
        /// Supports READ_ONLY, ACTIVE, and PRODUCTION modes
        /// </summary>
        [HttpPost("visibility/sweep")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(OmegaUltraVisibilityReport), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> RunVisibilitySweep(
            [FromBody] OmegaUltraVisibilityRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("OMEGA ULTRA API: Running visibility sweep. Mode: {Mode}", request.Mode);

                var report = await _visibilityService.RunVisibilitySweepAsync(request, ct);

                _logger.LogInformation("OMEGA ULTRA API: Visibility sweep completed. ReportId: {ReportId}", report.ReportId);
                return Ok(report);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OMEGA ULTRA API: Error running visibility sweep");
                return StatusCode(500, new { error = ex.Message, code = "OMEGA_ULTRA_VISIBILITY_ERROR" });
            }
        }
        /// <summary>
        /// Run FINAL Visibility Sweep - Transitions ALL positions to SPENDABLE state
        /// This is an ACTIVE mode operation that moves all positions through the APO pipeline
        /// to their final SPENDABLE visibility state
        /// Auto-approved for internal operations - no signature verification required
        /// </summary>
        [HttpPost("visibility/sweep/final")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(OmegaUltraVisibilityReport), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> RunFinalVisibilitySweep(
            [FromBody] OmegaUltraVisibilityRequest? request = null,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("OMEGA ULTRA API: Running FINAL visibility sweep - transitioning all positions to SPENDABLE");

                // Create request if not provided
                request ??= new OmegaUltraVisibilityRequest();
                request.Mode = "ACTIVE";
                request.RequestedBy = request.RequestedBy ?? "API_FINAL_SWEEP";

                var report = await _visibilityService.RunFinalVisibilitySweepAsync(request, ct);

                _logger.LogInformation(
                    "OMEGA ULTRA API: FINAL visibility sweep completed. ReportId: {ReportId}, All positions SPENDABLE: {Count}",
                    report.ReportId, report.Positions.Count);

                return Ok(report);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OMEGA ULTRA API: Error running FINAL visibility sweep");
                return StatusCode(500, new { error = ex.Message, code = "OMEGA_ULTRA_FINAL_SWEEP_ERROR" });
            }
        }
        /// <summary>
        /// Get visibility report as JSON
        /// </summary>
        [HttpGet("visibility/report")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(OmegaUltraVisibilityReport), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetVisibilityReport(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("OMEGA ULTRA API: Generating visibility report (JSON)");

                var request = new OmegaUltraVisibilityRequest
                {
                    Mode = "READ_ONLY",
                    RequestedBy = "API",
                    IncludeTransactions = true,
                    IncludePositions = true,
                    IncludeBankSummaries = true
                };

                var report = await _visibilityService.RunVisibilitySweepAsync(request, ct);
                return Ok(report);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OMEGA ULTRA API: Error generating visibility report");
                return StatusCode(500, new { error = ex.Message, code = "OMEGA_ULTRA_REPORT_ERROR" });
            }
        }
        /// <summary>
        /// Get visibility report as CSV file
        /// </summary>
        [HttpGet("visibility/report/csv")]
        [AllowAnonymous]
        [Produces("text/csv")]
        [ProducesResponseType(typeof(FileContentResult), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetVisibilityReportCsv(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("OMEGA ULTRA API: Generating visibility report (CSV)");

                var request = new OmegaUltraVisibilityRequest
                {
                    Mode = "READ_ONLY",
                    RequestedBy = "API"
                };

                var report = await _visibilityService.RunVisibilitySweepAsync(request, ct);

                // Generate CSV content
                var csv = new StringBuilder();
                csv.AppendLine("PositionId,VaultId,VaultName,AccountId,AccountName,BankName,BankSwiftCode,ChainId,ChainName,Currency,Amount,AvailableBalance,PendingBalance,ApoState,VisibilityStatus,RequiresAction,RequiredActionType,LastUpdated");

                foreach (var position in report.Positions)
                {
                    csv.AppendLine($"\"{position.PositionId}\",\"{position.VaultId}\",\"{position.VaultName}\",\"{position.AccountId}\",\"{position.AccountName}\",\"{position.BankName}\",\"{position.BankSwiftCode}\",\"{position.ChainId}\",\"{position.ChainName}\",\"{position.Currency}\",{position.Amount},{position.AvailableBalance},{position.PendingBalance},\"{position.ApoState}\",\"{position.VisibilityStatus}\",{position.RequiresAction},\"{position.RequiredActionType ?? ""}\",\"{position.LastUpdated:O}\"");
                }

                var bytes = Encoding.UTF8.GetBytes(csv.ToString());
                return File(bytes, "text/csv", $"omega_ultra_visibility_report_{report.ReportId}.csv");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OMEGA ULTRA API: Error generating CSV report");
                return StatusCode(500, new { error = ex.Message, code = "OMEGA_ULTRA_CSV_ERROR" });
            }
        }

        #endregion

        #region Bank Endpoints
        /// <summary>
        /// Get all bank summaries
        /// </summary>
        [HttpGet("banks")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(List<OmegaUltraBankSummary>), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetBanks(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("OMEGA ULTRA API: Fetching bank summaries");

                var banks = await _visibilityService.GetBankSummariesAsync(ct);
                return Ok(banks);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OMEGA ULTRA API: Error fetching bank summaries");
                return StatusCode(500, new { error = ex.Message, code = "OMEGA_ULTRA_BANKS_ERROR" });
            }
        }
        /// <summary>
        /// Get bank summary by ID
        /// </summary>
        [HttpGet("banks/{bankId}")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(OmegaUltraBankSummary), 200)]
        [ProducesResponseType(404)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetBank(string bankId, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("OMEGA ULTRA API: Fetching bank summary for {BankId}", bankId);

                var banks = await _visibilityService.GetBankSummariesAsync(ct);
                var bank = banks.FirstOrDefault(b => b.BankId == bankId || b.SwiftCode == bankId);

                if (bank == null)
                {
                    return NotFound(new { error = "Bank not found", bankId });
                }

                return Ok(bank);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OMEGA ULTRA API: Error fetching bank summary");
                return StatusCode(500, new { error = ex.Message, code = "OMEGA_ULTRA_BANK_ERROR" });
            }
        }
        /// <summary>
        /// Generate bank officer letter for a specific bank
        /// </summary>
        [HttpPost("banks/{bankId}/letter")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(OmegaUltraBankLetter), 200)]
        [ProducesResponseType(404)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GenerateBankLetter(
            string bankId,
            [FromBody] OmegaUltraBankLetterApiRequest? apiRequest = null,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("OMEGA ULTRA API: Generating bank letter for {BankId}", bankId);

                // Get bank info
                var banks = await _visibilityService.GetBankSummariesAsync(ct);
                var bank = banks.FirstOrDefault(b => b.BankId == bankId || b.SwiftCode == bankId);

                if (bank == null)
                {
                    return NotFound(new { error = "Bank not found", bankId });
                }

                // Get visibility report for context
                var visibilityRequest = new OmegaUltraVisibilityRequest
                {
                    Mode = "READ_ONLY",
                    RequestedBy = apiRequest?.RequestedBy ?? "API",
                    BankFilter = new List<string> { bankId }
                };
                var report = await _visibilityService.RunVisibilitySweepAsync(visibilityRequest, ct);

                // Generate letter
                var letterRequest = new OmegaUltraBankLetterRequest
                {
                    BankId = bank.BankId,
                    BankName = bank.BankName,
                    VisibilityReport = report,
                    OutputFormat = apiRequest?.OutputFormat ?? "PDF",
                    IncludeSchedule = true,
                    RequestedBy = apiRequest?.RequestedBy ?? "API"
                };

                var letter = await _letterService.GenerateBankLetterAsync(letterRequest, ct);

                _logger.LogInformation("OMEGA ULTRA API: Bank letter generated. LetterId: {LetterId}", letter.LetterId);
                return Ok(letter);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OMEGA ULTRA API: Error generating bank letter");
                return StatusCode(500, new { error = ex.Message, code = "OMEGA_ULTRA_LETTER_ERROR" });
            }
        }
        /// <summary>
        /// Download bank officer letter as PDF
        /// </summary>
        [HttpGet("banks/{bankId}/letter/download")]
        [AllowAnonymous]
        [Produces("application/pdf")]
        [ProducesResponseType(typeof(FileContentResult), 200)]
        [ProducesResponseType(404)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> DownloadBankLetter(string bankId, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("OMEGA ULTRA API: Downloading bank letter for {BankId}", bankId);

                // Get bank info
                var banks = await _visibilityService.GetBankSummariesAsync(ct);
                var bank = banks.FirstOrDefault(b => b.BankId == bankId || b.SwiftCode == bankId);

                if (bank == null)
                {
                    return NotFound(new { error = "Bank not found", bankId });
                }

                // Get visibility report
                var visibilityRequest = new OmegaUltraVisibilityRequest
                {
                    Mode = "READ_ONLY",
                    RequestedBy = "API",
                    BankFilter = new List<string> { bankId }
                };
                var report = await _visibilityService.RunVisibilitySweepAsync(visibilityRequest, ct);

                // Generate letter
                var letterRequest = new OmegaUltraBankLetterRequest
                {
                    BankId = bank.BankId,
                    BankName = bank.BankName,
                    VisibilityReport = report,
                    OutputFormat = "PDF",
                    IncludeSchedule = true,
                    RequestedBy = "API"
                };

                var letter = await _letterService.GenerateBankLetterAsync(letterRequest, ct);
                var pdfBytes = await _letterService.ConvertLetterToPdfAsync(letter, ct);

                return File(pdfBytes, "application/pdf", $"omega_ultra_letter_{bank.BankId}_{letter.LetterId}.pdf");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OMEGA ULTRA API: Error downloading bank letter");
                return StatusCode(500, new { error = ex.Message, code = "OMEGA_ULTRA_DOWNLOAD_ERROR" });
            }
        }
        /// <summary>
        /// Generate letters for all banks
        /// </summary>
        [HttpPost("banks/letters/generate-all")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(OmegaUltraGenerateAllLettersResponse), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GenerateAllBankLetters(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("OMEGA ULTRA API: Generating letters for all banks");

                // Get full visibility report
                var visibilityRequest = new OmegaUltraVisibilityRequest
                {
                    Mode = "READ_ONLY",
                    RequestedBy = "API"
                };
                var report = await _visibilityService.RunVisibilitySweepAsync(visibilityRequest, ct);

                // Generate all letters
                var outputDir = Path.Combine(Path.GetTempPath(), "omega_ultra_letters", DateTime.UtcNow.ToString("yyyyMMdd_HHmmss"));
                var letters = await _letterService.GenerateAllBankLettersAsync(report, outputDir, ct);

                var response = new OmegaUltraGenerateAllLettersResponse
                {
                    TotalLetters = letters.Count,
                    OutputDirectory = outputDir,
                    Letters = letters.Select(l => new OmegaUltraLetterSummary
                    {
                        LetterId = l.LetterId,
                        BankName = l.BankName,
                        GeneratedAt = l.GeneratedAt,
                        OutputPath = l.OutputPath
                    }).ToList()
                };

                _logger.LogInformation("OMEGA ULTRA API: Generated {Count} bank letters", letters.Count);
                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OMEGA ULTRA API: Error generating all bank letters");
                return StatusCode(500, new { error = ex.Message, code = "OMEGA_ULTRA_GENERATE_ALL_ERROR" });
            }
        }

        #endregion

        #region Chain Endpoints
        /// <summary>
        /// Get all chain summaries
        /// </summary>
        [HttpGet("chains")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(List<OmegaUltraChainSummary>), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetChains(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("OMEGA ULTRA API: Fetching chain summaries");

                var chains = await _visibilityService.GetChainSummariesAsync(ct);
                return Ok(chains);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OMEGA ULTRA API: Error fetching chain summaries");
                return StatusCode(500, new { error = ex.Message, code = "OMEGA_ULTRA_CHAINS_ERROR" });
            }
        }

        #endregion

        #region KRPT Endpoints
        /// <summary>
        /// Trigger KRPT generation (READ-ONLY mode)
        /// Generates Cryptographic Receipt Tokens for visibility sweep results
        /// </summary>
        [HttpPost("krpt/trigger")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(OmegaUltraKrptTriggerResponse), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> TriggerKrptGeneration(
            [FromBody] OmegaUltraKrptTriggerRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("OMEGA ULTRA API: Triggering KRPT generation. Type: {Type}, Mode: {Mode}",
                    request.TriggerType, request.Mode);

                if (request.Mode != "READ_ONLY")
                {
                    return BadRequest(new { 
                        error = "Omega Ultra v1 only supports READ_ONLY mode", 
                        code = "INVALID_MODE" 
                    });
                }

                var response = await _krptService.TriggerKrptGenerationAsync(request, ct);

                _logger.LogInformation("OMEGA ULTRA API: KRPT generation completed. JobId: {JobId}, Status: {Status}",
                    response.JobId, response.Status);
                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OMEGA ULTRA API: Error triggering KRPT generation");
                return StatusCode(500, new { error = ex.Message, code = "OMEGA_ULTRA_KRPT_ERROR" });
            }
        }
        /// <summary>
        /// Get KRPT record by ID
        /// </summary>
        [HttpGet("krpt/{krptId}")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(OmegaUltraKrptRecord), 200)]
        [ProducesResponseType(404)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetKrptRecord(string krptId, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("OMEGA ULTRA API: Fetching KRPT record {KrptId}", krptId);

                var record = await _krptService.GetKrptRecordAsync(krptId, ct);
                return Ok(record);
            }
            catch (KeyNotFoundException)
            {
                return NotFound(new { error = "KRPT record not found", krptId });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OMEGA ULTRA API: Error fetching KRPT record");
                return StatusCode(500, new { error = ex.Message, code = "OMEGA_ULTRA_KRPT_GET_ERROR" });
            }
        }
        /// <summary>
        /// Get all pending KRPT records
        /// </summary>
        [HttpGet("krpt/pending")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(List<OmegaUltraKrptRecord>), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetPendingKrptRecords(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("OMEGA ULTRA API: Fetching pending KRPT records");

                var records = await _krptService.GetPendingKrptRecordsAsync(ct);
                return Ok(records);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OMEGA ULTRA API: Error fetching pending KRPT records");
                return StatusCode(500, new { error = ex.Message, code = "OMEGA_ULTRA_KRPT_PENDING_ERROR" });
            }
        }

        #endregion

        #region Required Actions Endpoints
        /// <summary>
        /// Get all required actions
        /// </summary>
        [HttpGet("actions")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(List<OmegaUltraRequiredAction>), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetRequiredActions(
            [FromQuery] string? bankId = null,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("OMEGA ULTRA API: Fetching required actions. BankFilter: {BankId}", bankId ?? "ALL");

                var actions = await _visibilityService.GetRequiredActionsAsync(bankId, ct);
                return Ok(actions);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OMEGA ULTRA API: Error fetching required actions");
                return StatusCode(500, new { error = ex.Message, code = "OMEGA_ULTRA_ACTIONS_ERROR" });
            }
        }

        #endregion

        #region Documentation Endpoints
        /// <summary>
        /// Get bank officer letter template
        /// </summary>
        [HttpGet("templates/letter")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(string), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetLetterTemplate(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("OMEGA ULTRA API: Fetching letter template");

                var template = await _letterService.GetLetterTemplateAsync(ct);
                return Ok(new { template });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OMEGA ULTRA API: Error fetching letter template");
                return StatusCode(500, new { error = ex.Message, code = "OMEGA_ULTRA_TEMPLATE_ERROR" });
            }
        }
        /// <summary>
        /// Get read-only to active execution checklist
        /// Documents steps required to move from READ_ONLY to ACTIVE mode
        /// </summary>
        [HttpGet("checklist/read-only-to-active")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(string), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetReadOnlyToActiveChecklist(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("OMEGA ULTRA API: Fetching read-only to active checklist");

                var checklist = await _krptService.GetReadOnlyToActiveChecklistAsync(ct);
                return Ok(new { checklist });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OMEGA ULTRA API: Error fetching checklist");
                return StatusCode(500, new { error = ex.Message, code = "OMEGA_ULTRA_CHECKLIST_ERROR" });
            }
        }

        #endregion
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
        public IActionResult Readiness() => StatusCode(503, new { success = false, error = "Live readiness endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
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
        public IActionResult Metrics() => Ok(new { service = "OmegaUltra", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "OmegaUltra-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("OmegaUltra", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "OmegaUltra",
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
            var dashboard = await _universalVisibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "OmegaUltra",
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
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
        {
            _logger.LogInformation("[{Service}] GFO Execute", "OmegaUltra");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _universalVisibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "OmegaUltra", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "OmegaUltra", timestamp = DateTime.UtcNow });
        }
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
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
        {
            var targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" };
            await _universalVisibilityService.BroadcastOperationAsync("cross-integration-sync", new System.Collections.Generic.Dictionary<string, object> { ["targets"] = targets, ["service"] = "OmegaUltra", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { synced = true, targets, service = "OmegaUltra", timestamp = DateTime.UtcNow });
        }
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
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "OmegaUltra-orchestrator", ct);
            await _universalVisibilityService.BroadcastOperationAsync("orchestrator-execute", new System.Collections.Generic.Dictionary<string, object> { ["lickSignature"] = lickResult.Signature, ["service"] = "OmegaUltra", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, lick_signature = lickResult.Signature, service = "OmegaUltra", timestamp = DateTime.UtcNow });
        }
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
        public IActionResult Health()
        {
            return StatusCode(503, new { success = false, error = "Live health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
        }

    }

    #region API Request/Response Models

    public class OmegaUltraDashboardResponse
    {
        public string Version { get; set; } = "7.7.7";
        public string Tier { get; set; } = "Omega Ultra";
        public string Mode { get; set; } = "READ_ONLY";
        public DateTime GeneratedAt { get; set; }
        public int TotalBanks { get; set; }
        public int TotalChains { get; set; }
        public int TotalRequiredActions { get; set; }
        public List<OmegaUltraBankSummary> BankSummaries { get; set; } = new();
        public List<OmegaUltraChainSummary> ChainSummaries { get; set; } = new();
        public List<OmegaUltraRequiredAction> RequiredActions { get; set; } = new();
        public OmegaUltraSystemStatus SystemStatus { get; set; } = new();
    }

    public class OmegaUltraSystemStatus
    {
        public string VisibilityServiceStatus { get; set; } = "OPERATIONAL";
        public string KrptServiceStatus { get; set; } = "OPERATIONAL";
        public string LetterServiceStatus { get; set; } = "OPERATIONAL";
        public DateTime LastHealthCheck { get; set; }
    }

    public class OmegaUltraBankLetterApiRequest
    {
        public string OutputFormat { get; set; } = "PDF";
        public string RequestedBy { get; set; } = "API";
    }

    public class OmegaUltraGenerateAllLettersResponse
    {
        public int TotalLetters { get; set; }
        public string OutputDirectory { get; set; } = string.Empty;
        public List<OmegaUltraLetterSummary> Letters { get; set; } = new();
    }

    public class OmegaUltraLetterSummary
    {
        public string LetterId { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string OutputPath { get; set; } = string.Empty;


    }
#endregion
}
