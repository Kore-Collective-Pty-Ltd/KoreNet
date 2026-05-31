using Grpc.Core;
using Common.Fabric.Protos;
using static Common.Fabric.Protos.AlphaOmegaMirrorSyncService;

namespace Common.Fabric.Services;

/// <summary>
/// gRPC adapter for AlphaOmegaMirrorSyncService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class AlphaOmegaMirrorSyncGrpcService : AlphaOmegaMirrorSyncServiceBase
{
    private readonly IAlphaOmegaMirrorSyncService _service;
    private readonly ILogger<AlphaOmegaMirrorSyncGrpcService> _logger;

    public AlphaOmegaMirrorSyncGrpcService(IAlphaOmegaMirrorSyncService service, ILogger<AlphaOmegaMirrorSyncGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<AlphaOmegaSyncResponse> InitializeAlphaOmegaSync(AlphaOmegaSyncRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.AssetKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "AssetKoreId is required."));
        if (string.IsNullOrWhiteSpace(request.VaultKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "VaultKoreId is required."));

        try
        {
            var result = await _service.InitializeAlphaOmegaSyncAsync(
                request.AssetKoreId, request.VaultKoreId, request.SovereignFundKoreId, request.SyncType);
            return new AlphaOmegaSyncResponse
            {
                SyncKoreId = result.SyncKoreId,
                Success = result.Success,
                GenesisBlockHash = result.GenesisBlockHash ?? string.Empty,
                SovereignFundMirrorHash = result.SovereignFundMirrorHash ?? string.Empty,
                VaultTimelineIndex = result.VaultTimelineIndex,
                AssetTimelineMapping = result.AssetTimelineMapping ?? string.Empty,
                StatusMessage = result.StatusMessage ?? string.Empty
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "InitializeAlphaOmegaSync failed for {AssetKoreId}", request.AssetKoreId);
            throw new RpcException(new Status(StatusCode.Internal, $"InitializeAlphaOmegaSync failed: {ex.Message}"));
        }
    }

    public override async Task<GenesisBlockLinkResponse> LinkToGenesisBlock(GenesisBlockLinkRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.AssetKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "AssetKoreId is required."));

        try
        {
            var result = await _service.LinkToGenesisBlockAsync(request.AssetKoreId, request.BlockchainNetwork);
            return new GenesisBlockLinkResponse { LinkKoreId = result.LinkKoreId, GenesisBlockHash = result.GenesisBlockHash, LinkProof = result.LinkProof };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "LinkToGenesisBlock failed");
            throw new RpcException(new Status(StatusCode.Internal, $"LinkToGenesisBlock failed: {ex.Message}"));
        }
    }

    public override async Task<SovereignFundMirrorResponse> MirrorSovereignFund(SovereignFundMirrorRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.SovereignFundKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "SovereignFundKoreId is required."));

        try
        {
            var result = await _service.MirrorSovereignFundAsync(request.SovereignFundKoreId, request.MirrorType);
            return new SovereignFundMirrorResponse { MirrorId = result.MirrorId, Success = result.Success, MirrorHash = result.MirrorHash, StatusMessage = result.StatusMessage };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "MirrorSovereignFund failed");
            throw new RpcException(new Status(StatusCode.Internal, $"MirrorSovereignFund failed: {ex.Message}"));
        }
    }

    public override async Task<VaultTimelineResponse> CreateVaultTimeline(VaultTimelineRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.VaultKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "VaultKoreId is required."));

        try
        {
            var result = await _service.CreateVaultTimelineAsync(request.VaultKoreId, request.TimelineType);
            return new VaultTimelineResponse { TimelineId = result.TimelineId, Success = result.Success, TimelineIndex = result.TimelineIndex, StatusMessage = result.StatusMessage };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "CreateVaultTimeline failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CreateVaultTimeline failed: {ex.Message}"));
        }
    }

    public override async Task<AssetTimelineMappingResponse> MapAssetTimeline(AssetTimelineMappingRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.AssetKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "AssetKoreId is required."));

        try
        {
            var result = await _service.MapAssetTimelineAsync(request.AssetKoreId, request.TimelineId, request.MappingType);
            return new AssetTimelineMappingResponse { MappingId = result.MappingId, Success = result.Success, MappingHash = result.MappingHash, StatusMessage = result.StatusMessage };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "MapAssetTimeline failed");
            throw new RpcException(new Status(StatusCode.Internal, $"MapAssetTimeline failed: {ex.Message}"));
        }
    }
}
