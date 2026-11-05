using System;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data.Models;
using global::Common.Fabric.Audit;
using KoreNet.API.Utilities;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    /// <summary>
    /// Vale Liquidity Bridge — first-class liquidity source adapter (directive §13).
    ///
    /// The bridge exposes the Vale connection contract to the Universal Liquidity
    /// Router. It is FAIL-CLOSED: no method reports operational capability until a
    /// real provider endpoint is configured and the provider returns verified
    /// capabilities. With no endpoint configured every call returns a structured
    /// PROVIDER_NOT_CONFIGURED result — the adapter never fabricates liquidity,
    /// availability, reservations or transfer status.
    ///
    /// Configuration:
    ///   ValeLiquidity:Endpoint   — provider base URL (required to enable)
    ///   ValeLiquidity:ProviderId — registered provider identity
    ///   ValeLiquidity:TimeoutSeconds (default 30)
    ///
    /// Money movement is never triggered here: ExecuteDrawdown only forwards an
    /// authorised drawdown instruction to the provider; the funding side remains
    /// bound to reservations in TreasuryReservations / SettlementLedgerPostingService.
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
        private static readonly ValeOperationResult NotConfigured =
            new(false, false, null,
                "PROVIDER_NOT_CONFIGURED: Vale Liquidity Bridge endpoint is not configured. " +
                "Capability is not operational until a verified provider is connected.");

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

        public bool IsConfigured =>
            !string.IsNullOrWhiteSpace(_configuration["ValeLiquidity:Endpoint"]);

        private string Endpoint =>
            (_configuration["ValeLiquidity:Endpoint"] ?? string.Empty).TrimEnd('/');

        public async Task<ValeProviderCapabilities> GetProviderCapabilitiesAsync(CancellationToken ct = default)
        {
            if (!IsConfigured)
            {
                _logger.LogWarning("Vale Liquidity Bridge queried but not configured — reporting no capabilities.");
                return new ValeProviderCapabilities(false, Array.Empty<string>(), false, false, null);
            }

            try
            {
                var doc = await GetJsonAsync($"{Endpoint}/api/v1/provider/capabilities", ct);
                return new ValeProviderCapabilities(
                    Reachable: true,
                    SupportedCurrencies: ReadStringArray(doc, "currencies"),
                    ReservationsSupported: ReadBool(doc, "reservationsSupported"),
                    DrawdownSupported: ReadBool(doc, "drawdownSupported"),
                    RawVersion: ReadString(doc, "version"));
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Vale provider capabilities call failed; reporting unreachable.");
                return new ValeProviderCapabilities(false, Array.Empty<string>(), false, false, null);
            }
        }

        public async Task<string[]> GetSupportedCurrenciesAsync(CancellationToken ct = default)
            => (await GetProviderCapabilitiesAsync(ct)).SupportedCurrencies;

        public async Task<ValeLiquidityQuote> GetVerifiedLiquidityAsync(
            string currency, decimal amount, CancellationToken ct = default)
        {
            if (!IsConfigured)
                return new ValeLiquidityQuote(false, 0m, currency, null, null, null);

            var doc = await PostJsonAsync($"{Endpoint}/api/v1/liquidity/verify",
                new { currency, amount }, ct);
            return new ValeLiquidityQuote(
                Available: ReadBool(doc, "available") && ReadDecimal(doc, "verifiedAmount") >= amount,
                VerifiedAmount: ReadDecimal(doc, "verifiedAmount"),
                Currency: currency,
                AccountRef: ReadString(doc, "accountRef"),
                EvidenceRef: ReadString(doc, "evidenceRef"),
                VerifiedAtUtc: ReadDate(doc, "verifiedAtUtc"));
        }

        public async Task<ValeFundingEvidence> GetFundingEvidenceAsync(
            string accountRef, CancellationToken ct = default)
        {
            if (!IsConfigured)
                return new ValeFundingEvidence(false, null, null, null, "provider not configured");

            var doc = await GetJsonAsync($"{Endpoint}/api/v1/liquidity/evidence/{accountRef}", ct);
            return new ValeFundingEvidence(
                Verified: ReadBool(doc, "verified"),
                EvidenceType: ReadString(doc, "evidenceType"),
                Reference: ReadString(doc, "reference"),
                ObservedAtUtc: ReadDate(doc, "observedAtUtc"),
                Note: ReadString(doc, "note"));
        }

        public async Task<ValeOperationResult> ReserveLiquidityAsync(
            string idempotencyKey, decimal amount, string currency, string correlationId, CancellationToken ct = default)
        {
            if (!IsConfigured) return NotConfigured;
            var doc = await PostJsonAsync($"{Endpoint}/api/v1/liquidity/reservations",
                new { idempotencyKey, amount, currency, correlationId }, ct);
            var result = MapResult(doc);
            if (result.Success)
            {
                await _auditTrail.LogAsync("ValeLiquidityReserved", new
                { idempotencyKey, amount, currency, result.Reference, correlationId });
            }
            return result;
        }

        public async Task<ValeOperationResult> ConfirmReservationAsync(string reservationRef, CancellationToken ct = default)
        {
            if (!IsConfigured) return NotConfigured;
            var doc = await PostJsonAsync($"{Endpoint}/api/v1/liquidity/reservations/{reservationRef}/confirm", new { }, ct);
            return MapResult(doc);
        }

        public async Task<ValeOperationResult> AuthoriseDrawdownAsync(
            string reservationRef, string approvalRef, CancellationToken ct = default)
        {
            if (!IsConfigured) return NotConfigured;
            var doc = await PostJsonAsync($"{Endpoint}/api/v1/liquidity/drawdowns/authorise",
                new { reservationRef, approvalRef }, ct);
            return MapResult(doc);
        }

        public async Task<ValeOperationResult> ExecuteDrawdownAsync(
            string reservationRef, string instructionId, CancellationToken ct = default)
        {
            if (!IsConfigured) return NotConfigured;
            var doc = await PostJsonAsync($"{Endpoint}/api/v1/liquidity/drawdowns/execute",
                new { reservationRef, instructionId }, ct);
            var result = MapResult(doc);
            await _auditTrail.LogAsync(result.Success ? "ValeDrawdownExecuted" : "ValeDrawdownFailed", new
            { reservationRef, instructionId, result.Reference, result.Error });
            return result;
        }

        public async Task<ValeOperationResult> GetTransferStatusAsync(string transferRef, CancellationToken ct = default)
        {
            if (!IsConfigured) return NotConfigured;
            var doc = await GetJsonAsync($"{Endpoint}/api/v1/transfers/{transferRef}/status", ct);
            return MapResult(doc);
        }

        public async Task<ValeOperationResult> ReleaseReservationAsync(
            string reservationRef, string reason, CancellationToken ct = default)
        {
            if (!IsConfigured) return NotConfigured;
            var doc = await PostJsonAsync($"{Endpoint}/api/v1/liquidity/reservations/{reservationRef}/release",
                new { reason }, ct);
            var result = MapResult(doc);
            if (result.Success)
            {
                await _auditTrail.LogAsync("ValeLiquidityReleased", new { reservationRef, reason });
            }
            return result;
        }

        public async Task<ValeOperationResult> ReconcileFundingAsync(DateTime? sinceUtc, CancellationToken ct = default)
        {
            if (!IsConfigured) return NotConfigured;
            var doc = await PostJsonAsync($"{Endpoint}/api/v1/liquidity/reconcile", new { sinceUtc }, ct);
            return MapResult(doc);
        }

        // ── HTTP + JSON helpers ─────────────────────────────────────────────────

        private async Task<JsonDocument> GetJsonAsync(string url, CancellationToken ct)
        {
            var client = _httpFactory.CreateClient("vale-liquidity");
            client.Timeout = TimeSpan.FromSeconds(
                _configuration.GetValue("ValeLiquidity:TimeoutSeconds", 30));
            var response = await client.GetAsync(url, ct);
            var body = await response.Content.ReadAsStringAsync(ct);
            if (!response.IsSuccessStatusCode)
                throw new HttpRequestException(
                    $"Vale provider returned HTTP {(int)response.StatusCode}: {body[..Math.Min(300, body.Length)]}");
            return JsonDocument.Parse(body);
        }

        private async Task<JsonDocument> PostJsonAsync(string url, object payload, CancellationToken ct)
        {
            var client = _httpFactory.CreateClient("vale-liquidity");
            client.Timeout = TimeSpan.FromSeconds(
                _configuration.GetValue("ValeLiquidity:TimeoutSeconds", 30));
            var response = await client.PostAsJsonAsync(url, payload, ct);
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

        private static ValeOperationResult MapResult(JsonDocument doc)
        {
            var root = doc.RootElement;
            return new ValeOperationResult(
                Success: ReadBool(root, "success") || ReadBool(root, "ok"),
                Retryable: ReadBool(root, "retryable"),
                Reference: ReadString(root, "reference") ?? ReadString(root, "id") ?? ReadString(root, "status"),
                Error: ReadString(root, "error") ?? ReadString(root, "message"));
        }

        private static string? ReadString(JsonDocument doc, string key) => ReadString(doc.RootElement, key);
        private static string? ReadString(JsonElement root, string key)
            => root.ValueKind == JsonValueKind.Object && root.TryGetProperty(key, out var v) && v.ValueKind == JsonValueKind.String
                ? v.GetString() : null;

        private static bool ReadBool(JsonDocument doc, string key) => ReadBool(doc.RootElement, key);
        private static bool ReadBool(JsonElement root, string key)
            => root.ValueKind == JsonValueKind.Object && root.TryGetProperty(key, out var v)
                && v.ValueKind == JsonValueKind.True;

        private static decimal ReadDecimal(JsonDocument doc, string key)
            => doc.RootElement.ValueKind == JsonValueKind.Object
                && doc.RootElement.TryGetProperty(key, out var v)
                && v.ValueKind == JsonValueKind.Number
                && v.TryGetDecimal(out var d) ? d : 0m;

        private static DateTime? ReadDate(JsonDocument doc, string key)
            => DateTime.TryParse(ReadString(doc, key), out var d) ? d : null;

        private static string[] ReadStringArray(JsonDocument doc, string key)
        {
            if (doc.RootElement.ValueKind == JsonValueKind.Object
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
