using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Services;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("qpm/v3")]
    public class QuantumPostmanController : ControllerBase
    {
        private readonly IQuantumPostmanService _postmanService;

        public QuantumPostmanController(IQuantumPostmanService postmanService)
        {
            _postmanService = postmanService;
        }

        [HttpPost("transfer")]
        public async Task<IActionResult> ProcessLayer3Transfer([FromBody] QuantumPostmanRequest request)
        {
            var result = await _postmanService.ProcessLayer3TransferAsync(request);
            return Ok(result);
        }

        [HttpPost("instruments")]
        public async Task<IActionResult> ValidateInstruments([FromBody] InstrumentValidationRequest request)
        {
            var result = await _postmanService.ValidateInstrumentAsync(request);
            return Ok(result);
        }

        [HttpPost("escrow")]
        public async Task<IActionResult> ProcessEscrowServices([FromBody] QuantumPostmanRequest request)
        {
            request.Instruments.Add("ESCROW_SERVICE");
            var result = await _postmanService.ProcessLayer3TransferAsync(request);
            return Ok(result);
        }

        [HttpPost("funds-movement")]
        public async Task<IActionResult> ProcessFundsMovement([FromBody] FundsMovementRequest request)
        {
            var result = await _postmanService.ProcessFundsMovementAsync(request);
            return Ok(result);
        }

        [HttpPost("compliance")]
        public async Task<IActionResult> ValidateCompliance([FromBody] ComplianceValidationRequest request)
        {
            var result = await _postmanService.ValidateComplianceAsync(request);
            return Ok(result);
        }
    }
}
