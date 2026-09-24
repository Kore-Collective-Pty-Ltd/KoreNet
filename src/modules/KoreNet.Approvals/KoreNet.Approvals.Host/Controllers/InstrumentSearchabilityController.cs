using KoreNet.Approvals.Host.Models;
using KoreNet.Approvals.Host.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.Approvals.Host.Controllers;

[ApiController]
[Route("api/v1/approvals/instrument-searchability")]
[Authorize]
public sealed class InstrumentSearchabilityController : ControllerBase
{
    private readonly IInstrumentSearchabilityService _service;

    public InstrumentSearchabilityController(IInstrumentSearchabilityService service)
    {
        _service = service;
    }

    [HttpGet]
    public async Task<ActionResult<InstrumentSearchabilityResponse>> Get(
        [FromQuery] string? query,
        [FromQuery] string provider = "all",
        [FromQuery] int limit = 150,
        CancellationToken ct = default)
    {
        var response = await _service.SearchAsync(query, provider, limit, ct);
        return Ok(response);
    }
}