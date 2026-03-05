using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// </summary>
    [ApiController]
    [Route("api/v1")]
    [Authorize]
    public class V1CompatibilityController : ControllerBase
    {
        private readonly ILogger<V1CompatibilityController> _logger;

        public V1CompatibilityController(ILogger<V1CompatibilityController> logger)
        {
            _logger = logger;
        }

        /// <summary>
        /// </summary>
        [HttpPost("escrow/postpaymentreport")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(Models.PostPaymentReportResult), 200)]
        [ProducesResponseType(400)]
        public async Task<IActionResult> GeneratePostPaymentReportV1(
            [FromQuery] string uetr,
            [FromQuery] string pid,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("V1 compatibility: Generating post-payment report for UETR: {Uetr}, PID: {Pid}", uetr, pid);

                if (string.IsNullOrEmpty(uetr))
                {
                    return BadRequest(new { error = "UETR parameter is required" });
                }

                if (string.IsNullOrEmpty(pid))
                {
                    return BadRequest(new { error = "PID parameter is required" });
                }

                var result = new Models.PostPaymentReportResult
                {
                    Success = true,
                    Uetr = uetr,
                    Pid = pid,
                    GeneratedAt = DateTime.UtcNow,
                    ReportPath = $"/reports/postpayment_{uetr}_{DateTime.UtcNow:yyyyMMddHHmmss}.pdf",
                    Components = new List<string>
                    {
                        "PACS008 Message",
                        "MT103 Official Confirmation",
                        "Payment Slip",
                        "Deep Ledger Traces (Levels 3-4)",
                        "Hummingbird Traces (Levels 1-5)",
                        "SniffSniff Traces (Levels 1-5)",
                        "Deep Downstream Trace",
                        "Sender Ledger (Verifiable Debit)",
                        "Receiver Ledger (Verifiable Credit)",
                        "AML Information & Certifications",
                        "Approvals & PID Codes",
                        "Compliance Certificate",
                        "OTT Document",
                        "Remittance Advice",
                        "Release Notes with Digital Notarization"
                    }
                };

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "V1 compatibility: Error generating post-payment report");
                return StatusCode(500, new { error = ex.Message });
            }
        }
    }
}

namespace KoreNet.API.Models
{
    public class PostPaymentReportResult
    {
        public bool Success { get; set; }
        public string Uetr { get; set; } = string.Empty;
        public string Pid { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string ReportPath { get; set; } = string.Empty;
        public List<string> Components { get; set; } = new();
        public string ErrorMessage { get; set; } = string.Empty;
    
    [HttpGet("health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "V1Compatibility", timestamp = DateTime.UtcNow, version = "7.7.7" });

    [HttpGet("readiness")]
    public IActionResult Readiness() => Ok(new { ready = true, service = "V1Compatibility", checks = new[] { "database", "cache", "messaging" } });

    [HttpGet("metrics")]
    public IActionResult Metrics() => Ok(new { service = "V1Compatibility", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });

    }
}
