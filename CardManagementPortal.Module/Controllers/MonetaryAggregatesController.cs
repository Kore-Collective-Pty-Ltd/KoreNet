using CardManagementPortal.Module.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace CardManagementPortal.Module.Controllers;

[ApiController]
[Authorize]
[Route("api/monetary-aggregates")]
public sealed class MonetaryAggregatesController : ControllerBase
{
    [HttpPost("calculate")]
    public IActionResult Calculate([FromBody] MonetaryAggregateRequest request)
    {
        try
        {
            return Ok(MonetaryAggregateCalculator.Calculate(request, DateTime.UtcNow));
        }
        catch (ArgumentException ex)
        {
            return BadRequest(new
            {
                error = "MONETARY_AGGREGATE_VALIDATION_FAILED",
                detail = ex.Message,
                financialMutationEnabled = false,
                autonomousMintingEnabled = false,
            });
        }
    }
}
