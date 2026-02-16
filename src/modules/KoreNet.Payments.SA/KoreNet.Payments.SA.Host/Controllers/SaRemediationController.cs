using KoreNet.Payments.SA.Application.Remediation;
using KoreNet.Payments.SA.Application.Remediation.Models;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.Payments.SA.Host.Controllers;

[ApiController]
[Route("sa/remediation")]
public sealed class SaRemediationController : ControllerBase
{
    private readonly ISaRemediationPipeline _pipeline;
    private readonly ISaSweepExecutor _sweepExecutor;

    public SaRemediationController(
        ISaRemediationPipeline pipeline,
        ISaSweepExecutor sweepExecutor)
    {
        _pipeline = pipeline;
        _sweepExecutor = sweepExecutor;
    }

    [HttpPost("run")]
    public async Task<IActionResult> Run([FromBody] RemediationRequest request, CancellationToken ct)
    {
        var result = await _pipeline.RunAsync(request, ct);
        return Ok(result);
    }

    [HttpPost("sweep")]
    public async Task<IActionResult> Sweep([FromBody] SweepRequest request, CancellationToken ct)
    {
        var result = await _sweepExecutor.ExecuteAsync(request, ct);
        return Ok(result);
    }
}
