using KoreTradeX.Module.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;

namespace KoreTradeX.Module.Controllers;

[ApiController]
[Authorize]
[Route("api/v1/trade-reconstruction")]
public sealed class TradeReconstructionController : ControllerBase
{
    [HttpPost("reconstruct")]
    [ProducesResponseType(typeof(TradeReconstructionReport), StatusCodes.Status200OK)]
    public ActionResult<TradeReconstructionReport> Reconstruct(
        [FromBody] TradeReconstructionRequest request,
        [FromServices] ITradeReconstructionService service) =>
        Ok(service.Reconstruct(request with { EvidenceAuthenticityVerified = false }));
}