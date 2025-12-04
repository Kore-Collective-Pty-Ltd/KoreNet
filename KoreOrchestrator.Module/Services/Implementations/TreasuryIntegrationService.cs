using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class TreasuryIntegrationService : FabricIntegrationBase, ITreasuryIntegrationService
{
    public TreasuryIntegrationService(
        IConfiguration configuration,
        ILogger<TreasuryIntegrationService> logger)
        : base(
            "Treasury",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.com:443",
            configuration["RabbitMQ:Host"] ?? "rabbitmq",
            configuration["Redis:ConnectionString"] ?? "redis:6379",
            logger)
    {
    }

    public async Task<TreasuryResponse> ReserveFundsAsync(TreasuryRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Treasury: Reserving funds for KoreId={KoreId}, Amount={Amount} {Currency}, VaultId={VaultId}", 
            request.KoreId, request.Amount, request.Currency, request.VaultId);

        await PublishEventAsync("TREASURY_FUND_RESERVATION_REQUESTED", request, ct);

        var response = new TreasuryResponse
        {
            TransactionId = $"TREASURY-{Guid.NewGuid():N}",
            Status = "RESERVED",
            Success = true,
            AvailableBalance = 1000000000.00m,
            ReservedBalance = request.Amount
        };

        await PublishEventAsync("TREASURY_FUNDS_RESERVED", response, ct);

        return response;
    }

    public async Task<TreasuryResponse> ReleaseFundsAsync(TreasuryRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Treasury: Releasing funds for KoreId={KoreId}, Amount={Amount} {Currency}", 
            request.KoreId, request.Amount, request.Currency);

        await PublishEventAsync("TREASURY_FUND_RELEASE_REQUESTED", request, ct);

        var response = new TreasuryResponse
        {
            TransactionId = $"TREASURY-RELEASE-{Guid.NewGuid():N}",
            Status = "RELEASED",
            Success = true,
            AvailableBalance = 1000000000.00m + request.Amount,
            ReservedBalance = 0m
        };

        await PublishEventAsync("TREASURY_FUNDS_RELEASED", response, ct);

        return response;
    }

    public async Task<TreasuryResponse> GetBalanceAsync(TreasuryRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Treasury: Getting balance for VaultId={VaultId}", request.VaultId);

        var response = new TreasuryResponse
        {
            TransactionId = $"TREASURY-BALANCE-{Guid.NewGuid():N}",
            Status = "RETRIEVED",
            Success = true,
            AvailableBalance = 1000000000.00m,
            ReservedBalance = 0m
        };

        return response;
    }
}
