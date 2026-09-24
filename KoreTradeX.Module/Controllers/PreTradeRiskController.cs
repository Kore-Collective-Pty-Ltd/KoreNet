using KoreTradeX.Module.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;

namespace KoreTradeX.Module.Controllers;

[ApiController]
[Authorize]
[Route("api/v1/pretrade-risk")]
public sealed class PreTradeRiskController : ControllerBase
{
    [HttpPost("evaluate")]
    [ProducesResponseType(typeof(PreTradeRiskVerdict), StatusCodes.Status200OK)]
    public ActionResult<PreTradeRiskVerdict> Evaluate(
        [FromBody] PreTradeRiskRequest request,
        [FromServices] IPreTradeRiskEvaluator evaluator)
    {
        return Ok(evaluator.Evaluate(request));
    }
}