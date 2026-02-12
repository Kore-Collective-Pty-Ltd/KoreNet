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
                var tokenId = $"TOKEN-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
                
                _logger.LogInformation(
                    "TokenizeAsset called for asset_id={AssetId}, owner_id={OwnerId}",
                    request.AssetId,
                    request.OwnerId);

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
