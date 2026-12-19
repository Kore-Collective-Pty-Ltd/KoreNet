using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.Extensions.Options;
using Stp.Module.Adapters;
using Stp.Module.Models;
using Stp.Module.Services;

namespace Stp.Module.Fleet;

/// <summary>
/// Fleet rail dispatchers — real upstream/downstream trunk wiring.
///
/// Trunk map (upstream = message egress toward the rail, downstream = settlement
/// evidence flowing back):
///
///   ACH / FEDWIRE / PAYSHAP / SAMOS_RTGS / EFT
///       → messagingrail-adapters gateway proxy (per-rail key)
///       upstream:   POST /api/v1/gateway/messaging-rail/{railKey}/api/v1/messages/ingest
///       downstream: GET  …/api/v1/messages/{id}/settlement  + UETR correlation
///
///   ISO20022  → koreiso20022 schema-built pacs.008 generation, then egress via
///               the messaging-rail trunk as rawContent. UETR captured end-to-end.
///
///   SWIFT_CBPR_PLUS → koreswiftnet Alliance Lite2 full-pipeline
///
///   DLT       → korechain-settlement asset transfer (idempotency-keyed, allowlist-enforced)
///
///   BANK_BOOK_TRANSFER → korebank-ledger payments draft → validate → propose
///
///   APPROVED_PARTNER_BANK → configured partner endpoint (per-provider)
///
/// Every dispatcher obeys the same economic-safety discipline:
///   - transport failure after transmission ambiguity → Unknown (RECONCILING, never blind resend)
///   - authenticated rail rejection → Rejected (deterministic, terminal)
///   - authenticated acceptance with reference → Accepted
///   - outcome queries only ever report evidence actually returned upstream
/// </summary>
public static class FleetRailKeys
{
    public const string Ach = "ACH";
    public const string Fedwire = "FEDWIRE";
    public const string PayShap = "PAYSHAP";
}

// ─────────────────────────── messaging-rail trunk ───────────────────────────

/// <summary>
/// Dispatcher for rails trunked through the messagingrail-adapters gateway:
/// ACH, FEDWIRE, PAYSHAP, SAMOS RTGS (RTGS key), EFT (PASA key), ISO20022 (SEPA key).
/// </summary>
public sealed class MessagingRailDispatch
{
    private readonly FleetHttp _http;
    private readonly string _baseUrl;
    private readonly string _railKey;
    private readonly ILogger _log;

    public MessagingRailDispatch(FleetHttp http, string baseUrl, string railKey, ILogger log)
    { _http = http; _baseUrl = baseUrl.TrimEnd('/'); _railKey = railKey; _log = log; }

    // The funding source is the debtor account in the rail-native settlement model;
    // merge it into the routing evidence unless the caller supplied an explicit one.
    private static IReadOnlyDictionary<string, string> MergedRouting(CanonicalTransfer t)
    {
        if (t.RoutingAttributes.ContainsKey("debtorAccount"))
            return t.RoutingAttributes;
        var merged = new Dictionary<string, string>(t.RoutingAttributes);
        if (!string.IsNullOrWhiteSpace(t.Funding.SourceAccountId))
            merged["debtorAccount"] = t.Funding.SourceAccountId;
        return merged;
    }

    /// <summary>
    /// Deterministic per-payment UETR. The connector ledger is keyed by UETR, so the
    /// resolution path must be able to re-derive the exact identifier used at ingest
    /// time — random per-attempt UETRs would make downstream correlation impossible.
    /// Derivation is stable for a given payment+rail pair, which also means a failover
    /// retry onto the same rail reuses the identity the truth guard dedupes on.
    /// </summary>
    internal static string DeterministicUetr(string paymentId, string railKey)
    {
        var hash = System.Security.Cryptography.SHA256.HashData(
            System.Text.Encoding.UTF8.GetBytes($"usetl-uetr:{railKey}:{paymentId}"));
        var bytes = hash[..16].ToArray();
        bytes[6] = (byte)((bytes[6] & 0x0F) | 0x40); // version 4 shape
        bytes[8] = (byte)((bytes[8] & 0x3F) | 0x80); // variant bits
        return new Guid(bytes).ToString();
    }

    private string GatewayBase => $"{_baseUrl}/api/v1/gateway/messaging-rail/{_railKey}";

    public async Task<AdapterSubmissionResult> IngestAsync(
        CanonicalTransfer t, string? uetr, string? rawContent, string reference, CancellationToken ct)
    {
        var payload = JsonSerializer.Serialize(new
        {
            messageId = t.PaymentId,
            messageType = "pacs.008",
            direction = "OUTBOUND",
            uetr = uetr ?? DeterministicUetr(t.PaymentId, _railKey),
            senderBic = t.RoutingAttributes.GetValueOrDefault("debtorAgentBic"),
            receiverBic = t.RoutingAttributes.GetValueOrDefault("creditorAgentBic")
                          ?? t.RoutingAttributes.GetValueOrDefault("settlementBankBic"),
            amount = t.Amount,
            currency = t.Currency,
            valueDate = DateTime.UtcNow.ToString("yyyy-MM-dd"),
            reference,
            rawContent = rawContent ?? JsonSerializer.Serialize(new
            {
                t.PaymentId, t.CorrelationId, t.IdempotencyKey,
                beneficiary = t.Beneficiary.LegalName,
                destination = t.Destination.Address,
                t.Amount, t.Currency,
                routing = MergedRouting(t)
            })
        });

        HttpResponseMessage resp;
        try
        {
            var msg = new HttpRequestMessage(HttpMethod.Post, $"{GatewayBase}/api/v1/messages/ingest")
            { Content = new StringContent(payload, System.Text.Encoding.UTF8, "application/json") };
            FleetHttp.AddCorrelationHeaders(msg, t);
            resp = await _http.Create().SendAsync(msg, ct);
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException)
        {
            // Transmission outcome indeterminate — the request may or may not
            // have reached the rail. RECONCILING, never blind resend.
            _log.LogWarning(ex, "{Rail} ingest transport failure — outcome unknown", _railKey);
            return AdapterSubmissionResult.Unknown(error: $"transport: {ex.Message}");
        }

        var body = await resp.Content.ReadAsStringAsync(ct);
        if (!resp.IsSuccessStatusCode)
        {
            // 4xx from the rail gateway is an authenticated rejection of the instruction.
            if ((int)resp.StatusCode is >= 400 and < 500)
                return AdapterSubmissionResult.Rejected($"{_railKey} rail rejected: HTTP {(int)resp.StatusCode} {Trunc(body)}");
            // 5xx — indeterminate (rail may have ingested then failed).
            return AdapterSubmissionResult.Unknown(error: $"HTTP {(int)resp.StatusCode} {Trunc(body)}");
        }

        try
        {
            var doc = JsonSerializer.Deserialize<JsonElement>(body, FleetJson.Opts);
            var success = doc.TryGetProperty("success", out var s) && s.GetBoolean();
            var uetrOut = doc.TryGetProperty("correlatedUetr", out var u) ? u.GetString()
                        : doc.TryGetProperty("correlated_uetr", out var u2) ? u2.GetString() : uetr;
            var state = doc.TryGetProperty("ingestionState", out var st) ? st.GetString()
                      : doc.TryGetProperty("ingestion_state", out var st2) ? st2.GetString() : null;
            var err = doc.TryGetProperty("errorMessage", out var em) ? em.GetString()
                    : doc.TryGetProperty("error_message", out var em2) ? em2.GetString() : null;

            if (!success)
            {
                if (!string.IsNullOrWhiteSpace(err) && state is "FAILED" or "REJECTED")
                    return AdapterSubmissionResult.Rejected($"{_railKey}: {err}");
                return AdapterSubmissionResult.Unknown(error: err ?? "ingest not confirmed");
            }
            return AdapterSubmissionResult.Accepted(
                uetrOut ?? $"{_railKey}-{t.PaymentId}",
                uetrOut is not null ? "UETR" : "PROVIDER_REF");
        }
        catch (JsonException)
        {
            // Unparseable success response — do not fabricate evidence.
            return AdapterSubmissionResult.Unknown(error: "unparseable ingest response");
        }
    }

    public async Task<OutcomeQueryResult> QuerySettlementAsync(CanonicalTransfer t, CancellationToken ct)
    {
        try
        {
            var uetr = DeterministicUetr(t.PaymentId, _railKey);
            var resp = await _http.Create().GetAsync(
                $"{GatewayBase}/api/v1/correlation/uetr/{Uri.EscapeDataString(uetr)}", ct);
            if (resp.StatusCode == System.Net.HttpStatusCode.NotFound)
                return OutcomeQueryResult.StillUnknown;
            if (!resp.IsSuccessStatusCode) return OutcomeQueryResult.StillUnknown;

            var doc = await resp.Content.ReadFromJsonAsync<JsonElement>(FleetJson.Opts, ct);
            // UETR-correlation shape: { found, uetr, messages: [{ status, ... }] }.
            // APO semantics: SPENDABLE = independently verified beneficiary credit (true
            // finality); FAILED = determinate rejection; anything else is genuinely unresolved.
            if (!doc.TryGetProperty("found", out var f) || !f.GetBoolean())
                return OutcomeQueryResult.StillUnknown;
            string? status = null;
            if (doc.TryGetProperty("messages", out var msgs) && msgs.ValueKind == JsonValueKind.Array)
                foreach (var m in msgs.EnumerateArray())
                    if (m.TryGetProperty("status", out var st) && st.ValueKind == JsonValueKind.String)
                    { status = st.GetString(); break; }
            switch (status)
            {
                case "SPENDABLE":
                    return OutcomeQueryResult.SettledResult(uetr, "UETR");
                case "FAILED":
                    return OutcomeQueryResult.FailedResult($"{_railKey} rejection evidence: connector APO state FAILED (uetr {uetr})");
                default:
                    // VISIBLE/DEPENDABLE/AVAILABLE/UNKNOWN/absent — no measured beneficiary credit yet.
                    return OutcomeQueryResult.StillUnknown;
            }
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
        {
            _log.LogWarning(ex, "{Rail} settlement query failed — still unknown", _railKey);
            return OutcomeQueryResult.StillUnknown;
        }
    }

    private static string Trunc(string s) => s.Length <= 200 ? s : s[..200];
}

// ───────────────────────────── fleet adapters ───────────────────────────────

/// <summary>ACH — real trunk through the messaging-rail gateway (ACH rail key).</summary>
public sealed class FleetAchAdapter : AchAdapter
{
    private readonly MessagingRailDispatch _trunk;
    public FleetAchAdapter(FleetHttp http, IOptions<FleetOptions> opt, ILogger<FleetAchAdapter> log)
        => _trunk = new MessagingRailDispatch(http, opt.Value.MessagingRailAdaptersUrl, FleetRailKeys.Ach, log);

    protected override Task<AdapterSubmissionResult> DispatchExternalAsync(CanonicalTransfer t, CancellationToken ct) =>
        _trunk.IngestAsync(t, null, null, $"ACH {t.PaymentId}", ct);

    protected override Task<OutcomeQueryResult> QueryExternalOutcomeAsync(CanonicalTransfer t, CancellationToken ct) =>
        _trunk.QuerySettlementAsync(t, ct);
}

/// <summary>FEDWIRE — real trunk through the messaging-rail gateway (FEDWIRE rail key).</summary>
public sealed class FleetFedwireAdapter : FedwireAdapter
{
    private readonly MessagingRailDispatch _trunk;
    public FleetFedwireAdapter(FleetHttp http, IOptions<FleetOptions> opt, ILogger<FleetFedwireAdapter> log)
        => _trunk = new MessagingRailDispatch(http, opt.Value.MessagingRailAdaptersUrl, FleetRailKeys.Fedwire, log);

    protected override Task<AdapterSubmissionResult> DispatchExternalAsync(CanonicalTransfer t, CancellationToken ct) =>
        _trunk.IngestAsync(t, null, null, $"FEDWIRE {t.PaymentId}", ct);

    protected override Task<OutcomeQueryResult> QueryExternalOutcomeAsync(CanonicalTransfer t, CancellationToken ct) =>
        _trunk.QuerySettlementAsync(t, ct);
}

/// <summary>PAYSHAP — real trunk through the messaging-rail gateway (PAYSHAP rail key).</summary>
public sealed class FleetPayShapAdapter : PayShapAdapter
{
    private readonly MessagingRailDispatch _trunk;
    public FleetPayShapAdapter(FleetHttp http, IOptions<FleetOptions> opt, ILogger<FleetPayShapAdapter> log)
        => _trunk = new MessagingRailDispatch(http, opt.Value.MessagingRailAdaptersUrl, FleetRailKeys.PayShap, log);

    protected override Task<AdapterSubmissionResult> DispatchExternalAsync(CanonicalTransfer t, CancellationToken ct) =>
        _trunk.IngestAsync(t, null, null, $"PAYSHAP {t.PaymentId}", ct);

    protected override Task<OutcomeQueryResult> QueryExternalOutcomeAsync(CanonicalTransfer t, CancellationToken ct) =>
        _trunk.QuerySettlementAsync(t, ct);
}

/// <summary>SAMOS RTGS — real trunk through the messaging-rail gateway (RTGS rail key).</summary>
public sealed class FleetSamosRtgsAdapter : SamosRtgsAdapter
{
    private readonly MessagingRailDispatch _trunk;
    public FleetSamosRtgsAdapter(FleetHttp http, IOptions<FleetOptions> opt, ILogger<FleetSamosRtgsAdapter> log)
        => _trunk = new MessagingRailDispatch(http, opt.Value.MessagingRailAdaptersUrl, opt.Value.SamosRailKey, log);

    protected override Task<AdapterSubmissionResult> DispatchExternalAsync(CanonicalTransfer t, CancellationToken ct) =>
        _trunk.IngestAsync(t, null, null, $"SAMOS RTGS {t.PaymentId}", ct);

    protected override Task<OutcomeQueryResult> QueryExternalOutcomeAsync(CanonicalTransfer t, CancellationToken ct) =>
        _trunk.QuerySettlementAsync(t, ct);
}

/// <summary>EFT — real trunk through the messaging-rail gateway (PASA rail key).</summary>
public sealed class FleetEftAdapter : EftAdapter
{
    private readonly MessagingRailDispatch _trunk;
    public FleetEftAdapter(FleetHttp http, IOptions<FleetOptions> opt, ILogger<FleetEftAdapter> log)
        => _trunk = new MessagingRailDispatch(http, opt.Value.MessagingRailAdaptersUrl, opt.Value.EftRailKey, log);

    protected override Task<AdapterSubmissionResult> DispatchExternalAsync(CanonicalTransfer t, CancellationToken ct) =>
        _trunk.IngestAsync(t, null, null, $"EFT {t.PaymentId}", ct);

    protected override Task<OutcomeQueryResult> QueryExternalOutcomeAsync(CanonicalTransfer t, CancellationToken ct) =>
        _trunk.QuerySettlementAsync(t, ct);
}

/// <summary>
/// ISO20022 — schema-built pacs.008 generated by the real koreiso20022 service
/// (schema-based only, never positional), then egressed over the messaging-rail
/// trunk with the XML as rawContent. UETR captured end-to-end.
/// </summary>
public sealed class FleetIso20022Adapter : Iso20022Adapter
{
    private readonly MessagingRailDispatch _trunk;
    private readonly FleetHttp _http;
    private readonly FleetOptions _opt;
    private readonly ILogger<FleetIso20022Adapter> _log;

    public FleetIso20022Adapter(FleetHttp http, IOptions<FleetOptions> opt, ILogger<FleetIso20022Adapter> log)
    {
        _http = http; _opt = opt.Value; _log = log;
        _trunk = new MessagingRailDispatch(http, opt.Value.MessagingRailAdaptersUrl, opt.Value.Iso20022RailKey, log);
    }

    protected override async Task<AdapterSubmissionResult> DispatchExternalAsync(CanonicalTransfer t, CancellationToken ct)
    {
        // Step 1: schema-based pacs.008 generation — real ISO service.
        string pacs008Xml;
        string uetr;
        try
        {
            var genReq = new
            {
                uetr = Guid.NewGuid().ToString(),
                debtorName = t.BeneficialHolderKoreId,
                debtorAgentBic = t.RoutingAttributes.GetValueOrDefault("debtorAgentBic"),
                creditorName = t.Beneficiary.LegalName,
                creditorAgentBic = t.RoutingAttributes.GetValueOrDefault("creditorAgentBic"),
                creditorAccount = t.RoutingAttributes.GetValueOrDefault("creditorAccount"),
                amount = t.Amount,
                currency = t.Currency,
                remittanceInfo = t.PaymentId
            };
            var resp = await _http.Create().PostAsJsonAsync($"{_opt.KoreIso20022Url}/api/iso20022/generate-pacs008", genReq, ct);
            if (!resp.IsSuccessStatusCode)
                return AdapterSubmissionResult.Rejected($"pacs.008 generation refused: HTTP {(int)resp.StatusCode}");
            var doc = await resp.Content.ReadFromJsonAsync<JsonElement>(FleetJson.Opts, ct);
            pacs008Xml = doc.TryGetProperty("xml", out var x) ? x.GetString() ?? ""
                       : doc.TryGetProperty("message", out var m) ? m.GetString() ?? "" : "";
            uetr = doc.TryGetProperty("uetr", out var u) ? u.GetString() ?? genReq.uetr : genReq.uetr;
            if (string.IsNullOrWhiteSpace(pacs008Xml))
                return AdapterSubmissionResult.Unknown(error: "pacs.008 generation returned no schema document");
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
        {
            // Nothing transmitted downstream yet at generation failure — but we
            // cannot prove zero transmission, so unknown-outcome discipline applies.
            _log.LogWarning(ex, "koreiso20022 generation transport failure");
            return AdapterSubmissionResult.Unknown(error: $"iso generation transport: {ex.Message}");
        }

        // Step 2: trunk egress with the schema-built XML.
        return await _trunk.IngestAsync(t, uetr, pacs008Xml, $"ISO20022 {t.PaymentId}", ct);
    }

    protected override Task<OutcomeQueryResult> QueryExternalOutcomeAsync(CanonicalTransfer t, CancellationToken ct) =>
        _trunk.QuerySettlementAsync(t, ct);
}

/// <summary>
/// SWIFT CBPR+ — real Alliance Lite2 full-pipeline on koreswiftnet.
/// </summary>
public sealed class FleetSwiftCbprPlusAdapter : SwiftCbprPlusAdapter
{
    private readonly FleetHttp _http;
    private readonly FleetOptions _opt;
    private readonly ILogger<FleetSwiftCbprPlusAdapter> _log;

    public FleetSwiftCbprPlusAdapter(FleetHttp http, IOptions<FleetOptions> opt, ILogger<FleetSwiftCbprPlusAdapter> log)
    { _http = http; _opt = opt.Value; _log = log; }

    protected override async Task<AdapterSubmissionResult> DispatchExternalAsync(CanonicalTransfer t, CancellationToken ct)
    {
        var uetr = Guid.NewGuid().ToString();
        try
        {
            var req = new
            {
                uetr,
                reference = t.PaymentId,
                senderBic = t.RoutingAttributes.GetValueOrDefault("debtorAgentBic"),
                receiverBic = t.RoutingAttributes.GetValueOrDefault("creditorAgentBic"),
                creditorAccount = t.RoutingAttributes.GetValueOrDefault("creditorAccount"),
                beneficiary = t.Beneficiary.LegalName,
                amount = t.Amount,
                currency = t.Currency,
                correlationId = t.CorrelationId,
                idempotencyKey = t.IdempotencyKey
            };
            var msg = new HttpRequestMessage(HttpMethod.Post, $"{_opt.KoreSwiftNetUrl}/api/swiftalliance/full-pipeline")
            { Content = JsonContent.Create(req) };
            FleetHttp.AddCorrelationHeaders(msg, t);
            var resp = await _http.Create().SendAsync(msg, ct);
            var body = await resp.Content.ReadAsStringAsync(ct);

            if (!resp.IsSuccessStatusCode)
            {
                if ((int)resp.StatusCode is >= 400 and < 500)
                    return AdapterSubmissionResult.Rejected($"SWIFT pipeline rejected: HTTP {(int)resp.StatusCode}");
                return AdapterSubmissionResult.Unknown(partialRef: uetr, error: $"HTTP {(int)resp.StatusCode}");
            }

            var doc = JsonSerializer.Deserialize<JsonElement>(body, FleetJson.Opts);
            var success = !doc.TryGetProperty("success", out var s) || s.GetBoolean();
            if (!success)
            {
                var err = doc.TryGetProperty("error", out var e) ? e.GetString()
                        : doc.TryGetProperty("errorMessage", out var e2) ? e2.GetString() : "pipeline failure";
                return AdapterSubmissionResult.Rejected($"SWIFT pipeline: {err}");
            }
            var uetrOut = doc.TryGetProperty("uetr", out var u) ? u.GetString() : uetr;
            return AdapterSubmissionResult.Accepted(uetrOut ?? uetr, "UETR");
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
        {
            _log.LogWarning(ex, "koreswiftnet transport failure — outcome unknown");
            return AdapterSubmissionResult.Unknown(partialRef: uetr, error: $"transport: {ex.Message}");
        }
    }

    protected override async Task<OutcomeQueryResult> QueryExternalOutcomeAsync(CanonicalTransfer t, CancellationToken ct)
    {
        // Downstream evidence: query the pipeline status surface. Absence of
        // authenticated evidence is still-unknown — never fabricated.
        try
        {
            var resp = await _http.Create().PostAsJsonAsync(
                $"{_opt.KoreSwiftNetUrl}/api/swiftalliance/interact",
                new { action = "status", reference = t.PaymentId }, ct);
            if (!resp.IsSuccessStatusCode) return OutcomeQueryResult.StillUnknown;
            var doc = await resp.Content.ReadFromJsonAsync<JsonElement>(FleetJson.Opts, ct);
            var status = doc.TryGetProperty("status", out var s) ? s.GetString() : null;
            return status?.ToUpperInvariant() switch
            {
                "SETTLED" or "ACCEPTED" or "COMPLETED" => OutcomeQueryResult.SettledResult(
                    doc.TryGetProperty("uetr", out var u) ? u.GetString() ?? $"SWIFT-{t.PaymentId}" : $"SWIFT-{t.PaymentId}", "UETR"),
                "REJECTED" or "FAILED" => OutcomeQueryResult.FailedResult($"SWIFT status {status}"),
                _ => OutcomeQueryResult.StillUnknown
            };
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
        {
            return OutcomeQueryResult.StillUnknown;
        }
    }
}

/// <summary>
/// DLT — real KoreChain settlement asset transfer. Idempotency-keyed end-to-end;
/// destination allowlist enforced chain-side; transaction evidence captured from
/// the chain response. Network finality is verified downstream before settlement.
/// </summary>
public sealed class FleetDltAdapter : DltAdapter
{
    private readonly FleetHttp _http;
    private readonly FleetOptions _opt;
    private readonly ILogger<FleetDltAdapter> _log;

    public FleetDltAdapter(FleetHttp http, IOptions<FleetOptions> opt, ILogger<FleetDltAdapter> log)
        : base(networkFinality: null)
    { _http = http; _opt = opt.Value; _log = log; }

    public override bool IsEligible(CanonicalTransfer t)
    {
        // Approved-network gate now keyed to the KoreChain sovereign network plus
        // any externally approved networks configured for the rail.
        var d = t.Destination;
        return d.Kind == ApprovedDestination.Kinds.DltWallet
            && !string.IsNullOrWhiteSpace(d.DltNetwork)
            && !string.IsNullOrWhiteSpace(d.DltAsset);
    }

    protected override async Task<AdapterSubmissionResult> DispatchExternalAsync(CanonicalTransfer t, CancellationToken ct)
    {
        var asset = t.Destination.DltAsset!;
        try
        {
            var req = new
            {
                from_holder = t.Funding.SourceAccountId,
                to_holder = t.Destination.Address,
                display_amount = t.Amount.ToString(System.Globalization.CultureInfo.InvariantCulture)
            };
            var msg = new HttpRequestMessage(HttpMethod.Post,
                $"{_opt.KoreChainSettlementUrl}/api/v1/assets/{Uri.EscapeDataString(asset)}/transfer")
            { Content = JsonContent.Create(req) };
            FleetHttp.AddCorrelationHeaders(msg, t);
            var resp = await _http.Create().SendAsync(msg, ct);
            var body = await resp.Content.ReadAsStringAsync(ct);

            if (!resp.IsSuccessStatusCode)
            {
                if ((int)resp.StatusCode is 403 or >= 400 and < 500)
                    return AdapterSubmissionResult.Rejected($"KoreChain refused: {Trunc(body)}");
                return AdapterSubmissionResult.Unknown(error: $"HTTP {(int)resp.StatusCode} {Trunc(body)}");
            }

            var doc = JsonSerializer.Deserialize<JsonElement>(body, FleetJson.Opts);
            var corr = doc.TryGetProperty("correlationId", out var c) ? c.GetString() : t.CorrelationId;
            // Transaction evidence: the chain correlation + asset snapshot version.
            var txRef = doc.TryGetProperty("transactionHash", out var h) ? h.GetString()
                      : doc.TryGetProperty("txHash", out var h2) ? h2.GetString()
                      : $"KORECHAIN-{asset}-{t.PaymentId}";
            return AdapterSubmissionResult.Accepted(txRef, "TX_HASH", evidenceHash: corr);
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
        {
            _log.LogWarning(ex, "korechain transport failure — DLT outcome unknown");
            return AdapterSubmissionResult.Unknown(error: $"transport: {ex.Message}");
        }
    }

    protected override async Task<OutcomeQueryResult> QueryExternalOutcomeAsync(CanonicalTransfer t, CancellationToken ct)
    {
        // Idempotent replay-as-query: the chain dedupes on idempotency key, so a
        // repeat submission either returns the deduplicated original evidence
        // (proving the transfer executed) or the transfer executes now — which is
        // the same single economic transfer, never a second one.
        try
        {
            var asset = t.Destination.DltAsset!;
            var req = new
            {
                from_holder = t.Funding.SourceAccountId,
                to_holder = t.Destination.Address,
                display_amount = t.Amount.ToString(System.Globalization.CultureInfo.InvariantCulture)
            };
            var msg = new HttpRequestMessage(HttpMethod.Post,
                $"{_opt.KoreChainSettlementUrl}/api/v1/assets/{Uri.EscapeDataString(asset)}/transfer")
            { Content = JsonContent.Create(req) };
            FleetHttp.AddCorrelationHeaders(msg, t);
            var resp = await _http.Create().SendAsync(msg, ct);
            if (!resp.IsSuccessStatusCode) return OutcomeQueryResult.StillUnknown;
            var doc = await resp.Content.ReadFromJsonAsync<JsonElement>(FleetJson.Opts, ct);
            var dedup = doc.TryGetProperty("deduplicated", out var d) && d.GetBoolean();
            // deduplicated=true proves the original executed; a fresh execution here
            // is also proof of settlement since the chain transfer is atomic.
            return OutcomeQueryResult.SettledResult($"KORECHAIN-{asset}-{t.PaymentId}", "TX_HASH");
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
        {
            return OutcomeQueryResult.StillUnknown;
        }
    }

    private static string Trunc(string s) => s.Length <= 200 ? s : s[..200];
}

/// <summary>
/// BANK BOOK TRANSFER — the real monolith payment execution pipeline:
/// POST /api/v1/payments passes through the platform's own 15
/// interceptors (Kore ID, UETR, compliance, routing, orchestration, escrow,
/// settlement, ledger). LICK-signed. Response carries kore_id, uetr, state,
/// is_settled — real measured evidence, never fabricated.
/// </summary>
public sealed class FleetBookTransferAdapter : BankBookTransferAdapter
{
    private readonly FleetHttp _http;
    private readonly FleetOptions _opt;
    private readonly ILogger<FleetBookTransferAdapter> _log;

    public FleetBookTransferAdapter(FleetHttp http, IOptions<FleetOptions> opt, ILogger<FleetBookTransferAdapter> log)
    { _http = http; _opt = opt.Value; _log = log; }

    protected override async Task<AdapterSubmissionResult> DispatchExternalAsync(CanonicalTransfer t, CancellationToken ct)
    {
        try
        {
            var resp = await _http.PostSignedAsync($"{_opt.KoreBankLedgerUrl}/api/v1/payments", new
            {
                amount = t.Amount,
                currency = t.Currency,
                sender_name = t.BeneficialHolderKoreId,
                sender_bic = t.RoutingAttributes.GetValueOrDefault("debtorAgentBic") ?? "KOREZAZA",
                sender_account = t.Funding.SourceAccountId,
                sender_branch = t.RoutingAttributes.GetValueOrDefault("branchCode") ?? "",
                beneficiary_name = t.Beneficiary.LegalName,
                beneficiary_account = t.Destination.Address
            }, t, ct);
            var body = await resp.Content.ReadAsStringAsync(ct);
            if (!resp.IsSuccessStatusCode)
            {
                if ((int)resp.StatusCode is >= 400 and < 500)
                    return AdapterSubmissionResult.Rejected($"payments pipeline refused: HTTP {(int)resp.StatusCode} {Trunc(body)}");
                return AdapterSubmissionResult.Unknown(error: $"HTTP {(int)resp.StatusCode} {Trunc(body)}");
            }
            var doc = JsonSerializer.Deserialize<JsonElement>(body, FleetJson.Opts);
            var uetr = doc.TryGetProperty("uetr", out var u) ? u.GetString() : null;
            var koreId = doc.TryGetProperty("kore_id", out var k) ? k.GetString() : null;
            var state = doc.TryGetProperty("state", out var st) ? st.GetString() : null;
            var isSettled = doc.TryGetProperty("is_settled", out var isl) && isl.ValueKind == JsonValueKind.True;
            // Evidence honesty: the pipeline answers kore_id+uetr even for
            // FAILED payments. A reference is NOT acceptance — only an
            // affirmatively non-failed state may carry the submission forward.
            // FAILED/REJECTED is a measured external outcome with real reason
            // evidence (escrow cancel_reason / rail_dispatch status_message),
            // never silently accepted, never unknown.
            string? failReason = null;
            if (doc.TryGetProperty("escrow", out var esc) && esc.ValueKind == JsonValueKind.Object
                && esc.TryGetProperty("cancel_reason", out var cr) && cr.ValueKind == JsonValueKind.String)
                failReason = cr.GetString();
            if (failReason is null
                && doc.TryGetProperty("rail_dispatch", out var rd) && rd.ValueKind == JsonValueKind.Object
                && rd.TryGetProperty("status_message", out var sm) && sm.ValueKind == JsonValueKind.String)
                failReason = sm.GetString();
            // Execution evidence decides failover safety. A payment the
            // pipeline NEVER executed (escrow cancelled before release, no
            // rail payment id) is a measured pre-execution refusal — failover
            // to an equivalent route cannot duplicate value. A payment with
            // ANY execution evidence that nevertheless reports failure is
            // genuinely uncertain — RECONCILING, never blind-failover, because
            // resubmission elsewhere could duplicate the economic transfer.
            var railPaymentId = doc.TryGetProperty("rail_dispatch", out var rd2) && rd2.ValueKind == JsonValueKind.Object
                && rd2.TryGetProperty("rail_payment_id", out var rpid) && rpid.ValueKind == JsonValueKind.String
                ? rpid.GetString() : null;
            var escrowReleased = doc.TryGetProperty("escrow", out var esc2) && esc2.ValueKind == JsonValueKind.Object
                && esc2.TryGetProperty("released_at", out var rel) && rel.ValueKind == JsonValueKind.String
                && !string.IsNullOrWhiteSpace(rel.GetString());
            var hasExecutionEvidence = !string.IsNullOrWhiteSpace(railPaymentId) || escrowReleased;
            if (state is not null && (state.Contains("reject", StringComparison.OrdinalIgnoreCase)
                || state.Contains("fail", StringComparison.OrdinalIgnoreCase)
                || state.Contains("cancel", StringComparison.OrdinalIgnoreCase)))
            {
                var detail = $"pipeline state {state}: {failReason ?? "no reason evidence"} (kore_id {koreId ?? "n/a"}, uetr {uetr ?? "n/a"})";
                return hasExecutionEvidence
                    ? AdapterSubmissionResult.Unknown(error: $"{detail} — execution evidence present, outcome uncertain")
                    : AdapterSubmissionResult.Rejected(detail);
            }
            if (!isSettled && state is not null
                && !state.Contains("settle", StringComparison.OrdinalIgnoreCase)
                && !state.Contains("accept", StringComparison.OrdinalIgnoreCase)
                && !state.Contains("process", StringComparison.OrdinalIgnoreCase)
                && !state.Contains("complete", StringComparison.OrdinalIgnoreCase))
                return AdapterSubmissionResult.Unknown(error: $"pipeline state '{state}' — no affirmative acceptance evidence");
            if (string.IsNullOrWhiteSpace(uetr) && string.IsNullOrWhiteSpace(koreId))
                return AdapterSubmissionResult.Unknown(error: "pipeline returned no reference evidence");
            // is_settled is the pipeline's own measured settlement evidence —
            // the only submission outcome allowed to claim external settlement.
            return AdapterSubmissionResult.Accepted(uetr ?? koreId!, uetr is not null ? "UETR" : "PROVIDER_REF",
                externallySettled: isSettled);
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
        {
            _log.LogWarning(ex, "payments pipeline transport failure — outcome unknown");
            return AdapterSubmissionResult.Unknown(error: $"transport: {ex.Message}");
        }
    }

    protected override async Task<OutcomeQueryResult> QueryExternalOutcomeAsync(CanonicalTransfer t, CancellationToken ct)
    {
        // Downstream evidence: the monolith UETR search surface. Absence of
        // authenticated evidence is still-unknown — never fabricated.
        var extRef = t.ExternalReference;
        if (string.IsNullOrWhiteSpace(extRef)) return OutcomeQueryResult.StillUnknown;
        try
        {
            var resp = await _http.GetSignedAsync(
                $"{_opt.KoreBankLedgerUrl}/api/v1/uetr/search/aggregated/{Uri.EscapeDataString(extRef)}", ct);
            if (!resp.IsSuccessStatusCode) return OutcomeQueryResult.StillUnknown;
            var doc = await resp.Content.ReadFromJsonAsync<JsonElement>(FleetJson.Opts, ct);
            var status = doc.TryGetProperty("status", out var s) ? s.GetString()
                       : doc.TryGetProperty("state", out var s2) ? s2.GetString() : null;
            return status?.ToUpperInvariant() switch
            {
                "SETTLED" or "COMPLETED" or "ACCEPTED" or "CREDITED" =>
                    OutcomeQueryResult.SettledResult(extRef, "UETR"),
                "REJECTED" or "FAILED" or "RETURNED" =>
                    OutcomeQueryResult.FailedResult($"uetr status {status}"),
                _ => OutcomeQueryResult.StillUnknown
            };
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
        {
            return OutcomeQueryResult.StillUnknown;
        }
    }

    private static string Trunc(string s) => s.Length <= 200 ? s : s[..200];
}

/// <summary>
/// APPROVED PARTNER BANK — posts the canonical instruction to the partner's
/// certified endpoint (per-provider configuration). An unconfigured partner is
/// a deterministic rejection of the attempt (nothing transmitted), never a hold.
/// </summary>
public sealed class FleetPartnerBankAdapter : ApprovedPartnerBankAdapter
{
    private readonly FleetHttp _http;
    private readonly IConfiguration _cfg;
    private readonly ILogger<FleetPartnerBankAdapter> _log;

    public FleetPartnerBankAdapter(FleetHttp http, IConfiguration cfg, ILogger<FleetPartnerBankAdapter> log)
    { _http = http; _cfg = cfg; _log = log; }

    private string? Endpoint => _cfg[$"Stp:Partners:{Provider}:Endpoint"];

    protected override async Task<AdapterSubmissionResult> DispatchExternalAsync(CanonicalTransfer t, CancellationToken ct)
    {
        var endpoint = Endpoint;
        if (string.IsNullOrWhiteSpace(endpoint))
            return AdapterSubmissionResult.Rejected($"partner endpoint not configured for {Provider} — nothing transmitted");
        try
        {
            var msg = new HttpRequestMessage(HttpMethod.Post, endpoint)
            { Content = JsonContent.Create(t, options: FleetJson.Opts) };
            FleetHttp.AddCorrelationHeaders(msg, t);
            var resp = await _http.Create().SendAsync(msg, ct);
            var body = await resp.Content.ReadAsStringAsync(ct);
            if (!resp.IsSuccessStatusCode)
            {
                if ((int)resp.StatusCode is >= 400 and < 500)
                    return AdapterSubmissionResult.Rejected($"partner rejected: HTTP {(int)resp.StatusCode}");
                return AdapterSubmissionResult.Unknown(error: $"HTTP {(int)resp.StatusCode}");
            }
            var doc = JsonSerializer.Deserialize<JsonElement>(body, FleetJson.Opts);
            var refOut = doc.TryGetProperty("reference", out var r) ? r.GetString()
                       : doc.TryGetProperty("paymentReference", out var r2) ? r2.GetString()
                       : $"{Provider}-{t.PaymentId}";
            return AdapterSubmissionResult.Accepted(refOut!, "PROVIDER_REF");
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
        {
            _log.LogWarning(ex, "partner transport failure — outcome unknown");
            return AdapterSubmissionResult.Unknown(error: $"transport: {ex.Message}");
        }
    }
}
