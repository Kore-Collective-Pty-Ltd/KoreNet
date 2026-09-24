using KorePaymentMirror.Module.Models;
using KorePaymentMirror.Module.Services;
using Microsoft.AspNetCore.Mvc;

namespace KorePaymentMirror.Module.Controllers;

[ApiController]
[Route("api/v1/payment-mirror")]
public class PaymentMirrorController : ControllerBase
{
    private readonly IKorePaymentMirrorService _service;
    private readonly ILogger<PaymentMirrorController> _logger;

    public PaymentMirrorController(IKorePaymentMirrorService service, ILogger<PaymentMirrorController> logger)
    {
        _service = service;
        _logger = logger;
    }

    [HttpGet("health")]
    public async Task<IActionResult> Health(CancellationToken ct)
        => Ok(new { status = "healthy", healthy = await _service.GetHealthAsync(ct), timestamp = DateTimeOffset.UtcNow });

    [HttpPost("mint")]
    public async Task<IActionResult> Mint([FromBody] MirrorMintRequest request, CancellationToken ct)
    {
        var result = await _service.MintForPaymentAsync(request, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpPost("settle")]
    public async Task<IActionResult> Settle([FromBody] MirrorSettleRequest request, CancellationToken ct)
    {
        var result = await _service.RecordSettlementAsync(request, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpPost("redeem")]
    public async Task<IActionResult> Redeem([FromBody] MirrorRedeemRequest request, CancellationToken ct)
    {
        var result = await _service.RedeemForFiatAsync(request, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpPost("burn-sell")]
    public async Task<IActionResult> BurnSell([FromBody] MirrorBurnSellRequest request, CancellationToken ct)
    {
        var result = await _service.BurnSellForProceedsAsync(request, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpPost("{uetr}/close")]
    public async Task<IActionResult> Close(string uetr, [FromBody] LickSignedBody body, CancellationToken ct)
    {
        var result = await _service.CloseTrancheAsync(uetr, body.LickSignature, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpPost("{uetr}/pause")]
    public async Task<IActionResult> Pause(string uetr, [FromBody] PauseBody body, CancellationToken ct)
    {
        var result = await _service.PauseTrancheAsync(uetr, body.Reason, body.LickSignature, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpGet("{uetr}")]
    public async Task<IActionResult> Get(string uetr, CancellationToken ct)
    {
        var tranche = await _service.GetTrancheAsync(uetr, ct);
        return tranche is null ? NotFound() : Ok(tranche);
    }

    [HttpGet("")]
    public async Task<IActionResult> List([FromQuery] TrancheStatus? status, [FromQuery] int limit = 100, CancellationToken ct = default)
    {
        var list = await _service.ListTranchesAsync(status, limit, ct);
        return Ok(list);
    }

    public record LickSignedBody(string LickSignature);
    public record PauseBody(string Reason, string LickSignature);
}
