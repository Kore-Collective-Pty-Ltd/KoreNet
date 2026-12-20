using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.ULL;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.CBDC
{
    public interface ICBDCIntegrationService
    {
        Task<CBDCConnectionResult> ConnectToCentralBankAsync(string centralBankId, CBDCConnectionConfig config, CancellationToken ct = default);
        Task<CBDCIssuanceResult> IssueCBDCAsync(CBDCIssuanceRequest request, CancellationToken ct = default);
        Task<CBDCTransferResult> TransferCBDCAsync(CBDCTransferRequest request, CancellationToken ct = default);
        Task<CBDCSettlementResult> SettleCrossCBDCTransactionAsync(CrossCBDCSettlementRequest request, CancellationToken ct = default);
        Task<SovereigntyControlResult> ApplySovereigntyControlsAsync(SovereigntyControlRequest request, CancellationToken ct = default);
        Task<EmergencyCircuitBreakerResult> TriggerEmergencyCircuitBreakerAsync(EmergencyCircuitBreakerRequest request, CancellationToken ct = default);
        Task<bool> ReleaseEmergencyCircuitBreakerAsync(string jurisdiction, string releasedBy, CancellationToken ct = default);
    }

    /// <summary>
    /// CBDC integration over real central-bank APIs. A central bank is CONNECTED only after its
    /// configured HTTPS endpoint answers 2xx; issuance and transfers are forwarded to that
    /// endpoint and succeed only when the central bank accepts them. KoreNet never issues or
    /// moves CBDC itself. Circuit breakers and sovereignty policies persist in the ULL store
    /// and are enforced on every operation.
    /// </summary>
    public class CBDCIntegrationService : ICBDCIntegrationService
    {
        public static readonly IReadOnlyDictionary<string, string> CentralBankJurisdictions = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
        {
            ["FED"] = "US", ["ECB"] = "EU", ["BOE"] = "GB", ["BOJ"] = "JP", ["PBOC"] = "CN",
            ["RBI"] = "IN", ["BCB"] = "BR", ["BOC"] = "CA", ["RBA"] = "AU", ["SARB"] = "ZA",
            ["CBR"] = "RU", ["SNB"] = "CH", ["RBNZ"] = "NZ", ["BSP"] = "PH", ["BOT"] = "TH",
            ["BNM"] = "MY", ["MAS"] = "SG", ["BOI"] = "IL", ["CBE"] = "EG", ["CBK"] = "KE"
        };

        private static readonly HttpClient Http = new() { Timeout = TimeSpan.FromSeconds(20) };

        private readonly ILogger<CBDCIntegrationService> _logger;
        private readonly IULLStateStore _store;
        private readonly string _hostRegion;
        private readonly ConcurrentDictionary<string, HttpCBDCAdapter> _adapters = new(StringComparer.OrdinalIgnoreCase);
        private readonly ConcurrentDictionary<string, SovereigntyPolicy> _policies = new(StringComparer.OrdinalIgnoreCase);

        public CBDCIntegrationService(ILogger<CBDCIntegrationService> logger, IULLStateStore store, IConfiguration configuration)
        {
            _logger = logger;
            _store = store;
            _hostRegion = Common.Fabric.Validators.AzureGlobalValidatorNetwork.ResolveHostRegion(configuration);
        }

        public static string JurisdictionOf(string centralBankId) =>
            CentralBankJurisdictions.TryGetValue(centralBankId ?? string.Empty, out var j) ? j : (centralBankId ?? string.Empty).ToUpperInvariant();

        public async Task<CBDCConnectionResult> ConnectToCentralBankAsync(string centralBankId, CBDCConnectionConfig config, CancellationToken ct = default)
        {
            var result = new CBDCConnectionResult { CentralBankId = centralBankId, CBDCType = config.CBDCType, ConnectedAt = DateTime.UtcNow, SovereigntyLevel = config.SovereigntyPolicy.SovereigntyLevel };
            if (string.IsNullOrWhiteSpace(centralBankId))
            {
                result.ErrorMessage = "centralBankId is required";
                return result;
            }
            if (!Uri.TryCreate(config.ApiEndpoint, UriKind.Absolute, out var endpoint) || endpoint.Scheme != Uri.UriSchemeHttps)
            {
                result.ErrorMessage = "apiEndpoint must be the absolute HTTPS URL of the central bank's CBDC API";
                return result;
            }

            var adapter = new HttpCBDCAdapter(endpoint, config.ApiKey);
            var probe = await adapter.ConnectAsync(config, ct);
            await _store.UpsertCbdcConnectionAsync(new ULLCbdcConnection
            {
                CentralBankId = centralBankId,
                CBDCType = config.CBDCType,
                ApiEndpoint = endpoint.AbsoluteUri,
                Status = probe.IsSuccess ? "CONNECTED" : "ENDPOINT_ERROR",
                ConnectedAt = DateTime.UtcNow,
                LastProbeAt = DateTime.UtcNow
            });

            if (probe.IsSuccess)
            {
                _adapters[centralBankId] = adapter;
                _policies[centralBankId] = config.SovereigntyPolicy;
                await _store.AppendGovernanceRecordAsync("cbdc", $"CONNECT-{centralBankId}", JsonSerializer.Serialize(new
                {
                    centralBankId, config.CBDCType, endpoint = endpoint.AbsoluteUri, policy = config.SovereigntyPolicy
                }));
            }

            result.IsSuccess = probe.IsSuccess;
            result.SupportedOperations = probe.SupportedOperations;
            result.ComplianceLevel = probe.ComplianceLevel;
            result.ErrorMessage = probe.ErrorMessage;
            return result;
        }

        private async Task<string?> GuardAsync(string centralBankId, string operation)
        {
            if (!_adapters.ContainsKey(centralBankId))
                return $"central bank {centralBankId} is not CONNECTED on this ULL host — connect it first";
            var jurisdiction = JurisdictionOf(centralBankId);
            var breaker = (await _store.GetCircuitBreakersAsync()).FirstOrDefault(b => string.Equals(b.Jurisdiction, jurisdiction, StringComparison.OrdinalIgnoreCase));
            if (breaker != null)
                return $"{operation} refused: circuit breaker {breaker.TriggerType} engaged for {jurisdiction} since {breaker.TriggeredAt:O}";
            var policy = _policies.GetValueOrDefault(centralBankId);
            if (policy != null && policy.DataResidencyRequirements.Count > 0 &&
                !policy.DataResidencyRequirements.Contains(_hostRegion, StringComparer.OrdinalIgnoreCase))
                return $"{operation} refused: {centralBankId} requires processing in {string.Join(",", policy.DataResidencyRequirements)}; this ULL host runs in {_hostRegion}";
            return null;
        }

        public async Task<CBDCIssuanceResult> IssueCBDCAsync(CBDCIssuanceRequest request, CancellationToken ct = default)
        {
            var result = new CBDCIssuanceResult { CentralBankId = request.CentralBankId, CBDCType = request.CBDCType, Amount = request.Amount, IssuedAt = DateTime.UtcNow, ExpiryDate = request.ExpiryDate };
            if (request.Amount <= 0) { result.ErrorMessage = "amount must be positive"; return result; }
            var refusal = await GuardAsync(request.CentralBankId, "issuance");
            if (refusal != null) { result.ErrorMessage = refusal; return result; }

            var r = await _adapters[request.CentralBankId].IssueCBDCAsync(request, ct);
            if (r.IsSuccess)
                await _store.AppendGovernanceRecordAsync("cbdc", r.IssuanceId, JsonSerializer.Serialize(new { op = "ISSUED", request.CentralBankId, request.CBDCType, request.Amount, r.CirculationTrackingId }));
            result.IsSuccess = r.IsSuccess;
            result.IssuanceId = r.IssuanceId;
            result.CirculationTrackingId = r.CirculationTrackingId;
            result.ComplianceValidation = r.ComplianceValidation;
            result.ErrorMessage = r.ErrorMessage;
            return result;
        }

        public async Task<CBDCTransferResult> TransferCBDCAsync(CBDCTransferRequest request, CancellationToken ct = default)
        {
            var result = new CBDCTransferResult
            {
                CentralBankId = request.CentralBankId, CBDCType = request.CBDCType, Amount = request.Amount,
                FromAccount = request.FromAccount, ToAccount = request.ToAccount, TransferredAt = DateTime.UtcNow
            };
            if (request.Amount <= 0) { result.ErrorMessage = "amount must be positive"; return result; }
            if (string.IsNullOrWhiteSpace(request.FromAccount) || string.IsNullOrWhiteSpace(request.ToAccount)) { result.ErrorMessage = "fromAccount and toAccount are required"; return result; }
            var refusal = await GuardAsync(request.CentralBankId, "transfer");
            if (refusal != null) { result.ErrorMessage = refusal; return result; }

            var r = await _adapters[request.CentralBankId].TransferCBDCAsync(request, ct);
            if (r.IsSuccess)
                await _store.AppendGovernanceRecordAsync("cbdc", r.TransferId, JsonSerializer.Serialize(new { op = "TRANSFERRED", request.CentralBankId, request.CBDCType, request.Amount, request.FromAccount, request.ToAccount, r.TransactionHash }));
            result.IsSuccess = r.IsSuccess;
            result.TransferId = r.TransferId;
            result.SettlementTime = r.SettlementTime;
            result.TransactionHash = r.TransactionHash;
            result.ComplianceValidation = r.ComplianceValidation;
            result.ErrorMessage = r.ErrorMessage;
            return result;
        }

        /// <summary>
        /// Two-leg cross-CBDC settlement with compensation. Two independent central-bank APIs
        /// cannot be committed atomically, so AtomicityGuarantee is reported false: if the target
        /// leg fails after the source leg succeeded, the source leg is reversed and the outcome
        /// of that reversal is reported.
        /// </summary>
        public async Task<CBDCSettlementResult> SettleCrossCBDCTransactionAsync(CrossCBDCSettlementRequest request, CancellationToken ct = default)
        {
            var started = DateTime.UtcNow;
            var result = new CBDCSettlementResult
            {
                SettlementId = $"XCBDC-{DateTime.UtcNow:yyyyMMddHHmmssfff}",
                SourceCBDC = request.SourceCBDC, TargetCBDC = request.TargetCBDC,
                SourceAmount = request.SourceAmount, TargetAmount = request.TargetAmount,
                ExchangeRate = request.ExchangeRate, AtomicityGuarantee = false, SettledAt = DateTime.UtcNow
            };
            if (request.SourceAmount <= 0 || request.TargetAmount <= 0) { result.ErrorMessage = "amounts must be positive"; return result; }
            if (request.ExchangeRate > 0 && Math.Abs(request.SourceAmount * request.ExchangeRate - request.TargetAmount) > 0.01m * request.TargetAmount)
            {
                result.ErrorMessage = $"targetAmount {request.TargetAmount} inconsistent with sourceAmount×rate {request.SourceAmount * request.ExchangeRate}";
                return result;
            }
            var refusal = await GuardAsync(request.SourceCentralBankId, "cross-settlement") ?? await GuardAsync(request.TargetCentralBankId, "cross-settlement");
            if (refusal != null) { result.ErrorMessage = refusal; return result; }

            var escrow = $"KORENET-XCBDC-{result.SettlementId}";
            var source = await TransferCBDCAsync(new CBDCTransferRequest { CentralBankId = request.SourceCentralBankId, CBDCType = request.SourceCBDC, Amount = request.SourceAmount, FromAccount = request.SourceAccount, ToAccount = escrow }, ct);
            if (!source.IsSuccess) { result.ErrorMessage = $"source leg refused: {source.ErrorMessage}"; return result; }

            var target = await TransferCBDCAsync(new CBDCTransferRequest { CentralBankId = request.TargetCentralBankId, CBDCType = request.TargetCBDC, Amount = request.TargetAmount, FromAccount = escrow, ToAccount = request.TargetAccount }, ct);
            if (!target.IsSuccess)
            {
                var reversal = await TransferCBDCAsync(new CBDCTransferRequest { CentralBankId = request.SourceCentralBankId, CBDCType = request.SourceCBDC, Amount = request.SourceAmount, FromAccount = escrow, ToAccount = request.SourceAccount }, ct);
                result.ErrorMessage = $"target leg refused: {target.ErrorMessage}; source leg {(reversal.IsSuccess ? "reversed (" + reversal.TransferId + ")" : "REVERSAL FAILED: " + reversal.ErrorMessage + " — manual intervention required")}";
                return result;
            }

            result.IsSuccess = true;
            result.ComplianceValidation = source.ComplianceValidation && target.ComplianceValidation;
            result.SettlementTime = DateTime.UtcNow - started;
            await _store.AppendGovernanceRecordAsync("cbdc", result.SettlementId, JsonSerializer.Serialize(new { op = "CROSS_SETTLED", source = source.TransferId, target = target.TransferId, request.SourceAmount, request.TargetAmount, request.ExchangeRate }));
            return result;
        }

        public async Task<SovereigntyControlResult> ApplySovereigntyControlsAsync(SovereigntyControlRequest request, CancellationToken ct = default)
        {
            var jurisdiction = (request.Jurisdiction ?? string.Empty).ToUpperInvariant();
            var policyEntry = _policies.FirstOrDefault(p => string.Equals(JurisdictionOf(p.Key), jurisdiction, StringComparison.OrdinalIgnoreCase));
            var policy = policyEntry.Value;
            var result = new SovereigntyControlResult { Jurisdiction = jurisdiction, Operation = request.Operation, AppliedAt = DateTime.UtcNow };
            if (policy == null)
            {
                result.ErrorMessage = $"no sovereignty policy registered for {jurisdiction} — connect its central bank with a policy first";
                return result;
            }

            var breakers = await _store.GetCircuitBreakersAsync();
            result.DataResidencyCompliant = policy.DataResidencyRequirements.Count == 0 || policy.DataResidencyRequirements.Contains(_hostRegion, StringComparer.OrdinalIgnoreCase);
            result.JurisdictionalControlCompliant = _adapters.ContainsKey(policyEntry.Key);
            result.EmergencyControlsCompliant = !breakers.Any(b => string.Equals(b.Jurisdiction, jurisdiction, StringComparison.OrdinalIgnoreCase));
            result.IsCompliant = result.DataResidencyCompliant && result.JurisdictionalControlCompliant && result.EmergencyControlsCompliant;
            result.SovereigntyLevel = policy.SovereigntyLevel;
            result.ExpiryDate = DateTime.UtcNow.Add(policy.ControlDuration > TimeSpan.Zero ? policy.ControlDuration : TimeSpan.FromHours(24));
            if (!result.IsCompliant)
                result.ErrorMessage = string.Join("; ", new[]
                {
                    result.DataResidencyCompliant ? null : $"host region {_hostRegion} not in {string.Join(",", policy.DataResidencyRequirements)}",
                    result.JurisdictionalControlCompliant ? null : "central bank not connected",
                    result.EmergencyControlsCompliant ? null : "circuit breaker engaged"
                }.Where(x => x != null));
            return result;
        }

        public async Task<EmergencyCircuitBreakerResult> TriggerEmergencyCircuitBreakerAsync(EmergencyCircuitBreakerRequest request, CancellationToken ct = default)
        {
            var jurisdiction = (request.Jurisdiction ?? string.Empty).ToUpperInvariant();
            var result = new EmergencyCircuitBreakerResult
            {
                TriggerId = $"CB-{jurisdiction}-{DateTime.UtcNow:yyyyMMddHHmmssfff}",
                Jurisdiction = jurisdiction, TriggerType = request.TriggerType,
                AffectedSystems = request.AffectedSystems, TriggeredAt = DateTime.UtcNow
            };
            var validTriggers = new[] { "MARKET_STRESS", "SYSTEMIC_RISK", "REGULATORY_BREACH", "CYBER_SECURITY" };
            if (string.IsNullOrWhiteSpace(jurisdiction)) { result.ErrorMessage = "jurisdiction is required"; return result; }
            if (!validTriggers.Contains(request.TriggerType)) { result.ErrorMessage = $"triggerType must be one of {string.Join(",", validTriggers)}"; return result; }

            var policy = _policies.FirstOrDefault(p => string.Equals(JurisdictionOf(p.Key), jurisdiction, StringComparison.OrdinalIgnoreCase)).Value;
            var autoRecover = policy is { AutoRecoveryEnabled: true } && policy.ControlDuration > TimeSpan.Zero;
            var by = request.TriggerData.TryGetValue("triggeredBy", out var t) ? t?.ToString() ?? "unknown" : "unknown";

            await _store.SetCircuitBreakerAsync(new ULLCircuitBreakerState
            {
                Jurisdiction = jurisdiction,
                TriggerType = request.TriggerType,
                AffectedSystems = request.AffectedSystems,
                TriggeredAt = DateTime.UtcNow,
                AutoRecoverAt = autoRecover ? DateTime.UtcNow.Add(policy!.ControlDuration) : null,
                TriggeredBy = by
            });
            await _store.AppendGovernanceRecordAsync("circuitbreaker", result.TriggerId, JsonSerializer.Serialize(new { op = "ENGAGED", jurisdiction, request.TriggerType, request.AffectedSystems, by }));
            _logger.LogWarning("ULL: circuit breaker {TriggerType} ENGAGED for {Jurisdiction} by {By}", request.TriggerType, jurisdiction, by);

            result.IsSuccess = true;
            result.AutoRecoveryEnabled = autoRecover;
            result.EstimatedRecoveryTime = autoRecover ? policy!.ControlDuration : TimeSpan.Zero;
            result.ActionsExecuted = new List<string>
            {
                $"circuit breaker state persisted for {jurisdiction} ({request.TriggerType})",
                $"CBDC issuance, transfer and cross-settlement for {jurisdiction} central banks now refused",
                "ULL system status reports CIRCUIT_BREAKER_ENGAGED",
                autoRecover ? $"auto-release at {DateTime.UtcNow.Add(policy!.ControlDuration):O}" : "manual release required"
            };
            return result;
        }

        public async Task<bool> ReleaseEmergencyCircuitBreakerAsync(string jurisdiction, string releasedBy, CancellationToken ct = default)
        {
            var j = (jurisdiction ?? string.Empty).ToUpperInvariant();
            var engaged = (await _store.GetCircuitBreakersAsync()).Any(b => string.Equals(b.Jurisdiction, j, StringComparison.OrdinalIgnoreCase));
            if (!engaged) return false;
            await _store.ClearCircuitBreakerAsync(j);
            await _store.AppendGovernanceRecordAsync("circuitbreaker", $"CB-{j}-RELEASE-{DateTime.UtcNow:yyyyMMddHHmmssfff}", JsonSerializer.Serialize(new { op = "RELEASED", jurisdiction = j, releasedBy }));
            _logger.LogWarning("ULL: circuit breaker RELEASED for {Jurisdiction} by {By}", j, releasedBy);
            return true;
        }
    }

    public interface ICBDCAdapter
    {
        Task<CBDCConnectionResult> ConnectAsync(CBDCConnectionConfig config, CancellationToken ct = default);
        Task<CBDCIssuanceResult> IssueCBDCAsync(CBDCIssuanceRequest request, CancellationToken ct = default);
        Task<CBDCTransferResult> TransferCBDCAsync(CBDCTransferRequest request, CancellationToken ct = default);
    }

    /// <summary>
    /// Adapter for a central bank's CBDC REST API. Paths are conventional
    /// (/health, /issuance, /transfers) and every call succeeds only on a 2xx from the bank.
    /// </summary>
    public sealed class HttpCBDCAdapter : ICBDCAdapter
    {
        private static readonly HttpClient Http = new() { Timeout = TimeSpan.FromSeconds(20) };
        private readonly Uri _endpoint;
        private readonly string _apiKey;

        public HttpCBDCAdapter(Uri endpoint, string apiKey)
        {
            _endpoint = endpoint;
            _apiKey = apiKey ?? string.Empty;
        }

        private HttpRequestMessage Req(HttpMethod method, string path, object? body = null)
        {
            var msg = new HttpRequestMessage(method, new Uri(_endpoint, _endpoint.AbsolutePath.TrimEnd('/') + path));
            if (!string.IsNullOrEmpty(_apiKey)) msg.Headers.TryAddWithoutValidation("X-Api-Key", _apiKey);
            if (body != null) msg.Content = JsonContent.Create(body);
            return msg;
        }

        private static async Task<(bool Ok, JsonElement? Body, string Error)> SendAsync(HttpRequestMessage msg, CancellationToken ct)
        {
            try
            {
                using var resp = await Http.SendAsync(msg, ct);
                var text = await resp.Content.ReadAsStringAsync(ct);
                JsonElement? body = null;
                try { if (!string.IsNullOrWhiteSpace(text)) body = JsonDocument.Parse(text).RootElement.Clone(); } catch (JsonException) { }
                return resp.IsSuccessStatusCode
                    ? (true, body, string.Empty)
                    : (false, body, $"central bank returned HTTP {(int)resp.StatusCode} {resp.ReasonPhrase}: {(text.Length > 300 ? text[..300] : text)}");
            }
            catch (Exception ex) when (ex is not OperationCanceledException || !ct.IsCancellationRequested)
            {
                return (false, null, $"central bank unreachable: {ex.Message}");
            }
        }

        private static string Str(JsonElement? body, params string[] names)
        {
            if (body is not { ValueKind: JsonValueKind.Object } b) return string.Empty;
            foreach (var n in names)
                if (b.TryGetProperty(n, out var v) && v.ValueKind == JsonValueKind.String) return v.GetString() ?? string.Empty;
            return string.Empty;
        }

        public async Task<CBDCConnectionResult> ConnectAsync(CBDCConnectionConfig config, CancellationToken ct = default)
        {
            var (ok, body, error) = await SendAsync(Req(HttpMethod.Get, "/health"), ct);
            var ops = new List<string>();
            if (body is { ValueKind: JsonValueKind.Object } b && b.TryGetProperty("supportedOperations", out var so) && so.ValueKind == JsonValueKind.Array)
                ops.AddRange(so.EnumerateArray().Where(e => e.ValueKind == JsonValueKind.String).Select(e => e.GetString()!));
            return new CBDCConnectionResult { IsSuccess = ok, SupportedOperations = ops, ComplianceLevel = Str(body, "complianceLevel"), ErrorMessage = error };
        }

        public async Task<CBDCIssuanceResult> IssueCBDCAsync(CBDCIssuanceRequest request, CancellationToken ct = default)
        {
            var (ok, body, error) = await SendAsync(Req(HttpMethod.Post, "/issuance", new { request.CBDCType, request.Amount, request.ExpiryDate }), ct);
            return new CBDCIssuanceResult
            {
                IsSuccess = ok,
                IssuanceId = Str(body, "issuanceId", "id"),
                CirculationTrackingId = Str(body, "circulationTrackingId", "trackingId"),
                ComplianceValidation = ok,
                ErrorMessage = error
            };
        }

        public async Task<CBDCTransferResult> TransferCBDCAsync(CBDCTransferRequest request, CancellationToken ct = default)
        {
            var started = DateTime.UtcNow;
            var (ok, body, error) = await SendAsync(Req(HttpMethod.Post, "/transfers", new { request.CBDCType, request.Amount, request.FromAccount, request.ToAccount }), ct);
            return new CBDCTransferResult
            {
                IsSuccess = ok,
                TransferId = Str(body, "transferId", "id"),
                TransactionHash = Str(body, "transactionHash", "txHash"),
                SettlementTime = DateTime.UtcNow - started,
                ComplianceValidation = ok,
                ErrorMessage = error
            };
        }
    }

    public class CBDCConnectionConfig
    {
        public string? CentralBankId { get; set; }
        public string CBDCType { get; set; } = string.Empty;
        public string ApiEndpoint { get; set; } = string.Empty;
        public string ApiKey { get; set; } = string.Empty;
        public SovereigntyPolicy SovereigntyPolicy { get; set; } = new();
    }

    public class SovereigntyPolicy
    {
        public string SovereigntyLevel { get; set; } = string.Empty;
        public TimeSpan ControlDuration { get; set; }
        public bool AutoRecoveryEnabled { get; set; }
        public List<string> DataResidencyRequirements { get; set; } = new();
    }

    public class CBDCConnectionResult
    {
        public string CentralBankId { get; set; } = string.Empty;
        public string CBDCType { get; set; } = string.Empty;
        public bool IsSuccess { get; set; }
        public List<string> SupportedOperations { get; set; } = new();
        public string ComplianceLevel { get; set; } = string.Empty;
        public string SovereigntyLevel { get; set; } = string.Empty;
        public DateTime ConnectedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class CBDCIssuanceRequest
    {
        public string CentralBankId { get; set; } = string.Empty;
        public string CBDCType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public DateTime? ExpiryDate { get; set; }
    }

    public class CBDCIssuanceResult
    {
        public string IssuanceId { get; set; } = string.Empty;
        public string CentralBankId { get; set; } = string.Empty;
        public string CBDCType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public bool IsSuccess { get; set; }
        public string CirculationTrackingId { get; set; } = string.Empty;
        public bool ComplianceValidation { get; set; }
        public DateTime IssuedAt { get; set; }
        public DateTime? ExpiryDate { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class CBDCTransferRequest
    {
        public string CentralBankId { get; set; } = string.Empty;
        public string CBDCType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string FromAccount { get; set; } = string.Empty;
        public string ToAccount { get; set; } = string.Empty;
    }

    public class CBDCTransferResult
    {
        public string TransferId { get; set; } = string.Empty;
        public string CentralBankId { get; set; } = string.Empty;
        public string CBDCType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string FromAccount { get; set; } = string.Empty;
        public string ToAccount { get; set; } = string.Empty;
        public bool IsSuccess { get; set; }
        public TimeSpan SettlementTime { get; set; }
        public string TransactionHash { get; set; } = string.Empty;
        public bool ComplianceValidation { get; set; }
        public DateTime TransferredAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class CrossCBDCSettlementRequest
    {
        public string SourceCentralBankId { get; set; } = string.Empty;
        public string TargetCentralBankId { get; set; } = string.Empty;
        public string SourceCBDC { get; set; } = string.Empty;
        public string TargetCBDC { get; set; } = string.Empty;
        public decimal SourceAmount { get; set; }
        public decimal TargetAmount { get; set; }
        public string SourceAccount { get; set; } = string.Empty;
        public string TargetAccount { get; set; } = string.Empty;
        public decimal ExchangeRate { get; set; }
    }

    public class CBDCSettlementResult
    {
        public string SettlementId { get; set; } = string.Empty;
        public string SourceCBDC { get; set; } = string.Empty;
        public string TargetCBDC { get; set; } = string.Empty;
        public decimal SourceAmount { get; set; }
        public decimal TargetAmount { get; set; }
        public decimal ExchangeRate { get; set; }
        public bool IsSuccess { get; set; }
        public TimeSpan SettlementTime { get; set; }
        public bool AtomicityGuarantee { get; set; }
        public bool ComplianceValidation { get; set; }
        public DateTime SettledAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class SovereigntyControlRequest
    {
        public string Jurisdiction { get; set; } = string.Empty;
        public string Operation { get; set; } = string.Empty;
        public Dictionary<string, object> OperationData { get; set; } = new();
    }

    public class SovereigntyControlResult
    {
        public string Jurisdiction { get; set; } = string.Empty;
        public string Operation { get; set; } = string.Empty;
        public bool IsCompliant { get; set; }
        public bool DataResidencyCompliant { get; set; }
        public bool JurisdictionalControlCompliant { get; set; }
        public bool EmergencyControlsCompliant { get; set; }
        public string SovereigntyLevel { get; set; } = string.Empty;
        public DateTime AppliedAt { get; set; }
        public DateTime ExpiryDate { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class EmergencyCircuitBreakerRequest
    {
        public string Jurisdiction { get; set; } = string.Empty;
        public string TriggerType { get; set; } = string.Empty;
        public List<string> AffectedSystems { get; set; } = new();
        public Dictionary<string, object> TriggerData { get; set; } = new();
    }

    public class EmergencyCircuitBreakerResult
    {
        public string TriggerId { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public string TriggerType { get; set; } = string.Empty;
        public bool IsSuccess { get; set; }
        public List<string> ActionsExecuted { get; set; } = new();
        public List<string> AffectedSystems { get; set; } = new();
        public TimeSpan EstimatedRecoveryTime { get; set; }
        public DateTime TriggeredAt { get; set; }
        public bool AutoRecoveryEnabled { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class SovereigntyValidationResult
    {
        public bool IsValid { get; set; }
        public string Reason { get; set; } = string.Empty;
    }

    public class AtomicSettlementResult
    {
        public string SettlementId { get; set; } = string.Empty;
        public bool IsSuccess { get; set; }
        public TimeSpan SettlementTime { get; set; }
        public bool AtomicityGuarantee { get; set; }
        public bool ComplianceValidation { get; set; }
    }

    public class DataResidencyValidationResult
    {
        public bool IsValid { get; set; }
    }

    public class JurisdictionalControlValidationResult
    {
        public bool IsValid { get; set; }
    }

    public class EmergencyControlValidationResult
    {
        public bool IsValid { get; set; }
    }

    public class RetailCBDCAdapter : ICBDCAdapter
    {
        private readonly ILogger _logger;
        public RetailCBDCAdapter(ILogger logger) => _logger = logger;

        public async Task<CBDCConnectionResult> ConnectAsync(CBDCConnectionConfig config, CancellationToken ct = default)
        {
            return new CBDCConnectionResult
            {
                IsSuccess = true,
                SupportedOperations = new List<string> { "retail_payment", "peer_to_peer", "merchant_payment" },
                ComplianceLevel = "RETAIL_L3"
            };
        }

        public async Task<CBDCIssuanceResult> IssueCBDCAsync(CBDCIssuanceRequest request, CancellationToken ct = default)
        {
            return new CBDCIssuanceResult
            {
                IssuanceId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                IsSuccess = true,
                CirculationTrackingId = $"RETAIL_{DateTime.UtcNow.Ticks}",
                ComplianceValidation = true
            };
        }

        public async Task<CBDCTransferResult> TransferCBDCAsync(CBDCTransferRequest request, CancellationToken ct = default)
        {
            return new CBDCTransferResult
            {
                TransferId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                IsSuccess = true,
                SettlementTime = TimeSpan.FromSeconds(2),
                TransactionHash = $"0x{DateTime.UtcNow.Ticks:x}",
                ComplianceValidation = true
            };
        }
    }

    public class WholesaleCBDCAdapter : ICBDCAdapter
    {
        private readonly ILogger _logger;
        public WholesaleCBDCAdapter(ILogger logger) => _logger = logger;

        public async Task<CBDCConnectionResult> ConnectAsync(CBDCConnectionConfig config, CancellationToken ct = default)
        {
            return new CBDCConnectionResult
            {
                IsSuccess = true,
                SupportedOperations = new List<string> { "interbank_settlement", "large_value_transfer", "cross_border_settlement" },
                ComplianceLevel = "WHOLESALE_L5"
            };
        }

        public async Task<CBDCIssuanceResult> IssueCBDCAsync(CBDCIssuanceRequest request, CancellationToken ct = default)
        {
            return new CBDCIssuanceResult
            {
                IssuanceId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                IsSuccess = true,
                CirculationTrackingId = $"WHOLESALE_{DateTime.UtcNow.Ticks}",
                ComplianceValidation = true
            };
        }

        public async Task<CBDCTransferResult> TransferCBDCAsync(CBDCTransferRequest request, CancellationToken ct = default)
        {
            return new CBDCTransferResult
            {
                TransferId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                IsSuccess = true,
                SettlementTime = TimeSpan.FromMilliseconds(500),
                TransactionHash = $"0x{DateTime.UtcNow.Ticks:x}",
                ComplianceValidation = true
            };
        }
    }

    public class HybridCBDCAdapter : ICBDCAdapter
    {
        private readonly ILogger _logger;
        public HybridCBDCAdapter(ILogger logger) => _logger = logger;

        public async Task<CBDCConnectionResult> ConnectAsync(CBDCConnectionConfig config, CancellationToken ct = default)
        {
            return new CBDCConnectionResult
            {
                IsSuccess = true,
                SupportedOperations = new List<string> { "retail_payment", "wholesale_settlement", "cross_border_payment" },
                ComplianceLevel = "HYBRID_L4"
            };
        }

        public async Task<CBDCIssuanceResult> IssueCBDCAsync(CBDCIssuanceRequest request, CancellationToken ct = default)
        {
            return new CBDCIssuanceResult
            {
                IssuanceId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                IsSuccess = true,
                CirculationTrackingId = $"HYBRID_{DateTime.UtcNow.Ticks}",
                ComplianceValidation = true
            };
        }

        public async Task<CBDCTransferResult> TransferCBDCAsync(CBDCTransferRequest request, CancellationToken ct = default)
        {
            return new CBDCTransferResult
            {
                TransferId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                IsSuccess = true,
                SettlementTime = TimeSpan.FromSeconds(1),
                TransactionHash = $"0x{DateTime.UtcNow.Ticks:x}",
                ComplianceValidation = true
            };
        }
    }

    public class GenericCBDCAdapter : ICBDCAdapter
    {
        private readonly ILogger _logger;
        public GenericCBDCAdapter(ILogger logger) => _logger = logger;

        public async Task<CBDCConnectionResult> ConnectAsync(CBDCConnectionConfig config, CancellationToken ct = default)
        {
            return new CBDCConnectionResult
            {
                IsSuccess = true,
                SupportedOperations = new List<string> { "generic_payment", "generic_settlement" },
                ComplianceLevel = "GENERIC_L2"
            };
        }

        public async Task<CBDCIssuanceResult> IssueCBDCAsync(CBDCIssuanceRequest request, CancellationToken ct = default)
        {
            return new CBDCIssuanceResult
            {
                IssuanceId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                IsSuccess = true,
                CirculationTrackingId = $"GENERIC_{DateTime.UtcNow.Ticks}",
                ComplianceValidation = true
            };
        }

        public async Task<CBDCTransferResult> TransferCBDCAsync(CBDCTransferRequest request, CancellationToken ct = default)
        {
            return new CBDCTransferResult
            {
                TransferId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                IsSuccess = true,
                SettlementTime = TimeSpan.FromSeconds(3),
                TransactionHash = $"0x{DateTime.UtcNow.Ticks:x}",
                ComplianceValidation = true
            };
        }
    }
}
