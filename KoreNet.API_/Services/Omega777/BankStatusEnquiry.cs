using System.Net.Http.Json;
using System.Text.Json;
using KoreNet.OmegaEngine.Omega777;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.Omega777;

/// <summary>
/// H2H bank status enquiry — polls the bank's host-to-host status endpoint for
/// instructions whose transmission outcome is unresolved. Endpoint URLs come
/// from configuration (<c>Omega777:StatusEnquiry:Urls:{route}</c>); a route
/// with no configured endpoint reports NotFound rather than guessing.
/// </summary>
public class H2HBankStatusEnquiry : IBankStatusEnquiry
{
    private readonly IConfiguration _configuration;
    private readonly IHttpClientFactory _httpFactory;
    private readonly ILogger<H2HBankStatusEnquiry> _logger;

    public H2HBankStatusEnquiry(
        IConfiguration configuration,
        IHttpClientFactory httpFactory,
        ILogger<H2HBankStatusEnquiry> logger)
    {
        _configuration = configuration;
        _httpFactory = httpFactory;
        _logger = logger;
    }

    public async Task<BankStatusEnquiryResult> EnquireAsync(
        string route, string uetr, string? bankReference, CancellationToken ct = default)
    {
        var url = _configuration[$"Omega777:StatusEnquiry:Urls:{route}"];
        if (string.IsNullOrWhiteSpace(url))
        {
            return BankStatusEnquiryResult.NotFound($"no status-enquiry endpoint configured for route {route}");
        }

        var separator = url.Contains('?') ? '&' : '?';
        var requestUri = $"{url}{separator}uetr={Uri.EscapeDataString(uetr)}" +
                         (string.IsNullOrWhiteSpace(bankReference)
                             ? string.Empty
                             : $"&bankReference={Uri.EscapeDataString(bankReference)}");

        try
        {
            var client = _httpFactory.CreateClient("Omega777BankStatusEnquiry");
            using var response = await client.GetAsync(requestUri, ct);
            if (response.StatusCode == System.Net.HttpStatusCode.NotFound)
            {
                return BankStatusEnquiryResult.NotFound("bank has no record of the instruction");
            }
            response.EnsureSuccessStatusCode();

            var doc = await JsonSerializer.DeserializeAsync<JsonElement>(
                await response.Content.ReadAsStreamAsync(ct), cancellationToken: ct);
            return Map(doc);
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
        {
            _logger.LogWarning(ex, "H2H status enquiry failed for uetr {Uetr} on route {Route}", uetr, route);
            return BankStatusEnquiryResult.NotFound($"status enquiry unreachable: {ex.Message}");
        }
    }

    private static BankStatusEnquiryResult Map(JsonElement doc)
    {
        if (doc.ValueKind != JsonValueKind.Object)
        {
            return BankStatusEnquiryResult.NotFound("unrecognized status-enquiry response");
        }

        var state = doc.TryGetProperty("state", out var s) && s.ValueKind == JsonValueKind.String
            ? s.GetString()
            : doc.TryGetProperty("status", out var s2) && s2.ValueKind == JsonValueKind.String
                ? s2.GetString()
                : null;
        var bankRef = doc.TryGetProperty("bankReference", out var b) && b.ValueKind == JsonValueKind.String
            ? b.GetString()
            : doc.TryGetProperty("paymentId", out var p) && p.ValueKind == JsonValueKind.String
                ? p.GetString()
                : null;

        return (state ?? string.Empty).Trim().ToUpperInvariant() switch
        {
            "TRANSMITTED" or "ACCEPTED" or "ACCP" or "PDNG" =>
                new BankStatusEnquiryResult(true, InstructionState.Transmitted, bankRef),
            "RECONCILED" or "SETTLED" or "ACCC" =>
                new BankStatusEnquiryResult(true, InstructionState.Reconciled, bankRef),
            "REJECTED" or "RJCT" or "FAILED" =>
                new BankStatusEnquiryResult(true, InstructionState.Failed, bankRef),
            _ => BankStatusEnquiryResult.NotFound($"unrecognized bank state '{state}'"),
        };
    }
}

/// <summary>
/// Singleton façade over the scoped <see cref="H2HBankStatusEnquiry"/> so the
/// hosted recovery worker can resolve it from the root provider.
/// </summary>
public sealed class ScopedBankStatusEnquiry : IBankStatusEnquiry
{
    private readonly IServiceScopeFactory _scopeFactory;
    private readonly ILogger<ScopedBankStatusEnquiry> _logger;

    public ScopedBankStatusEnquiry(IServiceScopeFactory scopeFactory, ILogger<ScopedBankStatusEnquiry> logger)
    {
        _scopeFactory = scopeFactory;
        _logger = logger;
    }

    public async Task<BankStatusEnquiryResult> EnquireAsync(
        string route, string uetr, string? bankReference, CancellationToken ct = default)
    {
        await using var scope = _scopeFactory.CreateAsyncScope();
        var enquiry = scope.ServiceProvider.GetService<H2HBankStatusEnquiry>();
        if (enquiry is null)
        {
            _logger.LogWarning("H2HBankStatusEnquiry is not registered — cannot resolve uetr {Uetr}", uetr);
            return BankStatusEnquiryResult.NotFound("status enquiry service unavailable");
        }
        return await enquiry.EnquireAsync(route, uetr, bankReference, ct);
    }
}
