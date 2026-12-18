using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using OmniView.Module.Interfaces;
using OmniView.Module.Models;
using OmniView.Module.Services;

namespace OmniView.Module.Controllers
{
    [ApiController]
    [Route("api/v1/omniview/console")]
    [Produces("application/json")]
    public class OmniViewConsoleController : ControllerBase
    {
        private readonly ILogger<OmniViewConsoleController> _logger;
        private readonly IOmniViewSentinelConsoleService _consoleService;
        private readonly IOmniViewReportGeneratorService _reportService;

        public OmniViewConsoleController(
            ILogger<OmniViewConsoleController> logger,
            IOmniViewSentinelConsoleService consoleService,
            IOmniViewReportGeneratorService reportService)
        {
            _logger = logger;
            _consoleService = consoleService;
            _reportService = reportService;
        }

        /// <summary>
        /// Get Omni View Dashboard.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("dashboard")]
        public async Task<ActionResult<VisibilityDashboard>> GetOmniViewDashboard(CancellationToken ct)
        {
            _logger.LogInformation("API: Getting Omni-View dashboard");
            var dashboard = await _consoleService.GetOmniViewDashboardAsync(ct);
            return Ok(dashboard);
        }

        /// <summary>
        /// Get Bank By Bank Dashboard.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("dashboard/banks")]
        public async Task<ActionResult<BankVisibilitySummary>> GetBankByBankDashboard(CancellationToken ct)
        {
            _logger.LogInformation("API: Getting bank-by-bank dashboard");
            var summary = await _consoleService.GetBankByBankDashboardAsync(ct);
            return Ok(summary);
        }

        /// <summary>
        /// Get Vault By Vault Dashboard.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("dashboard/vaults")]
        public async Task<ActionResult<VaultVisibilitySummary>> GetVaultByVaultDashboard(CancellationToken ct)
        {
            _logger.LogInformation("API: Getting vault-by-vault dashboard");
            var summary = await _consoleService.GetVaultByVaultDashboardAsync(ct);
            return Ok(summary);
        }

        /// <summary>
        /// Get KRPT Control Panel.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("krpt-control")]
        public async Task<ActionResult<List<KRPTTrigger>>> GetKRPTControlPanel(CancellationToken ct)
        {
            _logger.LogInformation("API: Getting KRPT control panel");
            var triggers = await _consoleService.GetKRPTControlPanelAsync(ct);
            return Ok(triggers);
        }

        /// <summary>
        /// Execute KRPT Trigger.
        /// </summary>
        /// <param name="triggerId">The unique identifier.</param>
        /// <param name="parameters">The parameters parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("krpt-control/{triggerId}/execute")]
        public async Task<ActionResult<bool>> ExecuteKRPTTrigger(
            string triggerId,
            [FromBody] Dictionary<string, object>? parameters,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Executing KRPT trigger {TriggerId} from console", triggerId);
            var result = await _consoleService.ExecuteKRPTTriggerFromConsoleAsync(triggerId, parameters ?? new Dictionary<string, object>(), ct);
            return Ok(result);
        }

        /// <summary>
        /// Get Active Alerts.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("alerts")]
        public async Task<ActionResult<List<OperatorAlert>>> GetActiveAlerts(CancellationToken ct)
        {
            _logger.LogInformation("API: Getting active alerts for console");
            var alerts = await _consoleService.GetActiveAlertsForConsoleAsync(ct);
            return Ok(alerts);
        }

        /// <summary>
        /// Acknowledge Alert.
        /// </summary>
        /// <param name="alertId">The unique identifier.</param>
        /// <param name="operatorId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("alerts/{alertId}/acknowledge")]
        public async Task<ActionResult<bool>> AcknowledgeAlert(
            string alertId,
            [FromQuery] string operatorId,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Acknowledging alert {AlertId} by operator {OperatorId}", alertId, operatorId);
            var result = await _consoleService.AcknowledgeAlertFromConsoleAsync(alertId, operatorId, ct);
            return Ok(result);
        }

        /// <summary>
        /// Resolve Alert.
        /// </summary>
        /// <param name="alertId">The unique identifier.</param>
        /// <param name="operatorId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("alerts/{alertId}/resolve")]
        public async Task<ActionResult<bool>> ResolveAlert(
            string alertId,
            [FromQuery] string operatorId,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Resolving alert {AlertId} by operator {OperatorId}", alertId, operatorId);
            var result = await _consoleService.ResolveAlertFromConsoleAsync(alertId, operatorId, ct);
            return Ok(result);
        }

        /// <summary>
        /// Get Console Summary.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("summary")]
        public async Task<ActionResult<ConsoleSummary>> GetConsoleSummary(CancellationToken ct)
        {
            _logger.LogInformation("API: Getting console summary");
            var summary = await _consoleService.GetConsoleSummaryAsync(ct);
            return Ok(summary);
        }

        /// <summary>
        /// Refresh All Dashboards.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("refresh")]
        public async Task<ActionResult<bool>> RefreshAllDashboards(CancellationToken ct)
        {
            _logger.LogInformation("API: Refreshing all dashboards");
            var result = await _consoleService.RefreshAllDashboardsAsync(ct);
            return Ok(result);
        }

        /// <summary>
        /// Generate Compliance Report.
        /// </summary>
        /// <param name="fromDate">The date value.</param>
        /// <param name="toDate">The date value.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("reports/compliance")]
        public async Task<ActionResult<OmniViewReport>> GenerateComplianceReport(
            [FromQuery] DateTime fromDate,
            [FromQuery] DateTime toDate,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Generating compliance report from {FromDate} to {ToDate}", fromDate, toDate);
            var report = await _consoleService.GenerateComplianceReportFromConsoleAsync(fromDate, toDate, ct);
            return Ok(report);
        }

        /// <summary>
        /// Generate Visibility Report.
        /// </summary>
        /// <param name="fromDate">The date value.</param>
        /// <param name="toDate">The date value.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("reports/visibility")]
        public async Task<ActionResult<OmniViewReport>> GenerateVisibilityReport(
            [FromQuery] DateTime fromDate,
            [FromQuery] DateTime toDate,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Generating visibility report from {FromDate} to {ToDate}", fromDate, toDate);
            var report = await _reportService.GenerateVisibilityReportAsync(fromDate, toDate, ct);
            return Ok(report);
        }

        /// <summary>
        /// Generate Beneficiary Report.
        /// </summary>
        /// <param name="fromDate">The date value.</param>
        /// <param name="toDate">The date value.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("reports/beneficiary")]
        public async Task<ActionResult<OmniViewReport>> GenerateBeneficiaryReport(
            [FromQuery] DateTime fromDate,
            [FromQuery] DateTime toDate,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Generating beneficiary report from {FromDate} to {ToDate}", fromDate, toDate);
            var report = await _reportService.GenerateBeneficiaryReportAsync(fromDate, toDate, ct);
            return Ok(report);
        }

        /// <summary>
        /// Generate Vault Bank Trace Report.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("reports/vault-bank-trace")]
        public async Task<ActionResult<OmniViewReport>> GenerateVaultBankTraceReport(
            [FromQuery] string vaultId,
            [FromQuery] string bankCode,
            [FromQuery] DateTime fromDate,
            [FromQuery] DateTime toDate,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Generating vault-bank trace report for vault {VaultId} and bank {BankCode}", vaultId, bankCode);
            var report = await _reportService.GenerateVaultBankTraceReportAsync(vaultId, bankCode, fromDate, toDate, ct);
            return Ok(report);
        }

        /// <summary>
        /// Download Report Pdf.
        /// </summary>
        /// <param name="reportId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("reports/{reportId}/pdf")]
        public async Task<IActionResult> DownloadReportPdf(
            string reportId,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Downloading PDF for report {ReportId}", reportId);
            
            var report = new OmniViewReport { ReportId = reportId };
            var pdfContent = await _reportService.GeneratePdfFromReportAsync(report, ct);
            
            return File(pdfContent, "application/pdf", $"{reportId}.pdf");
        }
    }
}
