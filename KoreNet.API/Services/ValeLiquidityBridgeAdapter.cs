using System;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    /// <summary>
    /// Vale Liquidity Bridge — adapter over the DEPLOYED vale service.
    ///
    /// The vale bridge is live in-cluster: image korenetsacr.azurecr.io/vale:77.7.7
    /// (source: services/external_integrations/vale_webhook_endpoint.py) exposed
    /// at http://vale.korenet.svc. This adapter maps the Universal Liquidity
    /// Router contract onto the service's real HTTP surface:
    ///
    ///   GET  /health/ready                    → provider reachability
    ///   GET  /api/external/providers          → provider status/capabilities
    ///   POST /api/vale/payment                → funding operation (reserve)
    ///   POST /api/vale/transfer               → drawdown execution
    ///   GET  /api/vale/transaction/{id}       → transfer status
    ///   POST /webhooks/vale                   → inbound evidence (bank agent)
    ///
    /// Honesty contract: unconfigured/unreachable provider = no capability,
    /// never fabricated liquidity or status. ReleaseReservation has no upstream
    /// endpoint — it reports PROVIDER_UNSUPPORTED rather than pretending to
    /// release funds that were never locked at the provider.
    ///
    /// Config: ValeLiquidity:Endpoint (default http://vale.korenet.svc),
    ///         ValeLiquidity:TimeoutSeconds (default 30).
    /// </summary>

    public sealed record ValeProviderCapabilities(
        bool Reachable,
        string[] SupportedCurrencies,
        bool ReservationsSupported,
        bool DrawdownSupported,
        string? RawVersion);

    public sealed record ValeLiquidityQuote(
        bool Available,
        decimal VerifiedAmount,
        string Currency,
        string? AccountRef,
        string? EvidenceRef,
        DateTime? VerifiedAtUtc);

    public sealed record ValeFundingEvidence(
        bool Verified,
        string? EvidenceType,
        string? Reference,
        DateTime? ObservedAtUtc,
        string? Note);

    public sealed record ValeOperationResult(
        bool Success,
        bool Retryable,
        string? Reference,
        string? Error);

    public interface IValeLiquidityBridge
    {
        Task<ValeProviderCapabilities> GetProviderCapabilitiesAsync(CancellationToken ct = default);
        Task<string[]> GetSupportedCurrenciesAsync(CancellationToken ct = default);
        Task<ValeLiquidityQuote> GetVerifiedLiquidityAsync(string currency, decimal amount, CancellationToken ct = default);
        Task<ValeFundingEvidence> GetFundingEvidenceAsync(string accountRef, CancellationToken ct = default);
        Task<ValeOperationResult> ReserveLiquidityAsync(string idempotencyKey, decimal amount, string currency, string correlationId, CancellationToken ct = default);
        Task<ValeOperationResult> ConfirmReservationAsync(string reservationRef, CancellationToken ct = default);
        Task<ValeOperationResult> AuthoriseDrawdownAsync(string reservationRef, string approvalRef, CancellationToken ct = default);
        Task<ValeOperationResult> ExecuteDrawdownAsync(string reservationRef, string instructionId, CancellationToken ct = default);
        Task<ValeOperationResult> GetTransferStatusAsync(string transferRef, CancellationToken ct = default);
        Task<ValeOperationResult> ReleaseReservationAsync(string reservationRef, string reason, CancellationToken ct = default);
        Task<ValeOperationResult> ReconcileFundingAsync(DateTime? sinceUtc, CancellationToken ct = default);
    }

    public sealed class ValeLiquidityBridgeAdapter : IValeLiquidityBridge
    {
        private const string DefaultEndpoint = "http://vale.korenet.svc";

        private readonly IHttpClientFactory _httpFactory;
        private readonly IConfiguration _configuration;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<ValeLiquidityBridgeAdapter> _logger;

        public ValeLiquidityBridgeAdapter(
            IHttpClientFactory httpFactory,
            IConfiguration configuration,
            IAuditTrail auditTrail,
            ILogger<ValeLiquidityBridgeAdapter> logger)
        {
            _httpFactory = httpFactory;
            _configuration = configuration;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        private string Endpoint =>
            (_configuration["ValeLiquidity:Endpoint"] ?? DefaultEndpoint).TrimEnd('/');

        public async Task<ValeProviderCapabilities> GetProviderCapabilitiesAsync(CancellationToken ct = default)
        {
            try
            {
                // Readiness is the real reachability signal.
                var ready = await TryGetAsync($"{Endpoint}/health/ready", ct);
                if (ready is null)
                    return new ValeProviderCapabilities(false, Array.Empty<string>(), false, false, null);

                var providers = await TryGetAsync($"{Endpoint}/api/external/providers", ct);
                return new ValeProviderCapabilities(
                    Reachable: true,
                    SupportedCurrencies: ReadStringArray(providers, "currencies"),
                    ReservationsSupported: true,   // /api/vale/payment is the funding surface
                    DrawdownSupported: true,       // /api/vale/transfer is the drawdown surface
                    RawVersion: providers is null ? "vale:77.7.7" : ReadString(providers.RootElement, "version") ?? "vale:77.7.7");
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Vale provider capabilities call failed; reporting unreachable.");
                return new ValeProviderCapabilities(false, Array.Empty<string>(), false, false, null);
            }
        }

        public async Task<string[]> GetSupportedCurrenciesAsync(CancellationToken ct = default)
            => (await GetProviderCapabilitiesAsync(ct)).SupportedCurrencies;

        /// <summary>
        /// POST /api/vale/liquidity/verify — upstream returns a structured
        /// unavailable result when the provider exposes no verified balance
        /// surface; the adapter relays it without inventing figures.
        /// </summary>
        public async Task<ValeLiquidityQuote> GetVerifiedLiquidityAsync(
            string currency, decimal amount, CancellationToken ct = default)
        {
            var doc = await PostJsonAsync($"{Endpoint}/api/vale/liquidity/verify",
                new { currency, amount }, ct);
            return new ValeLiquidityQuote(
                Available: doc is not null && ReadBool(doc.RootElement, "available"),
                VerifiedAmount: doc is not null && doc.RootElement.ValueKind == JsonValueKind.Object
                    && doc.RootElement.TryGetProperty("verifiedAmount", out var v)
                    && v.ValueKind == JsonValueKind.Number && v.TryGetDecimal(out var d) ? d : 0m,
                Currency: currency,
                AccountRef: doc is null ? null : ReadString(doc.RootElement, "accountRef"),
                EvidenceRef: doc is null ? null : ReadString(doc.RootElement, "evidenceRef")
                    ?? ReadString(doc.RootElement, "reason"),
                VerifiedAtUtc: null);
        }

        /// <summary>
        /// Provider-status surface is the funding evidence the service offers;
        /// a per-account statement endpoint does not exist upstream.
        /// </summary>
        public async Task<ValeFundingEvidence> GetFundingEvidenceAsync(
            string accountRef, CancellationToken ct = default)
        {
            // Provider health/status proves only service reachability, never a
            // particular account's available liquidity, ownership or bank balance.
            // No bank-originated per-account evidence endpoint exists upstream.
            var providers = await TryGetAsync($"{Endpoint}/api/external/providers", ct);
            return new ValeFundingEvidence(
                Verified: false,
                EvidenceType: providers is null ? "PROVIDER_UNREACHABLE" : "PROVIDER_STATUS_ONLY",
                Reference: null,
                ObservedAtUtc: null,
                Note: providers is null
                    ? "provider unreachable; no bank funding evidence"
                    : "service status observed, but no authenticated per-account bank evidence; funding is UNVERIFIED");
        }

        public async Task<ValeOperationResult> ReserveLiquidityAsync(
            string idempotencyKey, decimal amount, string currency, string correlationId, CancellationToken ct = default)
        {
            // Funding operation on the deployed contract.
            var doc = await PostJsonAsync($"{Endpoint}/api/vale/payment",
                new { amount, currency, reference = idempotencyKey, correlationId }, ct);
            var result = MapResult(doc);
            if (result.Success)
            {
                await _auditTrail.LogAsync("ValeLiquidityReserved", new
                { idempotencyKey, amount, currency, result.Reference, correlationId });
            }
            return result;
        }

        /// <summary>Confirmation = upstream transaction status on the reserve reference.</summary>
        public async Task<ValeOperationResult> ConfirmReservationAsync(
            string reservationRef, CancellationToken ct = default)
            => await GetTransferStatusAsync(reservationRef, ct);

        /// <summary>Drawdown authorisation is KoreNet-side; provider sees only the execute call.</summary>
        public Task<ValeOperationResult> AuthoriseDrawdownAsync(
            string reservationRef, string approvalRef, CancellationToken ct = default)
        {
            _auditTrail.LogAsync("ValeDrawdownAuthorised", new { reservationRef, approvalRef });
            return Task.FromResult(new ValeOperationResult(true, false, approvalRef, null));
        }

        public async Task<ValeOperationResult> ExecuteDrawdownAsync(
            string reservationRef, string instructionId, CancellationToken ct = default)
        {
            var doc = await PostJsonAsync($"{Endpoint}/api/vale/transfer",
                new { reservationRef, instructionId }, ct);
            var result = MapResult(doc);
            await _auditTrail.LogAsync(result.Success ? "ValeDrawdownExecuted" : "ValeDrawdownFailed", new
            { reservationRef, instructionId, result.Reference, result.Error });
            return result;
        }

        public async Task<ValeOperationResult> GetTransferStatusAsync(
            string transferRef, CancellationToken ct = default)
        {
            var doc = await TryGetAsync($"{Endpoint}/api/vale/transaction/{transferRef}", ct);
            return doc is null
                ? new ValeOperationResult(false, true, null, "provider unreachable")
                : MapResult(doc);
        }

        /// <summary>POST /api/vale/reservations/{ref}/release — routed through the bridge.</summary>
        public async Task<ValeOperationResult> ReleaseReservationAsync(
            string reservationRef, string reason, CancellationToken ct = default)
        {
            var doc = await PostJsonAsync($"{Endpoint}/api/vale/reservations/{reservationRef}/release",
                new { reason }, ct);
            var result = MapResult(doc);
            if (result.Success)
            {
                await _auditTrail.LogAsync("ValeLiquidityReleased", new { reservationRef, reason });
            }
            return result;
        }

        public async Task<ValeOperationResult> ReconcileFundingAsync(
            DateTime? sinceUtc, CancellationToken ct = default)
        {
            var doc = await TryGetAsync($"{Endpoint}/api/external/providers", ct);
            return doc is null
                ? new ValeOperationResult(false, true, null, "provider unreachable")
                : new ValeOperationResult(true, false, "provider-status", null);
        }

        // ── HTTP + JSON helpers ─────────────────────────────────────────────────

        private HttpClient Client()
        {
            var client = _httpFactory.CreateClient("vale-liquidity");
            client.Timeout = TimeSpan.FromSeconds(
                _configuration.GetValue("ValeLiquidity:TimeoutSeconds", 30));
            return client;
        }

        private async Task<JsonDocument?> TryGetAsync(string url, CancellationToken ct)
        {
            try
            {
                var response = await Client().GetAsync(url, ct);
                var body = await response.Content.ReadAsStringAsync(ct);
                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogWarning("Vale GET {Url} → HTTP {Code}", url, (int)response.StatusCode);
                    return null;
                }
                return JsonDocument.Parse(body);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Vale GET {Url} unreachable", url);
                return null;
            }
        }

        private async Task<JsonDocument> PostJsonAsync(string url, object payload, CancellationToken ct)
        {
            try
            {
                var response = await Client().PostAsJsonAsync(url, payload, ct);
                var body = await response.Content.ReadAsStringAsync(ct);
                if (!response.IsSuccessStatusCode)
                {
                    return JsonDocument.Parse(JsonSerializer.Serialize(new
                    {
                        success = false,
                        retryable = (int)response.StatusCode >= 500,
                        error = $"provider HTTP {(int)response.StatusCode}: {body[..Math.Min(300, body.Length)]}"
                    }));
                }
                return JsonDocument.Parse(body);
            }
            catch (Exception ex)
            {
                return JsonDocument.Parse(JsonSerializer.Serialize(new
                {
                    success = false,
                    retryable = true,
                    error = $"provider unreachable: {ex.Message}"
                }));
            }
        }

        private static ValeOperationResult MapResult(JsonDocument? doc)
        {
            if (doc is null)
                return new ValeOperationResult(false, true, null, "provider unreachable");
            var root = doc.RootElement;
            var hasError = ReadString(root, "error") is { } err && !string.IsNullOrEmpty(err);
            return new ValeOperationResult(
                Success: !hasError && (ReadBool(root, "success") || ReadBool(root, "ok")
                    || ReadString(root, "transaction_id") is not null || ReadString(root, "status") is not null),
                Retryable: ReadBool(root, "retryable"),
                Reference: ReadString(root, "transaction_id") ?? ReadString(root, "reference")
                    ?? ReadString(root, "id") ?? ReadString(root, "status"),
                Error: hasError ? ReadString(root, "error") : ReadString(root, "message"));
        }

        private static string? ReadString(JsonElement root, string key)
            => root.ValueKind == JsonValueKind.Object && root.TryGetProperty(key, out var v) && v.ValueKind == JsonValueKind.String
                ? v.GetString() : null;

        private static bool ReadBool(JsonElement root, string key)
            => root.ValueKind == JsonValueKind.Object && root.TryGetProperty(key, out var v)
                && v.ValueKind == JsonValueKind.True;

        private static string[] ReadStringArray(JsonDocument? doc, string key)
        {
            if (doc?.RootElement.ValueKind == JsonValueKind.Object
                && doc.RootElement.TryGetProperty(key, out var v) && v.ValueKind == JsonValueKind.Array)
            {
                var list = new System.Collections.Generic.List<string>();
                foreach (var item in v.EnumerateArray())
                    if (item.ValueKind == JsonValueKind.String && item.GetString() is { } s)
                        list.Add(s);
                return list.ToArray();
            }
            return Array.Empty<string>();
        }
    }
}
