using Fabric.Data.Protos.Omniversal;
using Common.Fabric.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services;

public class EscrowIntegrationService : IEscrowIntegrationService
{
    private readonly IEscrowSmartContractService _escrowService;
    private readonly IConfiguration _configuration;
    private readonly ILogger<EscrowIntegrationService> _logger;

    public EscrowIntegrationService(
        IEscrowSmartContractService escrowService,
        IConfiguration configuration,
        ILogger<EscrowIntegrationService> logger)
    {
        _escrowService = escrowService;
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<EscrowLockResponse> LockFundsAsync(EscrowLockRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Locking escrow for VaultId: {VaultId}, Amount: {Amount} {Currency}", 
                request.VaultId, request.Amount, request.Currency);

            var escrowResult = await _escrowService.LockFundsAsync(
                request.VaultId,
                request.Amount,
                request.Currency,
                request.BeneficiaryId,
                request.ReleaseConditions.ToList(),
                ct);

            var response = new EscrowLockResponse
            {
                CorrelationId = request.CorrelationId,
                EscrowId = escrowResult.EscrowId,
                ContractAddress = escrowResult.SmartContractAddress,
                Status = escrowResult.IsLocked ? "LOCKED" : "FAILED",
                LockTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
                TransactionHash = escrowResult.BlockchainTxHash
            };

            _logger.LogInformation("Escrow locked successfully: {EscrowId}", response.EscrowId);
            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Escrow lock failed for VaultId: {VaultId}", request.VaultId);
            return new EscrowLockResponse
            {
                CorrelationId = request.CorrelationId,
                Status = "FAILED"
            };
        }
    }

    public async Task<EscrowReleaseResponse> ReleaseFundsAsync(EscrowReleaseRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Releasing escrow: {EscrowId}", request.EscrowId);

            var releaseResult = await _escrowService.ReleaseFundsAsync(
                request.EscrowId,
                request.Signatures.ToList(),
                request.ReleaseCode,
                ct);

            var response = new EscrowReleaseResponse
            {
                CorrelationId = request.CorrelationId,
                Success = releaseResult.IsReleased,
                Status = releaseResult.IsReleased ? "RELEASED" : "FAILED",
                ReleaseTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
                TransactionHash = releaseResult.BlockchainTxHash,
                ErrorMessage = releaseResult.ErrorMessage
            };

            _logger.LogInformation("Escrow release result: {Status}", response.Status);
            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Escrow release failed for EscrowId: {EscrowId}", request.EscrowId);
            return new EscrowReleaseResponse
            {
                CorrelationId = request.CorrelationId,
                Success = false,
                Status = "FAILED",
                ErrorMessage = ex.Message
            };
        }
    }
}
