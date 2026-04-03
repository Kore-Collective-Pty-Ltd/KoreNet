using KoreNet.PostGenesisVerification.Host;
using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using KoreNet.PreGenesisReadiness.Host;
using KoreNet.GenesisFinalization.Host;
using KoreNet.Forensics.Enums;
using KoreNet.Forensics.Models;
using KoreNet.Forensics.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new Microsoft.OpenApi.OpenApiInfo
    {
        Title = "KoreNet Forensics API",
        Version = "77.7.7",
        Description = "Phase 4-5: Append-only forensic ledger and evidence bundle generation. Generates forensics-report.pdf, event-timeline.json, and hash-proof.txt."
    
    // Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

});

builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

builder.Services.AddHealthChecks();

var fabricDataUrl = Environment.GetEnvironmentVariable("FABRIC_DATA_URL")
    ?? builder.Configuration["FabricData:BaseUrl"]
    ?? throw new InvalidOperationException("[PRODUCTION-ENFORCEMENT] FABRIC_DATA_URL is required. In-memory forensic repositories are not permitted in production.");

builder.Services.AddHttpClient("FabricData", client =>
{
    client.BaseAddress = new Uri(fabricDataUrl);
    client.Timeout = TimeSpan.FromSeconds(30);
    client.DefaultRequestHeaders.Add("User-Agent", "KoreNet-Forensics/77.7.7");
});

builder.Services.AddSingleton<IForensicLedgerRepository>(sp =>
    new FabricDataForensicLedgerRepository(
        sp.GetRequiredService<IHttpClientFactory>(),
        sp.GetRequiredService<ILogger<FabricDataForensicLedgerRepository>>()));
builder.Services.AddSingleton<IEvidenceBundleRepository>(sp =>
    new FabricDataEvidenceBundleRepository(
        sp.GetRequiredService<IHttpClientFactory>(),
        sp.GetRequiredService<ILogger<FabricDataEvidenceBundleRepository>>()));

builder.Services.AddSingleton<IMerkleProofService, MerkleProofService>();
builder.Services.AddSingleton<IForensicLedgerService, ForensicLedgerService>();
builder.Services.AddSingleton<IEvidenceBundleGeneratorService, EvidenceBundleGeneratorService>();

// Pre-Genesis Readiness Assessment
builder.Services.AddPreGenesisReadiness(builder.Configuration);
// Genesis Global Finalization
builder.Services.AddGenesisFinalization(builder.Configuration);
// Post-Genesis Verification
builder.Services.AddPostGenesisVerification(builder.Configuration);

builder.Services.AddLogging(logging =>
{
    logging.AddConsole();
    logging.SetMinimumLevel(LogLevel.Information);
});

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseRouting();
app.UseAuthorization();

app.MapControllers();
app.MapHealthChecks("/health");
app.MapGrpcReflectionService();

app.Logger.LogInformation("KoreNet Forensics v77.7.7 starting...");
app.Logger.LogInformation("Phase 4-5: Append-only forensic ledger and evidence bundle generation");
app.Logger.LogInformation("Outputs: forensics-report.pdf, event-timeline.json, hash-proof.txt");

app.Run();

namespace KoreNet.Forensics.Services
{
    public class FabricDataForensicLedgerRepository : IForensicLedgerRepository
    {
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly ILogger<FabricDataForensicLedgerRepository> _logger;

        public FabricDataForensicLedgerRepository(IHttpClientFactory httpClientFactory, ILogger<FabricDataForensicLedgerRepository> logger)
        {
            _httpClientFactory = httpClientFactory;
            _logger = logger;
        }

        private HttpClient CreateClient() => _httpClientFactory.CreateClient("FabricData");

        public async Task InsertEntryAsync(ForensicLedgerEntry entry, CancellationToken ct = default)
        {
            var client = CreateClient();
            var json = System.Text.Json.JsonSerializer.Serialize(entry);
            var response = await client.PostAsync("/api/forensic-ledger/entries",
                new StringContent(json, System.Text.Encoding.UTF8, "application/json"), ct);
            response.EnsureSuccessStatusCode();
            var body = await response.Content.ReadAsStringAsync(ct);
            var result = System.Text.Json.JsonSerializer.Deserialize<ForensicLedgerEntry>(body,
                new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
            if (result != null) entry.Id = result.Id;
        }

        public async Task<ForensicLedgerEntry?> GetEntryByIdAsync(string entryId, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.GetAsync($"/api/forensic-ledger/entries/{Uri.EscapeDataString(entryId)}", ct);
            if (!response.IsSuccessStatusCode) return null;
            var body = await response.Content.ReadAsStringAsync(ct);
            return System.Text.Json.JsonSerializer.Deserialize<ForensicLedgerEntry>(body,
                new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
        }

        public async Task<List<ForensicLedgerEntry>> GetEntriesForTransactionAsync(string transactionId, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.GetAsync($"/api/forensic-ledger/entries?transactionId={Uri.EscapeDataString(transactionId)}", ct);
            response.EnsureSuccessStatusCode();
            var body = await response.Content.ReadAsStringAsync(ct);
            return System.Text.Json.JsonSerializer.Deserialize<List<ForensicLedgerEntry>>(body,
                new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new();
        }

        public async Task<List<ForensicLedgerEntry>> GetEntriesForVaultAsync(string vaultId, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.GetAsync($"/api/forensic-ledger/entries?vaultId={Uri.EscapeDataString(vaultId)}", ct);
            response.EnsureSuccessStatusCode();
            var body = await response.Content.ReadAsStringAsync(ct);
            return System.Text.Json.JsonSerializer.Deserialize<List<ForensicLedgerEntry>>(body,
                new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new();
        }

        public async Task<List<ForensicLedgerEntry>> GetEntriesForAnomalyAsync(string anomalyId, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.GetAsync($"/api/forensic-ledger/entries?anomalyId={Uri.EscapeDataString(anomalyId)}", ct);
            response.EnsureSuccessStatusCode();
            var body = await response.Content.ReadAsStringAsync(ct);
            return System.Text.Json.JsonSerializer.Deserialize<List<ForensicLedgerEntry>>(body,
                new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new();
        }

        public async Task<List<ForensicLedgerEntry>> GetEntriesByTimeRangeAsync(DateTime startUtc, DateTime endUtc, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.GetAsync($"/api/forensic-ledger/entries?startUtc={Uri.EscapeDataString(startUtc.ToString("O"))}&endUtc={Uri.EscapeDataString(endUtc.ToString("O"))}", ct);
            response.EnsureSuccessStatusCode();
            var body = await response.Content.ReadAsStringAsync(ct);
            return System.Text.Json.JsonSerializer.Deserialize<List<ForensicLedgerEntry>>(body,
                new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new();
        }

        public async Task<ForensicLedgerEntry?> GetLatestEntryAsync(CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.GetAsync("/api/forensic-ledger/entries/latest", ct);
            if (!response.IsSuccessStatusCode) return null;
            var body = await response.Content.ReadAsStringAsync(ct);
            return System.Text.Json.JsonSerializer.Deserialize<ForensicLedgerEntry>(body,
                new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
        }

        public async Task<List<ForensicLedgerEntry>> GetAllEntriesAsync(CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.GetAsync("/api/forensic-ledger/entries", ct);
            response.EnsureSuccessStatusCode();
            var body = await response.Content.ReadAsStringAsync(ct);
            return System.Text.Json.JsonSerializer.Deserialize<List<ForensicLedgerEntry>>(body,
                new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new();
        }
    }

    public class FabricDataEvidenceBundleRepository : IEvidenceBundleRepository
    {
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly ILogger<FabricDataEvidenceBundleRepository> _logger;

        public FabricDataEvidenceBundleRepository(IHttpClientFactory httpClientFactory, ILogger<FabricDataEvidenceBundleRepository> logger)
        {
            _httpClientFactory = httpClientFactory;
            _logger = logger;
        }

        private HttpClient CreateClient() => _httpClientFactory.CreateClient("FabricData");

        public async Task InsertBundleAsync(EvidenceBundle bundle, CancellationToken ct = default)
        {
            var client = CreateClient();
            var json = System.Text.Json.JsonSerializer.Serialize(bundle);
            var response = await client.PostAsync("/api/evidence-bundles",
                new StringContent(json, System.Text.Encoding.UTF8, "application/json"), ct);
            response.EnsureSuccessStatusCode();
            var body = await response.Content.ReadAsStringAsync(ct);
            var result = System.Text.Json.JsonSerializer.Deserialize<EvidenceBundle>(body,
                new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
            if (result != null) bundle.Id = result.Id;
        }

        public async Task UpdateBundleAsync(EvidenceBundle bundle, CancellationToken ct = default)
        {
            var client = CreateClient();
            var json = System.Text.Json.JsonSerializer.Serialize(bundle);
            var response = await client.PutAsync($"/api/evidence-bundles/{Uri.EscapeDataString(bundle.BundleId)}",
                new StringContent(json, System.Text.Encoding.UTF8, "application/json"), ct);
            response.EnsureSuccessStatusCode();
        }

        public async Task<EvidenceBundle?> GetBundleByIdAsync(string bundleId, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.GetAsync($"/api/evidence-bundles/{Uri.EscapeDataString(bundleId)}", ct);
            if (!response.IsSuccessStatusCode) return null;
            var body = await response.Content.ReadAsStringAsync(ct);
            return System.Text.Json.JsonSerializer.Deserialize<EvidenceBundle>(body,
                new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
        }

        public async Task<List<EvidenceBundle>> GetBundlesForCaseAsync(string caseId, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.GetAsync($"/api/evidence-bundles?caseId={Uri.EscapeDataString(caseId)}", ct);
            response.EnsureSuccessStatusCode();
            var body = await response.Content.ReadAsStringAsync(ct);
            return System.Text.Json.JsonSerializer.Deserialize<List<EvidenceBundle>>(body,
                new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new();
        }

        public async Task<List<EvidenceBundle>> GetBundlesForAnomalyAsync(string anomalyId, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.GetAsync($"/api/evidence-bundles?anomalyId={Uri.EscapeDataString(anomalyId)}", ct);
            response.EnsureSuccessStatusCode();
            var body = await response.Content.ReadAsStringAsync(ct);
            return System.Text.Json.JsonSerializer.Deserialize<List<EvidenceBundle>>(body,
                new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new();
        }
    }
}
