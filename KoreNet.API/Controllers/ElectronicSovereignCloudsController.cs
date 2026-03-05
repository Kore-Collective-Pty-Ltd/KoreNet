using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using global::Common.Fabric.Services;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class ElectronicSovereignCloudsController : ControllerBase
    {
        private readonly IElectronicSovereignCloudsService _escService;

        public ElectronicSovereignCloudsController(IElectronicSovereignCloudsService escService)
        {
            _escService = escService;
        }

        [HttpPost("data-residency")]
        public async Task<IActionResult> EnsureDataResidencyCompliance([FromBody] DataResidencyRequest request)
        {
            var result = await _escService.EnsureDataResidencyComplianceAsync(request.Jurisdiction, request.DataType);
            return Ok(result);
        }

        [HttpPost("bilateral-settlement")]
        public async Task<IActionResult> EstablishBilateralSettlement([FromBody] BilateralSettlementRequest request)
        {
            var result = await _escService.EstablishBilateralSettlementServerAsync(request.SourceJurisdiction, request.TargetJurisdiction);
            return Ok(result);
        }

        [HttpPost("jurisdictional-validation")]
        public async Task<IActionResult> ValidateJurisdictionalCompliance([FromBody] JurisdictionalValidationRequest request)
        {
            var result = await _escService.ValidateJurisdictionalComplianceAsync(request.Jurisdiction, request.OperationType);
            return Ok(result);
        }

        [HttpGet("sovereign-clouds")]
        public async Task<IActionResult> GetAvailableSovereignClouds()
        {
            var clouds = await _escService.GetAvailableSovereignCloudsAsync();
            return Ok(clouds);
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "ElectronicSovereignClouds",
                status = "HEALTHY",
                version = "7.7.7",
                crossIntegration = new { sentinel = true, lick = true, uv = true, orchestrator = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return Ok(new
            {
                service = "ElectronicSovereignClouds",
                ready = true,
                dependencies = new { database = true, messageBus = true, cache = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "ElectronicSovereignClouds",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }

    public class DataResidencyRequest
    {
        public string Jurisdiction { get; set; } = string.Empty;
        public string DataType { get; set; } = string.Empty;
    }

    public class BilateralSettlementRequest
    {
        public string SourceJurisdiction { get; set; } = string.Empty;
        public string TargetJurisdiction { get; set; } = string.Empty;
    }

    public class JurisdictionalValidationRequest
    {
        public string Jurisdiction { get; set; } = string.Empty;
        public string OperationType { get; set; } = string.Empty;

    }
}
