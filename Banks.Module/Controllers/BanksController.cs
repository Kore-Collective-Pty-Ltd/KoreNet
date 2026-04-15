using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Banks.Module.Services;

namespace Banks.Module.Controllers;

[ApiController]
[Route("api/v1/[controller]")]
[Authorize]
public class BanksController : ControllerBase
{
    private readonly IBanksService _banksService;
    private readonly ILogger<BanksController> _logger;

    public BanksController(IBanksService banksService, ILogger<BanksController> logger) { _banksService = banksService; _logger = logger; }

    [HttpPost("register")]
    public async Task<IActionResult> RegisterBank([FromBody] RegisterBankRequest request, CancellationToken ct) => Ok(await _banksService.RegisterBankAsync(request, ct));

    [HttpPut("{bankId}")]
    public async Task<IActionResult> UpdateBank(string bankId, [FromBody] UpdateBankRequest request, CancellationToken ct) => Ok(await _banksService.UpdateBankAsync(bankId, request, ct));

    [HttpPost("{bankId}/deactivate")]
    public async Task<IActionResult> DeactivateBank(string bankId, [FromQuery] string reason, [FromQuery] string lickSignature, CancellationToken ct) => Ok(await _banksService.DeactivateBankAsync(bankId, reason, lickSignature, ct));

    [HttpGet("{bankId}")]
    public async Task<IActionResult> GetBank(string bankId, CancellationToken ct) { var bank = await _banksService.GetBankAsync(bankId, ct); return bank == null ? NotFound() : Ok(bank); }

    [HttpGet("bic/{bic}")]
    public async Task<IActionResult> GetBankByBic(string bic, CancellationToken ct) { var bank = await _banksService.GetBankByBicAsync(bic, ct); return bank == null ? NotFound() : Ok(bank); }

    [HttpGet]
    public async Task<IActionResult> QueryBanks([FromQuery] string? country, [FromQuery] string? bankType, [FromQuery] string? status, [FromQuery] int limit = 100, CancellationToken ct = default) => Ok(await _banksService.QueryBanksAsync(new BankQuery(country, bankType, status, limit), ct));

    [HttpPost("{bankId}/correspondents")]
    public async Task<IActionResult> RegisterCorrespondent(string bankId, [FromBody] CorrespondentRequest request, CancellationToken ct)
    {
        if (request.BankId != bankId) return BadRequest(new { error = "BankId in body must match route bankId", route_bank_id = bankId, body_bank_id = request.BankId });
        return Ok(await _banksService.RegisterCorrespondentAsync(request, ct));
    }

    [HttpGet("{bankId}/correspondents")]
    public async Task<IActionResult> GetCorrespondents(string bankId, CancellationToken ct) => Ok(await _banksService.GetCorrespondentsAsync(bankId, ct));

    [HttpPost("onboard")]
    public async Task<IActionResult> OnboardBank([FromBody] BankOnboardingRequest request, CancellationToken ct) => Ok(await _banksService.OnboardBankAsync(request, ct));

    [HttpPost("{bankId}/compliance-check")]
    public async Task<IActionResult> RunComplianceCheck(string bankId, [FromQuery] string lickSignature, CancellationToken ct) => Ok(await _banksService.RunComplianceCheckAsync(bankId, lickSignature, ct));

    [HttpGet("{bankId}/rails")]
    public async Task<IActionResult> GetSupportedRails(string bankId, CancellationToken ct) => Ok(await _banksService.GetSupportedRailsAsync(bankId, ct));

    [HttpGet("health")]
    public async Task<IActionResult> Health() => Ok(new { healthy = await _banksService.GetHealthAsync(), module = "Banks", version = "7.7.7" });
}
