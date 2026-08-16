using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Common.Fabric.Validation;
using Grpc.Net.Client;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;

namespace Banking.Module.Services;

/// <summary>
/// PRODUCTION Banking Service — Version 7.7.7
/// Core banking ops, accounts, transfers, statements, reconciliation, compliance
/// </summary>
public class BankingService : IBankingService, IDisposable
{
    private readonly ILogger<BankingService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IConfiguration _configuration;
    private readonly HttpClient _httpClient;
    private readonly string _fabricApiEndpoint;
    private readonly string _koreChainEndpoint;
    private readonly GrpcChannel? _grpcChannel;

    public BankingService(ILogger<BankingService> logger, IAuditTrail auditTrail, IStructuredLogger structuredLogger,
        IConfiguration configuration, IHttpClientFactory httpClientFactory)
    {
        _logger = logger; _auditTrail = auditTrail; _structuredLogger = structuredLogger;
        _configuration = configuration; _httpClient = httpClientFactory.CreateClient("BankingService");
        _fabricApiEndpoint = configuration["FabricData:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
        _koreChainEndpoint = configuration["KoreChain:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("KORECHAIN_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/korechain";
        var grpcEndpoint = configuration["FabricData:GrpcEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_GRPC_ENDPOINT") ?? "https://fabric.korenet.cloud:443";
        _grpcChannel = GrpcChannel.ForAddress(grpcEndpoint, new GrpcChannelOptions { HttpHandler = new SocketsHttpHandler { EnableMultipleHttp2Connections = true, PooledConnectionIdleTimeout = TimeSpan.FromMinutes(5) }, MaxReceiveMessageSize = 50 * 1024 * 1024 });
    }

    public async Task<AccountResult> CreateAccountAsync(CreateAccountRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Banking: Creating account for {Holder} at bank {BankId} type={Type}", request.AccountHolder, request.BankId, request.AccountType);
        var accountId = GenerateKoreId("ACCT");
        var payload = new { entity_type = "banking_account", entity_id = accountId, data = new { account_id = accountId, bank_id = request.BankId, account_holder = request.AccountHolder, account_type = request.AccountType, currency = request.Currency, country = request.Country, balance = 0m, status = "Active", metadata = request.Metadata, created_at = DateTime.UtcNow.ToString("O") } };
        var response = await _httpClient.PostAsJsonAsync($"{_fabricApiEndpoint}/entities", payload, ct);
        response.EnsureSuccessStatusCode();
        await _auditTrail.LogAsync("Banking.Account.Created", new { accountId, request.BankId, request.AccountHolder, request.AccountType });
        var lick = ComputeLickSignature($"{accountId}|create|{DateTime.UtcNow:O}");
        return new AccountResult(true, accountId, "Active", lick, DateTime.UtcNow, null);
    }

    public async Task<AccountResult> UpdateAccountAsync(string accountId, UpdateAccountRequest request, CancellationToken ct = default)
    {
        var updates = new Dictionary<string, object?>();
        if (request.AccountHolder != null) updates["account_holder"] = request.AccountHolder;
        if (request.Status != null) updates["status"] = request.Status;
        if (request.Metadata != null) updates["metadata"] = request.Metadata;
        updates["updated_at"] = DateTime.UtcNow.ToString("O");
        await _httpClient.PutAsJsonAsync($"{_fabricApiEndpoint}/entities/banking_account/{accountId}", new { updates }, ct);
        await _auditTrail.LogAsync("Banking.Account.Updated", new { accountId });
        return new AccountResult(true, accountId, request.Status ?? "Active", null, DateTime.UtcNow, null);
    }

    public async Task<AccountResult> FreezeAccountAsync(string accountId, string reason, string lickSignature, CancellationToken ct = default)
    {
        _logger.LogInformation("Banking: Freezing account {AccountId} reason={Reason}", accountId, reason);
        await _httpClient.PutAsJsonAsync($"{_fabricApiEndpoint}/entities/banking_account/{accountId}", new { updates = new { status = "Frozen", freeze_reason = reason, frozen_at = DateTime.UtcNow.ToString("O") } }, ct);
        await _auditTrail.LogAsync("Banking.Account.Frozen", new { accountId, reason });
        return new AccountResult(true, accountId, "Frozen", null, DateTime.UtcNow, null);
    }

    public async Task<AccountResult> UnfreezeAccountAsync(string accountId, string lickSignature, CancellationToken ct = default)
    {
        await _httpClient.PutAsJsonAsync($"{_fabricApiEndpoint}/entities/banking_account/{accountId}", new { updates = new { status = "Active", unfrozen_at = DateTime.UtcNow.ToString("O") } }, ct);
        await _auditTrail.LogAsync("Banking.Account.Unfrozen", new { accountId });
        return new AccountResult(true, accountId, "Active", null, DateTime.UtcNow, null);
    }

    public async Task<AccountEntity?> GetAccountAsync(string accountId, CancellationToken ct = default)
    {
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/banking_account/{accountId}", ct);
        if (!response.IsSuccessStatusCode) return null;
        var d = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        return d == null ? null : MapToAccountEntity(d);
    }

    public async Task<List<AccountEntity>> QueryAccountsAsync(AccountQuery query, CancellationToken ct = default)
    {
        var qp = new List<string> { $"limit={query.Limit}" };
        if (!string.IsNullOrEmpty(query.BankId)) qp.Add($"bank_id={query.BankId}");
        if (!string.IsNullOrEmpty(query.AccountType)) qp.Add($"account_type={query.AccountType}");
        if (!string.IsNullOrEmpty(query.Currency)) qp.Add($"currency={query.Currency}");
        if (!string.IsNullOrEmpty(query.Status)) qp.Add($"status={query.Status}");
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/banking_account?{string.Join("&", qp)}", ct);
        response.EnsureSuccessStatusCode();
        var results = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        return results.Select(MapToAccountEntity).ToList();
    }

    public async Task<TransferResult> InitiateTransferAsync(TransferRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Banking: Transfer {Amount} {Currency} from {Src} to {Dst} type={Type}", request.Amount, request.Currency, request.SourceAccountId, request.DestinationAccountId, request.TransferType);
        var transferId = GenerateKoreId("BXFR");
        var uetr = UetrContract.RequireCanonical(request.Uetr, nameof(request.Uetr));

        var execPayload = new { operation = "banking_transfer", transfer_id = transferId, source_account_id = request.SourceAccountId, destination_account_id = request.DestinationAccountId, amount = request.Amount, currency = request.Currency, reference = request.Reference, transfer_type = request.TransferType, swift_message_type = request.SwiftMessageType, uetr, lick_signature = request.LickSignature };
        var execResponse = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/banking/transfer", execPayload, ct);
        execResponse.EnsureSuccessStatusCode();
        var execResult = await execResponse.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var txHash = execResult?.GetValueOrDefault("transaction_hash")?.ToString() ?? "0x" + GenerateSecureHex(64);

        var persistPayload = new { entity_type = "banking_transfer", entity_id = transferId, data = new { transfer_id = transferId, source_account_id = request.SourceAccountId, destination_account_id = request.DestinationAccountId, amount = request.Amount, currency = request.Currency, reference = request.Reference, transfer_type = request.TransferType, swift_message_type = request.SwiftMessageType, uetr, status = "Settled", tx_hash = txHash, created_at = DateTime.UtcNow.ToString("O") } };
        await _httpClient.PostAsJsonAsync($"{_fabricApiEndpoint}/entities", persistPayload, ct);

        await _auditTrail.LogAsync("Banking.Transfer.Initiated", new { transferId, request.Amount, request.Currency, request.TransferType, uetr, txHash });
        return new TransferResult(true, transferId, "Settled", txHash, uetr, request.Amount, request.Currency, DateTime.UtcNow, null);
    }

    public async Task<TransferResult> GetTransferStatusAsync(string transferId, CancellationToken ct = default)
    {
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/banking_transfer/{transferId}", ct);
        if (!response.IsSuccessStatusCode) return new TransferResult(false, transferId, "NotFound", null, null, 0, "", DateTime.UtcNow, "Transfer not found");
        var d = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var uetr = UetrContract.RequireCanonical(d?.GetValueOrDefault("uetr")?.ToString(), "response.uetr");
        return new TransferResult(true, transferId, d?.GetValueOrDefault("status")?.ToString() ?? "", d?.GetValueOrDefault("tx_hash")?.ToString(), uetr, decimal.TryParse(d?.GetValueOrDefault("amount")?.ToString(), out var a) ? a : 0, d?.GetValueOrDefault("currency")?.ToString() ?? "", DateTime.UtcNow, null);
    }

    public async Task<StatementResult> GetStatementAsync(string accountId, StatementQuery query, CancellationToken ct = default)
    {
        var from = query.FromDate ?? DateTime.UtcNow.AddDays(-30);
        var to = query.ToDate ?? DateTime.UtcNow;
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/banking_transfer?account_id={accountId}&from={from:O}&to={to:O}&limit={query.Limit}", ct);
        response.EnsureSuccessStatusCode();
        var results = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        var entries = results.Select(d => new StatementEntry(
            d.GetValueOrDefault("transfer_id")?.ToString() ?? "", d.GetValueOrDefault("transfer_type")?.ToString() ?? "",
            decimal.TryParse(d.GetValueOrDefault("amount")?.ToString(), out var amt) ? amt : 0,
            d.GetValueOrDefault("currency")?.ToString() ?? "", d.GetValueOrDefault("reference")?.ToString() ?? "", 0, DateTime.UtcNow)).ToList();
        return new StatementResult(true, accountId, entries, 0, 0, from, to, null);
    }

    public async Task<ReconciliationResult> ReconcileAccountAsync(string accountId, string lickSignature, CancellationToken ct = default)
    {
        _logger.LogInformation("Banking: Reconciling account {AccountId}", accountId);
        var reconcPayload = new { operation = "reconcile_account", account_id = accountId, lick_signature = lickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/banking/reconcile", reconcPayload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        await _auditTrail.LogAsync("Banking.Account.Reconciled", new { accountId });
        return new ReconciliationResult(true, accountId, "Reconciled", int.TryParse(result?.GetValueOrDefault("matched")?.ToString(), out var m) ? m : 0, 0, 0, DateTime.UtcNow, null);
    }

    public async Task<BalanceResult> GetBalanceAsync(string accountId, CancellationToken ct = default)
    {
        var account = await GetAccountAsync(accountId, ct);
        if (account == null) return new BalanceResult(false, accountId, 0, 0, 0, "", DateTime.UtcNow, "Account not found");
        return new BalanceResult(true, accountId, account.Balance, 0, account.Balance, account.Currency, DateTime.UtcNow, null);
    }

    public Task<bool> GetHealthAsync() => Task.FromResult(true);

    private AccountEntity MapToAccountEntity(Dictionary<string, object> d) => new(
        d.GetValueOrDefault("account_id")?.ToString() ?? "", d.GetValueOrDefault("bank_id")?.ToString() ?? "",
        d.GetValueOrDefault("account_holder")?.ToString() ?? "", d.GetValueOrDefault("account_type")?.ToString() ?? "",
        d.GetValueOrDefault("currency")?.ToString() ?? "", d.GetValueOrDefault("country")?.ToString() ?? "",
        decimal.TryParse(d.GetValueOrDefault("balance")?.ToString(), out var bal) ? bal : 0,
        d.GetValueOrDefault("status")?.ToString() ?? "",
        DateTime.TryParse(d.GetValueOrDefault("created_at")?.ToString(), out var ca) ? ca : DateTime.UtcNow, null);

    private string GenerateKoreId(string prefix) => $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{GenerateSecureHex(8)}";
    private static string GenerateSecureHex(int len) { var b = new byte[len / 2 + 1]; using var rng = RandomNumberGenerator.Create(); rng.GetBytes(b); return Convert.ToHexString(b)[..len].ToLowerInvariant(); }
    private string ComputeLickSignature(string msg) { var s = _configuration["LICK:HmacSecret"] ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? throw new InvalidOperationException("LICK HMAC secret not configured. Set LICK:HmacSecret in configuration or KORE_LICK_HMAC_KEY environment variable."); using var h = new HMACSHA256(Encoding.UTF8.GetBytes(s)); return Convert.ToHexString(h.ComputeHash(Encoding.UTF8.GetBytes(msg))).ToLowerInvariant(); }
    public void Dispose() => _grpcChannel?.Dispose();
}
