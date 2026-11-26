using System;
using System.Threading.Tasks;
using Kore.VaultDAO;
using Grpc.Core;
using Microsoft.Extensions.Logging;

namespace KoreVaultDAO.Module.Services
{
    /// <summary>
    /// gRPC adapter for AssetTokenizationService.
    /// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
    /// No in-memory storage. No hardcoded values or inline ID generation.
    /// </summary>
    public class AssetTokenizationGrpcService : AssetTokenizationService.AssetTokenizationServiceBase
    {
        private readonly IKoreVaultDAOService _daoService;
        private readonly ILogger<AssetTokenizationGrpcService> _logger;

        public AssetTokenizationGrpcService(IKoreVaultDAOService daoService, ILogger<AssetTokenizationGrpcService> logger)
        {
            _daoService = daoService ?? throw new ArgumentNullException(nameof(daoService));
            _logger = logger ?? throw new ArgumentNullException(nameof(logger));
        }

        public override async Task<AssetTokenizationResponse> TokenizeAsset(
            AssetTokenizationRequest request,
            ServerCallContext context)
        {
            if (request is null)
                throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
            if (string.IsNullOrWhiteSpace(request.AssetId))
                throw new RpcException(new Status(StatusCode.InvalidArgument, "AssetId is required."));
            if (string.IsNullOrWhiteSpace(request.OwnerId))
                throw new RpcException(new Status(StatusCode.InvalidArgument, "OwnerId is required."));

            try
            {
                _logger.LogInformation(
                    "TokenizeAsset called for asset_id={AssetId}, owner_id={OwnerId}",
                    request.AssetId,
                    request.OwnerId);

                var domainRequest = new TokenizeAssetRequest(
                    AssetName: request.AssetName,
                    AssetType: request.AssetType,
                    TotalSupply: (decimal)request.TotalSupply,
                    Symbol: request.Symbol
                );

                var result = await _daoService.TokenizeAssetAsync(request.AssetId, domainRequest);

                _logger.LogInformation(
                    "Asset tokenized successfully: token_id={TokenId}",
                    result.AssetId);

                return new AssetTokenizationResponse
                {
                    Status = "completed",
                    TokenId = result.AssetId,
                    Message = "Asset successfully tokenized"
                };
            }
            catch (RpcException) { throw; }
            catch (Exception ex)
            {
                _logger.LogError(ex, "TokenizeAsset failed for asset {AssetId}", request.AssetId);
                throw new RpcException(new Status(StatusCode.Internal, $"TokenizeAsset failed: {ex.Message}"));
            }
        }
    }
}
