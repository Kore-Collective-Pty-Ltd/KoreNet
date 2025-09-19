using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class KorePayXController : ControllerBase
    {
        private readonly IKorePayXService _korePayXService;

        public KorePayXController(IKorePayXService korePayXService)
        {
            _korePayXService = korePayXService;
        }

        [HttpPost("cross-border-payment")]
        public async Task<IActionResult> ProcessCrossBorderPayment([FromBody] CrossBorderPaymentRequest request)
        {
            var result = await _korePayXService.ProcessCrossBorderPaymentAsync(request);
            return Ok(result);
        }

        [HttpGet("payment-rail/{railId}/status")]
        public async Task<IActionResult> GetPaymentRailStatus(string railId)
        {
            var status = await _korePayXService.GetPaymentRailStatusAsync(railId);
            return Ok(status);
        }

        [HttpGet("payment-rails")]
        public async Task<IActionResult> GetAvailablePaymentRails([FromQuery] string sourceCurrency, [FromQuery] string targetCurrency)
        {
            var rails = await _korePayXService.GetAvailablePaymentRailsAsync(sourceCurrency, targetCurrency);
            return Ok(rails);
        }

        [HttpPost("optimize-route")]
        public async Task<IActionResult> OptimizePaymentRoute([FromBody] PaymentRouteRequest request)
        {
            var optimization = await _korePayXService.OptimizePaymentRouteAsync(request);
            return Ok(optimization);
        }
    }
}
