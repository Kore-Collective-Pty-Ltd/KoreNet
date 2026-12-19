using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace AtomicSettlement.Module.Services;

/// <summary>
/// Bank-side presettlement options — bound from "BankSide:Settlement".
/// Same contract as Stp.Module FleetOptions / KoreNet.API
/// BankSideSettlementOptions: empty URLs mean the channel is unoperable and
/// the poster degrades honestly (core → GL → DLT), never fabricates a posting.
/// </summary>
public sealed class BankSidePresettlementOptions
{
    /// <summary>Core-banking connectors module base URL (bank's real core ledger).</summary>
    public string CoreBankingConnectorsUrl { get; set; } = "";

    /// <summary>Default core-banking connector id; per-settlement override via metadata.</summary>
    public string BankSideConnectorId { get; set; } = "";

    /// <summary>Generic bank-side GL/account posting seam (secondary channel).</summary>
    public string BankSideGlEndpoint { get; set; } = "";

    /// <summary>KoreChain settlement service base URL (DLT presettlement failover).</summary>
    public string KoreChainSettlementUrl { get; set; } = "";

    /// <summary>Infinity/nostro facility account the presettlement is drawn from.</summary>
    public string InfinityFacilityAccountId { get; set; } = "infinity-nostro-facility";

    /// <summary>Settlement-in-transit account the presettlement credits.</summary>
    public string SettlementInTransitAccountId { get; set; } = "settlement-in-transit";

    /// <summary>KoreChain asset used for the DLT presettlement failover leg.</summary>
    public string DltPresettlementAsset { get; set; } = "KORE";

    /// <summary>Authorized-by identity recorded on bank-core posting instructions.</summary>
    public string AuthorizedBy { get; set; } = "atomic-settlement-module";

    public int HttpTimeoutSeconds { get; set; } = 30;
}

/// <summary>Receipt for a bank-side presettlement posting.</summary>
public sealed record BankSidePresettlementReceipt(
    string PostingId,
    string Kind,
    string Channel,
    string Reference,
    string? FacilityAccountId,
    string? SettlementAccountId);

/// <summary>
/// Bank-side presettlement for atomic settlements — the same contract the STP
/// fleet bindings and the KoreNet.API bank-side service implement:
///
///   EVERY settlement is presettled from the infinity facility onto the
///   bank's own ledger BEFORE the on-chain leg initiates, in channel order:
///     1. CORE_BANKING → CoreBanking.Connectors posting/execute (the bank's
///        real core — Temenos/Finacle/Flexcube/…) via
///        CoreBankingConnectorsUrl + BankSideConnectorId, LICK-signed.
///     2. BANK_GL      → configured generic bank-side GL endpoint.
///     3. KORECHAIN_DLT→ DLT failover when both bank seams are unoperable.
///
/// Honesty rules (identical to the other surfaces):
///   - a posting is only claimed with upstream evidence;
///   - transport ambiguity never fabricates an outcome — indeterminate
///     outcomes throw and NEVER fail over (failover can double-post);
///   - only definitive pre-posting refusals fall through to the next channel;
///   - DLT presettlements are NEVER auto-reversed (a chain reversal is a
///     treasury operation, not a silent chain transaction).
/// </summary>
public sealed class BankSidePresettlementService
{
    public const string PresettlementKind = "PRESERTTLEMENT";
    public const string PresettlementReleaseKind = "PRESERTTLEMENT_RELEASE";

    private readonly IHttpClientFactory _httpFactory;
    private readonly BankSidePresettlementOptions _opt;
    private readonly ILogger<BankSidePresettlementService> _log;
    private readonly byte[]? _lickKey;

    private static readonly JsonSerializerOptions JsonOpts = new()
    {
        PropertyNameCaseInsensitive = true,
        DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull
    };

    public BankSidePresettlementService(
        IHttpClientFactory httpFactory,
        IConfiguration configuration,
        ILogger<BankSidePresettlementService> log)
    {
        _httpFactory = httpFactory;
        _log = log;
        _opt = new BankSidePresettlementOptions();
        configuration.GetSection("BankSide:Settlement").Bind(_opt);

        // LICK key resolution identical to Stp.Module FleetHttp /
        // KoreNet.API BankSideSettlementService: base64-first, UTF-8 fallback.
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
            catch { _lickKey = System.Text.Encoding.UTF8.GetBytes(secret); }
        }
    }

    private HttpClient CreateClient() =>
        _httpFactory.CreateClient("BankSidePresettlement");

    /// <summary>
    /// Presettle a settlement: facility → settlement-in-transit on the bank's
    /// own ledger. Throws on indeterminate outcomes — callers must NOT proceed
    /// with the settlement leg on a throw.
    /// </summary>
    public async Task<BankSidePresettlementReceipt> PresettleAsync(
        string paymentId, string correlationId, string idempotencyKey,
        decimal amount, string currency, string? uetr,
        string? connectorIdOverride, CancellationToken ct = default)
    {
        var facilityAccount = _opt.InfinityFacilityAccountId;
        var transitAccount = _opt.SettlementInTransitAccountId;

        // 1: the bank's own core ledger — the primary channel.
        var core = await TryCoreBankingPostAsync(
            paymentId, correlationId, idempotencyKey, amount, currency, uetr,
            connectorIdOverride, PresettlementKind,
            facilityAccount, transitAccount, null, ct);
        if (core is not null) return core;

        // 2: configured bank-side GL/account posting seam.
        if (!string.IsNullOrWhiteSpace(_opt.BankSideGlEndpoint))
        {
            var gl = await TryBankGlPostAsync(
                paymentId, correlationId, idempotencyKey, amount, currency,
                PresettlementKind, facilityAccount, transitAccount, null, ct);
            if (gl is not null) return gl;
        }
        else
        {
            _log.LogWarning(
                "BankSideGlEndpoint not configured — presettlement for {PaymentId} goes straight to DLT failover",
                paymentId);
        }

        // 3: DLT failover — owner-directed failover for the presettlement.
        return await PostDltPresettlementAsync(
            paymentId, correlationId, idempotencyKey, amount, uetr, ct);
    }

    /// <summary>
    /// Release the presettlement — reverse transit→facility on the bank ledger
    /// / GL seam. Best-effort; KORECHAIN_DLT presettlements are NEVER
    /// auto-reversed.
    /// </summary>
    public async Task ReleasePresettlementAsync(
        string paymentId, string correlationId, string idempotencyKey,
        decimal amount, string currency,
        string? connectorIdOverride, CancellationToken ct = default)
    {
        try
        {
            await TryCoreBankingPostAsync(
                paymentId, correlationId, idempotencyKey, amount, currency, null,
                connectorIdOverride, PresettlementReleaseKind,
                _opt.SettlementInTransitAccountId, _opt.InfinityFacilityAccountId, null, ct);
        }
        catch (Exception ex)
        {
            _log.LogWarning(ex, "core-banking presettlement release failed for {PaymentId}", paymentId);
        }
        if (!string.IsNullOrWhiteSpace(_opt.BankSideGlEndpoint))
        {
            try
            {
                await TryBankGlPostAsync(
                    paymentId, correlationId, idempotencyKey, amount, currency,
                    PresettlementReleaseKind, _opt.SettlementInTransitAccountId,
                    _opt.InfinityFacilityAccountId, null, ct);
            }
            catch (Exception ex)
            {
                _log.LogWarning(ex, "presettlement release posting unreachable for {PaymentId}", paymentId);
            }
        }
    }

    // ── core-banking channel ────────────────────────────────────────────

    private async Task<BankSidePresettlementReceipt?> TryCoreBankingPostAsync(
        string paymentId, string correlationId, string idempotencyKey,
        decimal amount, string currency, string? uetr,
        string? connectorIdOverride, string kind,
        string accountId, string? counterpartyAccount,
        string? counterpartyName, CancellationToken ct)
    {
        var connectorId = !string.IsNullOrWhiteSpace(connectorIdOverride)
            ? connectorIdOverride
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
        var paymentIdentity = $"{paymentId}:{operation}";
        var executionId = $"{idempotencyKey}-{operation}";
        var reference = $"{kind}:{paymentId}";
        var remittanceInfo = $"{kind} {paymentId} corr {correlationId}";
        var authorizedBy = _opt.AuthorizedBy;
        var valueDate = DateTime.UtcNow;

        var lickTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var lickPayload = string.Join('|',
            accountId ?? string.Empty,
            amount.ToString(System.Globalization.CultureInfo.InvariantCulture),
            currency ?? string.Empty,
            postingType,
            valueDate.ToString("O", System.Globalization.CultureInfo.InvariantCulture),
            reference,
            authorizedBy,
            counterpartyAccount ?? string.Empty,
            counterpartyName ?? string.Empty,
            remittanceInfo,
            executionId,
            uetr ?? string.Empty);
        var lickSignature = SignLickPayload(lickPayload, lickTimestamp);
        if (lickSignature is null)
        {
            _log.LogWarning(
                "core-banking posting {Kind} for {PaymentId} cannot be signed — connector channel unoperable",
                kind, paymentId);
            return null;
        }

        var payload = new Dictionary<string, object?>
        {
            ["accountId"] = accountId,
            ["amount"] = amount,
            ["currency"] = currency,
            ["postingType"] = postingType,
            ["valueDate"] = valueDate,
            ["reference"] = reference,
            ["counterpartyAccount"] = counterpartyAccount,
            ["counterpartyName"] = counterpartyName,
            ["remittanceInfo"] = remittanceInfo,
            ["bookingInstructionId"] = executionId,
            ["uetr"] = uetr,
            ["authorizedBy"] = authorizedBy,
            ["paymentId"] = paymentIdentity,
            ["executionId"] = executionId,
            ["lickSignature"] = lickSignature,
            ["lickTimestamp"] = lickTimestamp
        };

        HttpResponseMessage? resp = null;
        foreach (var url in urls)
        {
            resp = await PostSignedAsync(url, payload, correlationId, idempotencyKey, executionId, ct);
            if (resp.StatusCode == System.Net.HttpStatusCode.NotFound
                && !ReferenceEquals(url, urls[^1]))
            {
                _log.LogInformation(
                    "connector {Connector} not in the registry — trying OB gateway path for {PaymentId}",
                    connectorId, paymentId);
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

        var success = hasDoc && doc.ValueKind == JsonValueKind.Object
            && doc.TryGetProperty("success", out var s) && s.ValueKind == JsonValueKind.True;
        var state = Str(doc, hasDoc, "postingState", "posting_state", "state") ?? "UNKNOWN";
        var reason = Str(doc, hasDoc, "rejectReason", "errorCode", "errorMessage", "error");
        var txId = Str(doc, hasDoc, "transactionId", "transaction_id", "postingId", "posting_id");

        if (!resp.IsSuccessStatusCode)
        {
            if (IsAmbiguousPostingOutcome(state, reason) || resp.StatusCode == System.Net.HttpStatusCode.Conflict)
            {
                throw new InvalidOperationException(
                    $"core-banking posting {kind} for {paymentId} indeterminate on {connectorId}: " +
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
                    kind, paymentId, (int)resp.StatusCode, state, reason);
                return null;
            }

            throw new InvalidOperationException(
                $"core-banking posting {kind} for {paymentId} indeterminate on {connectorId}: " +
                $"HTTP {(int)resp.StatusCode} {state} {reason}");
        }

        if (success && string.Equals(state, "POSTED", StringComparison.OrdinalIgnoreCase))
        {
            _log.LogInformation(
                "{Kind} for {PaymentId} POSTED on bank core {Connector} (tx {Tx})",
                kind, paymentId, connectorId, txId);
            return new BankSidePresettlementReceipt(
                txId ?? $"{kind}-{paymentId}", kind, $"CORE_BANKING:{connectorId}",
                txId ?? $"{kind}:{paymentId}", _opt.InfinityFacilityAccountId, _opt.SettlementInTransitAccountId);
        }

        if (IsAmbiguousPostingOutcome(state, reason))
        {
            throw new InvalidOperationException(
                $"core-banking posting {kind} for {paymentId} indeterminate on {connectorId}: {state} {reason}" +
                (txId is not null ? $" (tx {txId})" : ""));
        }

        if (!success || string.Equals(state, "REJECTED", StringComparison.OrdinalIgnoreCase))
        {
            _log.LogWarning(
                "core-banking posting {Kind} for {PaymentId} refused by {Connector}: {State} {Err}",
                kind, paymentId, connectorId, state, reason);
            return null;
        }

        throw new InvalidOperationException(
            $"core-banking posting {kind} for {paymentId} indeterminate on {connectorId}: {state} {reason}" +
            (txId is not null ? $" (tx {txId})" : ""));
    }

    // ── generic bank-side GL seam ───────────────────────────────────────

    private async Task<BankSidePresettlementReceipt?> TryBankGlPostAsync(
        string paymentId, string correlationId, string idempotencyKey,
        decimal amount, string currency, string kind,
        string facilityAccountId, string settlementAccountId,
        string? beneficiaryAccount, CancellationToken ct)
    {
        try
        {
            var resp = await PostSignedAsync(_opt.BankSideGlEndpoint!, new Dictionary<string, object?>
            {
                ["kind"] = kind,
                ["paymentId"] = paymentId,
                ["correlationId"] = correlationId,
                ["idempotencyKey"] = $"{idempotencyKey}-{kind.ToLowerInvariant()}",
                ["amount"] = amount,
                ["currency"] = currency,
                ["facilityAccountId"] = facilityAccountId,
                ["settlementAccountId"] = settlementAccountId,
                ["beneficiaryAccount"] = beneficiaryAccount
            }, correlationId, idempotencyKey, $"{idempotencyKey}-{kind.ToLowerInvariant()}", ct);

            var body = await resp.Content.ReadAsStringAsync(ct);
            JsonElement doc = default;
            var hasDoc = false;
            try
            {
                doc = JsonSerializer.Deserialize<JsonElement>(body, JsonOpts);
                hasDoc = true;
            }
            catch (JsonException) { }

            var success = hasDoc && doc.ValueKind == JsonValueKind.Object
                && doc.TryGetProperty("success", out var sv) && sv.ValueKind == JsonValueKind.True;
            var successFalse = hasDoc && doc.ValueKind == JsonValueKind.Object
                && doc.TryGetProperty("success", out var sf) && sf.ValueKind == JsonValueKind.False;
            var state = Str(doc, hasDoc, "postingState", "posting_state", "state");
            var reason = Str(doc, hasDoc, "rejectReason", "errorCode", "errorMessage", "error");
            var postingId = Str(doc, hasDoc, "postingId", "posting_id", "id", "transactionId", "transaction_id");
            var reference = Str(doc, hasDoc, "entryId", "entry_id", "reference", "postingId", "posting_id", "transactionId", "transaction_id");

            if (IsAmbiguousPostingOutcome(state, reason) || resp.StatusCode == System.Net.HttpStatusCode.Conflict)
            {
                throw new InvalidOperationException(
                    $"bank-side GL {kind.ToLowerInvariant()} for {paymentId} indeterminate: HTTP {(int)resp.StatusCode} {state} {reason}");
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
                        $"bank-side GL {kind.ToLowerInvariant()} for {paymentId} indeterminate: HTTP {(int)resp.StatusCode} {state} {reason}");
                }
                _log.LogWarning(
                    "bank-side GL {Kind} definitively refused before posting for {PaymentId}: HTTP {Status} {State} {Err} — next channel",
                    kind, paymentId, (int)resp.StatusCode, state, reason);
                return null;
            }

            if (!hasDoc)
            {
                throw new InvalidOperationException(
                    $"bank-side GL {kind.ToLowerInvariant()} for {paymentId} returned a non-JSON response — posting state unproven");
            }

            var rejected = successFalse || string.Equals(state, "REJECTED", StringComparison.OrdinalIgnoreCase);
            if (rejected)
            {
                if (postingId is not null || reference is not null)
                {
                    throw new InvalidOperationException(
                        $"bank-side GL {kind.ToLowerInvariant()} for {paymentId} contradictory: rejected with posting evidence {postingId ?? reference}");
                }
                _log.LogWarning(
                    "bank-side GL {Kind} definitively rejected for {PaymentId}: {State} {Err} — next channel",
                    kind, paymentId, state, reason);
                return null;
            }

            var unrecognizedState = !string.IsNullOrWhiteSpace(state)
                && !string.Equals(state, "POSTED", StringComparison.OrdinalIgnoreCase);
            var posted = success
                || string.Equals(state, "POSTED", StringComparison.OrdinalIgnoreCase)
                || postingId is not null || reference is not null;
            if (unrecognizedState || !posted)
            {
                throw new InvalidOperationException(
                    $"bank-side GL {kind.ToLowerInvariant()} for {paymentId} unproven: state {state ?? "absent"}, success {(success ? "true" : "false")}");
            }
            if (postingId is null && reference is null)
            {
                throw new InvalidOperationException(
                    $"bank-side GL {kind.ToLowerInvariant()} for {paymentId} claimed success without a posting reference");
            }

            return new BankSidePresettlementReceipt(
                postingId ?? reference!, kind, "BANK_GL",
                reference ?? postingId!, facilityAccountId, settlementAccountId);
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
        {
            throw new InvalidOperationException(
                $"bank-side GL {kind.ToLowerInvariant()} for {paymentId} indeterminate — not failing over", ex);
        }
    }

    // ── DLT failover ────────────────────────────────────────────────────

    private async Task<BankSidePresettlementReceipt> PostDltPresettlementAsync(
        string paymentId, string correlationId, string idempotencyKey,
        decimal amount, string? uetr, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(_opt.KoreChainSettlementUrl))
        {
            throw new InvalidOperationException(
                $"presettlement for {paymentId} cannot be proven: no bank-side channel operable and no KoreChainSettlementUrl configured for DLT failover");
        }

        var asset = _opt.DltPresettlementAsset;
        try
        {
            var req = new Dictionary<string, object?>
            {
                ["from_holder"] = _opt.InfinityFacilityAccountId,
                ["to_holder"] = _opt.SettlementInTransitAccountId,
                ["display_amount"] = amount.ToString(System.Globalization.CultureInfo.InvariantCulture),
                ["memo"] = $"PRESERTTLEMENT {paymentId}"
            };
            var msg = new HttpRequestMessage(HttpMethod.Post,
                $"{_opt.KoreChainSettlementUrl.TrimEnd('/')}/api/v1/assets/{Uri.EscapeDataString(asset)}/transfer")
            {
                Content = JsonContent.Create(req)
            };
            msg.Headers.TryAddWithoutValidation("x-correlation-id", correlationId);
            msg.Headers.TryAddWithoutValidation("x-idempotency-key", $"{idempotencyKey}-presettle");
            var resp = await CreateClient().SendAsync(msg, ct);
            var body = await resp.Content.ReadAsStringAsync(ct);

            if (!resp.IsSuccessStatusCode)
                throw new InvalidOperationException(
                    $"DLT presettlement failover failed: HTTP {(int)resp.StatusCode} {Trunc(body)}");

            var doc = JsonSerializer.Deserialize<JsonElement>(body, JsonOpts);
            var txRef = FirstString(doc, "transactionHash", "txHash", "tx_hash", "correlationId")
                        ?? $"KORECHAIN-PRE-{asset}-{paymentId}";
            _log.LogInformation(
                "presettlement for {PaymentId} posted via KORECHAIN_DLT failover (asset {Asset}, ref {Ref})",
                paymentId, asset, txRef);
            return new BankSidePresettlementReceipt(
                $"PRESERT-DLT-{paymentId}", PresettlementKind, "KORECHAIN_DLT", txRef,
                _opt.InfinityFacilityAccountId, _opt.SettlementInTransitAccountId);
        }
        catch (InvalidOperationException) { throw; }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
        {
            throw new InvalidOperationException($"DLT presettlement failover unreachable: {ex.Message}", ex);
        }
    }

    // ── LICK signing (identical contract to FleetHttp) ──────────────────

    private string? SignLickPayload(string payload, long ts)
    {
        if (_lickKey is null) return null;
        var canonical = CanonicalizeLickPayload(payload);
        using var hmac = new System.Security.Cryptography.HMACSHA256(_lickKey);
        var sig = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes($"{canonical}\n{ts}"));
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
        if (_lickKey is null) return;
        var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var canonical = body.Trim();
        using var hmac = new System.Security.Cryptography.HMACSHA256(_lickKey);
        var sig = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes($"{canonical}\n{ts}"));
        req.Headers.TryAddWithoutValidation("x-lick-ts", ts.ToString());
        req.Headers.TryAddWithoutValidation("x-lick-sig", Convert.ToHexString(sig).ToLowerInvariant());
    }

    private async Task<HttpResponseMessage> PostSignedAsync(
        string url, object payload, string correlationId, string idempotencyKey,
        string? executionId, CancellationToken ct)
    {
        var body = JsonSerializer.Serialize(payload, JsonOpts);
        var req = new HttpRequestMessage(HttpMethod.Post, url)
        {
            Content = new StringContent(body, System.Text.Encoding.UTF8, "application/json")
        };
        ApplyLickSignature(req, body);
        req.Headers.TryAddWithoutValidation("x-correlation-id", correlationId);
        req.Headers.TryAddWithoutValidation("x-idempotency-key", executionId ?? idempotencyKey);
        return await CreateClient().SendAsync(req, ct);
    }

    // ── helpers ─────────────────────────────────────────────────────────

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

    private static string? Str(JsonElement doc, bool hasDoc, params string[] names)
    {
        if (!hasDoc || doc.ValueKind != JsonValueKind.Object) return null;
        foreach (var n in names)
            if (doc.TryGetProperty(n, out var v) && v.ValueKind == JsonValueKind.String)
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

    private static string Trunc(string s) => s.Length <= 200 ? s : s[..200];
}
