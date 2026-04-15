using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using CorridorManagement.Module.Services;

namespace CorridorManagement.Module.Controllers;

[ApiController]
[Route("api/v1/[controller]/kma-uma")]
[Authorize]
public class CorridorManagementKmaUmaController : ControllerBase
{
    private readonly ICorridorManagementKmaUmaIntegration _kmaUmaService;
    private readonly ILogger<CorridorManagementKmaUmaController> _logger;

    public CorridorManagementKmaUmaController(ICorridorManagementKmaUmaIntegration kmaUmaService, ILogger<CorridorManagementKmaUmaController> logger)
    {
        _kmaUmaService = kmaUmaService;
        _logger = logger;
    }

    // KMA Address Resolution
    [HttpGet("kma/resolve")]
    public async Task<IActionResult> ResolveKmaAddress([FromQuery] string address, CancellationToken ct) => Ok(await _kmaUmaService.ResolveKmaAddressAsync(address, ct));

    [HttpGet("kma/validate")]
    public async Task<IActionResult> ValidateKmaAddress([FromQuery] string address, CancellationToken ct) => Ok(await _kmaUmaService.ValidateKmaAddressAsync(address, ct));

    [HttpGet("kma/visibility")]
    public async Task<IActionResult> GetKmaMoneyVisibility([FromQuery] string address, CancellationToken ct) => Ok(await _kmaUmaService.GetKmaMoneyVisibilityAsync(address, ct));

    // UMA Address Resolution
    [HttpGet("uma/resolve")]
    public async Task<IActionResult> ResolveUmaAddress([FromQuery] string address, CancellationToken ct) => Ok(await _kmaUmaService.ResolveUmaAddressAsync(address, ct));

    [HttpGet("uma/validate")]
    public async Task<IActionResult> ValidateUmaAddress([FromQuery] string address, CancellationToken ct) => Ok(await _kmaUmaService.ValidateUmaAddressAsync(address, ct));

    // Payment Routing
    [HttpPost("kma/pay")]
    public async Task<IActionResult> RoutePaymentViaKma([FromBody] KmaUmaPaymentRequest request, CancellationToken ct) => Ok(await _kmaUmaService.RoutePaymentViaKmaAsync(request, ct));

    [HttpPost("uma/pay")]
    public async Task<IActionResult> RoutePaymentViaUma([FromBody] KmaUmaPaymentRequest request, CancellationToken ct) => Ok(await _kmaUmaService.RoutePaymentViaUmaAsync(request, ct));

    [HttpGet("payment/{paymentId}/status")]
    public async Task<IActionResult> GetPaymentStatus(string paymentId, CancellationToken ct) => Ok(await _kmaUmaService.GetPaymentStatusAsync(paymentId, ct));

    // Compliance & Health
    [HttpPost("compliance/verify")]
    public async Task<IActionResult> VerifyCompliance([FromQuery] string address, [FromQuery] decimal amount, [FromQuery] string currency, CancellationToken ct)
        => Ok(await _kmaUmaService.VerifyKmaUmaComplianceAsync(address, amount, currency, ct));

    [HttpGet("health")]
    public async Task<IActionResult> GetKmaUmaHealth(CancellationToken ct) => Ok(await _kmaUmaService.GetKmaUmaHealthAsync(ct));
}
