using Grpc.Core;
using Microsoft.Extensions.Logging;
using Common.Fabric.Protos;
using static Common.Fabric.Protos.AlphaOmegaMirrorSyncService;

// See SovereignAssetRegistryGrpcService for why this adapter does not live in
// Common.Fabric.Services: that namespace's domain POCOs shadow the generated proto
// messages of the same name.
using IAlphaOmegaMirrorSyncService = Common.Fabric.Services.IAlphaOmegaMirrorSyncService;
using DomainSyncRequest = Common.Fabric.Services.AlphaOmegaSyncRequest;
using DomainGenesisBlockLinkRequest = Common.Fabric.Services.GenesisBlockLinkRequest;
using DomainSovereignFundMirrorRequest = Common.Fabric.Services.SovereignFundMirrorRequest;
using DomainVaultTimelineRequest = Common.Fabric.Services.VaultTimelineRequest;
using DomainAssetTimelineMappingRequest = Common.Fabric.Services.AssetTimelineMappingRequest;

namespace Common.Fabric.Grpc;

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
            var result = await _service.InitializeAlphaOmegaSyncAsync(new DomainSyncRequest
            {
                AssetKoreId = request.AssetKoreId,
                VaultKoreId = request.VaultKoreId,
                SovereignFundKoreId = request.SovereignFundKoreId,
                SyncType = request.SyncType
            });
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
            var result = await _service.LinkToGenesisBlockAsync(new DomainGenesisBlockLinkRequest
            {
                AssetKoreId = request.AssetKoreId,
                BlockchainNetwork = request.BlockchainNetwork
            });
            return new GenesisBlockLinkResponse
            {
                LinkKoreId = result.LinkKoreId,
                GenesisBlockHash = result.GenesisBlockHash ?? string.Empty,
                LinkProof = result.LinkProof ?? string.Empty,
                BlockchainAnchor = result.BlockchainAnchor ?? string.Empty,
                Success = result.Success,
                StatusMessage = result.StatusMessage ?? string.Empty
            };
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
            var result = await _service.MirrorSovereignFundAsync(new DomainSovereignFundMirrorRequest
            {
                SovereignFundKoreId = request.SovereignFundKoreId,
                FundValue = request.FundValue,
                Jurisdiction = request.Jurisdiction
            });
            return new SovereignFundMirrorResponse
            {
                MirrorKoreId = result.MirrorKoreId,
                MirrorHash = result.MirrorHash ?? string.Empty,
                ReserveMapping = result.ReserveMapping ?? string.Empty,
                ComplianceProof = result.ComplianceProof ?? string.Empty,
                Success = result.Success,
                StatusMessage = result.StatusMessage ?? string.Empty
            };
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
            var result = await _service.CreateVaultTimelineAsync(new DomainVaultTimelineRequest
            {
                VaultKoreId = request.VaultKoreId,
                TimelineType = request.TimelineType
            });
            return new VaultTimelineResponse
            {
                TimelineKoreId = result.TimelineKoreId,
                TimelineIndex = result.TimelineIndex,
                TimelineHash = result.TimelineHash ?? string.Empty,
                Success = result.Success,
                StatusMessage = result.StatusMessage ?? string.Empty
            };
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
            var result = await _service.MapAssetTimelineAsync(new DomainAssetTimelineMappingRequest
            {
                AssetKoreId = request.AssetKoreId,
                VaultTimelineIndex = request.VaultTimelineIndex
            });
            return new AssetTimelineMappingResponse
            {
                MappingKoreId = result.MappingKoreId,
                MappingHash = result.MappingHash ?? string.Empty,
                BlockchainAnchor = result.BlockchainAnchor ?? string.Empty,
                Success = result.Success,
                StatusMessage = result.StatusMessage ?? string.Empty
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "MapAssetTimeline failed");
            throw new RpcException(new Status(StatusCode.Internal, $"MapAssetTimeline failed: {ex.Message}"));
        }
    }
}
