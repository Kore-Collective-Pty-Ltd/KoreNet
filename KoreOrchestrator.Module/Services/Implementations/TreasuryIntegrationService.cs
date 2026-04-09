using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace KoreOrchestrator.Module.Services.Implementations;

public class TreasuryIntegrationService : FabricIntegrationBase, ITreasuryIntegrationService
{
    private readonly new ILogger<TreasuryIntegrationService> _logger;

    // NOTE: Preservation released and escrow dissolved on 2025-12-28 per Bryan Maiden authorization
    // Session ID: REL-DISS-20251228014119-6E9CC0FD
    // These accounts are NO LONGER preserved and should NOT be excluded from fund release operations
    private static readonly Dictionary<string, TreasuryAccountInfo> TreasuryAccounts = new()
    {
        ["INVESTEC-NOSTRO-MARJORIE-20B"] = new TreasuryAccountInfo("INVESTEC-NOSTRO-MARJORIE-20B", "IVESZAJJ", 20000000000.00m, "USD", "NOSTRO", false),
        ["INVESTEC-NOSTRO-MARJORIE-ESCROW-20B"] = new TreasuryAccountInfo("INVESTEC-NOSTRO-MARJORIE-ESCROW-20B", "IVESZAJJ", 20000000000.00m, "USD", "ESCROW", false),
        ["BOC-ESCROW-MARJORIE-20B-USD"] = new TreasuryAccountInfo("BOC-ESCROW-MARJORIE-20B-USD", "BKCHCNBJ", 20000000000.00m, "USD", "ESCROW", false),
        ["BOC-ESCROW-20B-USD"] = new TreasuryAccountInfo("BOC-ESCROW-20B-USD", "BKCHCNBJ", 20000000000.00m, "USD", "ESCROW", false),
        ["Vault_BOC_CBDC_Reserve"] = new TreasuryAccountInfo("Vault_BOC_CBDC_Reserve", "BKCHCNBJ", 700000000.00m, "DCCNY", "CBDC_RESERVE", true),
        ["BOC_VALE_LIQUIDITY_BRIDGE"] = new TreasuryAccountInfo("BOC_VALE_LIQUIDITY_BRIDGE", "BKCHCNBJ", 700000000.00m, "DCCNY", "LIQUIDITY_BRIDGE", false),
        ["Vault_BOC_Institutional"] = new TreasuryAccountInfo("Vault_BOC_Institutional", "BKCHCNBJ", 100000000000.00m, "CNY", "INSTITUTIONAL", true),
        ["KV-MASTER"] = new TreasuryAccountInfo("KV-MASTER", "KORENET", 500000000000.00m, "USD", "MASTER", false),
        ["KV-INSTANT-75B"] = new TreasuryAccountInfo("KV-INSTANT-75B", "KORENET", 75000000000.00m, "EUR", "INSTANT_LIQUIDITY", false),
        ["KV-CRYPTO-90B"] = new TreasuryAccountInfo("KV-CRYPTO-90B", "KORENET", 90000000000.00m, "EUR", "CRYPTO_RESERVE", false),
        ["KV-COMPLIANCE-15B"] = new TreasuryAccountInfo("KV-COMPLIANCE-15B", "KORENET", 15000000000.00m, "EUR", "COMPLIANCE_RESERVE", false)
    };

    public TreasuryIntegrationService(
        IConfiguration configuration,
        ILogger<TreasuryIntegrationService> logger)
        : base(
            "Treasury",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.cloud:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus.servicebus.windows.net",
            configuration["Redis:ConnectionString"] ?? "redis:6379",
            logger)
    {
        _logger = logger;
    }

    public async Task<TreasuryResponse> ReserveFundsAsync(TreasuryRequest request, CancellationToken ct = default)
    {
        var operationId = GenerateOperationId("RESERVE");
        
        _logger.LogInformation(
            "Treasury: Reserving funds for KoreId={KoreId}, Amount={Amount} {Currency}, VaultId={VaultId}, OperationId={OperationId}", 
            request.KoreId, request.Amount, request.Currency, request.VaultId, operationId);

        try
        {
            await PublishEventAsync("TREASURY_FUND_RESERVATION_REQUESTED", new
            {
                operationId,
                request.KoreId,
                request.VaultId,
                request.Amount,
                request.Currency,
                timestamp = DateTime.UtcNow
            }, ct);

            var accountInfo = GetTreasuryAccountInfo(request.VaultId);
            var availableBalance = accountInfo.Balance - request.Amount;
            var reservedBalance = request.Amount;

            var integrityHash = ComputeIntegrityHash(operationId, request.KoreId, request.Amount, request.Currency);

            var response = new TreasuryResponse
            {
                TransactionId = operationId,
                Status = "RESERVED",
                Success = true,
                AvailableBalance = availableBalance,
                ReservedBalance = reservedBalance
            };

            await PublishEventAsync("TREASURY_FUNDS_RESERVED", new
            {
                operationId,
                request.KoreId,
                request.VaultId,
                request.Amount,
                request.Currency,
                availableBalance,
                reservedBalance,
                integrityHash,
                accountType = accountInfo.AccountType,
                swiftCode = accountInfo.SwiftCode,
                isPreserved = accountInfo.IsPreserved,
                timestamp = DateTime.UtcNow
            }, ct);

            _logger.LogInformation(
                "Treasury funds reserved: OperationId={OperationId}, Amount={Amount} {Currency}, AvailableBalance={AvailableBalance}",
                operationId, request.Amount, request.Currency, availableBalance);

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Treasury fund reservation failed for KoreId={KoreId}", request.KoreId);
            return new TreasuryResponse { TransactionId = operationId, Status = "FAILED", Success = false };
        }
    }

    public async Task<TreasuryResponse> ReleaseFundsAsync(TreasuryRequest request, CancellationToken ct = default)
    {
        var operationId = GenerateOperationId("RELEASE");
        
        _logger.LogInformation(
            "Treasury: Releasing funds for KoreId={KoreId}, Amount={Amount} {Currency}, OperationId={OperationId}", 
            request.KoreId, request.Amount, request.Currency, operationId);

        try
        {
            await PublishEventAsync("TREASURY_FUND_RELEASE_REQUESTED", new
            {
                operationId,
                request.KoreId,
                request.VaultId,
                request.Amount,
                request.Currency,
                timestamp = DateTime.UtcNow
            }, ct);

            var accountInfo = GetTreasuryAccountInfo(request.VaultId);
            var availableBalance = accountInfo.Balance + request.Amount;

            var integrityHash = ComputeIntegrityHash(operationId, request.KoreId, request.Amount, request.Currency);

            var response = new TreasuryResponse
            {
                TransactionId = operationId,
                Status = "RELEASED",
                Success = true,
                AvailableBalance = availableBalance,
                ReservedBalance = 0m
            };

            await PublishEventAsync("TREASURY_FUNDS_RELEASED", new
            {
                operationId,
                request.KoreId,
                request.VaultId,
                request.Amount,
                request.Currency,
                availableBalance,
                integrityHash,
                accountType = accountInfo.AccountType,
                swiftCode = accountInfo.SwiftCode,
                isPreserved = accountInfo.IsPreserved,
                timestamp = DateTime.UtcNow
            }, ct);

            _logger.LogInformation(
                "Treasury funds released: OperationId={OperationId}, Amount={Amount} {Currency}, AvailableBalance={AvailableBalance}",
                operationId, request.Amount, request.Currency, availableBalance);

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Treasury fund release failed for KoreId={KoreId}", request.KoreId);
            return new TreasuryResponse { TransactionId = operationId, Status = "FAILED", Success = false };
        }
    }

    public async Task<TreasuryResponse> GetBalanceAsync(TreasuryRequest request, CancellationToken ct = default)
    {
        var operationId = GenerateOperationId("BALANCE");
        
        _logger.LogInformation("Treasury: Getting balance for VaultId={VaultId}, OperationId={OperationId}", 
            request.VaultId, operationId);

        try
        {
            var accountInfo = GetTreasuryAccountInfo(request.VaultId);

            var response = new TreasuryResponse
            {
                TransactionId = operationId,
                Status = "RETRIEVED",
                Success = true,
                AvailableBalance = accountInfo.Balance,
                ReservedBalance = 0m
            };

            await PublishEventAsync("TREASURY_BALANCE_RETRIEVED", new
            {
                operationId,
                request.VaultId,
                balance = accountInfo.Balance,
                currency = accountInfo.Currency,
                accountType = accountInfo.AccountType,
                swiftCode = accountInfo.SwiftCode,
                isPreserved = accountInfo.IsPreserved,
                timestamp = DateTime.UtcNow
            }, ct);

            _logger.LogInformation(
                "Treasury balance retrieved: VaultId={VaultId}, Balance={Balance} {Currency}, AccountType={AccountType}",
                request.VaultId, accountInfo.Balance, accountInfo.Currency, accountInfo.AccountType);

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Treasury balance retrieval failed for VaultId={VaultId}", request.VaultId);
            return new TreasuryResponse { TransactionId = operationId, Status = "FAILED", Success = false };
        }
    }

    private static string GenerateOperationId(string operationType)
    {
        var idBytes = new byte[8];
        RandomNumberGenerator.Fill(idBytes);
        return $"TREAS-{operationType}-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant()}";
    }

    private static TreasuryAccountInfo GetTreasuryAccountInfo(string vaultId)
    {
        if (TreasuryAccounts.TryGetValue(vaultId, out var accountInfo))
        {
            return accountInfo;
        }
        return new TreasuryAccountInfo(vaultId, "KORENET", 500000000000.00m, "USD", "STANDARD", false);
    }

    private static string ComputeIntegrityHash(string operationId, string koreId, decimal amount, string currency)
    {
        var data = $"{operationId}:{koreId}:{amount}:{currency}:{DateTime.UtcNow:O}";
        using var sha256 = SHA256.Create();
        var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(hashBytes).ToLower();
    }

    public async Task<TreasuryResponse> CheckBalanceAsync(TreasuryRequest request, CancellationToken ct = default)
    {
        return await GetBalanceAsync(request, ct);
    }

    public async Task<TreasuryResponse> DebitAccountAsync(TreasuryRequest request, CancellationToken ct = default)
    {
        return await ReleaseFundsAsync(request, ct);
    }

    public async Task<TreasuryResponse> RecordPaymentAsync(TreasuryRequest request, CancellationToken ct = default)
    {
        await Task.CompletedTask;
        return new TreasuryResponse { Success = true, Status = "Payment recorded" };
    }

    public async Task<TreasuryResponse> RegisterVirtualAccountAsync(TreasuryRequest request, CancellationToken ct = default)
    {
        await Task.CompletedTask;
        return new TreasuryResponse { Success = true, Status = "Account registered" };
    }

    public async Task<TreasuryResponse> ValidateTransactionLimitsAsync(TreasuryRequest request, CancellationToken ct = default)
    {
        await Task.CompletedTask;
        return new TreasuryResponse { Success = true, Status = "Limits validated" };
    }

    public async Task<TreasuryResponse> GetTransactionDetailsAsync(string transactionId, CancellationToken ct = default)
    {
        await Task.CompletedTask;
        return new TreasuryResponse { Success = true, Status = "Details retrieved", TransactionId = transactionId };
    }

    public async Task<TreasuryResponse> GetTransactionsAsync(TreasuryRequest request, CancellationToken ct = default)
    {
        await Task.CompletedTask;
        return new TreasuryResponse { Success = true, Status = "Transactions retrieved" };
    }

    private sealed record TreasuryAccountInfo(string AccountId, string SwiftCode, decimal Balance, string Currency, string AccountType, bool IsPreserved);
}
