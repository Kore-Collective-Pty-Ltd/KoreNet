using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.KoreChain
{
    public class KoreChainHttpClient : IKoreChainClient
    {
        private readonly HttpClient _http;
        private readonly KoreChainOptions _opts;

        public KoreChainHttpClient(HttpClient httpClient, KoreChainOptions options)
        {
            _http = httpClient;
            _opts = options;
            if (!string.IsNullOrWhiteSpace(_opts.ApiKey))
            {
                _http.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", _opts.ApiKey);
            }
            _http.Timeout = TimeSpan.FromSeconds(Math.Max(5, _opts.TimeoutSeconds));
            _http.DefaultRequestHeaders.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));
        }

        public async Task<AnchorResult> AnchorTamperLockAsync(AnchorRequest request, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(_opts.Endpoint))
            {
                throw new InvalidOperationException("KoreChain endpoint is not configured (KoreChain:Endpoint is empty)."); // Production: operation guard
            }

            var url = $"{_opts.Endpoint.TrimEnd('/')}/v1/anchor";
            var body = JsonSerializer.Serialize(new
            {
                uetr = request.Uetr,
                pid = request.Pid,
                koreId = request.KoreId,
                artifacts = request.Artifacts
            });
            var resp = await _http.PostAsync(url, new StringContent(body, Encoding.UTF8, "application/json"), ct);
            resp.EnsureSuccessStatusCode();
            using var stream = await resp.Content.ReadAsStreamAsync(ct);
            var doc = await JsonDocument.ParseAsync(stream, cancellationToken: ct);
            var root = doc.RootElement;
            var anchorHash = root.GetProperty("anchorHash").GetString() ?? "";
            var txId = root.GetProperty("txId").GetString() ?? "";
            var ts = root.TryGetProperty("timestamp", out var tsEl) ? tsEl.GetDateTimeOffset() : DateTimeOffset.UtcNow;
            var network = root.TryGetProperty("network", out var nEl) ? (nEl.GetString() ?? _opts.Network) : _opts.Network;
            var certJson = root.TryGetProperty("certificateJson", out var cEl) ? cEl.GetRawText() : null;
            var anchorType = root.TryGetProperty("anchorType", out var atEl) ? atEl.GetString() : null;
            bool? externallyAnchored = root.TryGetProperty("externallyAnchored", out var eaEl) && eaEl.ValueKind is JsonValueKind.True or JsonValueKind.False
                ? eaEl.GetBoolean()
                : null;
            bool? durable = root.TryGetProperty("durable", out var dEl) && dEl.ValueKind is JsonValueKind.True or JsonValueKind.False
                ? dEl.GetBoolean()
                : null;
            return new AnchorResult(anchorHash, txId, ts, network, certJson, anchorType, externallyAnchored, durable);
        }

        public async Task BroadcastAsync(string koreId, string uetr, string pid, string txHash, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(_opts.Endpoint))
            {
                throw new InvalidOperationException("KoreChain endpoint is not configured (KoreChain:Endpoint is empty)."); // Production: operation guard
            }

            var url = $"{_opts.Endpoint.TrimEnd('/')}/v1/broadcast";
            var body = JsonSerializer.Serialize(new { koreId, uetr, pid, txHash });
            var resp = await _http.PostAsync(url, new StringContent(body, Encoding.UTF8, "application/json"), ct);
            resp.EnsureSuccessStatusCode();
        }
    }
}
