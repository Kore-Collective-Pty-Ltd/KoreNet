using Grpc.Core;
using GenesisBlock07.Module.Protos;
using Microsoft.Extensions.Logging;

namespace GenesisBlock07.Module.Services;

public class GenesisBlock07GrpcService : Protos.GenesisBlock07Service.GenesisBlock07ServiceBase
{
    private readonly IGenesisBlock07Service _service;
    private readonly ILogger<GenesisBlock07GrpcService> _logger;

    public GenesisBlock07GrpcService(
        IGenesisBlock07Service service,
        ILogger<GenesisBlock07GrpcService> logger)
    {
        _service = service;
        _logger = logger;
    }

    public override async Task<Protos.CreateGenesisBlockResponse> CreateGenesisBlock(
        Protos.CreateGenesisBlockRequest request, ServerCallContext context)
    {
        try
        {

            var metadata = request.Metadata.ToDictionary(kvp => kvp.Key, kvp => kvp.Value);
            var result = await _service.CreateGenesisBlockAsync(
                new Services.CreateGenesisBlockRequest(
                    request.BlockId, request.CommanderAddress, request.OperatorAddress,
                    request.TreasurerAddress, request.Network, request.LickSignature,
                    request.LickTimestamp, metadata),
                context.CancellationToken);

            return new Protos.CreateGenesisBlockResponse
            {
                Success = result.Success,
                GenesisBlockHash = result.GenesisBlockHash ?? "",
                EpochId = result.EpochId ?? "",
                AnchorTxHash = result.AnchorTxHash ?? "",
                KoreId = result.KoreId ?? "",
                CreatedAt = result.CreatedAt.Ticks,
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "CreateGenesisBlock failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CreateGenesisBlock failed: {ex.Message}"));
        }
    }

    public override async Task<SealGenesisEpochResponse> SealGenesisEpoch(
        SealGenesisEpochRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.SealGenesisEpochAsync(
                new Services.SealEpochRequest(
                    request.EpochId, request.CommanderSignature, request.OperatorSignature,
                    request.TreasurerSignature, request.LickSignature, request.LickTimestamp),
                context.CancellationToken);

            return new SealGenesisEpochResponse
            {
                Success = result.Success,
                SealHash = result.SealHash ?? "",
                FinalityProof = result.FinalityProof ?? "",
                AnchorTxHash = result.AnchorTxHash ?? "",
                SealedAt = result.SealedAt.Ticks,
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "SealGenesisEpoch failed");
            throw new RpcException(new Status(StatusCode.Internal, $"SealGenesisEpoch failed: {ex.Message}"));
        }
    }

    public override async Task<GetGenesisStateResponse> GetGenesisState(
        GetGenesisStateRequest request, ServerCallContext context)
    {
        try
        {

            var state = await _service.GetGenesisStateAsync(request.EpochId, context.CancellationToken);

            var response = new GetGenesisStateResponse
            {
                Success = true,
                EpochId = state.EpochId,
                State = state.State,
                GenesisBlockHash = state.GenesisBlockHash ?? "",
                SealHash = state.SealHash ?? "",
                SignatoryCount = state.SignatoryCount,
                RequiredSignatures = state.RequiredSignatures,
                CreatedAt = state.CreatedAt.Ticks,
                SealedAt = state.SealedAt?.Ticks ?? 0
            };

            foreach (var sig in state.Signatories)
            {
                response.Signatories.Add(new SignatoryInfo
                {
                    SignatoryId = sig.SignatoryId,
                    Address = sig.Address,
                    Role = sig.Role,
                    PublicKey = sig.PublicKey,
                    HasSigned = sig.HasSigned,
                    RegisteredAt = sig.RegisteredAt.Ticks
                });
            }

            foreach (var anchor in state.LedgerAnchors)
            {
                response.LedgerAnchors.Add(anchor.Key, anchor.Value);
            }

            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetGenesisState failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetGenesisState failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.RegisterSignatoryResponse> RegisterSignatory(
        Protos.RegisterSignatoryRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.RegisterSignatoryAsync(
                new Services.RegisterSignatoryRequest(
                    request.EpochId, request.SignatoryAddress, request.Role,
                    request.PublicKey, request.LickSignature, request.LickTimestamp),
                context.CancellationToken);

            return new Protos.RegisterSignatoryResponse
            {
                Success = result.Success,
                SignatoryId = result.SignatoryId ?? "",
                RegistrationTxHash = result.RegistrationTxHash ?? "",
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "RegisterSignatory failed");
            throw new RpcException(new Status(StatusCode.Internal, $"RegisterSignatory failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.AuthorizeOperationResponse> AuthorizeOperation(
        Protos.AuthorizeOperationRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.AuthorizeOperationAsync(
                new Services.AuthorizeOperationRequest(
                    request.EpochId, request.OperationType, request.OperationPayload,
                    request.SignatorySignatures.ToList(), request.LickSignature, request.LickTimestamp),
                context.CancellationToken);

            return new Protos.AuthorizeOperationResponse
            {
                Success = result.Success,
                AuthorizationId = result.AuthorizationId ?? "",
                OperationTxHash = result.OperationTxHash ?? "",
                SignaturesCollected = result.SignaturesCollected,
                SignaturesRequired = result.SignaturesRequired,
                FullyAuthorized = result.FullyAuthorized,
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "AuthorizeOperation failed");
            throw new RpcException(new Status(StatusCode.Internal, $"AuthorizeOperation failed: {ex.Message}"));
        }
    }

    public override async Task<GetLedgerAnchorResponse> GetLedgerAnchor(
        GetLedgerAnchorRequest request, ServerCallContext context)
    {
        try
        {

            var anchor = await _service.GetLedgerAnchorAsync(
                request.EpochId, request.Layer, context.CancellationToken);

            return new GetLedgerAnchorResponse
            {
                Success = true,
                AnchorHash = anchor.AnchorHash,
                Layer = anchor.Layer,
                AnchorTxHash = anchor.AnchorTxHash,
                AnchoredAt = anchor.AnchoredAt.Ticks
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetLedgerAnchor failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetLedgerAnchor failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.InitializeMoneySupplyLayerResponse> InitializeMoneySupplyLayer(
        Protos.InitializeMoneySupplyLayerRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.InitializeMoneySupplyLayerAsync(
                new Services.InitializeMoneySupplyLayerRequest(
                    request.EpochId, request.Layer, decimal.Parse(request.InitialSupply),
                    request.Currency, request.LickSignature, request.LickTimestamp),
                context.CancellationToken);

            return new Protos.InitializeMoneySupplyLayerResponse
            {
                Success = result.Success,
                LayerId = result.LayerId ?? "",
                AnchorTxHash = result.AnchorTxHash ?? "",
                InitialSupply = result.InitialSupply.ToString(),
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "InitializeMoneySupplyLayer failed");
            throw new RpcException(new Status(StatusCode.Internal, $"InitializeMoneySupplyLayer failed: {ex.Message}"));
        }
    }

    public override Task<HealthResponse> GetHealthStatus(HealthRequest request, ServerCallContext context)
    {
        return Task.FromResult(new HealthResponse
        {
            Status = "healthy",
            Version = "7.7.7",
            Module = "GenesisBlock07",
            ProductionReady = false,
            Timestamp = DateTime.UtcNow.Ticks
        });
    }
}
