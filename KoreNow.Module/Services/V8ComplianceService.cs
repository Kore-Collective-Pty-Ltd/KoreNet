using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Microsoft.Extensions.Logging;

namespace KoreNow.Module.Services;

public interface IV8ComplianceService
{
    /// <summary>
    /// Runs the real compliance screening phases against the KoreNet API
    /// surface (the same endpoints the settlement engine invokes):
    /// compliance/validate, sanctions-screening, aml-validation,
    /// kyc-verification. Fail-closed: any unreachable phase is reported as
    /// failed, never assumed passed.
    /// </summary>
    Task<V8ComplianceCheckResult> CheckAsync(V8ComplianceCheckRequest request, string? correlationId, CancellationToken ct = default);
}

public sealed class V8ComplianceService : IV8ComplianceService
{
    private static readonly (string Phase, string Path)[] Phases =
    {
        ("compliance-validate", "/api/compliance/validate"),
        ("sanctions-screening", "/api/compliance/sanctions-screening"),
        ("aml-validation", "/api/compliance/aml-validation"),
        ("kyc-verification", "/api/compliance/kyc-verification"),
    };

    private readonly HttpClient _http;
    private readonly IAuditTrail _audit;
    private readonly ILogger<V8ComplianceService> _logger;
    private readonly string _apiUrl;

    public V8ComplianceService(
        IHttpClientFactory httpClientFactory,
        IAuditTrail audit,
        ILogger<V8ComplianceService> logger)
    {
        _http = httpClientFactory.CreateClient("KoreNowSettlement");
        _audit = audit;
        _logger = logger;
        _apiUrl = Environment.GetEnvironmentVariable("KORENET_API_URL") ?? "https://api.korenet.cloud";
    }

    public async Task<V8ComplianceCheckResult> CheckAsync(
        V8ComplianceCheckRequest request, string? correlationId, CancellationToken ct = default)
    {
        var checkId = $"KORE-V8-COMP-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
        var result = new V8ComplianceCheckResult { CheckId = checkId, CorrelationId = correlationId };

        var payload = JsonSerializer.Serialize(new
        {
            checkId,
            request.Subject,
            request.Jurisdiction,
            request.Amount,
            request.Currency,
            correlationId,
            timestamp = DateTime.UtcNow
        });

        foreach (var (phase, path) in Phases)
        {
            try
            {
                var response = await _http.PostAsync(
                    $"{_apiUrl}{path}",
                    new StringContent(payload, Encoding.UTF8, "application/json"), ct);
                result.Phases[phase] = response.IsSuccessStatusCode;
                if (!response.IsSuccessStatusCode)
                    result.PhaseDetails[phase] = $"HTTP {(int)response.StatusCode}";
            }
            catch (Exception ex)
            {
                // Fail closed — an unreachable screening phase is a failed phase.
                result.Phases[phase] = false;
                result.PhaseDetails[phase] = ex.Message;
                _logger.LogWarning(ex, "[{CheckId}] compliance phase {Phase} unreachable", checkId, phase);
            }
        }

        result.Passed = result.Phases.Count == Phases.Length &&
                        !result.Phases.ContainsValue(false);
        result.CompletedAt = DateTime.UtcNow;

        await _audit.LogAsync("KoreNow.V8ComplianceCheck", new
        {
            checkId,
            request.Subject,
            request.Jurisdiction,
            passed = result.Passed,
            phases = result.Phases,
            correlationId
        });

        return result;
    }
}

public sealed class V8ComplianceCheckRequest
{
    public string Subject { get; set; } = string.Empty;
    public string? Jurisdiction { get; set; }
    public decimal? Amount { get; set; }
    public string? Currency { get; set; }
    public string? CorrelationId { get; set; }
}

public sealed class V8ComplianceCheckResult
{
    public string CheckId { get; set; } = string.Empty;
    public bool Passed { get; set; }
    public Dictionary<string, bool> Phases { get; set; } = new();
    public Dictionary<string, string> PhaseDetails { get; set; } = new();
    public string? CorrelationId { get; set; }
    public DateTime CompletedAt { get; set; }
}
