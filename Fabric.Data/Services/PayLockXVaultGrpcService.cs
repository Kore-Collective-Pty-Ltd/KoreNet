using Grpc.Core;
using Fabric.Data.Protos;
using static Fabric.Data.Protos.PayLockXVaultService;

namespace Fabric.Data.Services;

/// <summary>
/// gRPC adapter for PayLockXVaultService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class PayLockXVaultGrpcService : PayLockXVaultServiceBase
{
    private readonly IPayLockXVaultService _service;
    private readonly ILogger<PayLockXVaultGrpcService> _logger;

    public PayLockXVaultGrpcService(IPayLockXVaultService service, ILogger<PayLockXVaultGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<PairedWalletBalanceResponse> GetPairedWalletBalances(
        PairedWalletBalanceRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.VaultId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "VaultId is required."));
        if (request.WalletAddresses.Count == 0)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "At least one wallet address is required."));

        try
        {
            var result = await _service.GetPairedWalletBalancesAsync(
                request.VaultId,
                request.WalletAddresses.ToList(),
                request.WalletTypes.ToList(),
                request.IncludePending);

            var response = new PairedWalletBalanceResponse
            {
                Success = result.Success,
                VaultId = result.VaultId,
                TotalPairedBalanceUsd = result.TotalPairedBalanceUsd,
                Error = result.Error ?? string.Empty,
                LastUpdateTimestamp = result.LastUpdateTimestamp
            };
            foreach (var kvp in result.WalletBalances)
                response.WalletBalances[kvp.Key] = new WalletBalance
                {
                    WalletAddress = kvp.Value.WalletAddress,
                    WalletType = kvp.Value.WalletType,
                    Balance = kvp.Value.Balance,
                    Currency = kvp.Value.Currency,
                    UsdValue = kvp.Value.UsdValue,
                    IsAvailable = kvp.Value.IsAvailable,
                    ErrorMessage = kvp.Value.ErrorMessage ?? string.Empty
                };
            return response;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetPairedWalletBalances failed for vault {VaultId}", request.VaultId);
            throw new RpcException(new Status(StatusCode.Internal, $"GetPairedWalletBalances failed: {ex.Message}"));
        }
    }
}
