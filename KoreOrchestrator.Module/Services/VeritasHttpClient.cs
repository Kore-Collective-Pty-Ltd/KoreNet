using System.Net.Http.Json;
using KoreVeritas.Module.Models;

namespace KoreOrchestrator.Module.Services;

/// <summary>
/// Typed HTTP client for KoreVeritas — Public Truth / VNO Emission.
/// Postflight step: emit a Verifiable Narrative Object after settlement completes.
/// Fail closed if OmniView drift is detected.
/// </summary>
public sealed class VeritasHttpClient
{
    private readonly HttpClient _http;

    public VeritasHttpClient(HttpClient http) => _http = http;

    public async Task<VnoProof?> EmitProofAsync(EmitProofRequest request, CancellationToken ct = default)
    {
        try
        {
            var resp = await _http.PostAsJsonAsync("/veritas/proof/emit", request, ct).ConfigureAwait(false);
            if (resp.StatusCode == System.Net.HttpStatusCode.Conflict)
            {
                // 409 = OmniView drift blocked emission — treat as fail-closed: return null.
                return null;
            }
            return resp.IsSuccessStatusCode
                ? await resp.Content.ReadFromJsonAsync<VnoProof>(cancellationToken: ct).ConfigureAwait(false)
                : null;
        }
        catch
        {
            return null;
        }
    }

    public async Task<VnoProof?> GetProofAsync(string proofId, CancellationToken ct = default)
    {
        try
        {
            return await _http.GetFromJsonAsync<VnoProof>($"/veritas/proof/{Uri.EscapeDataString(proofId)}", ct).ConfigureAwait(false);
        }
        catch
        {
            return null;
        }
    }
}
