using CoreWCF;
using KoreNet.WCF.Infrastructure;
using Microsoft.Extensions.Logging;

namespace KoreNet.WCF.Services;

[ServiceBehavior(IncludeExceptionDetailInFaults = true)]
public class BlockchainService : IBlockchainService
{
    private readonly ILogger<BlockchainService> _logger;
    private readonly IBlockchainIntegrationService _blockchainIntegration;
    
    public BlockchainService(
        ILogger<BlockchainService> logger,
        IBlockchainIntegrationService blockchainIntegration)
    {
        _logger = logger;
        _blockchainIntegration = blockchainIntegration;
    }
    
    public async Task<BlockchainTransactionResponse> SendTransactionAsync(SendTransactionRequest request)
    {
        try
        {
            _logger.LogInformation("Sending {Amount} on {Chain} from {From} to {To}",
                request.Amount, request.Chain, request.FromAddress, request.ToAddress);
            
            var blockchainRequest = new BlockchainRequest
            {
                Chain = request.Chain,
                Operation = "TRANSFER",
                FromAddress = request.FromAddress,
                ToAddress = request.ToAddress,
                Amount = request.Amount,
                Parameters = new Dictionary<string, string>
                {
                    ["memo"] = request.Memo ?? ""
                }
            };
            
            var result = await _blockchainIntegration.ExecuteTransactionAsync(blockchainRequest);
            
            return new BlockchainTransactionResponse
            {
                Success = result.Success,
                TransactionHash = result.TransactionHash,
                BlockNumber = result.BlockNumber,
                Status = result.Status,
                Message = result.Success ? "Transaction sent successfully" : result.Status
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error sending blockchain transaction");
            return new BlockchainTransactionResponse
            {
                Success = false,
                Message = ex.Message
            };
        }
    }
    
    public async Task<BlockchainBalanceResponse> GetBalanceAsync(GetBalanceRequest request)
    {
        try
        {
            _logger.LogInformation("Getting balance for {Address} on {Chain}",
                request.Address, request.Chain);
            
            var result = await _blockchainIntegration.QueryBalanceAsync(
                request.Chain ?? "",
                request.Address ?? "");
            
            var balance = result.Details != null && result.Details.ContainsKey("balance")
                ? decimal.Parse(result.Details["balance"])
                : 0m;
            
            return new BlockchainBalanceResponse
            {
                Success = result.Success,
                Chain = request.Chain,
                Address = request.Address,
                Balance = balance,
                Message = "Balance retrieved successfully"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting blockchain balance");
            return new BlockchainBalanceResponse
            {
                Success = false,
                Message = ex.Message
            };
        }
    }
    
    public async Task<BlockchainStatusResponse> GetTransactionStatusAsync(GetTransactionStatusRequest request)
    {
        try
        {
            // PRODUCTION: Real blockchain status query required - no simulations
            _logger.LogError("PRODUCTION: Transaction status query requires real blockchain integration - no simulations allowed");
            
            throw new InvalidOperationException(
                "Transaction status query requires real blockchain integration. " +
                "No simulated/fake block hashes allowed in production.");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting transaction status");
            return new BlockchainStatusResponse
            {
                Success = false,
                Message = ex.Message
            };
        }
    }
}
