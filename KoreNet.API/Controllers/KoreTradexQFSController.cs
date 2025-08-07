using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Services;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public class KoreTradexQFSController : ControllerBase
    {
        private readonly IKoreTradexQFSService _qfsService;

        public KoreTradexQFSController(IKoreTradexQFSService qfsService)
        {
            _qfsService = qfsService;
        }

        [HttpPost("quantum-transaction")]
        public async Task<IActionResult> ProcessQuantumTransaction([FromBody] QuantumTransactionRequest request)
        {
            var result = await _qfsService.ProcessQuantumTransactionAsync(request);
            return Ok(result);
        }

        [HttpPost("islamic-compliance")]
        public async Task<IActionResult> ValidateIslamicCompliance([FromBody] IslamicComplianceRequest request)
        {
            var result = await _qfsService.ValidateIslamicComplianceAsync(request);
            return Ok(result);
        }

        [HttpPost("cbdc-bridge")]
        public async Task<IActionResult> ProcessCBDCBridge([FromBody] CBDCBridgeRequest request)
        {
            var result = await _qfsService.ProcessCBDCBridgeTransactionAsync(request);
            return Ok(result);
        }

        [HttpPost("sukuk-issuance")]
        public async Task<IActionResult> IssueSukuk([FromBody] SukukIssuanceRequest request)
        {
            var result = await _qfsService.IssueSukukCertificateAsync(request);
            return Ok(result);
        }

        [HttpPost("quantum-finality")]
        public async Task<IActionResult> CalculateQuantumFinality([FromBody] QuantumFinalityRequest request)
        {
            var result = await _qfsService.CalculateQuantumFinalityAsync(request);
            return Ok(result);
        }

        [HttpGet("system-metrics")]
        public async Task<IActionResult> GetSystemMetrics()
        {
            var result = await _qfsService.GetSystemMetricsAsync();
            return Ok(result);
        }
    }
}
