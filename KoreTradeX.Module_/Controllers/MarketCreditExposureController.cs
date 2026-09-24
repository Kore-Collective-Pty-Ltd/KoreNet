using KoreTradeX.Module.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;

namespace KoreTradeX.Module.Controllers;

[ApiController]
[Authorize]
[Route("api/v1/market-credit-exposure")]
public sealed class MarketCreditExposureController : ControllerBase
{
    [HttpPost("evaluate")]
    public ActionResult<MarketCreditExposureReport> Evaluate(
        [FromBody] MarketCreditExposureRequest request,
        [FromServices] MarketCreditExposureEvaluator evaluator) => Ok(evaluator.Evaluate(request));
}