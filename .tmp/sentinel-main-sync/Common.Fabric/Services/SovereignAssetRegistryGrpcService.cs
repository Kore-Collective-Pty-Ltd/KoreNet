using Grpc.Core;
using Common.Fabric.Protos;
using static Common.Fabric.Protos.SovereignAssetRegistryService;

namespace Common.Fabric.Services;

/// <summary>
/// gRPC adapter for SovereignAssetRegistryService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class SovereignAssetRegistryGrpcService : SovereignAssetRegistryServiceBase
{
    private readonly ISovereignAssetRegistryService _service;
    private readonly ILogger<SovereignAssetRegistryGrpcService> _logger;

    public SovereignAssetRegistryGrpcService(ISovereignAssetRegistryService service, ILogger<SovereignAssetRegistryGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<SovereignRegistryResponse> RegisterSovereignAsset(SovereignRegistryRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.AssetKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "AssetKoreId is required."));
        if (string.IsNullOrWhiteSpace(request.Jurisdiction))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Jurisdiction is required."));

        try
        {
            var result = await _service.RegisterSovereignAssetAsync(
                request.AssetKoreId, request.Jurisdiction, request.AssetClass, request.SovereignAuthority);
            return new SovereignRegistryResponse
            {
                SovereignRegistryKoreId = result.SovereignRegistryKoreId,
                Success = result.Success,
                SovereignHash = result.SovereignHash ?? string.Empty,
                LegalProof = result.LegalProof ?? string.Empty,
                MultiJurisdictionalRecognition = result.MultiJurisdictionalRecognition,
                StatusMessage = result.StatusMessage ?? string.Empty
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "RegisterSovereignAsset failed for {AssetKoreId}", request.AssetKoreId);
            throw new RpcException(new Status(StatusCode.Internal, $"RegisterSovereignAsset failed: {ex.Message}"));
        }
    }

    public override async Task<AssetRegistryResponse> GetAssetRegistry(AssetRegistryRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.SovereignRegistryKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "SovereignRegistryKoreId is required."));

        try
        {
            var result = await _service.GetAssetRegistryAsync(request.SovereignRegistryKoreId);
            if (result is null)
                throw new RpcException(new Status(StatusCode.NotFound, $"Sovereign registry '{request.SovereignRegistryKoreId}' not found."));
            return new AssetRegistryResponse
            {
                SovereignRegistryKoreId = result.SovereignRegistryKoreId,
                Success = true,
                StatusMessage = "OK"
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetAssetRegistry failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetAssetRegistry failed: {ex.Message}"));
        }
    }

    public override async Task<MultiJurisdictionalResponse> ProcessMultiJurisdictionalAsset(MultiJurisdictionalRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.AssetKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "AssetKoreId is required."));

        try
        {
            var result = await _service.ProcessMultiJurisdictionalAssetAsync(request.AssetKoreId, request.Jurisdictions.ToList());
            return new MultiJurisdictionalResponse { Success = result.Success, ProcessingId = result.ProcessingId, StatusMessage = result.StatusMessage };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ProcessMultiJurisdictionalAsset failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ProcessMultiJurisdictionalAsset failed: {ex.Message}"));
        }
    }

    public override async Task<SovereignFundResponse> ConnectToSovereignFund(SovereignFundRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.AssetKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "AssetKoreId is required."));

        try
        {
            var result = await _service.ConnectToSovereignFundAsync(request.AssetKoreId, request.FundCode);
            return new SovereignFundResponse { Success = result.Success, ConnectionId = result.ConnectionId, StatusMessage = result.StatusMessage };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ConnectToSovereignFund failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ConnectToSovereignFund failed: {ex.Message}"));
        }
    }

    public override async Task<SovereignRegistriesResponse> GetAll155SovereignRegistries(Empty request, ServerCallContext context)
    {
        try
        {
            var registries = await _service.GetAll155SovereignRegistriesAsync();
            var response = new SovereignRegistriesResponse { TotalCount = registries.Count };
            foreach (var r in registries)
                response.Registries.Add(new SovereignRegistryEntry { RegistryId = r.RegistryId, Jurisdiction = r.Jurisdiction, Status = r.Status });
            return response;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetAll155SovereignRegistries failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetAll155SovereignRegistries failed: {ex.Message}"));
        }
    }
}
