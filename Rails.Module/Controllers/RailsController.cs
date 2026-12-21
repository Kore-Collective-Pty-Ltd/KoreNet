using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Rails.Module.Services;

namespace Rails.Module.Controllers;

[ApiController]
[Route("api/v1/[controller]")]
[Authorize]
public class RailsController : ControllerBase
{
    private readonly IRailsService _railsService;
    private readonly ILogger<RailsController> _logger;

    public RailsController(IRailsService railsService, ILogger<RailsController> logger) { _railsService = railsService; _logger = logger; }

    [HttpPost("rtgs")]
    public async Task<IActionResult> InitiateRtgsPayment([FromBody] RtgsPaymentRequest request, CancellationToken ct) => Ok(await _railsService.InitiateRtgsPaymentAsync(request, ct));

    [HttpPost("pasa")]
    public async Task<IActionResult> InitiatePasaPayment([FromBody] PasaPaymentRequest request, CancellationToken ct) => Ok(await _railsService.InitiatePasaPaymentAsync(request, ct));

    [HttpPost("swift")]
    public async Task<IActionResult> InitiateSwiftPayment([FromBody] SwiftPaymentRequest request, CancellationToken ct) => Ok(await _railsService.InitiateSwiftPaymentAsync(request, ct));

    [HttpPost("cross-border")]
    public async Task<IActionResult> InitiateCrossBorderPayment([FromBody] CrossBorderPaymentRequest request, CancellationToken ct) => Ok(await _railsService.InitiateCrossBorderPaymentAsync(request, ct));

    [HttpGet("payments/{paymentId}")]
    public async Task<IActionResult> GetPaymentStatus(string paymentId, CancellationToken ct) => Ok(await _railsService.GetPaymentStatusAsync(paymentId, ct));

    [HttpGet("payments")]
    public async Task<IActionResult> QueryPayments([FromQuery] string? railType, [FromQuery] string? status, [FromQuery] string? sourceBankBic, [FromQuery] string? destinationBankBic, [FromQuery] int limit = 100, CancellationToken ct = default) => Ok(await _railsService.QueryPaymentsAsync(new RailQuery(railType, status, sourceBankBic, destinationBankBic, limit), ct));

    [HttpGet("corridors/{sourceCountry}/{destinationCountry}")]
    public async Task<IActionResult> GetCorridor(string sourceCountry, string destinationCountry, CancellationToken ct) => Ok(await _railsService.GetCorridorAsync(sourceCountry, destinationCountry, ct));

    [HttpGet("corridors")]
    public async Task<IActionResult> GetAllCorridors(CancellationToken ct) => Ok(await _railsService.GetAllCorridorsAsync(ct));

    [HttpPost("payments/{paymentId}/settle")]
    public async Task<IActionResult> SettlePayment(string paymentId, [FromQuery] string lickSignature, CancellationToken ct) => Ok(await _railsService.SettlePaymentAsync(paymentId, lickSignature, ct));

    [HttpPost("payments/{paymentId}/reverse")]
    public async Task<IActionResult> ReversePayment(string paymentId, [FromQuery] string reason, [FromQuery] string lickSignature, CancellationToken ct) => Ok(await _railsService.ReversePaymentAsync(paymentId, reason, lickSignature, ct));

    [HttpGet("health/{railType}")]
    public async Task<IActionResult> GetRailHealth(string railType, CancellationToken ct) => Ok(await _railsService.GetRailHealthAsync(railType, ct));

    [HttpGet("health")]
    public async Task<IActionResult> Health() => Ok(new { healthy = await _railsService.GetHealthAsync(), module = "Rails", version = "7.7.7" });
}
