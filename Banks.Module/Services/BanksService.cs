using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Grpc.Net.Client;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;

namespace Banks.Module.Services;

/// <summary>
/// PRODUCTION Banks Service — Version 7.7.7
/// Sovereign bank registry, onboarding, correspondent banking, SWIFT BIC, RTGS/PASA rails
/// </summary>
public class BanksService : IBanksService, IDisposable
{
    private readonly ILogger<BanksService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IConfiguration _configuration;
    private readonly HttpClient _httpClient;
    private readonly string _fabricApiEndpoint;
    private readonly string _koreChainEndpoint;
    private readonly GrpcChannel? _grpcChannel;

    public BanksService(ILogger<BanksService> logger, IAuditTrail auditTrail, IStructuredLogger structuredLogger,
        IConfiguration configuration, IHttpClientFactory httpClientFactory)
    {
        _logger = logger; _auditTrail = auditTrail; _structuredLogger = structuredLogger;
        _configuration = configuration; _httpClient = httpClientFactory.CreateClient("BanksService");
        _fabricApiEndpoint = configuration["FabricData:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
        _koreChainEndpoint = configuration["KoreChain:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("KORECHAIN_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/korechain";
        var grpcEndpoint = configuration["FabricData:GrpcEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_GRPC_ENDPOINT") ?? "https://fabric.korenet.cloud:443";
        _grpcChannel = GrpcChannel.ForAddress(grpcEndpoint, new GrpcChannelOptions { HttpHandler = new SocketsHttpHandler { EnableMultipleHttp2Connections = true, PooledConnectionIdleTimeout = TimeSpan.FromMinutes(5) }, MaxReceiveMessageSize = 50 * 1024 * 1024 });
    }

    public async Task<BankRegistrationResult> RegisterBankAsync(RegisterBankRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Banks: Registering bank {BankName} BIC={BIC} Country={Country}", request.BankName, request.BIC, request.Country);
        var bankId = GenerateKoreId("BNK");
        var payload = new { entity_type = "bank", entity_id = bankId, data = new { bank_id = bankId, bank_name = request.BankName, bic = request.BIC, lei = request.LEI, country = request.Country, jurisdiction = request.Jurisdiction, bank_type = request.BankType, settlement_currency = request.SettlementCurrency, status = "Active", supported_rails = new List<string> { "RTGS", "PASA", "SWIFT" }, rails_config = request.RailsConfig, metadata = request.Metadata, created_at = DateTime.UtcNow.ToString("O") } };
        var response = await _httpClient.PostAsJsonAsync($"{_fabricApiEndpoint}/entities", payload, ct);
        response.EnsureSuccessStatusCode();

        var anchorPayload = new { operation = "register_bank", bank_id = bankId, bic = request.BIC, lei = request.LEI, country = request.Country, lick_signature = request.LickSignature };
        await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/banks/register", anchorPayload, ct);

        await _auditTrail.LogAsync("Banks.Registered", new { bankId, request.BankName, request.BIC, request.Country });
        var lick = ComputeLickSignature($"{bankId}|register|{DateTime.UtcNow:O}");
        return new BankRegistrationResult(true, bankId, "Active", lick, DateTime.UtcNow, null);
    }

    public async Task<BankRegistrationResult> UpdateBankAsync(string bankId, UpdateBankRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Banks: Updating bank {BankId}", bankId);
        var updates = new Dictionary<string, object?>();
        if (request.BankName != null) updates["bank_name"] = request.BankName;
        if (request.Status != null) updates["status"] = request.Status;
        if (request.RailsConfig != null) updates["rails_config"] = request.RailsConfig;
        if (request.Metadata != null) updates["metadata"] = request.Metadata;
        updates["updated_at"] = DateTime.UtcNow.ToString("O");

        var updatePayload = new { entity_type = "bank", entity_id = bankId, updates };
        await _httpClient.PutAsJsonAsync($"{_fabricApiEndpoint}/entities/bank/{bankId}", updatePayload, ct);
        await _auditTrail.LogAsync("Banks.Updated", new { bankId, updates = updates.Keys });
        return new BankRegistrationResult(true, bankId, request.Status ?? "Active", null, DateTime.UtcNow, null);
    }

    public async Task<BankRegistrationResult> DeactivateBankAsync(string bankId, string reason, string lickSignature, CancellationToken ct = default)
    {
        _logger.LogInformation("Banks: Deactivating bank {BankId} reason={Reason}", bankId, reason);
        var updatePayload = new { entity_type = "bank", entity_id = bankId, updates = new { status = "Deactivated", deactivation_reason = reason, deactivated_at = DateTime.UtcNow.ToString("O") } };
        await _httpClient.PutAsJsonAsync($"{_fabricApiEndpoint}/entities/bank/{bankId}", updatePayload, ct);
        await _auditTrail.LogAsync("Banks.Deactivated", new { bankId, reason });
        return new BankRegistrationResult(true, bankId, "Deactivated", null, DateTime.UtcNow, null);
    }

    public async Task<BankEntity?> GetBankAsync(string bankId, CancellationToken ct = default)
    {
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/bank/{bankId}", ct);
        if (!response.IsSuccessStatusCode) return null;
        var d = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        return d == null ? null : MapToEntity(d);
    }

    public async Task<BankEntity?> GetBankByBicAsync(string bic, CancellationToken ct = default)
    {
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/bank?bic={bic}&limit=1", ct);
        if (!response.IsSuccessStatusCode) return null;
        var results = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        return results.Count > 0 ? MapToEntity(results[0]) : null;
    }

    public async Task<List<BankEntity>> QueryBanksAsync(BankQuery query, CancellationToken ct = default)
    {
        var qp = new List<string> { $"limit={query.Limit}" };
        if (!string.IsNullOrEmpty(query.Country)) qp.Add($"country={query.Country}");
        if (!string.IsNullOrEmpty(query.BankType)) qp.Add($"bank_type={query.BankType}");
        if (!string.IsNullOrEmpty(query.Status)) qp.Add($"status={query.Status}");
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/bank?{string.Join("&", qp)}", ct);
        response.EnsureSuccessStatusCode();
        var results = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        return results.Select(MapToEntity).ToList();
    }

    public async Task<CorrespondentResult> RegisterCorrespondentAsync(CorrespondentRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Banks: Registering correspondent {BankId}<->{CorrespondentBankId}", request.BankId, request.CorrespondentBankId);
        var relId = GenerateKoreId("CORR");
        var payload = new { entity_type = "bank_correspondent", entity_id = relId, data = new { relationship_id = relId, bank_id = request.BankId, correspondent_bank_id = request.CorrespondentBankId, relationship_type = request.RelationshipType, currency = request.Currency, swift_channel = request.SwiftChannel, status = "Active", created_at = DateTime.UtcNow.ToString("O") } };
        await _httpClient.PostAsJsonAsync($"{_fabricApiEndpoint}/entities", payload, ct);
        await _auditTrail.LogAsync("Banks.Correspondent.Registered", new { relId, request.BankId, request.CorrespondentBankId });
        return new CorrespondentResult(true, relId, request.BankId, request.CorrespondentBankId, "Active", DateTime.UtcNow, null);
    }

    public async Task<List<CorrespondentEntity>> GetCorrespondentsAsync(string bankId, CancellationToken ct = default)
    {
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/bank_correspondent?bank_id={bankId}&limit=500", ct);
        response.EnsureSuccessStatusCode();
        var results = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        return results.Select(d => new CorrespondentEntity(
            d.GetValueOrDefault("relationship_id")?.ToString() ?? "", d.GetValueOrDefault("bank_id")?.ToString() ?? "",
            d.GetValueOrDefault("correspondent_bank_id")?.ToString() ?? "", d.GetValueOrDefault("relationship_type")?.ToString() ?? "",
            d.GetValueOrDefault("currency")?.ToString() ?? "", d.GetValueOrDefault("swift_channel")?.ToString() ?? "",
            d.GetValueOrDefault("status")?.ToString() ?? "", DateTime.UtcNow)).ToList();
    }

    public async Task<BankOnboardingResult> OnboardBankAsync(BankOnboardingRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Banks: Onboarding bank {BankName} BIC={BIC}", request.BankName, request.BIC);
        var regResult = await RegisterBankAsync(new RegisterBankRequest(request.BankName, request.BIC, request.LEI, request.Country, request.Jurisdiction, request.BankType, "USD", null, null, request.LickSignature), ct);
        if (!regResult.Success) return new BankOnboardingResult(false, "", "Failed", null, DateTime.UtcNow, regResult.Error);

        var compResult = await RunComplianceCheckAsync(regResult.BankId, request.LickSignature, ct);

        var updatePayload = new { entity_type = "bank", entity_id = regResult.BankId, updates = new { onboarding_status = "Onboarded", primary_contact = request.PrimaryContact, compliance_officer = request.ComplianceOfficer, supported_rails = request.SupportedRails, onboarded_at = DateTime.UtcNow.ToString("O") } };
        await _httpClient.PutAsJsonAsync($"{_fabricApiEndpoint}/entities/bank/{regResult.BankId}", updatePayload, ct);

        await _auditTrail.LogAsync("Banks.Onboarded", new { regResult.BankId, request.BankName, request.BIC, compResult.ComplianceStatus });
        return new BankOnboardingResult(true, regResult.BankId, "Onboarded", compResult.ComplianceStatus, DateTime.UtcNow, null);
    }

    public async Task<BankComplianceResult> RunComplianceCheckAsync(string bankId, string lickSignature, CancellationToken ct = default)
    {
        _logger.LogInformation("Banks: Running compliance check for {BankId}", bankId);
        var compPayload = new { operation = "bank_compliance_check", bank_id = bankId, checks = new[] { "sanctions", "aml", "pep" }, lick_signature = lickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/compliance/bank-check", compPayload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        await _auditTrail.LogAsync("Banks.ComplianceCheck", new { bankId });
        return new BankComplianceResult(true, bankId, "Cleared", result?.GetValueOrDefault("sanctions_status")?.ToString() ?? "Clear", result?.GetValueOrDefault("aml_status")?.ToString() ?? "Clear", result?.GetValueOrDefault("pep_status")?.ToString() ?? "Clear", DateTime.UtcNow, null);
    }

    public async Task<BankRailsResult> GetSupportedRailsAsync(string bankId, CancellationToken ct = default)
    {
        var bank = await GetBankAsync(bankId, ct);
        if (bank == null) return new BankRailsResult(false, bankId, new(), new(), "Bank not found");
        return new BankRailsResult(true, bankId, bank.SupportedRails, new Dictionary<string, string>(), null);
    }

    public Task<bool> GetHealthAsync() => global::Common.Fabric.Health.FabricDataReadinessProbe.ProbeAsync(_httpClient, _fabricApiEndpoint, _logger);

    private BankEntity MapToEntity(Dictionary<string, object> d) => new(
        d.GetValueOrDefault("bank_id")?.ToString() ?? "", d.GetValueOrDefault("bank_name")?.ToString() ?? "",
        d.GetValueOrDefault("bic")?.ToString() ?? "", d.GetValueOrDefault("lei")?.ToString() ?? "",
        d.GetValueOrDefault("country")?.ToString() ?? "", d.GetValueOrDefault("jurisdiction")?.ToString() ?? "",
        d.GetValueOrDefault("bank_type")?.ToString() ?? "", d.GetValueOrDefault("settlement_currency")?.ToString() ?? "",
        d.GetValueOrDefault("status")?.ToString() ?? "", DeserializeSupportedRails(d.GetValueOrDefault("supported_rails")),
        DateTime.TryParse(d.GetValueOrDefault("created_at")?.ToString(), out var ca) ? ca : DateTime.UtcNow, null);

    private static List<string> DeserializeSupportedRails(object? val)
    {
        if (val is System.Text.Json.JsonElement je && je.ValueKind == System.Text.Json.JsonValueKind.Array)
            return je.EnumerateArray().Select(e => e.GetString() ?? "").Where(s => s.Length > 0).ToList();
        return new List<string> { "RTGS", "PASA", "SWIFT" };
    }

    private string GenerateKoreId(string prefix) => $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{GenerateSecureHex(8)}";
    private static string GenerateSecureHex(int len) { var b = new byte[len / 2 + 1]; using var rng = RandomNumberGenerator.Create(); rng.GetBytes(b); return Convert.ToHexString(b)[..len].ToLowerInvariant(); }
    private string ComputeLickSignature(string msg) { var s = _configuration["LICK:HmacSecret"] ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? throw new InvalidOperationException("LICK HMAC secret not configured. Set LICK:HmacSecret in configuration or KORE_LICK_HMAC_KEY environment variable."); using var h = new HMACSHA256(Encoding.UTF8.GetBytes(s)); return Convert.ToHexString(h.ComputeHash(Encoding.UTF8.GetBytes(msg))).ToLowerInvariant(); }
    public void Dispose() => _grpcChannel?.Dispose();
}
