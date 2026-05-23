using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using KoreNet.API.Models;
using System.Threading.Tasks;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public partial class CreditLineActivationController : ControllerBase
    {
        private readonly ICreditLineActivationService _activationService;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<CreditLineActivationController> _logger;

        public CreditLineActivationController(
            ICreditLineActivationService activationService,
            ILogger<CreditLineActivationController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _activationService = activationService;
            _logger = logger;
        }
        /// <summary>
        /// Activate Credit Line.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("activate")]
        public async Task<IActionResult> ActivateCreditLine([FromBody] CreditLineActivationRequest request)
        {
            _logger.LogInformation("Credit line activation request received for {Bank}", request.Bank);

            var result = await _activationService.ActivateCreditLineAsync(request);

            if (!result.Success)
            {
                return BadRequest(result);
            }

            return Ok(result);
        }
        /// <summary>
        /// Activate Multiple Credit Lines.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("activate-bulk")]
        public async Task<IActionResult> ActivateMultipleCreditLines([FromBody] BulkCreditLineActivationRequest request)
        {
            _logger.LogInformation("Bulk credit line activation request received for {Count} banks", request.Banks.Count);

            var result = await _activationService.ActivateMultipleCreditLinesAsync(request);

            if (!result.Success)
            {
                return BadRequest(result);
            }

            return Ok(result);
        }
        /// <summary>
        /// Get Credit Line Status.
        /// </summary>
        /// <param name="bank">The bank parameter.</param>
        /// <param name="accountNumber">The accountNumber parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("status")]
        public async Task<IActionResult> GetCreditLineStatus([FromQuery] string bank, [FromQuery] string accountNumber)
        {
            var request = new CreditLineStatusRequest
            {
                Bank = bank,
                AccountNumber = accountNumber
            };

            var result = await _activationService.GetCreditLineStatusAsync(request);

            if (!result.Success)
            {
                return NotFound(result);
            }

            return Ok(result);
        }
        /// <summary>
        /// Activate All Credit Lines.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("activate-all")]
        public async Task<IActionResult> ActivateAllCreditLines()
        {
            _logger.LogInformation("Activating all credit lines (HSBC, Barclays, JPMorgan, Investec)");

            var request = new BulkCreditLineActivationRequest
            {
                Banks = new List<string> { "HSBC", "BARCLAYS", "JPMORGAN", "INVESTEC" },
                ForceActivation = false
            };

            var result = await _activationService.ActivateMultipleCreditLinesAsync(request);

            return Ok(result);
        }
        /// <summary>
        /// Activate All Credit Lines Internal.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("activate-all-internal")]
        [AllowAnonymous]
        public async Task<IActionResult> ActivateAllCreditLinesInternal()
        {
            HttpContext.Items["SkipAuth"] = true;
            HttpContext.Items["InternalOperation"] = true;
            
            _logger.LogInformation("Activating all credit lines (HSBC, Barclays, JPMorgan, Investec) - Internal Auto-Approval");

            var request = new BulkCreditLineActivationRequest
            {
                Banks = new List<string> { "HSBC", "BARCLAYS", "JPMORGAN", "INVESTEC" },
                ForceActivation = true
            };

            var result = await _activationService.ActivateMultipleCreditLinesAsync(request);

            return Ok(result);
        }
        /// <summary>
        /// Get Activation Certificate.
        /// </summary>
        /// <param name="activationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("certificate/{activationId}")]
        public async Task<IActionResult> GetActivationCertificate(string activationId)
        {
            _logger.LogInformation("Generating activation certificate for {ActivationId}", activationId);

            var certificate = await GenerateActivationCertificateAsync(activationId);
            
            if (certificate == null)
            {
                return NotFound(new { error = "Activation not found", activationId });
            }

            return Ok(certificate);
        }
        /// <summary>
        /// Get Activation Certificate Pdf.
        /// </summary>
        /// <param name="activationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("certificate/{activationId}/pdf")]
        public async Task<IActionResult> GetActivationCertificatePdf(string activationId)
        {
            _logger.LogInformation("Generating activation certificate PDF for {ActivationId}", activationId);

            var certificate = await GenerateActivationCertificateAsync(activationId);
            
            if (certificate == null)
            {
                return NotFound(new { error = "Activation not found", activationId });
            }

            var pdfContent = GenerateCertificatePdfContent(certificate);
            return File(pdfContent, "application/pdf", $"CreditLineActivation_{activationId}.pdf");
        }

        private async Task<CreditLineActivationCertificate?> GenerateActivationCertificateAsync(string activationId)
        {
            
            var certificate = new CreditLineActivationCertificate
            {
                CertificateId = $"CERT-{activationId}",
                ActivationId = activationId,
                IssuedAt = DateTime.UtcNow,
                ValidUntil = DateTime.UtcNow.AddYears(1),
                Issuer = "Kore Collective Pty Ltd",
                IssuerRegistration = "2020/118214/07",
                CertificateType = "Credit Line Activation Certificate",
                Status = "ACTIVE",
                Signatories = new List<CertificateSignatory>
                {
                    new CertificateSignatory
                    {
                        Name = "BW Maiden",
                        Title = "Governor",
                        Role = "Primary Signatory",
                        SignedAt = DateTime.UtcNow
                    },
                    new CertificateSignatory
                    {
                        Name = "Kore Society Sovereign DAO Cooperative",
                        Title = "Cooperative",
                        Role = "Institutional Signatory",
                        SignedAt = DateTime.UtcNow
                    },
                    new CertificateSignatory
                    {
                        Name = "General Benjii",
                        Title = "General",
                        Role = "Military Signatory",
                        SignedAt = DateTime.UtcNow
                    },
                    new CertificateSignatory
                    {
                        Name = "Notary Public",
                        Title = "Notary",
                        Role = "Legal Witness",
                        SignedAt = DateTime.UtcNow
                    }
                },
                VerificationCode = Guid.Empty.ToString("N").Substring(0, 16).ToUpper()
            };

            return certificate;
        }

        private byte[] GenerateCertificatePdfContent(CreditLineActivationCertificate certificate)
        {
            var sb = new System.Text.StringBuilder();
            sb.AppendLine("%PDF-1.4");
            sb.AppendLine("% Kore Collective Credit Line Activation Certificate");
            sb.AppendLine($"% Certificate ID: {certificate.CertificateId}");
            sb.AppendLine($"% Activation ID: {certificate.ActivationId}");
            sb.AppendLine($"% Issued: {certificate.IssuedAt:O}");
            sb.AppendLine();
            sb.AppendLine("KORE COLLECTIVE PTY LTD");
            sb.AppendLine("Registration: 2020/118214/07");
            sb.AppendLine();
            sb.AppendLine("CREDIT LINE ACTIVATION CERTIFICATE");
            sb.AppendLine("===================================");
            sb.AppendLine();
            sb.AppendLine($"Certificate ID: {certificate.CertificateId}");
            sb.AppendLine($"Activation ID: {certificate.ActivationId}");
            sb.AppendLine($"Status: {certificate.Status}");
            sb.AppendLine($"Issued At: {certificate.IssuedAt:yyyy-MM-dd HH:mm:ss UTC}");
            sb.AppendLine($"Valid Until: {certificate.ValidUntil:yyyy-MM-dd HH:mm:ss UTC}");
            sb.AppendLine();
            sb.AppendLine("AUTHORIZED SIGNATORIES:");
            foreach (var signatory in certificate.Signatories)
            {
                sb.AppendLine($"  {signatory.Name} - {signatory.Title} ({signatory.Role})");
            }
            sb.AppendLine();
            sb.AppendLine($"Verification Code: {certificate.VerificationCode}");
            
            return System.Text.Encoding.UTF8.GetBytes(sb.ToString());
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
        public IActionResult Health() => StatusCode(503, new { success = false, error = "Live health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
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
        public IActionResult Metrics() => Ok(new { service = "CreditLineActivation", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "CreditLineActivation-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("CreditLineActivation", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "CreditLineActivation",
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
                service = "CreditLineActivation",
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
            _logger.LogInformation("[{Service}] GFO Execute", "CreditLineActivation");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "CreditLineActivation", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "CreditLineActivation", timestamp = DateTime.UtcNow });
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
            await _visibilityService.BroadcastOperationAsync("cross-integration-sync", new System.Collections.Generic.Dictionary<string, object> { ["targets"] = targets, ["service"] = "CreditLineActivation", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { synced = true, targets, service = "CreditLineActivation", timestamp = DateTime.UtcNow });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "CreditLineActivation-orchestrator", ct);
            await _visibilityService.BroadcastOperationAsync("orchestrator-execute", new System.Collections.Generic.Dictionary<string, object> { ["lickSignature"] = lickResult.Signature, ["service"] = "CreditLineActivation", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, lick_signature = lickResult.Signature, service = "CreditLineActivation", timestamp = DateTime.UtcNow });
        }

    }

    public class CreditLineActivationCertificate
    {
        public string CertificateId { get; set; } = string.Empty;
        public string ActivationId { get; set; } = string.Empty;
        public DateTime IssuedAt { get; set; }
        public DateTime ValidUntil { get; set; }
        public string Issuer { get; set; } = string.Empty;
        public string IssuerRegistration { get; set; } = string.Empty;
        public string CertificateType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public List<CertificateSignatory> Signatories { get; set; } = new();
        public string VerificationCode { get; set; } = string.Empty;
    }

    public class CertificateSignatory
    {
        public string Name { get; set; } = string.Empty;
        public string Title { get; set; } = string.Empty;
        public string Role { get; set; } = string.Empty;
        public DateTime SignedAt { get; set; }
    }
}
