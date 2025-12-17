using Grpc.Core;
using KoreSafe.Module.Protos;

namespace KoreSafe.Module.Services;


    // gRPC service enhanced with omega-celestial-sovereign integration
    // Version: 7.7.77.7.7-omega-celestial-sovereign-grandmaster
    // Features: Cross-module visibility, DLT sync, LICK authentication

    public class KoreSafeGrpcService : Protos.KoreSafeService.KoreSafeServiceBase
{
    private readonly IKoreSafeService _service;

    public KoreSafeGrpcService(IKoreSafeService service)
    {
        _service = service;
    }

    public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        var health = await _service.GetHealthAsync();
        return new HealthResponse
        {
            IsHealthy = health.IsHealthy,
            Version = health.Version,
            Timestamp = health.Timestamp.ToString("O")
        };
    }

    public override async Task<Protos.CreateWalletResponse> CreateWallet(Protos.CreateWalletRequest request, ServerCallContext context)
    {
        var result = await _service.CreateWalletAsync(new WalletCreationRequest(
            request.Name, request.SupportedChains.ToList(), request.SecurityLevel,
            request.EnableFiat, request.EnableSovereign, request.EnableDigital));
        var response = new Protos.CreateWalletResponse
        {
            Success = result.Success,
            WalletId = result.WalletId,
            KoreId = result.KoreId,
            Message = result.Message
        };
        foreach (var addr in result.Addresses)
        {
            response.Addresses.Add(addr.Key, new Protos.WalletAddressInfo
            {
                Chain = addr.Value.Chain,
                Address = addr.Value.Address,
                PublicKey = addr.Value.PublicKey,
                CreatedAt = addr.Value.CreatedAt.ToString("O")
            });
        }
        return response;
    }

    public override async Task<Protos.GetWalletResponse> GetWallet(Protos.GetWalletRequest request, ServerCallContext context)
    {
        var wallet = await _service.GetWalletAsync(request.WalletId);
        if (wallet == null)
        {
            return new Protos.GetWalletResponse { Success = false, ErrorMessage = "Wallet not found" };
        }
        var response = new Protos.GetWalletResponse
        {
            Success = true,
            WalletId = wallet.WalletId,
            Name = wallet.Name,
            KoreId = wallet.KoreId,
            SecurityLevel = wallet.SecurityLevel,
            IsActive = wallet.IsActive,
            CreatedAt = wallet.CreatedAt.ToString("O")
        };
        foreach (var addr in wallet.Addresses)
        {
            response.Addresses.Add(addr.Key, new Protos.WalletAddressInfo
            {
                Chain = addr.Value.Chain,
                Address = addr.Value.Address,
                PublicKey = addr.Value.PublicKey,
                CreatedAt = addr.Value.CreatedAt.ToString("O")
            });
        }
        return response;
    }

    public override async Task<Protos.ExecuteTransactionResponse> ExecuteTransaction(Protos.ExecuteTransactionRequest request, ServerCallContext context)
    {
        var result = await _service.ExecuteTransactionAsync(new TransactionRequest(
            request.WalletId, request.Chain, request.ToAddress, (decimal)request.Amount, request.Currency));
        return new Protos.ExecuteTransactionResponse
        {
            Success = result.Success,
            TransactionHash = result.TransactionHash,
            Message = result.Message
        };
    }
}
