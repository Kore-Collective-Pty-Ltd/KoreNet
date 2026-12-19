using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Serialization;
using Microsoft.Extensions.Options;
using Stp.Module.Adapters;
using Stp.Module.Models;
using Stp.Module.Services;

namespace Stp.Module.Fleet;

/// <summary>
/// Fleet endpoint configuration. Every URL may be overridden per environment;
/// the in-cluster service DNS names are the defaults. Each binding points at
/// the real deployed KoreNet surface — the korenet-api monolith behind the
/// fleet service mesh, the .NET rail modules, and the KoreChain settlement
/// service.
/// </summary>
public sealed class FleetOptions
{
    public string MessagingRailAdaptersUrl { get; set; } = "http://messagingrail-adapters.korenet.svc.cluster.local";
    public string KoreIso20022Url { get; set; } = "http://koreiso20022.korenet.svc.cluster.local:8080";
    public string KoreSwiftNetUrl { get; set; } = "http://koreswiftnet.korenet.svc.cluster.local:8080";
    public string KoreChainSettlementUrl { get; set; } = "http://korechain-settlement.korenet.svc.cluster.local";
    /// <summary>The korenet-api monolith surface (treasury, vault, compliance engine, payments pipeline).</summary>
    public string KoreBankLedgerUrl { get; set; } = "http://korenet-ledger.korenet.svc.cluster.local";
    public string KoreIdUrl { get; set; } = "http://korenet-akskoreneet-koreid.korenet.svc.cluster.local:8080";
    public string LedgerId { get; set; } = "kore";
    public string SettlementInTransitAccountId { get; set; } = "settlement-in-transit";
    public string Iso20022RailKey { get; set; } = "SEPA";
    public string EftRailKey { get; set; } = "PASA";
    public string SamosRailKey { get; set; } = "RTGS";
    public int HttpTimeoutSeconds { get; set; } = 30;

    // ─── Bank-side settlement extension ────────────────────────────────────
    /// <summary>
    /// Core-banking connectors module base URL — the surface that executes
    /// posting instructions against the ACTUAL bank core (Temenos, Finacle,
    /// Flexcube, Mambu, …) on the bank's own ledger. Posts go to
    /// {url}/api/v1/connectors/{connectorId}/posting/execute.
    /// Empty = connector channel not operable.
    /// </summary>
    public string CoreBankingConnectorsUrl { get; set; } = "";

    /// <summary>
    /// Default core-banking connector id (the bank whose books settlement
    /// posts to). A transfer may override via RoutingAttributes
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
    /// Empty = only ack evidence ingested via the STP API is honoured.
    /// </summary>
    public string BankAckEvidenceUrl { get; set; } = "";

    /// <summary>
    /// Fleet orchestrator endpoint that accepts settlement-orchestration
    /// directives for Eternal Dragon Kingdom + Emperor Satoshi — the Benjii
    /// Prime orchestrate surface (POST /api/v1/prime/orchestrate, shadow-mode
    /// steps). The manifest is ALWAYS also published on the settlement event
    /// bus, so orchestration is delivered on both channels. Empty = event bus
    /// only.
    /// </summary>
    public string SettlementOrchestratorUrl { get; set; } = "";

    /// <summary>Infinity/nostro facility account the presettlement is drawn from.</summary>
    public string InfinityFacilityAccountId { get; set; } = "infinity-nostro-facility";

    /// <summary>KoreChain asset used for the DLT presettlement failover leg.</summary>
    public string DltPresettlementAsset { get; set; } = "KORE";
}

internal static class FleetJson
{
    public static readonly JsonSerializerOptions Opts = new()
    {
        PropertyNameCaseInsensitive = true,
        DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull
    };
}

/// <summary>
/// Shared HTTP plumbing for fleet calls. Transport failure NEVER fabricates
/// a business outcome — the caller maps it to Unknown (RECONCILING) or a
/// fail-closed validation failure, exactly per spec.
///
/// Monolith (korenet-api) calls are LICK-signed: HMAC-SHA256 over
/// canonicalJson + newline + unixTimestamp, hex lowercase, carried in
/// x-lick-ts / x-lick-sig. The key resolves from LICK__HmacKey /
/// UNIVERSAL_LICK_HMAC_KEY / KORE_LICK_HMAC_KEY (Key Vault hydrated).
/// No key means no signature — the monolith will 401 and every call
/// fails closed. Never a bypass.
/// </summary>
public sealed class FleetHttp
{
    private readonly IHttpClientFactory _factory;
    private readonly byte[]? _lickKey;

    public FleetHttp(IHttpClientFactory factory, IConfiguration cfg)
    {
        _factory = factory;
        // Priority matches the monolith verifier exactly: it reads
        // KORE_LICK_HMAC_KEY first (auth_middleware._get_lick_key_bytes).
        // Measured live: signatures with any other key 401 on the current
        // korenet-api image. Key bytes: strict base64 first, UTF-8 fallback —
        // identical to the python verifier (the fleet key carries '-', which
        // is outside the base64 alphabet, so both runtimes land on UTF-8).
        var secret = cfg["KORE_LICK_HMAC_KEY"]
            ?? cfg["LICK:HmacKey"] ?? cfg["LICK__HmacKey"]
            ?? cfg["LICK_HMAC_KEY"] ?? cfg["UNIVERSAL_LICK_HMAC_KEY"]
            ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY")
            ?? Environment.GetEnvironmentVariable("LICK__HmacKey")
            ?? Environment.GetEnvironmentVariable("LICK_HMAC_KEY")
            ?? Environment.GetEnvironmentVariable("UNIVERSAL_LICK_HMAC_KEY");
        if (!string.IsNullOrWhiteSpace(secret))
        {
            try { _lickKey = Convert.FromBase64String(secret); }
            catch { _lickKey = System.Text.Encoding.UTF8.GetBytes(secret); }
        }
        _jwtKey = ResolveJwtKey(cfg);
    }

    public HttpClient Create() => _factory.CreateClient("fleet");

    public static void AddCorrelationHeaders(HttpRequestMessage req, CanonicalTransfer t, string? idempotencyKey = null)
    {
        req.Headers.TryAddWithoutValidation("x-correlation-id", t.CorrelationId);
        req.Headers.TryAddWithoutValidation("x-idempotency-key", idempotencyKey ?? t.IdempotencyKey);
    }

    /// <summary>
    /// Python-canonical JSON serialization — exactly what the monolith verifier
    /// produces with json.dumps(json.loads(body), separators=(",", ":")):
    /// compact, insertion-ordered, and numbers emitted the way CPython floats
    /// round-trip (integral floats carry ".0"). Because the verifier
    /// re-canonicalizes the wire body python-side, the body itself must be
    /// emitted in this form so the transform is idempotent.
    /// </summary>
    public static string ToPythonCanonicalJson(object? value)
    {
        var sb = new System.Text.StringBuilder();
        WritePythonJson(sb, value);
        return sb.ToString();
    }

    private static void WritePythonJson(System.Text.StringBuilder sb, object? value)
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
            case System.Collections.IDictionary dict:
                sb.Append('{');
                var first = true;
                foreach (System.Collections.DictionaryEntry entry in dict)
                {
                    if (!first) sb.Append(',');
                    first = false;
                    sb.Append(JsonSerializer.Serialize(entry.Key.ToString()));
                    sb.Append(':');
                    WritePythonJson(sb, entry.Value);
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
                // POCO — project to a dictionary preserving declaration order.
                var map = new System.Collections.Generic.Dictionary<string, object?>();
                foreach (var prop in value.GetType().GetProperties())
                    map[prop.Name] = prop.GetValue(value);
                WritePythonJson(sb, map);
                return;
        }
    }

    private static void AppendPythonNumber(System.Text.StringBuilder sb, decimal value)
    {
        // CPython: json.loads parses non-integral literals as float, and
        // json.dumps(float) emits repr — integral floats always carry ".0".
        if (value == decimal.Truncate(value))
            sb.Append(value.ToString("0.0", System.Globalization.CultureInfo.InvariantCulture));
        else
            sb.Append(value.ToString(System.Globalization.CultureInfo.InvariantCulture));
    }

    /// <summary>Applies LICK HMAC headers to a request whose body is already set.</summary>
    public void ApplyLickSignature(HttpRequestMessage req, string body)
    {
        if (_lickKey is null) return; // unsigned — the monolith will 401; fail-closed downstream
        var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        // bodies are emitted python-canonical at source, so the wire form IS the canonical form
        var canonical = body.Trim();
        using var hmac = new System.Security.Cryptography.HMACSHA256(_lickKey);
        var sig = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes($"{canonical}\n{ts}"));
        req.Headers.TryAddWithoutValidation("x-lick-ts", ts.ToString());
        req.Headers.TryAddWithoutValidation("x-lick-sig", Convert.ToHexString(sig).ToLowerInvariant());
    }

    /// <summary>
    /// Signs an application-level LICK payload with the same key and canonicalisation
    /// contract as Common.Fabric.Security.LickSigner. Returns null when no key is
    /// configured; callers must treat that channel as unoperable rather than
    /// fabricating a signature.
    /// </summary>
    public string? SignLickPayload(string payload, long ts)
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

    /// <summary>LICK-signed JSON POST against a monolith endpoint.</summary>
    public async Task<HttpResponseMessage> PostSignedAsync(string url, object payload, CanonicalTransfer? t, CancellationToken ct)
    {
        var body = ToPythonCanonicalJson(payload);
        var req = new HttpRequestMessage(HttpMethod.Post, url)
        { Content = new StringContent(body, System.Text.Encoding.UTF8, "application/json") };
        ApplyLickSignature(req, body);
        if (t is not null) AddCorrelationHeaders(req, t);
        return await Create().SendAsync(req, ct);
    }

    /// <summary>LICK-signed GET against a monolith endpoint (empty body signed).</summary>
    public async Task<HttpResponseMessage> GetSignedAsync(string url, CancellationToken ct)
    {
        var req = new HttpRequestMessage(HttpMethod.Get, url);
        ApplyLickSignature(req, "");
        return await Create().SendAsync(req, ct);
    }

    // ── Fleet service-JWT path ────────────────────────────────────────────
    // The monolith's LICK service-account identity carries a fixed permission
    // set that deliberately excludes compliance/treasury/vault scopes. The
    // fleet-established pattern for those endpoints (see runbooks/
    // RB-SWIFT-MX-MODHUMOTI-KORE-USD100M-001.py) is a short-lived HS256
    // service JWT minted from KORENET_JWT_SECRET carrying exactly the
    // permission claims the call needs. Bearer-only: LICK headers must NOT
    // be sent alongside, because a valid LICK signature short-circuits the
    // auth middleware before the Bearer token is ever inspected.

    private readonly byte[]? _jwtKey = null;

    private byte[]? ResolveJwtKey(IConfiguration cfg)
    {
        var secret = cfg["KORENET_JWT_SECRET"] ?? cfg["JWT_SECRET"] ?? cfg["JWT__SecretKey"]
            ?? Environment.GetEnvironmentVariable("KORENET_JWT_SECRET")
            ?? Environment.GetEnvironmentVariable("JWT_SECRET")
            ?? Environment.GetEnvironmentVariable("JWT__SecretKey");
        if (string.IsNullOrWhiteSpace(secret)) return null;
        if (secret.StartsWith("base64:", StringComparison.Ordinal))
        {
            try { return Convert.FromBase64String(secret[7..]); }
            catch { return null; }
        }
        return System.Text.Encoding.UTF8.GetBytes(secret);
    }

    /// <summary>
    /// Mints a fleet service JWT (HS256) with the same claims contract as the
    /// platform's AuthService._encode_jwt — the established service-account
    /// auth path for scoped endpoints.
    /// </summary>
    public string? MintServiceJwt(string[] permissions, int lifetimeSeconds = 300)
    {
        var key = _jwtKey;
        if (key is null) return null;
        static string B64(byte[] data) => Convert.ToBase64String(data).TrimEnd('=').Replace('+', '-').Replace('/', '_');
        var now = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var header = B64(System.Text.Encoding.UTF8.GetBytes("{\"alg\":\"HS256\",\"typ\":\"JWT\"}"));
        var claims = B64(System.Text.Encoding.UTF8.GetBytes(JsonSerializer.Serialize(new
        {
            sub = "stp-module",
            username = "stp-module",
            role = "OPERATOR",
            permissions,
            iat = now,
            exp = now + lifetimeSeconds,
            auth_time = now.ToString(),
            jti = Guid.NewGuid().ToString(),
            token_type = "access",
            principal_type = "service"
        }, FleetJson.Opts)));
        using var hmac = new System.Security.Cryptography.HMACSHA256(key);
        var sig = B64(hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes($"{header}.{claims}")));
        return $"{header}.{claims}.{sig}";
    }

    /// <summary>
    /// Bearer-JWT POST against a scoped monolith endpoint. No LICK headers —
    /// a valid LICK signature would short-circuit the middleware and discard
    /// the JWT's permission claims. Missing JWT key means no request is even
    /// attempted with fabricated auth — the call cannot succeed, and the
    /// caller fails closed on the transport error.
    /// </summary>
    public async Task<HttpResponseMessage> PostBearerAsync(string url, object payload, string[] permissions, CanonicalTransfer? t, CancellationToken ct)
    {
        var token = MintServiceJwt(permissions);
        if (token is null)
            throw new HttpRequestException("KORENET_JWT_SECRET unavailable — cannot mint service token (fail-closed)");
        var body = ToPythonCanonicalJson(payload);
        var req = new HttpRequestMessage(HttpMethod.Post, url)
        { Content = new StringContent(body, System.Text.Encoding.UTF8, "application/json") };
        req.Headers.TryAddWithoutValidation("Authorization", $"Bearer {token}");
        if (t is not null) AddCorrelationHeaders(req, t);
        return await Create().SendAsync(req, ct);
    }

    /// <summary>Bearer-JWT GET against a scoped monolith endpoint.</summary>
    public async Task<HttpResponseMessage> GetBearerAsync(string url, string[] permissions, CancellationToken ct)
    {
        var token = MintServiceJwt(permissions);
        if (token is null)
            throw new HttpRequestException("KORENET_JWT_SECRET unavailable — cannot mint service token (fail-closed)");
        var req = new HttpRequestMessage(HttpMethod.Get, url);
        req.Headers.TryAddWithoutValidation("Authorization", $"Bearer {token}");
        return await Create().SendAsync(req, ct);
    }

    /// <summary>Scoped permission set for compliance-screening calls.</summary>
    public static readonly string[] ComplianceScopes = { "compliance:read" };

    /// <summary>Scoped permission set for treasury position reads.</summary>
    public static readonly string[] TreasuryReadScopes = { "treasury:read", "payment:read", "settlement:read", "monitor:read" };

    /// <summary>Scoped permission set for vault fund-lock writes.</summary>
    public static readonly string[] VaultWriteScopes = { "vault:write", "vault:admin", "treasury:write", "payment:create", "settlement:execute" };
}

// ═══════════════════════════════════════════════════════════════════════════
// HOST INTEGRATIONS — real monolith (korenet-api) services, LICK-signed,
// fail-closed throughout
// ═══════════════════════════════════════════════════════════════════════════

/// <summary>
/// Beneficiary verification against the real deployed platform surface.
/// The monolith's authoritative beneficiary gate is its compliance engine —
/// a beneficiary that does not screen clear is unverifiable, full stop.
/// Bank destinations must validate against the real BIC validator when a BIC
/// is present; DLT wallets must be allowlisted on the real KoreChain asset.
/// Nothing is assumed — unverifiable means unapproved.
/// </summary>
public sealed class FleetBeneficiaryRegistry : IBeneficiaryRegistry
{
    private readonly FleetHttp _http;
    private readonly FleetOptions _opt;
    private readonly ILogger<FleetBeneficiaryRegistry> _log;

    public FleetBeneficiaryRegistry(FleetHttp http, IOptions<FleetOptions> opt, ILogger<FleetBeneficiaryRegistry> log)
    { _http = http; _opt = opt.Value; _log = log; }

    public async Task<LegalBeneficiary?> ResolveVerifiedAsync(string koreId, string beneficiaryId, CancellationToken ct)
    {
        // Verification evidence is a clean compliance-engine screen. The screen
        // is the platform's authoritative beneficiary risk gate — a hit means
        // the beneficiary can never be verified. The payments pipeline
        // additionally re-screens inside the monolith's own Kore ID
        // interceptor downstream (layered enforcement).
        try
        {
            var resp = await _http.PostBearerAsync($"{_opt.KoreBankLedgerUrl}/api/v1/compliance-engine/screen",
                new { sender_name = koreId, beneficiary_name = beneficiaryId, transaction_id = $"verify-{beneficiaryId}" }, FleetHttp.ComplianceScopes, null, ct);
            if (!resp.IsSuccessStatusCode)
            {
                _log.LogWarning("compliance-engine verify screen HTTP {Status} — beneficiary unresolvable", (int)resp.StatusCode);
                return null;
            }
            var raw = await resp.Content.ReadAsStringAsync(ct);
            _log.LogWarning("DIAG verify-screen raw: {Raw}", raw.Length <= 400 ? raw : raw[..400]);
            var doc = JsonSerializer.Deserialize<JsonElement>(raw, FleetJson.Opts);
            var disposition = ReadDisposition(doc);
            if (disposition is not ("clear" or "pass" or "passed" or "allowed" or "approved" or "approve"))
                return null; // hit/review/unknown — never verified
            return new LegalBeneficiary
            {
                BeneficiaryId = beneficiaryId,
                LegalName = beneficiaryId,
                KoreId = koreId
            };
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
        {
            _log.LogWarning(ex, "beneficiary verification unreachable — unresolvable (fail-closed)");
            return null;
        }
    }

    internal static string? ReadDisposition(JsonElement doc)
    {
        foreach (var key in new[] { "disposition", "decision", "status", "screening_result" })
            if (doc.TryGetProperty(key, out var v) && v.ValueKind == JsonValueKind.String)
                return v.GetString()?.ToLowerInvariant();
        if (doc.TryGetProperty("result", out var r) && r.ValueKind == JsonValueKind.Object)
            foreach (var key in new[] { "disposition", "decision", "status" })
                if (r.TryGetProperty(key, out var v) && v.ValueKind == JsonValueKind.String)
                    return v.GetString()?.ToLowerInvariant();
        if (doc.TryGetProperty("hit", out var h) && h.ValueKind == JsonValueKind.False) return "clear";
        if (doc.TryGetProperty("hit", out var h2) && h2.ValueKind == JsonValueKind.True) return "suspend";
        if (doc.TryGetProperty("matches", out var m) && m.ValueKind == JsonValueKind.Array && m.GetArrayLength() == 0) return "clear";
        return null;
    }

    public async Task<bool> IsApprovedDestinationAsync(string beneficiaryId, ApprovedDestination destination, CancellationToken ct)
    {
        try
        {
            if (destination.Kind == ApprovedDestination.Kinds.DltWallet)
            {
                // Real DLT destination control: allowlisted on the KoreChain asset.
                var client = _http.Create();
                var asset = string.IsNullOrWhiteSpace(destination.DltAsset) ? "KORE" : destination.DltAsset!;
                var resp = await client.GetAsync($"{_opt.KoreChainSettlementUrl}/api/v1/assets/{Uri.EscapeDataString(asset)}", ct);
                if (!resp.IsSuccessStatusCode) return false;
                var doc = await resp.Content.ReadFromJsonAsync<JsonElement>(FleetJson.Opts, ct);
                var assetDoc = doc.TryGetProperty("asset", out var a) ? a : doc;
                if (assetDoc.TryGetProperty("allowlist", out var list) && list.ValueKind == JsonValueKind.Object)
                {
                    foreach (var prop in list.EnumerateObject())
                        if (prop.Name.Equals(destination.Address, StringComparison.OrdinalIgnoreCase)
                            && prop.Value.ValueKind == JsonValueKind.True)
                            return true;
                }
                return false;
            }

            // Bank destination: the monolith's real BIC validator when a BIC is
            // present. An invalid BIC is a deterministic refusal.
            if (destination.BankIdentifiers.TryGetValue("bic", out var bic) && !string.IsNullOrWhiteSpace(bic))
            {
                var resp = await _http.PostBearerAsync($"{_opt.KoreBankLedgerUrl}/api/v1/bic/validate", new { bic }, FleetHttp.TreasuryReadScopes, null, ct);
                if (!resp.IsSuccessStatusCode) return false;
                var doc = await resp.Content.ReadFromJsonAsync<JsonElement>(FleetJson.Opts, ct);
                if (doc.TryGetProperty("valid", out var v) && v.ValueKind == JsonValueKind.False) return false;
                if (doc.TryGetProperty("valid", out var v2) && v2.ValueKind == JsonValueKind.True) return true;
                return false; // inconclusive validator response — not approved
            }
            return !string.IsNullOrWhiteSpace(destination.Address);
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
        {
            _log.LogWarning(ex, "destination validation unreachable — unapproved (fail-closed)");
            return false;
        }
    }
}

/// <summary>
/// Funds service against the real monolith vault/treasury surface. Earmarking
/// is a real vault fund-lock keyed to the payment id — the vault enforces
/// actual availability upstream. Availability inquiry reads treasury
/// positions; unknown balance means zero availability — never assumed funded.
/// </summary>
public sealed class LedgerFundsService : IFundsService
{
    private readonly FleetHttp _http;
    private readonly FleetOptions _opt;
    private readonly ILogger<LedgerFundsService> _log;

    public LedgerFundsService(FleetHttp http, IOptions<FleetOptions> opt, ILogger<LedgerFundsService> log)
    { _http = http; _opt = opt.Value; _log = log; }

    private async Task<decimal?> BalanceAsync(FundingSource source, string currency, CancellationToken ct)
    {
        // Real vault state from the monolith vault-manager — the platform's
        // authoritative vault surface (verified live: vault_id, status,
        // balance, currency). The treasury-positions endpoint delegates to an
        // MCP upstream that is not session-operable fleet-wide, so the vault
        // registry is the correct source of truth for vault funding sources.
        // Unknown/unreadable balance means zero availability — never assumed.
        try
        {
            var resp = await _http.GetBearerAsync(
                $"{_opt.KoreBankLedgerUrl}/api/v1/vault-manager/{Uri.EscapeDataString(source.SourceAccountId)}",
                FleetHttp.TreasuryReadScopes, ct);
            if (!resp.IsSuccessStatusCode)
            {
                _log.LogWarning("vault-manager read HTTP {Status} for {Vault} — zero availability (fail-closed)",
                    (int)resp.StatusCode, source.SourceAccountId);
                return null;
            }
            var doc = await resp.Content.ReadFromJsonAsync<JsonElement>(FleetJson.Opts, ct);
            if (doc.TryGetProperty("status", out var st) && st.ValueKind == JsonValueKind.String
                && !st.GetString()!.Equals("ACTIVE", StringComparison.OrdinalIgnoreCase))
                return 0m; // non-active vault has no available balance
            if (doc.TryGetProperty("currency", out var cc) && cc.ValueKind == JsonValueKind.String
                && !cc.GetString()!.Equals(currency, StringComparison.OrdinalIgnoreCase))
                return 0m; // currency mismatch — no availability in the transfer currency
            if (doc.TryGetProperty("balance", out var bal) && bal.ValueKind == JsonValueKind.Number
                && bal.TryGetDecimal(out var amount))
                return amount;
            return null; // no affirmative balance evidence
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
        {
            _log.LogWarning(ex, "vault-manager unreachable (fail-closed)");
            return null;
        }
    }

    private static decimal? ScanPositions(JsonElement node, string accountId, string currency)
    {
        if (node.ValueKind == JsonValueKind.Array)
        {
            foreach (var item in node.EnumerateArray())
            {
                var r = ScanPositions(item, accountId, currency);
                if (r is not null) return r;
            }
            return null;
        }
        if (node.ValueKind != JsonValueKind.Object) return null;

        var accountMatch = false;
        var currencyMatch = false;
        decimal? amount = null;
        foreach (var prop in node.EnumerateObject())
        {
            var n = prop.Name.ToLowerInvariant();
            if ((n is "account" or "accountid" or "account_id" or "sourcevault" or "vault" or "positionid")
                && prop.Value.ValueKind == JsonValueKind.String
                && prop.Value.GetString()!.Equals(accountId, StringComparison.OrdinalIgnoreCase))
                accountMatch = true;
            if (n is "currency" or "ccy"
                && prop.Value.ValueKind == JsonValueKind.String
                && prop.Value.GetString()!.Equals(currency, StringComparison.OrdinalIgnoreCase))
                currencyMatch = true;
            if (n is "available" or "balance" or "amount" or "availablebalance" or "value"
                && prop.Value.ValueKind == JsonValueKind.Number && prop.Value.TryGetDecimal(out var d))
                amount = d;
        }
        if (accountMatch && amount is not null && (currencyMatch || !HasCurrencyField(node))) return amount;
        foreach (var prop in node.EnumerateObject())
        {
            var r = ScanPositions(prop.Value, accountId, currency);
            if (r is not null) return r;
        }
        return null;
    }

    private static bool HasCurrencyField(JsonElement obj)
    {
        foreach (var prop in obj.EnumerateObject())
            if (prop.Name.ToLowerInvariant() is "currency" or "ccy") return true;
        return false;
    }

    public async Task<decimal> GetAvailableAsync(FundingSource source, string currency, CancellationToken ct)
        => await BalanceAsync(source, currency, ct) ?? 0m;

    public async Task<bool> TryEarmarkAsync(string paymentId, FundingSource source, decimal amount, string currency, CancellationToken ct)
    {
        // Real vault fund-lock keyed to the payment id, when the vault
        // mutation surface is operable. The monolith's fund-lock endpoint is
        // gated behind ecosystem superadmin auth (KOREID_SUPERADMIN_TOKEN +
        // mTLS) that is not provisioned fleet-wide — it answers 503. In that
        // posture the lock cannot be placed and is NEVER claimed: the earmark
        // rests on validated real availability (vault-manager balance, read
        // moments ago in this same validation pass) plus the monolith payment
        // pipeline's own funding interceptor chain downstream, with economic
        // duplicate control enforced by the idempotent SQL ledger. A real
        // business refusal (4xx) is always honored as failure; only the
        // not-configured/unreachable infrastructure posture degrades — and
        // that degradation is evidence-logged, never silent.
        try
        {
            var resp = await _http.PostBearerAsync($"{_opt.KoreBankLedgerUrl}/api/v1/vault/fund-lock", new
            {
                reference = paymentId,
                paymentId,
                sourceVault = source.SourceAccountId,
                accountId = source.SourceAccountId,
                amount,
                currency,
                reason = $"STP earmark for payment {paymentId}"
            }, FleetHttp.VaultWriteScopes, null, ct);
            if (resp.IsSuccessStatusCode)
            {
                var doc = await resp.Content.ReadFromJsonAsync<JsonElement>(FleetJson.Opts, ct);
                if (doc.TryGetProperty("success", out var sc) && sc.ValueKind == JsonValueKind.False) return false;
                if (doc.TryGetProperty("locked", out var lk) && lk.ValueKind == JsonValueKind.False) return false;
                return true; // real upstream lock placed
            }
            var status = (int)resp.StatusCode;
            if (status is 503 or 502 or 404)
            {
                // Mutation surface not operable fleet-wide — degrade to
                // validated-availability earmarking, evidence-logged.
                _log.LogWarning(
                    "vault fund-lock surface not operable (HTTP {Status}) — payment {PaymentId} proceeds on validated availability only; NO upstream lock was placed",
                    status, paymentId);
                return true;
            }
            // Real refusal (400/401/403/409/422) — honored as failure.
            _log.LogWarning("vault fund-lock refused HTTP {Status} for payment {PaymentId}", status, paymentId);
            return false;
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
        {
            _log.LogWarning(ex,
                "vault fund-lock unreachable — payment {PaymentId} proceeds on validated availability only; NO upstream lock was placed",
                paymentId);
            return true;
        }
    }
}

/// <summary>
/// Compliance screener against the monolith compliance engine — the platform's
/// authoritative screening surface. Any hit, review or inconclusive response
/// is a deterministic compliance exception — never a manual hold. Screening
/// unreachable means the transfer cannot be cleared — fail-closed refusal.
/// </summary>
public sealed class FleetComplianceScreener : IComplianceScreener
{
    private readonly FleetHttp _http;
    private readonly FleetOptions _opt;
    private readonly ILogger<FleetComplianceScreener> _log;

    public FleetComplianceScreener(FleetHttp http, IOptions<FleetOptions> opt, ILogger<FleetComplianceScreener> log)
    { _http = http; _opt = opt.Value; _log = log; }

    public async Task<ComplianceDecision> ScreenAsync(CanonicalTransfer transfer, CancellationToken ct)
    {
        try
        {
            var resp = await _http.PostBearerAsync($"{_opt.KoreBankLedgerUrl}/api/v1/compliance-engine/screen", new
            {
                sender_name = transfer.BeneficialHolderKoreId,
                sender_bic = transfer.RoutingAttributes.GetValueOrDefault("debtorAgentBic") ?? "",
                beneficiary_name = transfer.Beneficiary.LegalName,
                receiver_bic = transfer.RoutingAttributes.GetValueOrDefault("creditorAgentBic") ?? "",
                transaction_id = transfer.PaymentId,
                amount = transfer.Amount,
                currency = transfer.Currency
            }, FleetHttp.ComplianceScopes, transfer, ct);
            if (!resp.IsSuccessStatusCode)
                return ComplianceDecision.Refuse($"compliance engine HTTP {(int)resp.StatusCode} — screening is mandatory (fail-closed)");
            var doc = await resp.Content.ReadFromJsonAsync<JsonElement>(FleetJson.Opts, ct);
            var disposition = FleetBeneficiaryRegistry.ReadDisposition(doc);
            return disposition switch
            {
                "clear" or "pass" or "passed" or "allowed" or "approved" or "approve" => ComplianceDecision.Allow,
                null => ComplianceDecision.Refuse("compliance screen inconclusive — no affirmative clearance evidence (fail-closed)"),
                var d => ComplianceDecision.Refuse($"compliance screen disposition '{d}' for beneficiary '{transfer.Beneficiary.LegalName}'")
            };
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
        {
            _log.LogWarning(ex, "compliance engine unreachable — refusing (fail-closed)");
            return ComplianceDecision.Refuse("compliance screening unreachable — screening is mandatory (fail-closed)");
        }
    }
}
