using System.Net.Http.Json;
using KorePraetor.Module.Models;

namespace KoreOrchestrator.Module.Services;

/// <summary>
/// Typed HTTP client for KorePraetor — Human Authority Boundary.
/// Preflight step 1: validate authority envelope and check duress state.
/// </summary>
public sealed class PraetorHttpClient
{
    private readonly HttpClient _http;

    public PraetorHttpClient(HttpClient http) => _http = http;

    public async Task<PraetorStatus?> GetStatusAsync(CancellationToken ct = default)
    {
        try
        {
            return await _http.GetFromJsonAsync<PraetorStatus>("/praetor/status", ct).ConfigureAwait(false);
        }
        catch
        {
            return null; // Fail-open for status reads only; action gates remain fail-closed.
        }
    }

    public async Task<(bool ok, string? error)> ValidateEnvelopeAsync(
        AuthorityEnvelope envelope, CancellationToken ct = default)
    {
        try
        {
            var resp = await _http.PostAsJsonAsync("/praetor/authority/envelope", envelope, ct).ConfigureAwait(false);
            return resp.IsSuccessStatusCode
                ? (true, null)
                : (false, $"Praetor rejected envelope: HTTP {(int)resp.StatusCode}");
        }
        catch (Exception ex)
        {
            return (false, $"Praetor unreachable: {ex.Message}");
        }
    }
}
