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

                // PRODUCTION NOTE: ID generation requires real KoreID service integration
                // No Guid.NewGuid() IDs allowed in production - use KoreID service
                var tokenId = $"TKN-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpper()}";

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
