using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services;
using Sentinel.Core.Models;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class BridgeController : ControllerBase
{
    private readonly ILogger<BridgeController> _logger;
    private readonly ISmartContractBridgeService _bridgeService;

    public BridgeController(ILogger<BridgeController> logger, ISmartContractBridgeService bridgeService)
    {
        _logger = logger;
        _bridgeService = bridgeService;
    }

    [HttpPost("deploy")]
    public async Task<IActionResult> DeployBridge([FromBody] BridgeDeploymentRequest request)
    {
        try
        {
            var contractAddress = await _bridgeService.DeployBridge(request);
            return Ok(new { ContractAddress = contractAddress, Status = "Deployed" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error deploying bridge");
            return StatusCode(500, new { error = "Bridge deployment failed" });
        }
    }

    [HttpGet("mainnets")]
    public async Task<IActionResult> GetSupportedMainnets()
    {
        try
        {
            var mainnets = await _bridgeService.GetSupportedMainnets();
            return Ok(new { SupportedMainnets = mainnets, Count = mainnets.Count });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving supported mainnets");
            return StatusCode(500, new { error = "Failed to retrieve mainnets" });
        }
    }

    [HttpGet("validators/{chainName}")]
    public async Task<IActionResult> GetValidators(string chainName)
    {
        try
        {
            var validators = await _bridgeService.GetValidators(chainName);
            return Ok(new { ChainName = chainName, Validators = validators, Count = validators.Count });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving validators for {ChainName}", chainName);
            return StatusCode(500, new { error = "Failed to retrieve validators" });
        }
    }

    [HttpPost("deploy-node")]
    public async Task<IActionResult> DeployNode([FromBody] BridgeNodeRequest request)
    {
        try
        {
            var node = await _bridgeService.DeployNode(request.ChainName, request.NodeType);
            return Ok(new { Node = node, Status = "Deployed" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error deploying bridge node");
            return StatusCode(500, new { error = "Node deployment failed" });
        }
    }

    [HttpPost("validate/{contractAddress}")]
    public async Task<IActionResult> ValidateBridge(string contractAddress)
    {
        try
        {
            var isValid = await _bridgeService.ValidateBridge(contractAddress);
            return Ok(new { ContractAddress = contractAddress, IsValid = isValid });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating bridge");
            return StatusCode(500, new { error = "Bridge validation failed" });
        }
    }
}
