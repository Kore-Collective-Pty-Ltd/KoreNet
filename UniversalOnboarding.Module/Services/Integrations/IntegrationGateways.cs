using System.Diagnostics;
using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.Extensions.Configuration;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services.Integrations;

/// <summary>
/// Base class for estate integration gateways. Performs REAL HTTP calls;
/// every attempt is journaled to audit.integration_calls with correlation id,
/// target, latency and outcome. UNCONFIGURED = fail closed (constructor
/// throws) — a gateway never silently no-ops.
/// Config: Integrations:&lt;Name&gt;:BaseUrl, :TimeoutSeconds (default 15),
/// :TokenRef (Key Vault reference — bearer when set; vault resolution itself
/// is the estate secret seam).
/// </summary>
public abstract class IntegrationGatewayBase
{
    private readonly OnboardingDbContext _db;
    private readonly HttpClient _http;

    protected IntegrationGatewayBase(
        string name, OnboardingDbContext db, IConfiguration config, HttpClient? http)
    {
        var baseUrl = config[$"Integrations:{name}:BaseUrl"];
        if (string.IsNullOrWhiteSpace(baseUrl))
            throw new InvalidOperationException(
                $"Integration '{name}' unconfigured — set Integrations:{name}:BaseUrl (fail closed).");

        Name = name;
        BaseUrl = baseUrl.TrimEnd('/');
        _db = db;
        _http = http ?? new HttpClient();
        _http.Timeout = TimeSpan.FromSeconds(
            Math.Clamp(config.GetValue($"Integrations:{name}:TimeoutSeconds", 15), 1, 120));

        var tokenRef = config[$"Integrations:{name}:TokenRef"];
        if (!string.IsNullOrWhiteSpace(tokenRef))
            _http.DefaultRequestHeaders.Authorization =
                new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", tokenRef);
    }

    public string Name { get; }
    public string BaseUrl { get; }

    protected async Task<JsonObject> CallAsync(
        string operation, HttpMethod method, string path,
        JsonObject? body, string correlationId, string? onboardingId,
        CancellationToken ct)
    {
        var journal = new IntegrationCallEntity
        {
            Gateway = Name, Operation = operation,
            TargetUrl = $"{BaseUrl}{path}",
            CorrelationId = correlationId, OnboardingId = onboardingId
        };
        var sw = Stopwatch.StartNew();
        try
        {
            using var request = new HttpRequestMessage(method, journal.TargetUrl);
            if (body is not null)
                request.Content = JsonContent.Create(body);
            using var response = await _http.SendAsync(request, ct);
            journal.StatusCode = (int)response.StatusCode;
            journal.LatencyMs = (int)sw.ElapsedMilliseconds;
            journal.Outcome = response.IsSuccessStatusCode ? "SUCCESS" : "ERROR";
            if (!response.IsSuccessStatusCode)
                journal.Error = (await response.Content.ReadAsStringAsync(ct)) is { } e
                    ? e.Length > 1000 ? e[..1000] : e : null;

            var text = await response.Content.ReadAsStringAsync(ct);
            response.EnsureSuccessStatusCode();
            return string.IsNullOrWhiteSpace(text)
                ? new JsonObject()
                : JsonNode.Parse(text) as JsonObject ?? new JsonObject { ["value"] = text };
        }
        catch (TaskCanceledException ex) when (!ct.IsCancellationRequested)
        {
            journal.Outcome = "TIMEOUT";
            journal.Error = "request timed out";
            journal.LatencyMs = (int)sw.ElapsedMilliseconds;
            throw new TimeoutException($"Integration '{Name}' call '{operation}' timed out.", ex);
        }
        finally
        {
            _db.Set<IntegrationCallEntity>().Add(journal);
            await _db.SaveChangesAsync(CancellationToken.None);
        }
    }
}

/// <summary>KoreID identity gateway — verify + resolve.</summary>
public interface IKoreIdGateway
{
    Task<JsonObject> VerifyAsync(JsonObject identity, string correlationId, CancellationToken ct);
    Task<JsonObject> ResolveAsync(string koreId, string correlationId, CancellationToken ct);
}

public class KoreIdGateway : IntegrationGatewayBase, IKoreIdGateway, IScopedService
{
    public KoreIdGateway(OnboardingDbContext db, IConfiguration config, AuditFabric audit)
        : this(db, config, audit, new HttpClient()) { }

    public KoreIdGateway(OnboardingDbContext db, IConfiguration config, AuditFabric audit, HttpClient http)
        : base("koreid", db, config, http) { }

    public Task<JsonObject> VerifyAsync(JsonObject identity, string correlationId, CancellationToken ct)
        => CallAsync("verify", HttpMethod.Post, "/api/identity/verify", identity, correlationId, null, ct);

    public Task<JsonObject> ResolveAsync(string koreId, string correlationId, CancellationToken ct)
        => CallAsync("resolve", HttpMethod.Get, $"/api/identity/{Uri.EscapeDataString(koreId)}", null, correlationId, null, ct);
}

/// <summary>KoreCRM party gateway — upsert + fetch.</summary>
public interface IKoreCrmGateway
{
    Task<JsonObject> UpsertPartyAsync(JsonObject party, string correlationId, string? onboardingId, CancellationToken ct);
    Task<JsonObject> GetPartyAsync(string partyRef, string correlationId, CancellationToken ct);
}

public class KoreCrmGateway : IntegrationGatewayBase, IKoreCrmGateway, IScopedService
{
    public KoreCrmGateway(OnboardingDbContext db, IConfiguration config, AuditFabric audit)
        : this(db, config, audit, new HttpClient()) { }

    public KoreCrmGateway(OnboardingDbContext db, IConfiguration config, AuditFabric audit, HttpClient http)
        : base("korecrm", db, config, http) { }

    public Task<JsonObject> UpsertPartyAsync(JsonObject party, string correlationId, string? onboardingId, CancellationToken ct)
        => CallAsync("upsert-party", HttpMethod.Post, "/api/parties", party, correlationId, onboardingId, ct);

    public Task<JsonObject> GetPartyAsync(string partyRef, string correlationId, CancellationToken ct)
        => CallAsync("get-party", HttpMethod.Get, $"/api/parties/{Uri.EscapeDataString(partyRef)}", null, correlationId, null, ct);
}

/// <summary>Kore Academy gateway — live completion check + assignment push.</summary>
public interface IKoreAcademyGateway
{
    Task<JsonObject> CompletionAsync(string trainee, string course, string correlationId, CancellationToken ct);
    Task<JsonObject> AssignAsync(string trainee, string course, string role, string correlationId, string? onboardingId, CancellationToken ct);
}

public class KoreAcademyGateway : IntegrationGatewayBase, IKoreAcademyGateway, IScopedService
{
    public KoreAcademyGateway(OnboardingDbContext db, IConfiguration config, AuditFabric audit)
        : this(db, config, audit, new HttpClient()) { }

    public KoreAcademyGateway(OnboardingDbContext db, IConfiguration config, AuditFabric audit, HttpClient http)
        : base("academy", db, config, http) { }

    public Task<JsonObject> CompletionAsync(string trainee, string course, string correlationId, CancellationToken ct)
        => CallAsync("completion", HttpMethod.Get,
            $"/api/completions/{Uri.EscapeDataString(trainee)}/{Uri.EscapeDataString(course)}",
            null, correlationId, null, ct);

    public Task<JsonObject> AssignAsync(string trainee, string course, string role,
        string correlationId, string? onboardingId, CancellationToken ct)
        => CallAsync("assign", HttpMethod.Post, "/api/assignments",
            new JsonObject { ["trainee"] = trainee, ["course"] = course, ["role"] = role },
            correlationId, onboardingId, ct);
}
