using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using Common.Fabric.SettlementTruth;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public class PasaBridgeController : ControllerBase
    {
        private readonly IPasaBridgeService _pasaBridgeService;
        private readonly ILogger<PasaBridgeController> _logger;

        public PasaBridgeController(
            IPasaBridgeService pasaBridgeService,
            ILogger<PasaBridgeController> logger)
        {
            _pasaBridgeService = pasaBridgeService;
            _logger = logger;
        }

        [HttpPost("submit")]
        public async Task<IActionResult> Submit([FromBody] PasaBridgeRequest request, CancellationToken ct)
        {
            _logger.LogInformation(
                "[PasaBridge] Submit request: Rail={Rail} KoreId={KoreId} Amount={Amount} {Currency}",
                request.Rail, request.KoreId, request.Amount, request.Currency);
            var result = await _pasaBridgeService.SubmitToRailAsync(request, ct);
            return Ok(result);
        }

        [HttpPost("submit/{rail}")]
        public async Task<IActionResult> SubmitToRail(
            string rail, [FromBody] PasaBridgeRequest request, CancellationToken ct)
        {
            request.Rail = rail.ToUpperInvariant();
            _logger.LogInformation(
                "[PasaBridge] Submit to {Rail}: KoreId={KoreId} Amount={Amount} {Currency}",
                request.Rail, request.KoreId, request.Amount, request.Currency);
            var result = await _pasaBridgeService.SubmitToRailAsync(request, ct);
            return Ok(result);
        }

        [HttpGet("status/{submissionId}")]
        public async Task<IActionResult> GetStatus(string submissionId, CancellationToken ct)
        {
            var result = await _pasaBridgeService.GetSubmissionStatusAsync(submissionId, ct);
            if (!result.Found)
                return NotFound(new { error = $"Submission {submissionId} not found" });
            return Ok(result);
        }

        [HttpGet("health")]
        public async Task<IActionResult> GetHealth(CancellationToken ct)
        {
            var result = await _pasaBridgeService.GetBridgeHealthAsync(ct);
            return Ok(result);
        }

        [HttpGet("state")]
        public IActionResult GetState()
        {
            var state = _pasaBridgeService.GetBridgeState();
            return Ok(state);
        }
    }
}
