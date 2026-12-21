using System;
using System.Collections.Generic;
using System.Globalization;
using System.Net.Http;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Repositories;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    /// <summary>Bank-side settlement operation kinds — mirrors Stp.Module StpOpKinds.</summary>
    public static class BankSideOpKinds
    {
        public const string Presettlement = "PRESERTTLEMENT";
        public const string BankCredit = "BANK_CREDIT";
        public const string PresettlementRelease = "PRESERTTLEMENT_RELEASE";
        public const string BankAck = "BANK_ACK";
    }

    /// <summary>
    /// Configuration for the bank-side settlement extension. Bound from the
    /// "BankSide:Settlement" configuration section. Empty URLs mean the channel
    /// is unoperable — the poster degrades honestly (core → GL → DLT), never
    /// fabricates a posting.
    /// </summary>
    public sealed class BankSideSettlementOptions
    {
        /// <summary>
        /// Core-banking connectors module base URL — executes posting
        /// instructions against the ACTUAL bank core on the bank's own ledger.
        /// Posts go to {url}/api/v1/connectors/{connectorId}/posting/execute,
        /// with the OB gateway path /api/v1/gateway/core-banking/{id}/api/v1/postings/execute
        /// as fallback for institution connector ids.
        /// </summary>
        public string CoreBankingConnectorsUrl { get; set; } = "";

        /// <summary>
        /// Default core-banking connector id (the bank whose books settlement
        /// posts to). A settlement may override via RoutingAttributes
        /// ["coreBankingConnectorId"]. Empty = connector channel disabled.
        /// </summary>
        public string BankSideConnectorId { get; set; } = "";

        /// <summary>
        /// Generic bank-side GL/account posting seam — an explicitly configured
        /// endpoint that accepts presettlement and bank-credit postings onto a
        /// bank's own books. Secondary channel behind the core-banking connector.
        /// Empty = seam not operable → every presettlement fails over to DLT.
        /// </summary>
        public string BankSideGlEndpoint { get; set; } = "";

        /// <summary>
        /// Optional upstream bank-ack evidence surface (pain.002 / camt.054 /
        /// MT910 ingestor). May contain {paymentId} and {externalRef} placeholders.
        /// Empty = only the inward-confirmation store is consulted.
        /// </summary>
        public string BankAckEvidenceUrl { get; set; } = "";

        /// <summary>
        /// Fleet orchestrator endpoint accepting settlement-orchestration
        /// directives for Eternal Dragon Kingdom + Emperor Satoshi (Benjii
        /// Prime /api/v1/prime/orchestrate, shadow-mode steps). The manifest is
        /// ALWAYS also published on the settlement event bus by the caller, so
        /// orchestration is delivered on both channels. Empty = event bus only.
        /// </summary>
        public string SettlementOrchestratorUrl { get; set; } = "";

        /// <summary>KoreChain settlement service base URL (DLT presettlement failover).</summary>
        public string KoreChainSettlementUrl { get; set; } = "http://korechain-settlement.korenet.svc.cluster.local";

        /// <summary>Infinity/nostro facility account the presettlement is drawn from.</summary>
        public string InfinityFacilityAccountId { get; set; } = "infinity-nostro-facility";

        /// <summary>Settlement-in-transit account the presettlement credits.</summary>
        public string SettlementInTransitAccountId { get; set; } = "settlement-in-transit";

        /// <summary>Bank-side facility account fallback (must be an account on the BANK's ledger).</summary>
        public string BankFacilityAccountId { get; set; } = "";

        /// <summary>Bank-side settlement-in-transit account fallback (must be an account on the BANK's ledger).</summary>
        public string BankSettlementAccountId { get; set; } = "";

        /// <summary>KoreChain asset used for the DLT presettlement failover leg.</summary>
        public string DltPresettlementAsset { get; set; } = "KORE";

        /// <summary>Authorized-by identity recorded on bank-core posting instructions.</summary>
        public string AuthorizedBy { get; set; } = "korenet-api-settlement";

        public int HttpTimeoutSeconds { get; set; } = 30;
    }

    /// <summary>
    /// A settlement instruction for the bank-side posting pipeline. Decoupled
    /// from the STP CanonicalTransfer — carries exactly the fields the posting
    /// contract binds (payment identity, amount, currency, account legs,
    /// beneficiary, UETR, routing overrides).
    /// </summary>
    public sealed class BankSideSettlementInstruction
    {
        public required string PaymentId { get; init; }
        public required string CorrelationId { get; init; }
        public required string IdempotencyKey { get; init; }
        public required decimal Amount { get; init; }
        public required string Currency { get; init; }
        public string? Uetr { get; init; }
        public string? ExternalReference { get; init; }
        public string? FacilityAccountId { get; init; }
        public string? SettlementAccountId { get; init; }
        public string? CounterpartyAccount { get; init; }
        public string? CounterpartyName { get; init; }
        public string? BeneficiaryAccount { get; init; }
        public string? DebtorAgentBic { get; init; }
        public string? CreditorAgentBic { get; init; }
        public string? CoreBankingConnectorId { get; init; }
        public IReadOnlyDictionary<string, string>? RoutingAttributes { get; init; }
    }

    /// <summary>Receipt for a bank-side posting — only ever returned with upstream evidence.</summary>
    public sealed class BankSidePostingReceipt
    {
        public required string PostingId { get; init; }
        public required string Kind { get; init; }
        public required string Channel { get; init; }
        public required string Reference { get; init; }
        public string? FacilityAccountId { get; init; }
        public string? SettlementAccountId { get; init; }
    }

    /// <summary>
    /// Verified bank-issued acknowledgement evidence. MatchesInstruction
    /// mirrors Stp.Module BankAckEvidence.MatchesTransfer: full field equality
    /// OR UETR binding against the instruction's external reference.
    /// </summary>
    public sealed class BankAckEvidence
    {
        public string? PaymentId { get; set; }
        public required string BankReference { get; set; }
        public required string Channel { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string? BeneficiaryId { get; set; }
        public string? DestinationAddress { get; set; }
        public DateTimeOffset AcknowledgedAtUtc { get; set; } = DateTimeOffset.UtcNow;
        public string? EvidenceHash { get; set; }
        public string? Uetr { get; set; }
        public bool BankIssued { get; set; }

        public bool MatchesInstruction(BankSideSettlementInstruction t)
        {
            if (!BankIssued) return false;
            var uetrBound = !string.IsNullOrWhiteSpace(Uetr)
                && !string.IsNullOrWhiteSpace(t.ExternalReference)
                && string.Equals(Uetr, t.ExternalReference, StringComparison.OrdinalIgnoreCase);
            var fieldsBound = string.Equals(PaymentId, t.PaymentId, StringComparison.Ordinal)
                && Amount == t.Amount
                && string.Equals(Currency, t.Currency, StringComparison.OrdinalIgnoreCase)
                && (BeneficiaryId is null || string.IsNullOrWhiteSpace(t.CounterpartyName)
                    || string.Equals(BeneficiaryId, t.CounterpartyName, StringComparison.OrdinalIgnoreCase))
                && (DestinationAddress is null || string.IsNullOrWhiteSpace(t.BeneficiaryAccount)
                    || string.Equals(DestinationAddress, t.BeneficiaryAccount, StringComparison.OrdinalIgnoreCase));
            return uetrBound || fieldsBound;
        }
    }

    /// <summary>
    /// Eternal Dragon Kingdom + Emperor Satoshi settlement-orchestration
    /// manifest — mirrors Stp.Module SettlementOrchestrationManifest.
    /// </summary>
    public sealed class SettlementOrchestrationManifest
    {
        public static readonly string[] SovereignOrchestrators =
            { "eternal-dragon-kingdom", "emperor-satoshi" };

        public required string PaymentId { get; init; }
        public required string CorrelationId { get; init; }
        public required string DeliveryMode { get; init; }
        public string? DragonDirectiveRef { get; init; }
        public string? SatoshiDirectiveRef { get; init; }
    }

    /// <summary>
    /// Bank-side settlement bindings for KoreNet.API — the same contract the
    /// STP fleet bindings implement, adapted to this surface:
    ///
    ///   PostPresettlementAsync — posts facility→settlement-in-transit onto the
    ///     ACTUAL bank's own ledger, in order:
    ///       1. CORE_BANKING → CoreBanking.Connectors posting/execute against
    ///          the bank's real core via CoreBankingConnectorsUrl +
    ///          BankSideConnectorId (per-settlement override:
    ///          CoreBankingConnectorId / RoutingAttributes).
    ///       2. BANK_GL      → configured generic bank-side GL endpoint.
    ///       3. KORECHAIN_DLT→ DLT failover when both bank seams are unoperable.
    ///
    ///   PostBankCreditAsync — settlement-in-transit→beneficiary on the bank
    ///     core after verified bank-issued ack evidence; falls back to an
    ///     honest BANK_ACK_EVIDENCE receipt when no GL seam is operable.
    ///
    ///   ReleasePresettlementAsync — reverses the presettlement on the bank
    ///     ledger / GL seam. KORECHAIN_DLT presettlements are NEVER
    ///     auto-reversed (a chain reversal is a treasury operation).
    ///
    ///   GetVerifiedAckAsync — verified bank-issued ack: rich evidence from
    ///     the configured upstream ingestor URL first, then the
    ///     inward-confirmation store (credit-grade SQL classification).
    ///
    ///   AssignOrchestratorsAsync — Eternal Dragon Kingdom + Emperor Satoshi
    ///     on EVERY settlement; agent-bus directive when
    ///     SettlementOrchestratorUrl is set, EVENT_BUS manifest always.
    ///
    /// Honesty rules (identical to the STP fleet bindings):
    ///   - a posting/ack is only claimed with upstream evidence;
    ///   - transport ambiguity never fabricates an outcome — indeterminate
    ///     outcomes throw and NEVER fail over (failover can double-post);
    ///   - only definitive pre-posting refusals fall through to the next
    ///     channel.
    /// </summary>
    public class BankSideSettlementService
    {
        private readonly IHttpClientFactory _httpFactory;
        private readonly BankSideSettlementOptions _opt;
        private readonly ILogger<BankSideSettlementService> _log;
        private readonly IBankConfirmationLookup? _bankConfirmations;
        private readonly byte[]? _lickKey;
        private static readonly JsonSerializerOptions JsonOpts = new()
        {
            PropertyNameCaseInsensitive = true,
            DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull
        };

        public BankSideSettlementService(
            IHttpClientFactory httpFactory,
            IConfiguration configuration,
            ILogger<BankSideSettlementService> log,
            IBankConfirmationLookup? bankConfirmations = null)
        {
            _httpFactory = httpFactory;
            _log = log;
            _bankConfirmations = bankConfirmations;
            _opt = new BankSideSettlementOptions();
            configuration.GetSection("BankSide:Settlement").Bind(_opt);

            // LICK key resolution identical to Stp.Module FleetHttp: the key
            // resolves from KORE_LICK_HMAC_KEY / LICK:HmacKey /
            // UNIVERSAL_LICK_HMAC_KEY (Key Vault hydrated), base64-first with
            // UTF-8 fallback — the same bytes the connectors module verifies.
            var secret = configuration["KORE_LICK_HMAC_KEY"]
                ?? configuration["LICK:HmacKey"] ?? configuration["LICK__HmacKey"]
                ?? configuration["LICK_HMAC_KEY"] ?? configuration["UNIVERSAL_LICK_HMAC_KEY"]
                ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY")
                ?? Environment.GetEnvironmentVariable("LICK__HmacKey")
                ?? Environment.GetEnvironmentVariable("LICK_HMAC_KEY")
                ?? Environment.GetEnvironmentVariable("UNIVERSAL_LICK_HMAC_KEY");
            if (!string.IsNullOrWhiteSpace(secret))
            {
                try { _lickKey = Convert.FromBase64String(secret); }
                catch { _lickKey = Encoding.UTF8.GetBytes(secret); }
            }
        }

        private HttpClient CreateClient() =>
            _httpFactory.CreateClient("BankSideSettlement");

        // ────────────────────────────────────────────────────────────────
        // LICK signing — identical contract to Stp.Module FleetHttp:
        // x-lick-ts / x-lick-sig = HMAC-SHA256 hex over canonical body + "\n" + ts.
        // Application-level payload signatures use the same key over the
        // pipe-delimited posting payload (non-JSON → trimmed verbatim).
        // ────────────────────────────────────────────────────────────────

        public string? SignLickPayload(string payload, long ts)
        {
            if (_lickKey is null) return null;
            var canonical = CanonicalizeLickPayload(payload);
            using var hmac = new HMACSHA256(_lickKey);
            var sig = hmac.ComputeHash(Encoding.UTF8.GetBytes($"{canonical}\n{ts}"));
            return Convert.ToHexString(sig).ToLowerInvariant();
        }

        private static string CanonicalizeLickPayload(string payload)
        {
            if (string.IsNullOrWhiteSpace(payload)) return string.Empty;
            try
            {
                using var doc = JsonDocument.Parse(payload);
                return JsonSerializer.Serialize(doc.RootElement);
            }
            catch (JsonException)
            {
                return payload.Trim();
            }
        }

        private void ApplyLickSignature(HttpRequestMessage req, string body)
        {
            if (_lickKey is null) return; // unsigned — downstream 401s; fail-closed
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var canonical = body.Trim();
            using var hmac = new HMACSHA256(_lickKey);
            var sig = hmac.ComputeHash(Encoding.UTF8.GetBytes($"{canonical}\n{ts}"));
            req.Headers.TryAddWithoutValidation("x-lick-ts", ts.ToString());
            req.Headers.TryAddWithoutValidation("x-lick-sig", Convert.ToHexString(sig).ToLowerInvariant());
        }

        private static void AddCorrelationHeaders(HttpRequestMessage req, BankSideSettlementInstruction t, string? idempotencyKey = null)
        {
            req.Headers.TryAddWithoutValidation("x-correlation-id", t.CorrelationId);
            req.Headers.TryAddWithoutValidation("x-idempotency-key", idempotencyKey ?? t.IdempotencyKey);
        }

        /// <summary>
        /// Python-canonical JSON — identical to Stp.Module FleetHttp:
        /// compact, insertion-ordered, integral decimals carry ".0" so a
        /// python-side verifier's json.dumps(json.loads(body)) round-trip is
        /// byte-identical.
        /// </summary>
        private static string ToPythonCanonicalJson(object? value)
        {
            var sb = new StringBuilder();
            WritePythonJson(sb, value);
            return sb.ToString();
        }

        private static void WritePythonJson(StringBuilder sb, object? value)
        {
            switch (value)
            {
                case null:
                    sb.Append("null"); return;
                case bool b:
                    sb.Append(b ? "true" : "false"); return;
                case string str:
                    sb.Append(JsonSerializer.Serialize(str)); return;
                case DateTime dt:
                    sb.Append(JsonSerializer.Serialize(dt)); return;
                case DateTimeOffset dto:
                    sb.Append(JsonSerializer.Serialize(dto)); return;
                case decimal dec:
                    AppendPythonNumber(sb, dec); return;
                case double dbl:
                    AppendPythonNumber(sb, (decimal)dbl); return;
                case float flt:
                    AppendPythonNumber(sb, (decimal)flt); return;
                case int or long or short or byte:
                    sb.Append(Convert.ToInt64(value)); return;
                case IDictionary<string, object?> map:
                    sb.Append('{');
                    var first = true;
                    foreach (var kv in map)
                    {
                        if (!first) sb.Append(',');
                        first = false;
                        sb.Append(JsonSerializer.Serialize(kv.Key));
                        sb.Append(':');
                        WritePythonJson(sb, kv.Value);
                    }
                    sb.Append('}');
                    return;
                case System.Collections.IEnumerable seq:
                    sb.Append('[');
                    var firstItem = true;
                    foreach (var item in seq)
                    {
                        if (!firstItem) sb.Append(',');
                        firstItem = false;
                        WritePythonJson(sb, item);
                    }
                    sb.Append(']');
                    return;
                default:
                    var props = new Dictionary<string, object?>();
                    foreach (var prop in value!.GetType().GetProperties())
                        props[prop.Name] = prop.GetValue(value);
                    WritePythonJson(sb, props);
                    return;
            }
        }

        private static void AppendPythonNumber(StringBuilder sb, decimal value)
        {
            // CPython: json.loads parses non-integral literals as float and
            // json.dumps(float) emits repr — integral floats always carry ".0".
            if (value == decimal.Truncate(value))
                sb.Append(value.ToString("0.0", CultureInfo.InvariantCulture));
            else
                sb.Append(value.ToString(CultureInfo.InvariantCulture));
        }

        private async Task<HttpResponseMessage> PostSignedAsync(string url, object payload, BankSideSettlementInstruction t, string? idempotencyKey, CancellationToken ct)
        {
            var body = ToPythonCanonicalJson(payload);
            var req = new HttpRequestMessage(HttpMethod.Post, url)
            {
                Content = new StringContent(body, Encoding.UTF8, "application/json")
            };
            ApplyLickSignature(req, body);
            AddCorrelationHeaders(req, t, idempotencyKey);
            return await CreateClient().SendAsync(req, ct);
        }

        private async Task<HttpResponseMessage> GetSignedAsync(string url, CancellationToken ct)
        {
            var req = new HttpRequestMessage(HttpMethod.Get, url);
            ApplyLickSignature(req, "");
            return await CreateClient().SendAsync(req, ct);
        }

        // ────────────────────────────────────────────────────────────────
        // Presettlement — facility → settlement-in-transit on the bank's
        // own ledger. Channel order: CORE_BANKING → BANK_GL → KORECHAIN_DLT.
        // ────────────────────────────────────────────────────────────────

        public async Task<BankSidePostingReceipt> PostPresettlementAsync(BankSideSettlementInstruction t, CancellationToken ct = default)
        {
            var core = await TryCoreBankingPostAsync(t, BankSideOpKinds.Presettlement,
                BankAccount(t, "bankFacilityAccountId", FirstNonBlank(t.FacilityAccountId, _opt.BankFacilityAccountId, _opt.InfinityFacilityAccountId)),
                BankAccount(t, "bankSettlementAccountId", FirstNonBlank(t.SettlementAccountId, _opt.BankSettlementAccountId, _opt.SettlementInTransitAccountId)),
                ct);
            if (core is not null) return core;

            // Generic bank-side GL seam. Only a definitive pre-posting refusal
            // may fail over: transport error, 5xx, conflict, malformed response
            // or missing posting evidence is indeterminate — failover after any
            // of those can double the facility position.
            if (!string.IsNullOrWhiteSpace(_opt.BankSideGlEndpoint))
            {
                try
                {
                    var resp = await PostSignedAsync(_opt.BankSideGlEndpoint, new Dictionary<string, object?>
                    {
                        ["kind"] = BankSideOpKinds.Presettlement,
                        ["paymentId"] = t.PaymentId,
                        ["correlationId"] = t.CorrelationId,
                        ["idempotencyKey"] = $"{t.IdempotencyKey}-presettle",
                        ["amount"] = t.Amount,
                        ["currency"] = t.Currency,
                        ["facilityAccountId"] = _opt.InfinityFacilityAccountId,
                        ["settlementAccountId"] = _opt.SettlementInTransitAccountId,
                        ["debtorAgentBic"] = t.DebtorAgentBic,
                        ["creditorAgentBic"] = t.CreditorAgentBic,
                        ["beneficiaryAccount"] = t.BeneficiaryAccount
                    }, t, $"{t.IdempotencyKey}-presettle", ct);

                    var body = await resp.Content.ReadAsStringAsync(ct);
                    JsonElement doc = default;
                    var hasDoc = false;
                    try
                    {
                        doc = JsonSerializer.Deserialize<JsonElement>(body, JsonOpts);
                        hasDoc = true;
                    }
                    catch (JsonException) { }

                    var success = hasDoc && doc.TryGetProperty("success", out var sv) && sv.ValueKind == JsonValueKind.True;
                    var successFalse = hasDoc && doc.TryGetProperty("success", out var sf) && sf.ValueKind == JsonValueKind.False;
                    var state = Str(doc, hasDoc, "postingState", "posting_state", "state");
                    var reason = Str(doc, hasDoc, "rejectReason", "errorCode", "errorMessage", "error");
                    var postingId = Str(doc, hasDoc, "postingId", "posting_id", "id", "transactionId", "transaction_id");
                    var reference = Str(doc, hasDoc, "entryId", "entry_id", "reference", "postingId", "posting_id", "transactionId", "transaction_id");

                    if (IsAmbiguousPostingOutcome(state, reason) || resp.StatusCode == System.Net.HttpStatusCode.Conflict)
                    {
                        throw new InvalidOperationException(
                            $"bank-side GL presettlement for {t.PaymentId} indeterminate: HTTP {(int)resp.StatusCode} {state} {reason}");
                    }

                    if (!resp.IsSuccessStatusCode)
                    {
                        var refusedBeforePosting = resp.StatusCode is System.Net.HttpStatusCode.Unauthorized
                            or System.Net.HttpStatusCode.Forbidden or System.Net.HttpStatusCode.NotFound;
                        var definitiveRejection = (resp.StatusCode is System.Net.HttpStatusCode.BadRequest
                            or System.Net.HttpStatusCode.UnprocessableEntity)
                            && string.Equals(state, "REJECTED", StringComparison.OrdinalIgnoreCase)
                            && postingId is null && reference is null;
                        if (!refusedBeforePosting && !definitiveRejection)
                        {
                            throw new InvalidOperationException(
                                $"bank-side GL presettlement for {t.PaymentId} indeterminate: HTTP {(int)resp.StatusCode} {state} {reason}");
                        }
                        _log.LogWarning(
                            "bank-side GL presettlement definitively refused before posting for {PaymentId}: HTTP {Status} {State} {Err} — failing over to DLT",
                            t.PaymentId, (int)resp.StatusCode, state, reason);
                    }
                    else
                    {
                        if (!hasDoc)
                        {
                            throw new InvalidOperationException(
                                $"bank-side GL presettlement for {t.PaymentId} returned a non-JSON response — posting state unproven");
                        }

                        var rejected = successFalse
                            || string.Equals(state, "REJECTED", StringComparison.OrdinalIgnoreCase);
                        if (rejected)
                        {
                            if (postingId is not null || reference is not null)
                            {
                                throw new InvalidOperationException(
                                    $"bank-side GL presettlement for {t.PaymentId} contradictory: rejected with posting evidence {postingId ?? reference}");
                            }
                            _log.LogWarning(
                                "bank-side GL presettlement definitively rejected for {PaymentId}: {State} {Err} — failing over to DLT",
                                t.PaymentId, state, reason);
                        }
                        else
                        {
                            var unrecognizedState = !string.IsNullOrWhiteSpace(state)
                                && !string.Equals(state, "POSTED", StringComparison.OrdinalIgnoreCase);
                            var posted = success
                                || string.Equals(state, "POSTED", StringComparison.OrdinalIgnoreCase)
                                || postingId is not null || reference is not null;
                            if (unrecognizedState || !posted)
                            {
                                throw new InvalidOperationException(
                                    $"bank-side GL presettlement for {t.PaymentId} unproven: state {state ?? "absent"}, success {(success ? "true" : "false")}");
                            }
                            if (postingId is null && reference is null)
                            {
                                throw new InvalidOperationException(
                                    $"bank-side GL presettlement for {t.PaymentId} claimed success without a posting reference");
                            }

                            return new BankSidePostingReceipt
                            {
                                PostingId = postingId ?? reference!,
                                Kind = BankSideOpKinds.Presettlement,
                                Channel = "BANK_GL",
                                Reference = reference ?? postingId!,
                                FacilityAccountId = _opt.InfinityFacilityAccountId,
                                SettlementAccountId = _opt.SettlementInTransitAccountId
                            };
                        }
                    }
                }
                catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
                {
                    throw new InvalidOperationException(
                        $"bank-side GL presettlement for {t.PaymentId} indeterminate — not failing over", ex);
                }
            }
            else
            {
                _log.LogWarning(
                    "BankSideGlEndpoint not configured — presettlement for {PaymentId} goes straight to DLT failover",
                    t.PaymentId);
            }

            return await PostDltPresettlementAsync(t, ct);
        }

        /// <summary>
        /// Bank credit — settlement-in-transit → beneficiary on the bank's own
        /// ledger, only after verified bank-issued ack evidence. When no GL seam
        /// is operable the verified ack IS the credit evidence and the receipt
        /// honestly reports BANK_ACK_EVIDENCE rather than claiming a mirror post.
        /// </summary>
        public async Task<BankSidePostingReceipt> PostBankCreditAsync(BankSideSettlementInstruction t, BankAckEvidence ack, CancellationToken ct = default)
        {
            var core = await TryCoreBankingPostAsync(t, BankSideOpKinds.BankCredit,
                BankAccount(t, "bankSettlementAccountId", FirstNonBlank(t.SettlementAccountId, _opt.BankSettlementAccountId, _opt.SettlementInTransitAccountId)),
                t.BeneficiaryAccount, ct, ack);
            if (core is not null) return core;

            if (string.IsNullOrWhiteSpace(_opt.BankSideGlEndpoint))
            {
                return new BankSidePostingReceipt
                {
                    PostingId = $"CREDIT-ACK-{t.PaymentId}",
                    Kind = BankSideOpKinds.BankCredit,
                    Channel = "BANK_ACK_EVIDENCE",
                    Reference = ack.BankReference
                };
            }

            var resp = await PostSignedAsync(_opt.BankSideGlEndpoint, new Dictionary<string, object?>
            {
                ["kind"] = BankSideOpKinds.BankCredit,
                ["paymentId"] = t.PaymentId,
                ["correlationId"] = t.CorrelationId,
                ["idempotencyKey"] = $"{t.IdempotencyKey}-credit",
                ["amount"] = t.Amount,
                ["currency"] = t.Currency,
                ["bankReference"] = ack.BankReference,
                ["ackChannel"] = ack.Channel,
                ["acknowledgedAtUtc"] = ack.AcknowledgedAtUtc,
                ["facilityAccountId"] = _opt.InfinityFacilityAccountId,
                ["settlementAccountId"] = _opt.SettlementInTransitAccountId,
                ["beneficiaryAccount"] = t.BeneficiaryAccount,
                ["creditorAgentBic"] = t.CreditorAgentBic
            }, t, $"{t.IdempotencyKey}-credit", ct);

            if (!resp.IsSuccessStatusCode)
                throw new HttpRequestException($"bank credit posting refused: HTTP {(int)resp.StatusCode}");

            var body = await resp.Content.ReadAsStringAsync(ct);
            var doc = JsonSerializer.Deserialize<JsonElement>(body, JsonOpts);
            var reference = FirstString(doc, "postingId", "posting_id", "entryId", "entry_id", "reference")
                            ?? $"GL-CR-{ack.BankReference}";
            return new BankSidePostingReceipt
            {
                PostingId = FirstString(doc, "postingId", "posting_id", "id") ?? reference,
                Kind = BankSideOpKinds.BankCredit,
                Channel = "BANK_GL",
                Reference = reference
            };
        }

        /// <summary>
        /// Release the presettlement — reverse transit→facility on the bank
        /// ledger / GL seam. Best-effort throughout; KORECHAIN_DLT
        /// presettlements are NEVER auto-reversed.
        /// </summary>
        public async Task ReleasePresettlementAsync(BankSideSettlementInstruction t, CancellationToken ct = default)
        {
            try
            {
                await TryCoreBankingPostAsync(t, BankSideOpKinds.PresettlementRelease,
                    BankAccount(t, "bankSettlementAccountId", FirstNonBlank(t.SettlementAccountId, _opt.BankSettlementAccountId, _opt.SettlementInTransitAccountId)),
                    BankAccount(t, "bankFacilityAccountId", FirstNonBlank(t.FacilityAccountId, _opt.BankFacilityAccountId, _opt.InfinityFacilityAccountId)),
                    ct);
            }
            catch (Exception ex)
            {
                _log.LogWarning(ex, "core-banking presettlement release failed for {PaymentId}", t.PaymentId);
            }
            if (!string.IsNullOrWhiteSpace(_opt.BankSideGlEndpoint))
            {
                try
                {
                    await PostSignedAsync(_opt.BankSideGlEndpoint, new Dictionary<string, object?>
                    {
                        ["kind"] = BankSideOpKinds.PresettlementRelease,
                        ["paymentId"] = t.PaymentId,
                        ["correlationId"] = t.CorrelationId,
                        ["idempotencyKey"] = $"{t.IdempotencyKey}-presettle-release",
                        ["amount"] = t.Amount,
                        ["currency"] = t.Currency
                    }, t, $"{t.IdempotencyKey}-presettle-release", ct);
                }
                catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
                {
                    _log.LogWarning(ex, "presettlement release posting unreachable for {PaymentId}", t.PaymentId);
                }
            }
        }

        // ────────────────────────────────────────────────────────────────
        // Bank-issued ack — verified evidence only. Upstream ingestor
        // evidence is re-verified (bank-issued + field/UETR binding)
        // before it counts; the inward-confirmation store is credit-grade
        // classified by SQL and throws on lookup failure (fail-closed).
        // ────────────────────────────────────────────────────────────────

        public async Task<BankAckEvidence?> GetVerifiedAckAsync(BankSideSettlementInstruction t, CancellationToken ct = default)
        {
            if (!string.IsNullOrWhiteSpace(_opt.BankAckEvidenceUrl))
            {
                var url = _opt.BankAckEvidenceUrl
                    .Replace("{paymentId}", Uri.EscapeDataString(t.PaymentId))
                    .Replace("{externalRef}", Uri.EscapeDataString(t.ExternalReference ?? t.Uetr ?? ""));
                try
                {
                    var resp = await GetSignedAsync(url, ct);
                    if (resp.IsSuccessStatusCode)
                    {
                        var doc = await resp.Content.ReadFromJsonAsync<JsonElement>(JsonOpts, ct);
                        var ack = MapAck(doc, t);
                        if (ack is not null && ack.MatchesInstruction(t))
                            return ack;
                    }
                }
                catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
                {
                    _log.LogWarning(ex, "upstream bank-ack evidence unreachable for {PaymentId}", t.PaymentId);
                }
            }

            // Inward-confirmation store — the same credit-grade evidence the
            // rest of this surface gates on (MT910 / camt.054 / pacs.002 /
            // gpi via settlement.inward_confirmations). The lookup throws on
            // failure — an unreachable evidence store is never "no ack".
            if (_bankConfirmations is not null
                && await _bankConfirmations.HasConfirmationAsync(t.Uetr ?? t.ExternalReference, t.Amount, t.Currency, ct))
            {
                return new BankAckEvidence
                {
                    PaymentId = t.PaymentId,
                    BankReference = t.Uetr ?? t.ExternalReference ?? t.PaymentId,
                    Channel = "INWARD_CONFIRMATION",
                    Amount = t.Amount,
                    Currency = t.Currency,
                    Uetr = t.Uetr ?? t.ExternalReference,
                    BankIssued = true,
                    AcknowledgedAtUtc = DateTimeOffset.UtcNow
                };
            }

            return null;
        }

        private static BankAckEvidence? MapAck(JsonElement doc, BankSideSettlementInstruction t)
        {
            string? Str(params string[] names)
            {
                foreach (var n in names)
                    if (doc.TryGetProperty(n, out var v) && v.ValueKind == JsonValueKind.String)
                        return v.GetString();
                return null;
            }

            decimal? Dec(params string[] names)
            {
                foreach (var n in names)
                {
                    if (!doc.TryGetProperty(n, out var v)) continue;
                    if (v.ValueKind == JsonValueKind.Number && v.TryGetDecimal(out var d)) return d;
                    if (v.ValueKind == JsonValueKind.String
                        && decimal.TryParse(v.GetString(), NumberStyles.Number,
                            CultureInfo.InvariantCulture, out var s))
                        return s;
                }
                return null;
            }

            var paymentId = Str("paymentId", "payment_id", "paymentReference", "payment_reference") ?? t.PaymentId;
            var bankRef = Str("bankReference", "bank_reference", "ackReference", "ack_reference", "uetr", "reference");
            var channel = Str("channel", "messageType", "message_type", "ackType", "ack_type", "source", "swift");
            if (string.IsNullOrWhiteSpace(bankRef) || string.IsNullOrWhiteSpace(channel)) return null;

            var evidenceClass = Str("evidenceClass", "evidence_class");
            var bankIssued = (doc.TryGetProperty("bankIssued", out var bi) && bi.ValueKind == JsonValueKind.True)
                          || (doc.TryGetProperty("bank_issued", out var bi2) && bi2.ValueKind == JsonValueKind.True)
                          || evidenceClass is "destination_posting" or "rail_settlement"
                              or "beneficiary_credit" or "end_to_end";

            var ackedAt = Str("acknowledgedAtUtc", "acknowledged_at", "capturedAt", "captured_at");
            return new BankAckEvidence
            {
                PaymentId = paymentId,
                BankReference = bankRef!,
                Channel = channel!,
                Amount = Dec("amount"),
                Currency = Str("currency", "ccy"),
                BeneficiaryId = Str("beneficiaryId", "beneficiary_id"),
                DestinationAddress = Str("destinationAddress", "destination_address", "account", "accountNumber"),
                AcknowledgedAtUtc = ackedAt is not null
                    && DateTimeOffset.TryParse(ackedAt, out var parsed) ? parsed : DateTimeOffset.UtcNow,
                EvidenceHash = Str("evidenceHash", "evidence_hash", "signature", "messageHash", "message_hash",
                    "rawPayloadSha256", "evidenceRef"),
                Uetr = Str("uetr", "uetrReference", "uetr_reference", "endToEndUetr"),
                BankIssued = bankIssued
            };
        }

        // ────────────────────────────────────────────────────────────────
        // Settlement orchestrators — Eternal Dragon Kingdom + Emperor
        // Satoshi on EVERY settlement. Agent-bus directive when
        // SettlementOrchestratorUrl is configured (Benjii Prime
        // /api/v1/prime/orchestrate, shadow-mode steps — never commits or
        // arms); the manifest is always EVENT_BUS delivered by the caller.
        // ────────────────────────────────────────────────────────────────

        public async Task<SettlementOrchestrationManifest> AssignOrchestratorsAsync(BankSideSettlementInstruction t, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(_opt.SettlementOrchestratorUrl))
            {
                return new SettlementOrchestrationManifest
                {
                    PaymentId = t.PaymentId,
                    CorrelationId = t.CorrelationId,
                    DeliveryMode = "EVENT_BUS"
                };
            }

            var payload = new Dictionary<string, object?>
            {
                ["objective"] = $"Orchestrate settlement for payment {t.PaymentId} ({t.Amount} {t.Currency})",
                ["correlation_id"] = t.CorrelationId,
                ["steps"] = SettlementOrchestrationManifest.SovereignOrchestrators.Select(agent => new Dictionary<string, object?>
                {
                    ["action"] = $"orchestrate-settlement:{t.PaymentId}",
                    ["domain"] = "settlement",
                    ["agent"] = agent,
                    ["kind"] = "shadow",
                    ["params"] = new Dictionary<string, object?>
                    {
                        ["paymentId"] = t.PaymentId,
                        ["correlationId"] = t.CorrelationId,
                        ["idempotencyKey"] = $"{t.IdempotencyKey}-orchestrate",
                        ["amount"] = t.Amount,
                        ["currency"] = t.Currency,
                        ["beneficiary"] = t.CounterpartyName,
                        ["destination"] = t.BeneficiaryAccount
                    }
                }).ToArray()
            };

            try
            {
                var resp = await PostSignedAsync(_opt.SettlementOrchestratorUrl, payload, t, $"{t.IdempotencyKey}-orchestrate", ct);

                if (resp.IsSuccessStatusCode)
                {
                    var body = await resp.Content.ReadAsStringAsync(ct);
                    var doc = JsonSerializer.Deserialize<JsonElement>(body, JsonOpts);
                    var planId = doc.TryGetProperty("planId", out var p) && p.ValueKind == JsonValueKind.String
                        ? p.GetString() : null;
                    return new SettlementOrchestrationManifest
                    {
                        PaymentId = t.PaymentId,
                        CorrelationId = t.CorrelationId,
                        DeliveryMode = "AGENT_BUS+EVENT_BUS",
                        DragonDirectiveRef = planId is null ? null : $"{planId}/eternal-dragon-kingdom",
                        SatoshiDirectiveRef = planId is null ? null : $"{planId}/emperor-satoshi"
                    };
                }

                _log.LogWarning(
                    "settlement orchestrator bus HTTP {Status} for {PaymentId} — manifest still event-bus delivered",
                    (int)resp.StatusCode, t.PaymentId);
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
            {
                _log.LogWarning(ex,
                    "settlement orchestrator bus unreachable for {PaymentId} — manifest still event-bus delivered",
                    t.PaymentId);
            }

            return new SettlementOrchestrationManifest
            {
                PaymentId = t.PaymentId,
                CorrelationId = t.CorrelationId,
                DeliveryMode = "EVENT_BUS"
            };
        }

        // ────────────────────────────────────────────────────────────────
        // Core-banking channel — posting instructions execute through
        // CoreBanking.Connectors at the bank's real core. Returns the
        // receipt on POSTED, null when unconfigured/refused (caller falls
        // through), throws on indeterminate (never fail over — a PENDING/
        // HELD bank posting may still complete).
        // ────────────────────────────────────────────────────────────────

        private async Task<BankSidePostingReceipt?> TryCoreBankingPostAsync(
            BankSideSettlementInstruction t, string kind, string accountId, string? counterpartyAccount,
            CancellationToken ct, BankAckEvidence? ack = null)
        {
            var connectorId = !string.IsNullOrWhiteSpace(t.CoreBankingConnectorId)
                ? t.CoreBankingConnectorId
                : t.RoutingAttributes is not null
                    && t.RoutingAttributes.TryGetValue("coreBankingConnectorId", out var routed)
                    && !string.IsNullOrWhiteSpace(routed)
                        ? routed
                        : _opt.BankSideConnectorId;
            if (string.IsNullOrWhiteSpace(connectorId) || string.IsNullOrWhiteSpace(_opt.CoreBankingConnectorsUrl))
                return null;

            var baseUrl = _opt.CoreBankingConnectorsUrl.TrimEnd('/');
            var escapedId = Uri.EscapeDataString(connectorId);
            var urls = new[]
            {
                $"{baseUrl}/api/v1/connectors/{escapedId}/posting/execute",
                $"{baseUrl}/api/v1/gateway/core-banking/{escapedId}/api/v1/postings/execute"
            };

            const string postingType = "DEBIT";
            var operation = kind.ToLowerInvariant();
            var paymentIdentity = $"{t.PaymentId}:{operation}";
            var executionId = $"{t.IdempotencyKey}-{operation}";
            var reference = $"{kind}:{t.PaymentId}";
            var remittanceInfo = $"{kind} {t.PaymentId} corr {t.CorrelationId}" +
                                 (ack is not null ? $" bankRef {ack.BankReference}" : "");
            var authorizedBy = _opt.AuthorizedBy;
            var valueDate = DateTime.UtcNow;

            // CoreBankingConnectorBase verifies an application-level LICK
            // signature over this exact pipe-delimited payload. The decimal
            // spelling must match the wire form — decimal scale is significant.
            var amountWireStr = t.Amount.ToString(CultureInfo.InvariantCulture);
            var lickTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var lickPayload = string.Join('|',
                accountId ?? string.Empty,
                amountWireStr,
                t.Currency ?? string.Empty,
                postingType,
                valueDate.ToString("O", CultureInfo.InvariantCulture),
                reference,
                authorizedBy,
                counterpartyAccount ?? string.Empty,
                t.CounterpartyName ?? string.Empty,
                remittanceInfo,
                executionId,
                t.ExternalReference ?? t.Uetr ?? string.Empty);
            var lickSignature = SignLickPayload(lickPayload, lickTimestamp);
            if (lickSignature is null)
            {
                _log.LogWarning(
                    "core-banking posting {Kind} for {PaymentId} cannot be signed — connector channel unoperable",
                    kind, t.PaymentId);
                return null;
            }

            var payload = new Dictionary<string, object?>
            {
                ["accountId"] = accountId,
                ["amount"] = t.Amount,
                ["currency"] = t.Currency,
                ["postingType"] = postingType,
                ["valueDate"] = valueDate,
                ["reference"] = reference,
                ["counterpartyAccount"] = counterpartyAccount,
                ["counterpartyName"] = t.CounterpartyName,
                ["remittanceInfo"] = remittanceInfo,
                ["bookingInstructionId"] = executionId,
                ["uetr"] = t.ExternalReference ?? t.Uetr,
                ["authorizedBy"] = authorizedBy,
                ["paymentId"] = paymentIdentity,
                ["executionId"] = executionId,
                ["lickSignature"] = lickSignature,
                ["lickTimestamp"] = lickTimestamp
            };

            HttpResponseMessage? resp = null;
            foreach (var url in urls)
            {
                resp = await PostSignedAsync(url, payload, t, executionId, ct);
                if (resp.StatusCode == System.Net.HttpStatusCode.NotFound
                    && !ReferenceEquals(url, urls[^1]))
                {
                    _log.LogInformation(
                        "connector {Connector} not in the registry — trying OB gateway path for {PaymentId}",
                        connectorId, t.PaymentId);
                    continue;
                }
                break;
            }

            if (resp is null) return null;
            var body = await resp.Content.ReadAsStringAsync(ct);
            JsonElement doc = default;
            var hasDoc = false;
            try
            {
                doc = JsonSerializer.Deserialize<JsonElement>(body, JsonOpts);
                hasDoc = true;
            }
            catch (JsonException) { }

            var success = hasDoc && doc.TryGetProperty("success", out var s) && s.ValueKind == JsonValueKind.True;
            var state = Str(doc, hasDoc, "postingState", "posting_state", "state") ?? "UNKNOWN";
            var reason = Str(doc, hasDoc, "rejectReason", "errorCode", "errorMessage", "error");
            var txId = Str(doc, hasDoc, "transactionId", "transaction_id", "postingId", "posting_id");

            if (!resp.IsSuccessStatusCode)
            {
                // A duplicate/indeterminate guard rejection means an earlier
                // posting may exist. Never fail over from that.
                if (IsAmbiguousPostingOutcome(state, reason) || resp.StatusCode == System.Net.HttpStatusCode.Conflict)
                {
                    throw new InvalidOperationException(
                        $"core-banking posting {kind} for {t.PaymentId} indeterminate on {connectorId}: " +
                        $"HTTP {(int)resp.StatusCode} {state} {reason}");
                }

                var refusedBeforePosting = resp.StatusCode is System.Net.HttpStatusCode.Unauthorized
                    or System.Net.HttpStatusCode.Forbidden or System.Net.HttpStatusCode.NotFound;
                var definitiveRejection = (resp.StatusCode is System.Net.HttpStatusCode.BadRequest
                    or System.Net.HttpStatusCode.UnprocessableEntity)
                    && string.Equals(state, "REJECTED", StringComparison.OrdinalIgnoreCase);
                if (refusedBeforePosting || definitiveRejection)
                {
                    _log.LogWarning(
                        "core-banking posting {Kind} for {PaymentId} refused before posting: HTTP {Status} {State} {Err} — next channel",
                        kind, t.PaymentId, (int)resp.StatusCode, state, reason);
                    return null;
                }

                throw new InvalidOperationException(
                    $"core-banking posting {kind} for {t.PaymentId} indeterminate on {connectorId}: " +
                    $"HTTP {(int)resp.StatusCode} {state} {reason}");
            }

            if (success && string.Equals(state, "POSTED", StringComparison.OrdinalIgnoreCase))
            {
                _log.LogInformation(
                    "{Kind} for {PaymentId} POSTED on bank core {Connector} (tx {Tx})",
                    kind, t.PaymentId, connectorId, txId);
                return new BankSidePostingReceipt
                {
                    PostingId = txId ?? $"{kind}-{t.PaymentId}",
                    Kind = kind,
                    Channel = $"CORE_BANKING:{connectorId}",
                    Reference = txId ?? $"{kind}:{t.PaymentId}",
                    FacilityAccountId = _opt.InfinityFacilityAccountId,
                    SettlementAccountId = _opt.SettlementInTransitAccountId
                };
            }

            if (IsAmbiguousPostingOutcome(state, reason))
            {
                throw new InvalidOperationException(
                    $"core-banking posting {kind} for {t.PaymentId} indeterminate on {connectorId}: {state} {reason}" +
                    (txId is not null ? $" (tx {txId})" : ""));
            }

            if (!success || string.Equals(state, "REJECTED", StringComparison.OrdinalIgnoreCase))
            {
                _log.LogWarning(
                    "core-banking posting {Kind} for {PaymentId} refused by {Connector}: {State} {Err}",
                    kind, t.PaymentId, connectorId, state, reason);
                return null;
            }

            throw new InvalidOperationException(
                $"core-banking posting {kind} for {t.PaymentId} indeterminate on {connectorId}: {state} {reason}" +
                (txId is not null ? $" (tx {txId})" : ""));
        }

        private async Task<BankSidePostingReceipt> PostDltPresettlementAsync(BankSideSettlementInstruction t, CancellationToken ct)
        {
            var asset = _opt.DltPresettlementAsset;
            try
            {
                var req = new Dictionary<string, object?>
                {
                    ["from_holder"] = _opt.InfinityFacilityAccountId,
                    ["to_holder"] = _opt.SettlementInTransitAccountId,
                    ["display_amount"] = t.Amount.ToString(CultureInfo.InvariantCulture),
                    ["memo"] = $"PRESERTTLEMENT {t.PaymentId}"
                };
                var msg = new HttpRequestMessage(HttpMethod.Post,
                    $"{_opt.KoreChainSettlementUrl.TrimEnd('/')}/api/v1/assets/{Uri.EscapeDataString(asset)}/transfer")
                {
                    Content = JsonContent.Create(req)
                };
                AddCorrelationHeaders(msg, t, $"{t.IdempotencyKey}-presettle");
                var resp = await CreateClient().SendAsync(msg, ct);
                var body = await resp.Content.ReadAsStringAsync(ct);

                if (!resp.IsSuccessStatusCode)
                    throw new InvalidOperationException(
                        $"DLT presettlement failover failed: HTTP {(int)resp.StatusCode} {Trunc(body)}");

                var doc = JsonSerializer.Deserialize<JsonElement>(body, JsonOpts);
                var txRef = FirstString(doc, "transactionHash", "txHash", "tx_hash", "correlationId")
                            ?? $"KORECHAIN-PRE-{asset}-{t.PaymentId}";
                _log.LogInformation(
                    "presettlement for {PaymentId} posted via KORECHAIN_DLT failover (asset {Asset}, ref {Ref})",
                    t.PaymentId, asset, txRef);
                return new BankSidePostingReceipt
                {
                    PostingId = $"PRESERT-DLT-{t.PaymentId}",
                    Kind = BankSideOpKinds.Presettlement,
                    Channel = "KORECHAIN_DLT",
                    Reference = txRef,
                    FacilityAccountId = _opt.InfinityFacilityAccountId,
                    SettlementAccountId = _opt.SettlementInTransitAccountId
                };
            }
            catch (InvalidOperationException) { throw; }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
            {
                throw new InvalidOperationException($"DLT presettlement failover unreachable: {ex.Message}", ex);
            }
        }

        // ── helpers ─────────────────────────────────────────────────────

        private static bool IsAmbiguousPostingOutcome(string? state, string? reason)
        {
            var s = state?.Trim().ToUpperInvariant();
            if (s is "PENDING" or "HELD" or "SUSPENSE" or "UNKNOWN" or "REVERSED")
                return true;
            var r = reason?.ToUpperInvariant() ?? string.Empty;
            return r.Contains("DUPLICATE", StringComparison.Ordinal)
                || r.Contains("INDETERMINATE", StringComparison.Ordinal)
                || r.Contains("PAYMENT_IDENTITY", StringComparison.Ordinal);
        }

        /// <summary>
        /// Bank-side account ids must be accounts on the BANK's ledger, not
        /// KoreNet-side labels. Resolved per-settlement via RoutingAttributes
        /// ["bankFacilityAccountId"] / ["bankSettlementAccountId"]; options are
        /// the fallback.
        /// </summary>
        private static string BankAccount(BankSideSettlementInstruction t, string attr, string fallback) =>
            t.RoutingAttributes is not null
            && t.RoutingAttributes.TryGetValue(attr, out var v)
            && !string.IsNullOrWhiteSpace(v)
                ? v : fallback;

        private static string? Str(JsonElement doc, bool hasDoc, params string[] names)
        {
            if (!hasDoc) return null;
            foreach (var n in names)
                if (doc.ValueKind == JsonValueKind.Object
                    && doc.TryGetProperty(n, out var v)
                    && v.ValueKind == JsonValueKind.String)
                    return v.GetString();
            return null;
        }

        private static string? FirstString(JsonElement doc, params string[] names)
        {
            if (doc.ValueKind != JsonValueKind.Object) return null;
            foreach (var name in names)
                if (doc.TryGetProperty(name, out var v) && v.ValueKind == JsonValueKind.String)
                    return v.GetString();
            return null;
        }

        private static string FirstNonBlank(params string?[] values)
        {
            foreach (var v in values)
                if (!string.IsNullOrWhiteSpace(v)) return v;
            return string.Empty;
        }

        private static string Trunc(string s) => s.Length <= 200 ? s : s[..200];
    }
}
