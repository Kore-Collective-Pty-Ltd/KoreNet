using Grpc.Core;
using Microsoft.Extensions.Logging;
using Common.Fabric.Protos;
using static Common.Fabric.Protos.SovereignAssetRegistryService;

// Common.Fabric.Services declares domain POCOs with the same simple names as the
// generated proto messages (SovereignRegistryRequest, AssetRegistryResponse, ...).
// Declaring this adapter in that namespace made those POCOs win name resolution over
// the `using Common.Fabric.Protos` import, so the overrides did not match the
// generated base class. Sitting outside that namespace lets the proto types bind, and
// the domain interface is pulled in by alias rather than by importing the whole
// namespace (which would reintroduce the collision).
using ISovereignAssetRegistryService = Common.Fabric.Services.ISovereignAssetRegistryService;
using DomainRegistryRequest = Common.Fabric.Services.SovereignRegistryRequest;
using DomainMultiJurisdictionalRequest = Common.Fabric.Services.MultiJurisdictionalRequest;
using DomainSovereignFundRequest = Common.Fabric.Services.SovereignFundRequest;
using DomainRegistryInfo = Common.Fabric.Services.SovereignRegistryInfo;
using DomainJurisdictionalApproval = Common.Fabric.Services.JurisdictionalApproval;

namespace Common.Fabric.Grpc;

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
            var result = await _service.RegisterSovereignAssetAsync(new DomainRegistryRequest
            {
                AssetKoreId = request.AssetKoreId,
                Jurisdiction = request.Jurisdiction,
                AssetClass = request.AssetClass,
                SovereignAuthority = request.SovereignAuthority
            });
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
                Success = result.Success,
                RegistryInfo = ToProto(result.RegistryInfo),
                StatusMessage = result.StatusMessage ?? string.Empty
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
            var result = await _service.ProcessMultiJurisdictionalAssetAsync(new DomainMultiJurisdictionalRequest
            {
                AssetKoreId = request.AssetKoreId,
                Jurisdictions = request.Jurisdictions.ToList(),
                SovereignAuthorities = request.SovereignAuthorities.ToList()
            });
            var response = new MultiJurisdictionalResponse
            {
                ProcessKoreId = result.ProcessKoreId,
                Success = result.Success,
                TreatyValidation = result.TreatyValidation ?? string.Empty,
                LegalHarmonization = result.LegalHarmonization ?? string.Empty,
                StatusMessage = result.StatusMessage ?? string.Empty
            };
            foreach (var approval in result.JurisdictionalApprovals)
                response.JurisdictionalApprovals.Add(ToProto(approval));
            return response;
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
        if (string.IsNullOrWhiteSpace(request.SovereignFundKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "SovereignFundKoreId is required."));

        try
        {
            var result = await _service.ConnectToSovereignFundAsync(new DomainSovereignFundRequest
            {
                SovereignFundKoreId = request.SovereignFundKoreId,
                FundName = request.FundName,
                Jurisdiction = request.Jurisdiction,
                FundValue = request.FundValue,
                Currency = request.Currency
            });
            var response = new SovereignFundResponse
            {
                ConnectionKoreId = result.ConnectionKoreId,
                SovereignFundKoreId = result.SovereignFundKoreId,
                Success = result.Success,
                ConnectionStatus = result.ConnectionStatus ?? string.Empty,
                M1Claims = result.M1Claims,
                StatusMessage = result.StatusMessage ?? string.Empty
            };
            response.StructuredFacilities.AddRange(result.StructuredFacilities);
            return response;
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
            var response = new SovereignRegistriesResponse { TotalCount = registries.Count, Success = true, StatusMessage = "OK" };
            foreach (var r in registries)
                response.Registries.Add(ToProto(r));
            return response;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetAll155SovereignRegistries failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetAll155SovereignRegistries failed: {ex.Message}"));
        }
    }

    // Timestamps cross the wire as round-trip ("O") ISO 8601 so no precision or offset is lost.
    private static SovereignRegistryInfo ToProto(DomainRegistryInfo info)
    {
        var proto = new SovereignRegistryInfo
        {
            SovereignRegistryKoreId = info.SovereignRegistryKoreId ?? string.Empty,
            AssetKoreId = info.AssetKoreId ?? string.Empty,
            Jurisdiction = info.Jurisdiction ?? string.Empty,
            AssetClass = info.AssetClass ?? string.Empty,
            SovereignAuthority = info.SovereignAuthority ?? string.Empty,
            RegistrationTimestamp = info.RegistrationTimestamp.ToString("O"),
            Status = info.Status ?? string.Empty,
            ComplianceLevel = info.ComplianceLevel ?? string.Empty,
            LegalFramework = info.LegalFramework ?? string.Empty,
            SovereignHash = info.SovereignHash ?? string.Empty,
            LegalProof = info.LegalProof ?? string.Empty,
            MultiJurisdictionalRecognition = info.MultiJurisdictionalRecognition
        };
        proto.TreatyRecognition.AddRange(info.TreatyRecognition);
        return proto;
    }

    private static JurisdictionalApproval ToProto(DomainJurisdictionalApproval approval) => new()
    {
        ApprovalKoreId = approval.ApprovalKoreId ?? string.Empty,
        AssetKoreId = approval.AssetKoreId ?? string.Empty,
        Jurisdiction = approval.Jurisdiction ?? string.Empty,
        Approved = approval.Approved,
        ApprovalTimestamp = approval.ApprovalTimestamp.ToString("O"),
        LegalAuthority = approval.LegalAuthority ?? string.Empty,
        ComplianceStatus = approval.ComplianceStatus ?? string.Empty
    };
}
