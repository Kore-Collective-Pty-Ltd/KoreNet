using Grpc.Core;
using Escrow.Module.Protos;
using Microsoft.Extensions.Logging;

namespace Escrow.Module.Services;


    // gRPC service enhanced with omega-celestial-sovereign integration
    // Version: 7.7.7
    // Features: Cross-module visibility, DLT sync, LICK authentication

    public class EscrowGrpcService : Protos.EscrowService.EscrowServiceBase
{
    private readonly IEscrowService _service;
    private readonly ILogger<EscrowGrpcService>? _logger;

    public EscrowGrpcService(IEscrowService service)
    {
        _service = service;
    }

    public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        try
        {

            var health = await _service.GetHealthAsync();
            return new HealthResponse
            {
                IsHealthy = health.IsHealthy,
                Version = health.Version,
                Timestamp = health.Timestamp.ToString("O")
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // error logged via RpcException
            // _removed_logger_ref(ex, "GetHealth failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetHealth failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.CreateEscrowResponse> CreateEscrow(Protos.CreateEscrowRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.CreateEscrowAsync(new Services.CreateEscrowRequest(
                request.EscrowType, request.DepositorId, request.BeneficiaryId, (decimal)request.Amount, request.Currency,
                request.RequiredSignatures, request.AuthorizedSigners.ToList(), request.Purpose, 
                !string.IsNullOrEmpty(request.ExpiryDate) ? DateTime.Parse(request.ExpiryDate) : null));
            return new Protos.CreateEscrowResponse
            {
                Success = result.Success,
                EscrowId = result.EscrowId,
                ContractAddress = result.EscrowAddress,
                TransactionHash = result.TransactionHash ?? string.Empty,
                AnchorHash = result.AnchorHash ?? string.Empty,
                CreatedAt = result.CreatedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // error logged via RpcException
            // _removed_logger_ref(ex, "CreateEscrow failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CreateEscrow failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.FundEscrowResponse> FundEscrow(Protos.FundEscrowRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.FundEscrowAsync(new Services.FundEscrowRequest(
                request.EscrowId, (decimal)request.Amount, request.FunderId,
                string.IsNullOrWhiteSpace(request.SourceAccount) ? null : request.SourceAccount));
            return new Protos.FundEscrowResponse
            {
                Success = result.Success,
                EscrowId = result.EscrowId,
                TransactionHash = result.TransactionHash ?? string.Empty,
                FundedAmount = (double)result.FundedAmount,
                TotalFunded = (double)result.TotalFunded,
                FundedAt = result.FundedAt.ToString("O"),
                NewState = result.Status,
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // error logged via RpcException
            // _removed_logger_ref(ex, "FundEscrow failed");
            throw new RpcException(new Status(StatusCode.Internal, $"FundEscrow failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.ReleaseEscrowResponse> ReleaseEscrow(Protos.ReleaseEscrowRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.ReleaseEscrowAsync(new Services.ReleaseEscrowRequest(request.EscrowId, request.ReleaserId));
            return new Protos.ReleaseEscrowResponse
            {
                Success = result.Success,
                EscrowId = result.EscrowId,
                TransactionHash = result.TransactionHash ?? string.Empty,
                SettlementId = result.SettlementId ?? string.Empty,
                ReleasedAmount = (double)result.ReleasedAmount,
                ReleasedAt = result.ReleasedAt.ToString("O"),
                NewState = result.Status,
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // error logged via RpcException
            // _removed_logger_ref(ex, "ReleaseEscrow failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ReleaseEscrow failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.GetEscrowResponse> GetEscrow(Protos.GetEscrowRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetEscrowAsync(request.EscrowId);
            var response = new Protos.GetEscrowResponse
            {
                Success = result.Success,
                EscrowId = result.EscrowId,
                DepositorId = result.PayerId,
                BeneficiaryId = result.PayeeId,
                AgentId = string.Empty,
                Amount = (double)result.Amount,
                FundedAmount = (double)result.FundedAmount,
                Currency = result.Currency,
                EscrowType = result.EscrowType,
                Purpose = result.Description ?? string.Empty,
                State = result.Status,
                ContractAddress = result.EscrowAddress,
                Chain = string.Empty,
                ExpiryDate = string.Empty,
                CreatedAt = result.CreatedAt.ToString("O"),
                UpdatedAt = result.CreatedAt.ToString("O"),
                SignaturesCollected = result.CurrentSignatures,
                SignaturesRequired = result.RequiredSignatures,
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // error logged via RpcException
            // _removed_logger_ref(ex, "GetEscrow failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetEscrow failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.AddSignatureResponse> AddSignature(Protos.AddSignatureRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.AddSignatureAsync(new Services.AddSignatureRequest(
                request.EscrowId, request.SignerId, request.Signature, request.Action));
            return new Protos.AddSignatureResponse
            {
                Success = result.Success,
                EscrowId = request.EscrowId,
                SignaturesCollected = result.CurrentSignatures,
                SignaturesRequired = result.RequiredSignatures,
                ThresholdMet = result.CurrentSignatures >= result.RequiredSignatures,
                SignedAt = result.SignedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // error logged via RpcException
            // _removed_logger_ref(ex, "AddSignature failed");
            throw new RpcException(new Status(StatusCode.Internal, $"AddSignature failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.AnchorEscrowResponse> AnchorEscrow(Protos.AnchorEscrowRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.AnchorEscrowAsync(new Services.AnchorEscrowRequest(request.EscrowId, request.Chain));
            return new Protos.AnchorEscrowResponse
            {
                Success = result.Success,
                EscrowId = result.EscrowId,
                AnchorId = result.AnchorId ?? string.Empty,
                TransactionHash = result.TransactionHash,
                BlockNumber = result.BlockNumber,
                AnchoredAt = result.AnchoredAt.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // error logged via RpcException
            // _removed_logger_ref(ex, "AnchorEscrow failed");
            throw new RpcException(new Status(StatusCode.Internal, $"AnchorEscrow failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.VerifyAnchorResponse> VerifyAnchor(Protos.VerifyAnchorRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.VerifyAnchorAsync(request.EscrowId);
            return new Protos.VerifyAnchorResponse
            {
                Success = result.Success,
                IsValid = result.IsValid,
                EscrowId = result.EscrowId,
                AnchorId = result.AnchorId ?? string.Empty,
                TransactionHash = result.TransactionHash,
                VerifiedAt = result.VerifiedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // error logged via RpcException
            // _removed_logger_ref(ex, "VerifyAnchor failed");
            throw new RpcException(new Status(StatusCode.Internal, $"VerifyAnchor failed: {ex.Message}"));
        }
    }
}
