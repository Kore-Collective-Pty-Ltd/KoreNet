using System;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using Common.Fabric.SettlementTruth;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public class KoreDoctorController : ControllerBase
    {
        private readonly IKoreDoctorService _koreDoctorService;
        private readonly IKoreDoctorGatewayResolver _gatewayResolver;
        private readonly ILogger<KoreDoctorController> _logger;

        public KoreDoctorController(
            IKoreDoctorService koreDoctorService,
            IKoreDoctorGatewayResolver gatewayResolver,
            ILogger<KoreDoctorController> logger)
        {
            _koreDoctorService = koreDoctorService;
            _gatewayResolver = gatewayResolver;
            _logger = logger;
        }

        [HttpPost("diagnose")]
        public async Task<IActionResult> Diagnose(CancellationToken ct)
        {
            _logger.LogInformation("[KoreDoctor] Diagnosis requested");
            var result = await _koreDoctorService.DiagnoseConnectivityAsync(ct);
            return Ok(result);
        }

        [HttpPost("resolve")]
        public async Task<IActionResult> Resolve(CancellationToken ct)
        {
            _logger.LogInformation("[KoreDoctor] Resolution requested");
            var result = await _koreDoctorService.ResolveConnectivityAsync(ct);
            return Ok(result);
        }

        [HttpPost("diagnose-and-resolve")]
        public async Task<IActionResult> DiagnoseAndResolve(CancellationToken ct)
        {
            _logger.LogInformation("[KoreDoctor] Full diagnose-and-resolve requested");
            var result = await _koreDoctorService.DiagnoseAndResolveAsync(ct);
            return Ok(result);
        }

        [HttpGet("gateway-state")]
        public IActionResult GetGatewayState()
        {
            var state = _koreDoctorService.GetCurrentGatewayState();
            return Ok(state);
        }

        [HttpPost("gateway-override")]
        public IActionResult SetGatewayOverride([FromBody] GatewayOverrideRequest request)
        {
            if (string.IsNullOrEmpty(request.Rail) || string.IsNullOrEmpty(request.Url))
                return BadRequest(new { error = "Rail and Url are required" });

            _gatewayResolver.SetGatewayOverride(
                request.Rail,
                request.Url,
                request.Method ?? "MANUAL");

            return Ok(new
            {
                success = true,
                rail = request.Rail,
                url = request.Url,
                method = request.Method ?? "MANUAL",
                state = _gatewayResolver.GetCurrentState()
            });
        }

        [HttpDelete("gateway-override/{rail}")]
        public IActionResult ClearGatewayOverride(string rail)
        {
            _gatewayResolver.ClearGatewayOverride(rail);
            return Ok(new
            {
                success = true,
                rail,
                state = _gatewayResolver.GetCurrentState()
            });
        }

        [HttpDelete("gateway-overrides")]
        public IActionResult ClearAllOverrides()
        {
            _gatewayResolver.ClearAllOverrides();
            return Ok(new
            {
                success = true,
                state = _gatewayResolver.GetCurrentState()
            });
        }
    }

    public class GatewayOverrideRequest
    {
        public string Rail { get; set; } = string.Empty;
        public string Url { get; set; } = string.Empty;
        public string? Method { get; set; }
    }
}
