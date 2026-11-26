using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using TokenLaunch.Module.Services;

namespace TokenLaunch.Module.Controllers;

[ApiController]
[Route("api/v1/tokens")]
[Authorize]
public class TokenLaunchController : ControllerBase
{
    private readonly ITokenLaunchService _service;
    private readonly ILogger<TokenLaunchController> _logger;

    public TokenLaunchController(ITokenLaunchService service, ILogger<TokenLaunchController> logger)
    {
        _service = service;
        _logger = logger;
    }

    [HttpPost("launch")]
    public async Task<IActionResult> LaunchTokenAsync([FromBody] TokenLaunchRequest request)
    {
        var result = await _service.LaunchTokenAsync(request);
        return Ok(result);
    }

    [HttpPost("coins/launch")]
    public async Task<IActionResult> LaunchCoinAsync([FromBody] CoinLaunchRequest request)
    {
        var result = await _service.LaunchCoinAsync(request);
        return Ok(result);
    }

    [HttpPost("mint")]
    public async Task<IActionResult> MintTokensAsync(string? tokenAddress = null, decimal amount = 0, string? recipientAddress = null, string? chain = null, string? lickSignature = null)
    {
        var result = await _service.MintTokensAsync(tokenAddress, amount, recipientAddress, chain, lickSignature);
        return Ok(result);
    }

    [HttpPost("burn")]
    public async Task<IActionResult> BurnTokensAsync(string? tokenAddress = null, decimal amount = 0, string? chain = null, string? lickSignature = null)
    {
        var result = await _service.BurnTokensAsync(tokenAddress, amount, chain, lickSignature);
        return Ok(result);
    }

    [HttpGet("{tokenAddress}")]
    public async Task<IActionResult> GetTokenInfoAsync([FromRoute] string tokenAddress, string? chain = null)
    {
        var result = await _service.GetTokenInfoAsync(tokenAddress, chain);
        return Ok(result);
    }

    [HttpGet("")]
    public async Task<IActionResult> GetAllTokensAsync(string? chain = null)
    {
        var result = await _service.GetAllTokensAsync(chain);
        return Ok(result);
    }

    [HttpPost("deploy-multi-chain")]
    public async Task<IActionResult> DeployTokenAcrossChainsAsync([FromBody] MultiChainDeployRequest request)
    {
        var result = await _service.DeployTokenAcrossChainsAsync(request);
        return Ok(result);
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public async Task<IActionResult> GetHealthAsync()
    {
        var healthy = await _service.GetHealthAsync();
        return healthy
            ? Ok(new { status = "healthy", version = "7.7.7", evidence_basis = "LICK HMAC secret is configured, so outbound signed calls can be made; no upstream connectivity probe performed" })
            : StatusCode(503, new { status = "unhealthy", version = "7.7.7", evidence_basis = "LICK HMAC secret is not configured; every outbound call would fail to sign" });
    }
}