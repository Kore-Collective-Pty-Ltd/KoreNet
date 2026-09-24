using KoreTradeX.Module.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;

namespace KoreTradeX.Module.Controllers;

[ApiController]
[Authorize]
[Route("api/v1/market-surveillance")]
public sealed class MarketSurveillanceController : ControllerBase
{
    [HttpPost("evaluate")]
    [ProducesResponseType(typeof(MarketSurveillanceVerdict), StatusCodes.Status200OK)]
    public ActionResult<MarketSurveillanceVerdict> Evaluate(
        [FromBody] MarketSurveillanceRequest request,
        [FromServices] IMarketSurveillanceEvaluator evaluator) => Ok(evaluator.Evaluate(request));
}