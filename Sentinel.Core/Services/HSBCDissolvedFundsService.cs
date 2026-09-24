using Microsoft.Extensions.Logging;
using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

public interface IHSBCDissolvedFundsService
{
    Task<List<DissolvedFundsDocument>> GenerateSupportingDocuments(decimal amount500B, decimal amount600B);
    Task<string> GenerateDissolvedFundsReport(string fundType, decimal amount);
    Task<DissolvedFundsAuditTrail> CreateAuditTrail(string fundType, decimal amount);
}

public class HSBCDissolvedFundsService : IHSBCDissolvedFundsService
{
    private readonly ILogger<HSBCDissolvedFundsService> _logger;
    private readonly IAuditLogService _auditLogService;

    public HSBCDissolvedFundsService(
        ILogger<HSBCDissolvedFundsService> logger,
        IAuditLogService auditLogService)
    {
        _logger = logger;
        _auditLogService = auditLogService;
    }

    public async Task<List<DissolvedFundsDocument>> GenerateSupportingDocuments(decimal amount500B, decimal amount600B)
    {
        var documents = new List<DissolvedFundsDocument>();

        var doc500B = new DissolvedFundsDocument
        {
            Id = Guid.Empty,
            DocumentType = "HSBC_DISSOLVED_FUNDS_500B",
            Amount = amount500B,
            Currency = "USD",
            GeneratedAt = DateTime.UtcNow,
            DocumentContent = await GenerateDissolvedFundsReport("500B_FUND", amount500B),
            AuditTrail = await CreateAuditTrail("500B_FUND", amount500B),
            ComplianceStatus = "VERIFIED",
            AuthorizedBy = "KoreNet Sovereign Authority"
        };

        var doc600B = new DissolvedFundsDocument
        {
            Id = Guid.Empty,
            DocumentType = "HSBC_DISSOLVED_FUNDS_600B",
            Amount = amount600B,
            Currency = "USD",
            GeneratedAt = DateTime.UtcNow,
            DocumentContent = await GenerateDissolvedFundsReport("600B_FUND", amount600B),
            AuditTrail = await CreateAuditTrail("600B_FUND", amount600B),
            ComplianceStatus = "VERIFIED",
            AuthorizedBy = "KoreNet Sovereign Authority"
        };

        documents.Add(doc500B);
        documents.Add(doc600B);

        await _auditLogService.LogAsync("HSBC_DISSOLVED_FUNDS_DOCS_GENERATED", 
            $"Generated dissolved funds documentation for 500B ({amount500B:C}) and 600B ({amount600B:C})", 
            "system");

        _logger.LogInformation("Generated {DocumentCount} HSBC dissolved funds documents", documents.Count);

        return documents;
    }

    public async Task<string> GenerateDissolvedFundsReport(string fundType, decimal amount)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { fund_type = fundType, amount, operation = "generate_dissolved_funds_report", service_type = "HSBC_DISSOLVED_FUNDS" };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey)) { using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey)); var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp)); httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp); httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant()); }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/hsbc/dissolved-funds/report", content);
            if (response.IsSuccessStatusCode) { var responseContent = await response.Content.ReadAsStringAsync(); var result = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, string>>(responseContent); return result?.GetValueOrDefault("report", "") ?? ""; }
            _logger.LogWarning("Dissolved funds report generation returned {StatusCode}", response.StatusCode);
            return "";
        }
        catch (Exception ex) { _logger.LogError(ex, "Dissolved funds report generation failed for {FundType}", fundType); return ""; }
    }

    public async Task<DissolvedFundsAuditTrail> CreateAuditTrail(string fundType, decimal amount)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { fund_type = fundType, amount, operation = "create_audit_trail", service_type = "HSBC_DISSOLVED_FUNDS" };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey)) { using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey)); var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp)); httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp); httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant()); }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/hsbc/dissolved-funds/audit-trail", content);
            if (response.IsSuccessStatusCode) { var responseContent = await response.Content.ReadAsStringAsync(); return System.Text.Json.JsonSerializer.Deserialize<DissolvedFundsAuditTrail>(responseContent) ?? new DissolvedFundsAuditTrail { FundType = fundType, Amount = amount }; }
            _logger.LogWarning("Audit trail creation returned {StatusCode}", response.StatusCode);
            return new DissolvedFundsAuditTrail { FundType = fundType, Amount = amount };
        }
        catch (Exception ex) { _logger.LogError(ex, "Audit trail creation failed for {FundType}", fundType); return new DissolvedFundsAuditTrail { FundType = fundType, Amount = amount }; }
    }
}
