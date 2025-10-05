using System;
using System.Threading.Tasks;
using Company.Protos;
using Grpc.Core;
using Microsoft.Extensions.Logging;

namespace KoreVaultDAO.Module.Services
{
    public class AssetTokenizationService : Company.Protos.AssetTokenizationService.AssetTokenizationServiceBase
    {
        private readonly ILogger<AssetTokenizationService> _logger;

        public AssetTokenizationService(ILogger<AssetTokenizationService> logger)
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

                var tokenId = $"TOKEN-{Guid.NewGuid():N}"[..16];

                var response = new AssetTokenizationResponse
                {
                    Status = TokenizationStatus.Completed,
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
                    Status = TokenizationStatus.Failed,
                    TokenId = string.Empty,
                    Message = $"Tokenization failed: {ex.Message}"
                };
            }
        }
    }
}
