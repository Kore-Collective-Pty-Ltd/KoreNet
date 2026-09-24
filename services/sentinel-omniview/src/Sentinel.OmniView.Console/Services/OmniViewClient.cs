using System.Net.Http.Json;
using Sentinel.OmniView.Console.Models;

namespace Sentinel.OmniView.Console.Services;

public sealed class OmniViewClient
{
    private readonly HttpClient _http;

    public OmniViewClient(HttpClient http)
    {
        _http = http;
    }

    public async Task<IReadOnlyList<VisibilityRecord>> GetRecentVisibilityAsync(int take = 100)
    {
        var response = await _http.GetAsync($"/api/visibility?take={take}");
        response.EnsureSuccessStatusCode();
        var data = await response.Content.ReadFromJsonAsync<List<VisibilityRecord>>();
        return data ?? new List<VisibilityRecord>();
    }

    public async Task<IReadOnlyList<KrptTrigger>> RaiseVisibilityRepairAsync(CancellationToken ct = default)
    {
        var response = await _http.PostAsync("/api/krpt/visibility-repair", content: null, ct);
        response.EnsureSuccessStatusCode();
        var data = await response.Content.ReadFromJsonAsync<List<KrptTrigger>>(cancellationToken: ct);
        return data ?? new List<KrptTrigger>();
    }

    public async Task<IReadOnlyList<VisibilityRepairAction>> GetRepairPlanAsync(CancellationToken ct = default)
    {
        var response = await _http.GetAsync("/api/visibility/repair-plan", ct);
        response.EnsureSuccessStatusCode();
        var data = await response.Content.ReadFromJsonAsync<List<VisibilityRepairAction>>(cancellationToken: ct);
        return data ?? new List<VisibilityRepairAction>();
    }

    public async Task<IReadOnlyList<SettlementInstruction>> GetSsiAsync(CancellationToken ct = default)
    {
        var response = await _http.GetAsync("/api/ssi", ct);
        response.EnsureSuccessStatusCode();
        var data = await response.Content.ReadFromJsonAsync<List<SettlementInstruction>>(cancellationToken: ct);
        return data ?? new List<SettlementInstruction>();
    }

    public async Task<SettlementInstruction?> GetSsiFromKoreIdAsync(string koreId, CancellationToken ct = default)
    {
        var response = await _http.GetAsync($"/api/ssi/from-koreid?koreId={Uri.EscapeDataString(koreId)}", ct);
        if (response.StatusCode == System.Net.HttpStatusCode.NotFound)
            return null;
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<SettlementInstruction>(cancellationToken: ct);
    }
}
