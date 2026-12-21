using Common.Fabric.Finality.NostroFfc;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>Read-only CoreLedger / UETR evidence trace. Never writes, posts or retries.</summary>
[ApiController]
[Route("api/v1/finality/trace")]
[Authorize]
public sealed class FinalityTraceController(CoreLedgerEvidenceTracer tracer) : ControllerBase
{
    [HttpGet("{reference}")]
    public async Task<ActionResult<CoreLedgerTraceReport>> Trace([FromRoute] string reference, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(reference) || reference.Length > 128)
            return BadRequest(new { error = "REFERENCE_REQUIRED" });
        if (Request.Headers.TryGetValue("X-Correlation-ID", out var corr) && !string.IsNullOrWhiteSpace(corr))
            Response.Headers["X-Correlation-ID"] = corr.ToString();
        return Ok(await tracer.TraceAsync(reference, ct));
    }
}
