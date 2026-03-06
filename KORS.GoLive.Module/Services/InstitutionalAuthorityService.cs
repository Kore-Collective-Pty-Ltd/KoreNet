using Common.Fabric.Audit;
using Common.Fabric.Security;
using KORS.GoLive.Module.Models;
using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace KORS.GoLive.Module.Services;

/// <summary>
/// Section 4 — Organization & HR Structure Sync.
/// Discovers authorized operators, treasury contacts, reconciliation/settlement officers
/// per institution and creates InstitutionalAuthorityProfiles.
/// </summary>
public interface IInstitutionalAuthorityService
{
    Task<List<InstitutionalAuthorityProfile>> SyncAllInstitutionsAsync(CancellationToken ct = default);
    Task<InstitutionalAuthorityProfile?> GetProfileAsync(string institutionId, CancellationToken ct = default);
}

public class InstitutionalAuthorityService : IInstitutionalAuthorityService
{
    private readonly ILickSigner _lickSigner;
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<InstitutionalAuthorityService> _logger;
    private readonly HttpClient _httpClient;
    private readonly Microsoft.Extensions.Configuration.IConfiguration _config;

    public InstitutionalAuthorityService(
        ILickSigner lickSigner,
        IAuditTrail auditTrail,
        ILogger<InstitutionalAuthorityService> logger,
        HttpClient httpClient,
        Microsoft.Extensions.Configuration.IConfiguration config)
    {
        _lickSigner = lickSigner;
        _auditTrail = auditTrail;
        _logger = logger;
        _httpClient = httpClient;
        _config = config;
    }

    public async Task<List<InstitutionalAuthorityProfile>> SyncAllInstitutionsAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("[SECTION 4] Starting institutional authority profile sync");

        var orchestratorUrl = _config["GoLiveEndpoints:KoreOrchestrator"]
            ?? _config["SystemEndpoints:KoreOrchestrator"]
            ?? Environment.GetEnvironmentVariable("KORE_ORCHESTRATOR_URL")
            ?? "http://kore-orchestrator:5010";

        // Discover all registered institutions from KoreOrchestrator
        List<InstitutionRecord> institutions;
        try
        {
            var response = await _httpClient.GetAsync($"{orchestratorUrl}/api/v1/institutions", ct);
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogWarning("[SECTION 4] Orchestrator returned HTTP {StatusCode} for /api/v1/institutions — proceeding with empty institution list", response.StatusCode);
                institutions = new List<InstitutionRecord>();
            }
            else
            {
                var content = await response.Content.ReadAsStringAsync(ct);
                institutions = JsonSerializer.Deserialize<List<InstitutionRecord>>(content,
                    new JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new List<InstitutionRecord>();
            }
        }
        catch (HttpRequestException ex)
        {
            _logger.LogWarning(ex, "[SECTION 4] Orchestrator unreachable at {Url} — proceeding with empty institution list", orchestratorUrl);
            institutions = new List<InstitutionRecord>();
        }

        _logger.LogInformation("[SECTION 4] Found {Count} institutions to sync", institutions.Count);

        var profiles = new List<InstitutionalAuthorityProfile>();
        foreach (var institution in institutions)
        {
            try
            {
                var profile = await SyncInstitutionAsync(orchestratorUrl, institution, ct);
                profiles.Add(profile);
                _logger.LogInformation("[SECTION 4] Synced profile for {Institution}", institution.InstitutionId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[SECTION 4] Failed to sync profile for {Institution}", institution.InstitutionId);
                throw; // FAIL CLOSED
            }
        }

        await _auditTrail.LogAsync("InstitutionalAuthoritySyncComplete", new
        {
            TotalInstitutions = institutions.Count,
            ProfilesSynced = profiles.Count,
            Timestamp = DateTime.UtcNow
        });

        _logger.LogInformation("[SECTION 4] Completed institutional authority sync: {Count} profiles", profiles.Count);
        return profiles;
    }

    public async Task<InstitutionalAuthorityProfile?> GetProfileAsync(string institutionId, CancellationToken ct = default)
    {
        var orchestratorUrl = _config["GoLiveEndpoints:KoreOrchestrator"]
            ?? _config["SystemEndpoints:KoreOrchestrator"]
            ?? Environment.GetEnvironmentVariable("KORE_ORCHESTRATOR_URL")
            ?? "http://kore-orchestrator:5010";

        var response = await _httpClient.GetAsync($"{orchestratorUrl}/api/v1/institutions/{institutionId}/authority-profile", ct);
        if (!response.IsSuccessStatusCode) return null;

        var content = await response.Content.ReadAsStringAsync(ct);
        return JsonSerializer.Deserialize<InstitutionalAuthorityProfile>(content,
            new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
    }

    private async Task<InstitutionalAuthorityProfile> SyncInstitutionAsync(
        string orchestratorUrl, InstitutionRecord institution, CancellationToken ct)
    {
        // Discover operators, contacts, and officers from institution's HR system
        var operatorsResponse = await _httpClient.GetAsync(
            $"{orchestratorUrl}/api/v1/institutions/{institution.InstitutionId}/operators", ct);
        var operators = operatorsResponse.IsSuccessStatusCode
            ? JsonSerializer.Deserialize<List<AuthorizedOperator>>(
                await operatorsResponse.Content.ReadAsStringAsync(ct),
                new JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new List<AuthorizedOperator>()
            : new List<AuthorizedOperator>();

        var treasuryResponse = await _httpClient.GetAsync(
            $"{orchestratorUrl}/api/v1/institutions/{institution.InstitutionId}/treasury-contacts", ct);
        var treasuryContacts = treasuryResponse.IsSuccessStatusCode
            ? JsonSerializer.Deserialize<List<TreasuryContact>>(
                await treasuryResponse.Content.ReadAsStringAsync(ct),
                new JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new List<TreasuryContact>()
            : new List<TreasuryContact>();

        var reconResponse = await _httpClient.GetAsync(
            $"{orchestratorUrl}/api/v1/institutions/{institution.InstitutionId}/reconciliation-officers", ct);
        var reconOfficers = reconResponse.IsSuccessStatusCode
            ? JsonSerializer.Deserialize<List<ReconciliationOfficer>>(
                await reconResponse.Content.ReadAsStringAsync(ct),
                new JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new List<ReconciliationOfficer>()
            : new List<ReconciliationOfficer>();

        var settlementResponse = await _httpClient.GetAsync(
            $"{orchestratorUrl}/api/v1/institutions/{institution.InstitutionId}/settlement-officers", ct);
        var settlementOfficers = settlementResponse.IsSuccessStatusCode
            ? JsonSerializer.Deserialize<List<SettlementOfficer>>(
                await settlementResponse.Content.ReadAsStringAsync(ct),
                new JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new List<SettlementOfficer>()
            : new List<SettlementOfficer>();

        var corridorsResponse = await _httpClient.GetAsync(
            $"{orchestratorUrl}/api/v1/institutions/{institution.InstitutionId}/corridors", ct);
        var corridors = corridorsResponse.IsSuccessStatusCode
            ? JsonSerializer.Deserialize<List<string>>(
                await corridorsResponse.Content.ReadAsStringAsync(ct),
                new JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new List<string>()
            : new List<string>();

        var profilePayload = JsonSerializer.Serialize(new
        {
            institution.InstitutionId,
            institution.InstitutionName,
            OperatorCount = operators.Count,
            TreasuryCount = treasuryContacts.Count,
            ReconCount = reconOfficers.Count,
            SettlementCount = settlementOfficers.Count
        });
        var lickSignature = _lickSigner.Sign(profilePayload, DateTimeOffset.UtcNow.ToUnixTimeSeconds());

        var profile = new InstitutionalAuthorityProfile(
            ProfileId: $"IAP-{institution.InstitutionId}-{DateTime.UtcNow:yyyyMMddHHmmss}",
            InstitutionId: institution.InstitutionId,
            InstitutionName: institution.InstitutionName,
            AuthorizedOperators: operators,
            TreasuryContacts: treasuryContacts,
            ReconciliationOfficers: reconOfficers,
            SettlementOfficers: settlementOfficers,
            CorridorPermissions: corridors,
            CreatedAt: DateTime.UtcNow,
            LastSyncedAt: DateTime.UtcNow,
            LickSignature: lickSignature);

        // Register profile with KoreOrchestrator
        var registerPayload = JsonSerializer.Serialize(profile);
        var registerContent = new StringContent(registerPayload, System.Text.Encoding.UTF8, "application/json");
        var registerResponse = await _httpClient.PostAsync(
            $"{orchestratorUrl}/api/v1/institutions/{institution.InstitutionId}/authority-profile", registerContent, ct);

        if (!registerResponse.IsSuccessStatusCode)
        {
            _logger.LogWarning("[SECTION 4] Failed to register profile for {Institution}: HTTP {StatusCode}",
                institution.InstitutionId, registerResponse.StatusCode);
        }

        await _auditTrail.LogAsync("InstitutionalAuthorityProfileCreated", new
        {
            profile.ProfileId,
            profile.InstitutionId,
            Operators = operators.Count,
            Treasury = treasuryContacts.Count,
            Recon = reconOfficers.Count,
            Settlement = settlementOfficers.Count,
            Corridors = corridors.Count
        });

        return profile;
    }

    private record InstitutionRecord(string InstitutionId, string InstitutionName);
}
