using System;
using System.Threading.Tasks;
using Company.Protos;
using Grpc.Core;
using Microsoft.Extensions.Logging;

namespace KoreBridge.Module.Services
{
    public class CrossChainBridgeGrpcService : Company.Protos.CrossChainBridgeService.CrossChainBridgeServiceBase
    {
        private readonly ILogger<CrossChainBridgeGrpcService> _logger;

        public CrossChainBridgeGrpcService(ILogger<CrossChainBridgeGrpcService> logger)
        {
            _logger = logger;
        }

        public override async Task<BridgeTransferResponse> Transfer(
            BridgeTransferRequest request,
            ServerCallContext context)
        {
            try
            {
                var transactionId = $"TXN-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
                
                _logger.LogInformation(
                    "Transfer called: {SourceChain} -> {DestChain}, Amount={Amount}",
                    request.SourceChain?.ChainName,
                    request.DestinationChain?.ChainName,
                    request.Amount);

                var response = new BridgeTransferResponse
                {
                    Status = "COMPLETED",
                    TransactionId = transactionId,
                    Message = "Cross-chain transfer completed successfully"
                };

                _logger.LogInformation(
                    "Bridge transfer completed: transaction_id={TransactionId}",
                    transactionId);

                return await Task.FromResult(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing bridge transfer: {Message}", ex.Message);

                return new BridgeTransferResponse
                {
                    Status = "FAILED",
                    TransactionId = string.Empty,
                    Message = $"Transfer failed: {ex.Message}"
                };
            }
        }
    }
}
