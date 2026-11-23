using System.Net.Http.Json;
using KoreAegis.Module.Models;

namespace KoreOrchestrator.Module.Services;

/// <summary>
/// Typed HTTP client for KoreAegis — Liquidity Shock Absorber.
/// Preflight step 2: check for active stress events and triage plan state.
/// </summary>
public sealed class AegisHttpClient
{
    private readonly HttpClient _http;

    public AegisHttpClient(HttpClient http) => _http = http;

    /// <summary>
    /// Submit a stress event to Aegis and get back a deterministic triage plan.
    /// Fail-open: if Aegis is unreachable, returns null and the caller decides whether to proceed.
    /// Settlement-gating callers MUST treat null as fail-closed.
    /// </summary>
    public async Task<TriagePlan?> SubmitStressEventAsync(StressEvent stressEvent, CancellationToken ct = default)
    {
        try
        {
            var resp = await _http.PostAsJsonAsync("/aegis/stress/event", stressEvent, ct).ConfigureAwait(false);
            return resp.IsSuccessStatusCode
                ? await resp.Content.ReadFromJsonAsync<TriagePlan>(cancellationToken: ct).ConfigureAwait(false)
                : null;
        }
        catch
        {
            return null;
        }
    }

    /// <summary>Check whether a settlement-pausing stress condition is active on a corridor.</summary>
    public async Task<bool> IsSettlementPausedAsync(string correlationId, CancellationToken ct = default)
    {
        try
        {
            var resp = await _http.PostAsync($"/aegis/triage/plan?correlationId={Uri.EscapeDataString(correlationId)}", null, ct).ConfigureAwait(false);
            if (!resp.IsSuccessStatusCode) return false;
            var plan = await resp.Content.ReadFromJsonAsync<TriagePlan>(cancellationToken: ct).ConfigureAwait(false);
            return plan?.SettlementPaused ?? false;
        }
        catch
        {
            return false;
        }
    }
}
