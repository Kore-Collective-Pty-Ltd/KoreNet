using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using NFT.Module.Services;

namespace NFT.Module.Controllers;

[ApiController]
[Route("api/v1/nft")]
[Authorize]
public class NFTController : ControllerBase
{
    private readonly INFTService _service;
    private readonly ILogger<NFTController> _logger;

    public NFTController(INFTService service, ILogger<NFTController> logger)
    {
        _service = service;
        _logger = logger;
    }

    [HttpPost("mint")]
    public async Task<IActionResult> MintNFTAsync([FromBody] MintNFTRequest request)
    {
        var result = await _service.MintNFTAsync(request);
        return Ok(result);
    }

    [HttpPost("transfer")]
    public async Task<IActionResult> TransferNFTAsync(string? tokenId = null, string? fromAddress = null, string? toAddress = null, string? chain = null, string? lickSignature = null)
    {
        var result = await _service.TransferNFTAsync(tokenId, fromAddress, toAddress, chain, lickSignature);
        return Ok(result);
    }

    [HttpPost("burn")]
    public async Task<IActionResult> BurnNFTAsync(string? tokenId = null, string? ownerAddress = null, string? chain = null, string? lickSignature = null)
    {
        var result = await _service.BurnNFTAsync(tokenId, ownerAddress, chain, lickSignature);
        return Ok(result);
    }

    [HttpGet("{tokenId}")]
    public async Task<IActionResult> GetNFTAsync([FromRoute] string tokenId, string? chain = null)
    {
        var result = await _service.GetNFTAsync(tokenId, chain);
        return Ok(result);
    }

    [HttpGet("owner/{ownerAddress}")]
    public async Task<IActionResult> GetNFTsByOwnerAsync([FromRoute] string ownerAddress, string? chain = null, int limit = 100)
    {
        var result = await _service.GetNFTsByOwnerAsync(ownerAddress, chain, limit);
        return Ok(result);
    }

    [HttpPost("contracts/deploy")]
    public async Task<IActionResult> DeployNFTContractAsync([FromBody] NFTContractDeployRequest request)
    {
        var result = await _service.DeployNFTContractAsync(request);
        return Ok(result);
    }

    [HttpPut("{tokenId}/metadata")]
    public async Task<IActionResult> SetNFTMetadataAsync([FromRoute] string tokenId, [FromBody] Dictionary<string, object> metadata, [FromQuery] string? chain = null)
    {
        var result = await _service.SetNFTMetadataAsync(tokenId, metadata, chain);
        return Ok(result);
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public async Task<IActionResult> GetHealthAsync()
    {
        var healthy = await _service.GetHealthAsync();
        return healthy ? Ok(new { status = "healthy", version = "7.7.7" }) : StatusCode(503);
    }
}