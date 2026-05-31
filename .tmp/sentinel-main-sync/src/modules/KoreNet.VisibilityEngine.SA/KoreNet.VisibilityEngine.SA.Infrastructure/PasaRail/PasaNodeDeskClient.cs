using System.Net.Http;
using System.Net.Http.Headers;
using System.Text.Json;
using KoreNet.VisibilityEngine.SA.Core.Interfaces;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.VisibilityEngine.SA.Infrastructure.PasaRail;

/// <summary>
/// Real HTTPS client against the PASA universal-settlement node-desk status
/// endpoint. Fail-closed on transport, TLS, or parse errors.
/// </summary>
public sealed class PasaNodeDeskClient : IPasaNodeDeskClient
{
    private readonly IHttpClientFactory _httpFactory;
    private readonly IConfiguration _cfg;
    private readonly ILogger<PasaNodeDeskClient> _log;
    private readonly string _endpoint;
    private readonly string? _clientId;

    public PasaNodeDeskClient(IHttpClientFactory httpFactory, IConfiguration cfg, ILogger<PasaNodeDeskClient> log)
    {
        _httpFactory = httpFactory;
        _cfg = cfg;
        _log = log;
        _endpoint = cfg["PASA_NODEDESK_ENDPOINT"]
                 ?? Environment.GetEnvironmentVariable("PASA_NODEDESK_ENDPOINT")
                 ?? "https://pasa.co.za/universal/nodedesk";
        _clientId = cfg["PASA_CLIENT_ID"]
                 ?? Environment.GetEnvironmentVariable("PASA_CLIENT_ID");
    }

    public async Task<(bool Crossed, string RawJson, string? PasaReference)> CheckCrossingAsync(
        string uetr, string nodeDeskId, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(uetr))       throw new ArgumentException("UETR required (fail-closed).", nameof(uetr));
        if (string.IsNullOrWhiteSpace(nodeDeskId)) throw new ArgumentException("NodeDeskId required (fail-closed).", nameof(nodeDeskId));

        var client = _httpFactory.CreateClient("pasa-nodedesk");
        var url    = $"{_endpoint}?uetr={Uri.EscapeDataString(uetr)}&nodeDeskId={Uri.EscapeDataString(nodeDeskId)}";

        using var req = new HttpRequestMessage(HttpMethod.Get, url);
        req.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));
        if (!string.IsNullOrWhiteSpace(_clientId))
            req.Headers.TryAddWithoutValidation("X-Client-Id", _clientId);
        req.Headers.TryAddWithoutValidation("X-UETR", uetr);

        using var resp = await client.SendAsync(req, ct);
        var body = await resp.Content.ReadAsStringAsync(ct);
        if (!resp.IsSuccessStatusCode)
        {
            _log.LogWarning("PASA node-desk HTTP {code} for UETR {uetr}", (int)resp.StatusCode, uetr);
            throw new InvalidOperationException(
                $"PASA node-desk HTTP {(int)resp.StatusCode} (fail-closed).");
        }

        try
        {
            using var doc = JsonDocument.Parse(body);
            var root = doc.RootElement;
            var crossed =
                (root.TryGetProperty("crossed", out var a) && a.ValueKind == JsonValueKind.True) ||
                (root.TryGetProperty("nodeDeskCrossed", out var b) && b.ValueKind == JsonValueKind.True) ||
                (root.TryGetProperty("status", out var s)
                    && s.ValueKind == JsonValueKind.String
                    && s.GetString()?.ToUpperInvariant() == "CROSSED");
            string? pasaRef = null;
            if (root.TryGetProperty("pasaReference", out var r) && r.ValueKind == JsonValueKind.String)
                pasaRef = r.GetString();
            else if (root.TryGetProperty("reference", out var r2) && r2.ValueKind == JsonValueKind.String)
                pasaRef = r2.GetString();
            return (crossed, body, pasaRef);
        }
        catch (Exception ex)
        {
            _log.LogError(ex, "PASA node-desk response parse failure, body={body}", body);
            throw new InvalidOperationException(
                "PASA node-desk response was not valid JSON (fail-closed).", ex);
        }
    }
}
