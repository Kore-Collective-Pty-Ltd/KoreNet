using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.Gateway
{
    /// <summary>Result of a gateway proxy call. Fail-closed: Ok is false unless the
    /// downstream returned a 2xx with a body we forward verbatim.</summary>
    public sealed record GatewayResult(bool Ok, int StatusCode, string? Json, string? Error);

    public interface ISovereignGatewayService
    {
        IReadOnlyList<SovereignEndpoint> Catalog(SovereignSurfaceKind? kind = null);

        /// <summary>Read-oriented GET probe against a control-plane / mesh endpoint's status path.</summary>
        Task<GatewayResult> GetStatusAsync(string key, string correlationId, CancellationToken ct);

        /// <summary>
        /// Forward a JSON body (JSON-RPC for MCP, memory op for VectorMesh) via POST.
        /// <paramref name="requiredKind"/> optionally pins the call to a single
        /// <see cref="SovereignSurfaceKind"/>: the MCP invoke surface passes
        /// <see cref="SovereignSurfaceKind.Mcp"/> so ControlPlane/Mesh/Memory keys
        /// can never receive a tool-call POST, even if a future upstream gains one.
        /// </summary>
        Task<GatewayResult> PostAsync(string key, string relativePath, string bodyJson, string correlationId,
            CancellationToken ct, SovereignSurfaceKind? requiredKind = null);
    }

    /// <summary>
    /// The single sanctioned egress to the sovereign fabric (control planes,
    /// MCP fleet, mesh, VectorMesh). Deny-by-default (allow-list registry),
    /// correlationId-propagating, bounded-timeout, and fail-closed: any transport
    /// fault or non-2xx becomes an explicit error result (never a fabricated OK),
    /// and is structured-logged for EventBus error routing.
    /// </summary>
    public sealed class SovereignGatewayService : ISovereignGatewayService
    {
        public const string HttpClientName = "SovereignGateway";

        private readonly IHttpClientFactory _httpClientFactory;
        private readonly ILogger<SovereignGatewayService> _logger;

        public SovereignGatewayService(
            IHttpClientFactory httpClientFactory,
            ILogger<SovereignGatewayService> logger)
        {
            _httpClientFactory = httpClientFactory;
            _logger = logger;
        }

        public IReadOnlyList<SovereignEndpoint> Catalog(SovereignSurfaceKind? kind = null)
            => kind is null
                ? SovereignEndpointRegistry.Endpoints
                : new List<SovereignEndpoint>(SovereignEndpointRegistry.OfKind(kind.Value));

        public async Task<GatewayResult> GetStatusAsync(string key, string correlationId, CancellationToken ct)
        {
            var ep = SovereignEndpointRegistry.Find(key);
            if (ep is null)
                return DenyUnknown(key, correlationId);
            if (!ep.TryResolveBaseUrl(out var baseUrl, out var urlError))
                return Deny(key, correlationId, urlError);

            using var req = new HttpRequestMessage(HttpMethod.Get, ep.StatusUrl(baseUrl));
            return await SendAsync(ep, req, correlationId, ct);
        }

        public async Task<GatewayResult> PostAsync(
            string key, string relativePath, string bodyJson, string correlationId, CancellationToken ct,
            SovereignSurfaceKind? requiredKind = null)
        {
            var ep = SovereignEndpointRegistry.Find(key);
            if (ep is null)
                return DenyUnknown(key, correlationId);

            // Kind allow-listing: a tool-call/state-changing surface may only POST to
            // endpoints of its declared kind. ControlPlane keys stay read-only (GET
            // statusPath via GetStatusAsync); they must never receive a JSON-RPC POST.
            if (requiredKind is { } kind && ep.Kind != kind)
                return Deny(key, correlationId,
                    $"endpoint kind '{ep.Kind}' is not invocable via this surface (requires kind '{kind}')");
            if (requiredKind == SovereignSurfaceKind.Mcp && !ep.ApiInvoke)
                return Deny(key, correlationId,
                    "endpoint is catalogued for discovery only; API invoke is not enabled (use a direct gateway session)");
            if (!ep.TryResolveBaseUrl(out var baseUrl, out var urlError))
                return Deny(key, correlationId, urlError);

            var suffix = string.IsNullOrEmpty(relativePath)
                ? string.Empty
                : (relativePath.StartsWith('/') ? relativePath : "/" + relativePath);
            var url = baseUrl + suffix;
            using var req = new HttpRequestMessage(HttpMethod.Post, url)
            {
                Content = new StringContent(bodyJson ?? "{}", Encoding.UTF8, "application/json"),
            };
            return await SendAsync(ep, req, correlationId, ct);
        }

        private async Task<GatewayResult> SendAsync(
            SovereignEndpoint ep, HttpRequestMessage req, string correlationId, CancellationToken ct)
        {
            req.Headers.TryAddWithoutValidation("X-Correlation-Id", correlationId);
            req.Headers.TryAddWithoutValidation("X-Kore-Gateway", "sovereign-gateway");

            // Internal hop auth: downstream sovereign surfaces (e.g. the
            // fleet-topology mesh endpoint) sit behind Bearer/AgentApiKey. The
            // gateway authenticates itself with the same agent key the
            // AgentApiKey scheme resolves (SOVEREIGN_GATEWAY_AGENT_KEY override,
            // else KORENET_AGENT_AUTH_KEY). Absent key → request goes unsigned
            // and the downstream fails closed, never fake-OK.
            var agentKey = Environment.GetEnvironmentVariable("SOVEREIGN_GATEWAY_AGENT_KEY")
                ?? Environment.GetEnvironmentVariable("KORENET_AGENT_AUTH_KEY");
            if (!string.IsNullOrWhiteSpace(agentKey))
                req.Headers.TryAddWithoutValidation("X-Api-Key", agentKey.Trim());

            try
            {
                var client = _httpClientFactory.CreateClient(HttpClientName);
                using var resp = await client.SendAsync(req, HttpCompletionOption.ResponseContentRead, ct);
                var body = await resp.Content.ReadAsStringAsync(ct);

                if (!resp.IsSuccessStatusCode)
                {
                    _logger.LogWarning(
                        "{CorrelationId} gateway downstream non-2xx key={Key} status={Status}",
                        correlationId, ep.Key, (int)resp.StatusCode);
                    return new GatewayResult(false, (int)resp.StatusCode, null,
                        $"downstream {ep.Key} returned {(int)resp.StatusCode}");
                }

                return new GatewayResult(true, (int)resp.StatusCode, body, null);
            }
            catch (OperationCanceledException) when (ct.IsCancellationRequested)
            {
                _logger.LogWarning("{CorrelationId} gateway call cancelled key={Key}", correlationId, ep.Key);
                return new GatewayResult(false, 499, null, "request cancelled");
            }
            catch (Exception ex)
            {
                // Fail-closed: transport fault is an explicit error, never a fake OK.
                _logger.LogError(ex,
                    "{CorrelationId} gateway transport fault key={Key} url={Url}",
                    correlationId, ep.Key, req.RequestUri);
                return new GatewayResult(false, 502, null, $"gateway transport fault to {ep.Key}: {ex.Message}");
            }
        }

        private GatewayResult DenyUnknown(string key, string correlationId)
            => Deny(key, correlationId, SovereignEndpointRegistry.ReplacementFor(key) is { } replacement
                ? $"endpoint retired and removed from the allow-list; use '{replacement}'"
                : "endpoint not in allow-list registry");

        private GatewayResult Deny(string key, string correlationId, string reason)
        {
            _logger.LogWarning("{CorrelationId} gateway DENY key={Key} reason={Reason}", correlationId, key, reason);
            return new GatewayResult(false, 403, null, $"denied: {reason}");
        }
    }
}
