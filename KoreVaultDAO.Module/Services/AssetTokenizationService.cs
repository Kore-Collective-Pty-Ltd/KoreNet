using System;
using System.Threading.Tasks;
using Kore.VaultDAO;
using Grpc.Core;
using Microsoft.Extensions.Logging;

namespace KoreVaultDAO.Module.Services
{
    public class AssetTokenizationGrpcService : AssetTokenizationService.AssetTokenizationServiceBase
    {
        private readonly ILogger<AssetTokenizationGrpcService> _logger;

        public AssetTokenizationGrpcService(ILogger<AssetTokenizationGrpcService> logger)
        {
            _logger = logger;
        }

        public override async Task<AssetTokenizationResponse> TokenizeAsset(
            AssetTokenizationRequest request,
            ServerCallContext context)
        {
            try
            {
                _logger.LogInformation(
                    "TokenizeAsset called for asset_id={AssetId}, owner_id={OwnerId}",
                    request.AssetId,
                    request.OwnerId);

                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

                var response = new AssetTokenizationResponse
                {
                    Status = "completed",
                    TokenId = tokenId,
                    Message = "Asset successfully tokenized"
                };

                _logger.LogInformation(
                    "Asset tokenized successfully: token_id={TokenId}",
                    tokenId);

                return await Task.FromResult(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error tokenizing asset: {Message}", ex.Message);

                return new AssetTokenizationResponse
                {
                    Status = "failed",
                    TokenId = string.Empty,
                    Message = $"Tokenization failed: {ex.Message}"
                };
            }
        }
    }
}
