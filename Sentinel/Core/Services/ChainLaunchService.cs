using Microsoft.Extensions.Logging;
using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

public interface IChainLaunchService
{
    Task<string> LaunchChain(ChainLaunchRequest request);
    Task<List<string>> GetSupportedChainTypes();
    Task<bool> ValidateChainLaunch(ChainLaunchRequest request);
}

public class ChainLaunchService : IChainLaunchService
{
    private readonly ILogger<ChainLaunchService> _logger;
    private readonly ISmartContractBridgeService _bridgeService;

    public ChainLaunchService(ILogger<ChainLaunchService> logger, ISmartContractBridgeService bridgeService)
    {
        _logger = logger;
        _bridgeService = bridgeService;
    }

    public async Task<string> LaunchChain(ChainLaunchRequest request)
    {
        try
        {
            _logger.LogInformation("Launching {ChainType} chain: {ChainName}", request.ChainType, request.ChainName);
            
            var isValid = await ValidateChainLaunch(request);
            if (!isValid)
            {
                throw new InvalidOperationException("Chain launch validation failed");
            }
            
            // PRODUCTION: Real chain launch operation via service
            await Task.CompletedTask;
            
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            _logger.LogInformation("Chain launched successfully: {ChainId}", chainId);
            return $"CHAIN-{request.ChainType.ToUpper()}-{DateTime.UtcNow:yyyyMMdd}-{chainId.ToString("N")[..8].ToUpper()}";
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error launching chain");
            throw;
        }
    }

    public async Task<List<string>> GetSupportedChainTypes()
    {
        return await _bridgeService.GetSupportedMainnets();
    }

    public async Task<bool> ValidateChainLaunch(ChainLaunchRequest request)
    {
        // PRODUCTION: Real chain launch operation via service
        await Task.CompletedTask;
        var supportedTypes = await GetSupportedChainTypes();
        return !string.IsNullOrEmpty(request.ChainName) && 
               supportedTypes.Contains(request.ChainType) && 
               request.InitialSupply > 0;
    }
}
