using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Grpc.Net.Client;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;

namespace NostroManagement.Module.Services;

/// <summary>
/// PRODUCTION Nostro Management Service — Version 7.7.7
/// Nostro/Vostro account management, cross-bank reconciliation, position tracking, liquidity optimization
/// </summary>
public class NostroManagementService : INostroManagementService, IDisposable
{
    private readonly ILogger<NostroManagementService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IConfiguration _configuration;
    private readonly HttpClient _httpClient;
    private readonly string _fabricApiEndpoint;
    private readonly string _koreChainEndpoint;
    private readonly GrpcChannel? _grpcChannel;

    public NostroManagementService(ILogger<NostroManagementService> logger, IAuditTrail auditTrail, IStructuredLogger structuredLogger,
        IConfiguration configuration, IHttpClientFactory httpClientFactory)
    {
        _logger = logger; _auditTrail = auditTrail; _structuredLogger = structuredLogger;
        _configuration = configuration; _httpClient = httpClientFactory.CreateClient("NostroManagementService");
        _fabricApiEndpoint = configuration["FabricData:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
        _koreChainEndpoint = configuration["KoreChain:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("KORECHAIN_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/korechain";
        var grpcEndpoint = configuration["FabricData:GrpcEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_GRPC_ENDPOINT") ?? "https://fabric.korenet.cloud:443";
        _grpcChannel = GrpcChannel.ForAddress(grpcEndpoint, new GrpcChannelOptions { HttpHandler = new SocketsHttpHandler { EnableMultipleHttp2Connections = true, PooledConnectionIdleTimeout = TimeSpan.FromMinutes(5) }, MaxReceiveMessageSize = 50 * 1024 * 1024 });
    }

    public async Task<NostroResult> RegisterNostroAccountAsync(RegisterNostroRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Nostro: Registering nostro account {BankId}<->{CorrBank} {Currency}", request.BankId, request.CorrespondentBankId, request.Currency);
        var nostroId = GenerateKoreId("NSTR");
        var payload = new { entity_type = "nostro_account", entity_id = nostroId, data = new { nostro_id = nostroId, bank_id = request.BankId, correspondent_bank_id = request.CorrespondentBankId, currency = request.Currency, account_number = request.AccountNumber, swift_bic = request.SwiftBic, account_type = request.AccountType, metadata = request.Metadata, status = "Active", balance = 0m, created_at = DateTime.UtcNow.ToString("O") } };
        var response = await _httpClient.PostAsJsonAsync($"{_fabricApiEndpoint}/entities", payload, ct);
        response.EnsureSuccessStatusCode();
        await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/nostro/register", new { operation = "register_nostro", nostro_id = nostroId, bank_id = request.BankId, correspondent_bank_id = request.CorrespondentBankId, lick_signature = request.LickSignature }, ct);
        await _auditTrail.LogAsync("Nostro.Registered", new { nostroId, request.BankId, request.CorrespondentBankId, request.Currency });
        var lick = ComputeLickSignature($"{nostroId}|register|{DateTime.UtcNow:O}");
        return new NostroResult(true, nostroId, "Active", lick, DateTime.UtcNow, null);
    }

    public async Task<NostroResult> UpdateNostroAccountAsync(string nostroId, UpdateNostroRequest request, CancellationToken ct = default)
    {
        var updates = new Dictionary<string, object?>();
        if (request.Status != null) updates["status"] = request.Status;
        if (request.AccountNumber != null) updates["account_number"] = request.AccountNumber;
        if (request.Metadata != null) updates["metadata"] = request.Metadata;
        updates["updated_at"] = DateTime.UtcNow.ToString("O");
        await _httpClient.PutAsJsonAsync($"{_fabricApiEndpoint}/entities/nostro_account/{nostroId}", new { updates }, ct);
        await _auditTrail.LogAsync("Nostro.Updated", new { nostroId });
        return new NostroResult(true, nostroId, request.Status ?? "Active", null, DateTime.UtcNow, null);
    }

    public async Task<NostroEntity?> GetNostroAccountAsync(string nostroId, CancellationToken ct = default)
    {
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/nostro_account/{nostroId}", ct);
        if (!response.IsSuccessStatusCode) return null;
        var d = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        return d == null ? null : MapToEntity(d);
    }

    public async Task<List<NostroEntity>> QueryNostroAccountsAsync(NostroQuery query, CancellationToken ct = default)
    {
        var qp = new List<string> { $"limit={query.Limit}" };
        if (!string.IsNullOrEmpty(query.BankId)) qp.Add($"bank_id={Uri.EscapeDataString(query.BankId)}");
        if (!string.IsNullOrEmpty(query.Currency)) qp.Add($"currency={Uri.EscapeDataString(query.Currency)}");
        if (!string.IsNullOrEmpty(query.Status)) qp.Add($"status={Uri.EscapeDataString(query.Status)}");
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/nostro_account?{string.Join("&", qp)}", ct);
        response.EnsureSuccessStatusCode();
        var results = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        return results.Select(MapToEntity).ToList();
    }

    public async Task<PositionResult> GetPositionAsync(string nostroId, CancellationToken ct = default)
    {
        var account = await GetNostroAccountAsync(nostroId, ct);
        if (account == null) return new PositionResult(false, nostroId, "", 0, 0, 0, 0, DateTime.UtcNow, "Nostro account not found");
        var posResponse = await _httpClient.GetAsync($"{_koreChainEndpoint}/nostro/{nostroId}/position", ct);
        posResponse.EnsureSuccessStatusCode();
        var pos = await posResponse.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var available = decimal.TryParse(pos?.GetValueOrDefault("available_balance")?.ToString(), out var ab) ? ab : account.Balance;
        var pendingIn = decimal.TryParse(pos?.GetValueOrDefault("pending_in")?.ToString(), out var pi) ? pi : 0m;
        var pendingOut = decimal.TryParse(pos?.GetValueOrDefault("pending_out")?.ToString(), out var po) ? po : 0m;
        return new PositionResult(true, nostroId, account.Currency, account.Balance, available, pendingIn, pendingOut, DateTime.UtcNow, null);
    }

    public async Task<List<PositionResult>> GetAllPositionsAsync(string bankId, CancellationToken ct = default)
    {
        var accounts = await QueryNostroAccountsAsync(new NostroQuery(bankId, null, "Active"), ct);
        var positions = new List<PositionResult>();
        foreach (var acct in accounts)
        {
            var pos = await GetPositionForAccountAsync(acct, ct);
            positions.Add(pos);
        }
        return positions;
    }

    private async Task<PositionResult> GetPositionForAccountAsync(NostroEntity account, CancellationToken ct)
    {
        var posResponse = await _httpClient.GetAsync($"{_koreChainEndpoint}/nostro/{account.NostroId}/position", ct);
        posResponse.EnsureSuccessStatusCode();
        var pos = await posResponse.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var available = decimal.TryParse(pos?.GetValueOrDefault("available_balance")?.ToString(), out var ab) ? ab : account.Balance;
        var pendingIn = decimal.TryParse(pos?.GetValueOrDefault("pending_in")?.ToString(), out var pi) ? pi : 0m;
        var pendingOut = decimal.TryParse(pos?.GetValueOrDefault("pending_out")?.ToString(), out var po) ? po : 0m;
        return new PositionResult(true, account.NostroId, account.Currency, account.Balance, available, pendingIn, pendingOut, DateTime.UtcNow, null);
    }

    public async Task<ReconciliationResult> ReconcileNostroAsync(string nostroId, string lickSignature, CancellationToken ct = default)
    {
        _logger.LogInformation("Nostro: Reconciling nostro account {NostroId}", nostroId);
        var reconcPayload = new { operation = "reconcile_nostro", nostro_id = nostroId, lick_signature = lickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/nostro/reconcile", reconcPayload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var matched = int.TryParse(result?.GetValueOrDefault("matched")?.ToString(), out var m) ? m : 0;
        var unmatched = int.TryParse(result?.GetValueOrDefault("unmatched")?.ToString(), out var u) ? u : 0;
        var exceptions = int.TryParse(result?.GetValueOrDefault("exceptions")?.ToString(), out var e) ? e : 0;
        await _auditTrail.LogAsync("Nostro.Reconciled", new { nostroId, matched, unmatched, exceptions });
        return new ReconciliationResult(true, nostroId, "Reconciled", matched, unmatched, exceptions, DateTime.UtcNow, null);
    }

    public async Task<ReconciliationResult> BulkReconcileAsync(string bankId, string lickSignature, CancellationToken ct = default)
    {
        _logger.LogInformation("Nostro: Bulk reconciling all nostro accounts for bank {BankId}", bankId);
        var accounts = await QueryNostroAccountsAsync(new NostroQuery(bankId, null, "Active"), ct);
        int totalMatched = 0, totalUnmatched = 0, totalExceptions = 0;
        foreach (var acct in accounts)
        {
            var result = await ReconcileNostroAsync(acct.NostroId, lickSignature, ct);
            totalMatched += result.Matched; totalUnmatched += result.Unmatched; totalExceptions += result.Exceptions;
        }
        await _auditTrail.LogAsync("Nostro.BulkReconciled", new { bankId, accountCount = accounts.Count, totalMatched, totalUnmatched });
        return new ReconciliationResult(true, bankId, "BulkReconciled", totalMatched, totalUnmatched, totalExceptions, DateTime.UtcNow, null);
    }

    public async Task<LiquidityResult> OptimizeLiquidityAsync(string bankId, string lickSignature, CancellationToken ct = default)
    {
        _logger.LogInformation("Nostro: Optimizing liquidity for bank {BankId}", bankId);
        var optPayload = new { operation = "optimize_liquidity", bank_id = bankId, lick_signature = lickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/nostro/optimize-liquidity", optPayload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var totalExcess = decimal.TryParse(result?.GetValueOrDefault("total_excess")?.ToString(), out var te) ? te : 0m;
        var totalDeficit = decimal.TryParse(result?.GetValueOrDefault("total_deficit")?.ToString(), out var td) ? td : 0m;
        await _auditTrail.LogAsync("Nostro.LiquidityOptimized", new { bankId, totalExcess, totalDeficit });
        return new LiquidityResult(true, bankId, new List<Dictionary<string, object>>(), totalExcess, totalDeficit, null);
    }

    public async Task<StatementResult> GetNostroStatementAsync(string nostroId, StatementQuery query, CancellationToken ct = default)
    {
        var from = query.FromDate ?? DateTime.UtcNow.AddDays(-30);
        var to = query.ToDate ?? DateTime.UtcNow;
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/nostro_transaction?nostro_id={Uri.EscapeDataString(nostroId)}&from={from:O}&to={to:O}&limit={query.Limit}", ct);
        response.EnsureSuccessStatusCode();
        var entries = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        return new StatementResult(true, nostroId, entries, 0, 0, from, to, null);
    }

    public async Task<SwiftResult> SendMT950Async(string nostroId, string lickSignature, CancellationToken ct = default)
    {
        _logger.LogInformation("Nostro: Sending MT950 statement request for {NostroId}", nostroId);
        var messageId = GenerateKoreId("MT950");
        var mt950Payload = new { operation = "send_mt950", nostro_id = nostroId, message_id = messageId, lick_signature = lickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/nostro/swift/mt950", mt950Payload, ct);
        response.EnsureSuccessStatusCode();
        await _auditTrail.LogAsync("Nostro.MT950.Sent", new { nostroId, messageId });
        return new SwiftResult(true, nostroId, "MT950", messageId, "Sent", DateTime.UtcNow, null);
    }

    public Task<bool> GetHealthAsync() => global::Common.Fabric.Health.FabricDataReadinessProbe.ProbeAsync(_httpClient, _fabricApiEndpoint, _logger);

    private NostroEntity MapToEntity(Dictionary<string, object> d) => new(
        d.GetValueOrDefault("nostro_id")?.ToString() ?? "", d.GetValueOrDefault("bank_id")?.ToString() ?? "",
        d.GetValueOrDefault("correspondent_bank_id")?.ToString() ?? "", d.GetValueOrDefault("currency")?.ToString() ?? "",
        d.GetValueOrDefault("account_number")?.ToString() ?? "", d.GetValueOrDefault("swift_bic")?.ToString() ?? "",
        d.GetValueOrDefault("account_type")?.ToString() ?? "", d.GetValueOrDefault("status")?.ToString() ?? "",
        decimal.TryParse(d.GetValueOrDefault("balance")?.ToString(), out var bal) ? bal : 0,
        DateTime.TryParse(d.GetValueOrDefault("created_at")?.ToString(), out var ca) ? ca : DateTime.UtcNow, null);

    private string GenerateKoreId(string prefix) => $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{GenerateSecureHex(8)}";
    private static string GenerateSecureHex(int len) { var b = new byte[len / 2 + 1]; using var rng = RandomNumberGenerator.Create(); rng.GetBytes(b); return Convert.ToHexString(b)[..len].ToLowerInvariant(); }
    private string ComputeLickSignature(string msg) { var s = _configuration["LICK:HmacSecret"] ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? throw new InvalidOperationException("LICK HMAC secret not configured. Set LICK:HmacSecret in configuration or KORE_LICK_HMAC_KEY environment variable."); using var h = new HMACSHA256(Encoding.UTF8.GetBytes(s)); return Convert.ToHexString(h.ComputeHash(Encoding.UTF8.GetBytes(msg))).ToLowerInvariant(); }
    public void Dispose() => _grpcChannel?.Dispose();
}
