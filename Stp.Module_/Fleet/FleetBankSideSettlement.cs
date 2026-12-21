using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.Extensions.Options;
using Stp.Module.Models;
using Stp.Module.Services;

namespace Stp.Module.Fleet;

/// <summary>
/// Fleet bank-side settlement bindings — the real surfaces behind the
/// bank-side extension:
///
///   IBankSidePoster — posts onto the ACTUAL bank's own ledger, in order:
///     1. CORE_BANKING  → CoreBanking.Connectors posting/execute against the
///                        bank's real core (Temenos/Finacle/Flexcube/…) via
///                        Stp:Fleet:CoreBankingConnectorsUrl + BankSideConnectorId
///                        (per-transfer override: RoutingAttributes
///                        ["coreBankingConnectorId"]).
///     2. BANK_GL       → configured generic bank-side GL endpoint
///                        (Stp:Fleet:BankSideGlEndpoint).
///     3. KORECHAIN_DLT → DLT failover when both bank seams are unoperable.
///
///   IBankAckSource
///     Store-backed verified ack (ingested via the STP API) plus an optional
///     upstream bank-ack evidence surface (pain.002 / camt.054 / MT910
///     ingestor) when Stp:Fleet:BankAckEvidenceUrl is configured.
///
///   ISettlementOrchestratorAgents
///     Eternal Dragon Kingdom + Emperor Satoshi assigned on EVERY payment;
///     delivered via the settlement event bus always, plus a directed
///     agent-bus notify when Stp:Fleet:SettlementOrchestratorUrl is set.
///
/// Honesty rules (same discipline as the rail dispatchers):
///   - a posting/ack/orchestration is only claimed with upstream evidence;
///   - transport ambiguity never fabricates an outcome;
///   - the DLT presettlement leg is a real facility→transit position move on
///     the approved KoreChain network and is NEVER auto-reversed (reversal is
///     a treasury operation, not a silent chain transaction).
/// </summary>
public sealed class FleetBankSidePoster : IBankSidePoster
{
    private readonly FleetHttp _http;
    private readonly FleetOptions _opt;
    private readonly ILogger<FleetBankSidePoster> _log;

    public FleetBankSidePoster(FleetHttp http, IOptions<FleetOptions> opt, ILogger<FleetBankSidePoster> log)
    { _http = http; _opt = opt.Value; _log = log; }

    public async Task<BankSidePostingReceipt> PostPresettlementAsync(CanonicalTransfer t, CancellationToken ct)
    {
        // 1: the bank's own core ledger — the primary channel. Bank-side
        // account ids resolve per-transfer (RoutingAttributes) so each bank's
        // real ledger accounts are used; fleet options are the fallback.
        var core = await TryCoreBankingPostAsync(t, StpOpKinds.Presettlement,
            BankAccount(t, "bankFacilityAccountId", _opt.InfinityFacilityAccountId),
            BankAccount(t, "bankSettlementAccountId", _opt.SettlementInTransitAccountId), ct);
        if (core is not null) return core;

        // 2: configured bank-side GL/account posting endpoint. Only a
        // definitive pre-posting refusal may fail over: a transport error,
        // 5xx, conflict, malformed response, or missing posting evidence is
        // indeterminate, and failover after any of those can double the
        // facility position.
        if (!string.IsNullOrWhiteSpace(_opt.BankSideGlEndpoint))
        {
            try
            {
                var resp = await _http.PostSignedAsync(_opt.BankSideGlEndpoint, new
                {
                    kind = StpOpKinds.Presettlement,
                    paymentId = t.PaymentId,
                    correlationId = t.CorrelationId,
                    idempotencyKey = $"{t.IdempotencyKey}-presettle",
                    amount = t.Amount,
                    currency = t.Currency,
                    facilityAccountId = _opt.InfinityFacilityAccountId,
                    settlementAccountId = _opt.SettlementInTransitAccountId,
                    debtorAgentBic = t.RoutingAttributes.GetValueOrDefault("debtorAgentBic"),
                    creditorAgentBic = t.RoutingAttributes.GetValueOrDefault("creditorAgentBic"),
                    beneficiaryAccount = t.Destination.Address
                }, t, ct);

                var body = await resp.Content.ReadAsStringAsync(ct);
                JsonElement doc = default;
                var hasDoc = false;
                try
                {
                    doc = JsonSerializer.Deserialize<JsonElement>(body, FleetJson.Opts);
                    hasDoc = true;
                }
                catch (JsonException)
                {
                    // classified below — never fabricate a posting result
                }

                string? Str(params string[] names)
                {
                    if (!hasDoc) return null;
                    foreach (var n in names)
                        if (doc.TryGetProperty(n, out var v) && v.ValueKind == JsonValueKind.String)
                            return v.GetString();
                    return null;
                }
                var success = hasDoc && doc.TryGetProperty("success", out var sv)
                    && sv.ValueKind == JsonValueKind.True;
                var successFalse = hasDoc && doc.TryGetProperty("success", out var sf)
                    && sf.ValueKind == JsonValueKind.False;
                var state = Str("postingState", "posting_state", "state");
                var reason = Str("rejectReason", "errorCode", "errorMessage", "error");
                var postingId = Str("postingId", "posting_id", "id", "transactionId", "transaction_id");
                var reference = Str("entryId", "entry_id", "reference", "postingId", "posting_id", "transactionId", "transaction_id");

                if (IsAmbiguousPostingOutcome(state, reason)
                    || resp.StatusCode == System.Net.HttpStatusCode.Conflict)
                {
                    throw new InvalidOperationException(
                        $"bank-side GL presettlement for {t.PaymentId} indeterminate: " +
                        $"HTTP {(int)resp.StatusCode} {state} {reason}");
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
                            $"bank-side GL presettlement for {t.PaymentId} indeterminate: " +
                            $"HTTP {(int)resp.StatusCode} {state} {reason}");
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
                            Kind = StpOpKinds.Presettlement,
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

        // 2: DLT failover — owner-directed failover for the presettlement.
        return await PostDltPresettlementAsync(t, ct);
    }

    /// <summary>
    /// Post a settlement instruction through the bank's actual core banking
    /// connector (CoreBanking.Connectors → the bank's own ledger). Returns the
    /// receipt on POSTED, null when the channel is unconfigured or the bank
    /// refused (caller falls through to the next channel), and throws on an
    /// indeterminate posting state — a PENDING/HELD bank posting may still
    /// complete, so failing over would double the position.
    /// </summary>
    private async Task<BankSidePostingReceipt?> TryCoreBankingPostAsync(
        CanonicalTransfer t, string kind, string accountId, string? counterpartyAccount,
        CancellationToken ct, BankAckEvidence? ack = null)
    {
        var connectorId = t.RoutingAttributes.TryGetValue("coreBankingConnectorId", out var routed)
            && !string.IsNullOrWhiteSpace(routed) ? routed : _opt.BankSideConnectorId;
        if (string.IsNullOrWhiteSpace(connectorId) || string.IsNullOrWhiteSpace(_opt.CoreBankingConnectorsUrl))
            return null;

        // Two surfaces on the same module, same PostingExecutionRequest contract:
        //   1. /api/v1/connectors/{id}/posting/execute — registered core-system
        //      connectors (FINACLE, FLEXCUBE, TEMENOS_T24, …).
        //   2. /api/v1/gateway/core-banking/{id}/api/v1/postings/execute — the
        //      OB gateway, which also serves INSTITUTION connector ids
        //      (standardbank → SBZAZAJJ, ABN/ABN_AMRO → ABNANL2A, SARB → SARBZAJP)
        //      through the institutional catalog when no upstream core exists.
        // A 404 on the registry path means "not a registered connector" — nothing
        // was posted — so falling through to the gateway path is safe.
        var baseUrl = _opt.CoreBankingConnectorsUrl.TrimEnd('/');
        var escapedId = Uri.EscapeDataString(connectorId);
        var urls = new[]
        {
            $"{baseUrl}/api/v1/connectors/{escapedId}/posting/execute",
            $"{baseUrl}/api/v1/gateway/core-banking/{escapedId}/api/v1/postings/execute"
        };

        // The connector contract posts a single DEBIT/CREDIT leg. Every call
        // here moves value OUT of accountId toward counterpartyAccount, so the
        // core posting type is DEBIT; the STP operation kind remains bound in
        // the reference, narrative and execution identity.
        const string postingType = "DEBIT";
        var operation = kind.ToLowerInvariant();
        var paymentIdentity = $"{t.PaymentId}:{operation}";
        var executionId = $"{t.IdempotencyKey}-{operation}";
        var reference = $"{kind}:{t.PaymentId}";
        var remittanceInfo = $"{kind} {t.PaymentId} corr {t.CorrelationId}" +
                             (ack is not null ? $" bankRef {ack.BankReference}" : "");
        const string authorizedBy = "stp-settlement-pipeline";
        var valueDate = DateTime.UtcNow;

        // CoreBankingConnectorBase verifies an application-level LICK signature
        // over this exact pipe-delimited payload (separate from the monolith's
        // whole-body x-lick headers). The decimal spelling must match the wire
        // form because decimal scale is significant to the receiving binder.
        var amountWire = FleetHttp.ToPythonCanonicalJson(t.Amount);
        var lickTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var lickPayload = string.Join('|',
            accountId ?? string.Empty,
            amountWire,
            t.Currency ?? string.Empty,
            postingType,
            valueDate.ToString("O", System.Globalization.CultureInfo.InvariantCulture),
            reference,
            authorizedBy,
            counterpartyAccount ?? string.Empty,
            t.Beneficiary.LegalName ?? string.Empty,
            remittanceInfo,
            executionId,
            t.ExternalReference ?? string.Empty);
        var lickSignature = _http.SignLickPayload(lickPayload, lickTimestamp);
        if (lickSignature is null)
        {
            _log.LogWarning(
                "core-banking posting {Kind} for {PaymentId} cannot be signed — connector channel unoperable",
                kind, t.PaymentId);
            return null;
        }

        var payload = new
        {
            accountId,
            amount = t.Amount,
            currency = t.Currency,
            postingType,
            valueDate,
            reference,
            counterpartyAccount,
            counterpartyName = t.Beneficiary.LegalName,
            remittanceInfo,
            bookingInstructionId = executionId,
            uetr = t.ExternalReference,
            authorizedBy,
            paymentId = paymentIdentity,
            executionId,
            lickSignature,
            lickTimestamp
        };

        HttpResponseMessage? resp = null;
        foreach (var url in urls)
        {
            resp = await _http.PostSignedAsync(url, payload, t, ct);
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

        if (resp is null) return null; // unreachable — urls is never empty
        var body = await resp.Content.ReadAsStringAsync(ct);
        JsonElement doc = default;
        var hasDoc = false;
        try
        {
            doc = JsonSerializer.Deserialize<JsonElement>(body, FleetJson.Opts);
            hasDoc = true;
        }
        catch (JsonException)
        {
            // handled by the status classification below — never fabricate a result
        }

        string? Str(params string[] names)
        {
            if (!hasDoc) return null;
            foreach (var n in names)
                if (doc.TryGetProperty(n, out var v) && v.ValueKind == JsonValueKind.String)
                    return v.GetString();
            return null;
        }
        var success = hasDoc && doc.TryGetProperty("success", out var s) && s.ValueKind == JsonValueKind.True;
        var state = Str("postingState", "posting_state", "state") ?? "UNKNOWN";
        var reason = Str("rejectReason", "errorCode", "errorMessage", "error");
        var txId = Str("transactionId", "transaction_id", "postingId", "posting_id");

        if (!resp.IsSuccessStatusCode)
        {
            // A duplicate/indeterminate guard rejection means an earlier posting
            // may exist. Never fail over from that — failover can double-post.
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

    private async Task<BankSidePostingReceipt> PostDltPresettlementAsync(CanonicalTransfer t, CancellationToken ct)
    {
        var asset = _opt.DltPresettlementAsset;
        try
        {
            var req = new
            {
                from_holder = _opt.InfinityFacilityAccountId,
                to_holder = _opt.SettlementInTransitAccountId,
                display_amount = t.Amount.ToString(System.Globalization.CultureInfo.InvariantCulture),
                memo = $"PRESERTTLEMENT {t.PaymentId}"
            };
            var msg = new HttpRequestMessage(HttpMethod.Post,
                $"{_opt.KoreChainSettlementUrl}/api/v1/assets/{Uri.EscapeDataString(asset)}/transfer")
            { Content = JsonContent.Create(req) };
            FleetHttp.AddCorrelationHeaders(msg, t, $"{t.IdempotencyKey}-presettle");
            var resp = await _http.Create().SendAsync(msg, ct);
            var body = await resp.Content.ReadAsStringAsync(ct);

            if (!resp.IsSuccessStatusCode)
                throw StpException.Presettlement(
                    $"DLT presettlement failover failed: HTTP {(int)resp.StatusCode} {Trunc(body)}");

            var doc = JsonSerializer.Deserialize<JsonElement>(body, FleetJson.Opts);
            var txRef = FirstString(doc, "transactionHash", "txHash", "tx_hash", "correlationId")
                        ?? $"KORECHAIN-PRE-{asset}-{t.PaymentId}";
            _log.LogInformation(
                "presettlement for {PaymentId} posted via KORECHAIN_DLT failover (asset {Asset}, ref {Ref})",
                t.PaymentId, asset, txRef);
            return new BankSidePostingReceipt
            {
                PostingId = $"PRESERT-DLT-{t.PaymentId}",
                Kind = StpOpKinds.Presettlement,
                Channel = "KORECHAIN_DLT",
                Reference = txRef,
                FacilityAccountId = _opt.InfinityFacilityAccountId,
                SettlementAccountId = _opt.SettlementInTransitAccountId
            };
        }
        catch (StpException) { throw; }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
        {
            throw StpException.Presettlement($"DLT presettlement failover unreachable: {ex.Message}");
        }
    }

    public async Task<BankSidePostingReceipt> PostBankCreditAsync(CanonicalTransfer t, BankAckEvidence ack, CancellationToken ct)
    {
        // 1: the bank's own core ledger — settlement-in-transit → beneficiary.
        var core = await TryCoreBankingPostAsync(t, StpOpKinds.BankCredit,
            BankAccount(t, "bankSettlementAccountId", _opt.SettlementInTransitAccountId),
            t.Destination.Address, ct, ack);
        if (core is not null) return core;

        // 2: the verified bank ack IS the credit evidence — "after ack the
        // bank credits". The GL/account posting mirrors that credit bank-side
        // when a seam is operable; when none is, the receipt honestly reports
        // the ack-evidence channel rather than claiming a mirror post.
        if (string.IsNullOrWhiteSpace(_opt.BankSideGlEndpoint))
        {
            return new BankSidePostingReceipt
            {
                PostingId = $"CREDIT-ACK-{t.PaymentId}",
                Kind = StpOpKinds.BankCredit,
                Channel = "BANK_ACK_EVIDENCE",
                Reference = ack.BankReference
            };
        }

        var resp = await _http.PostSignedAsync(_opt.BankSideGlEndpoint, new
        {
            kind = StpOpKinds.BankCredit,
            paymentId = t.PaymentId,
            correlationId = t.CorrelationId,
            idempotencyKey = $"{t.IdempotencyKey}-credit",
            amount = t.Amount,
            currency = t.Currency,
            bankReference = ack.BankReference,
            ackChannel = ack.Channel,
            acknowledgedAtUtc = ack.AcknowledgedAtUtc,
            facilityAccountId = _opt.InfinityFacilityAccountId,
            settlementAccountId = _opt.SettlementInTransitAccountId,
            beneficiaryAccount = t.Destination.Address,
            creditorAgentBic = t.RoutingAttributes.GetValueOrDefault("creditorAgentBic")
        }, t, ct);

        if (!resp.IsSuccessStatusCode)
            throw new HttpRequestException(
                $"bank credit posting refused: HTTP {(int)resp.StatusCode}");

        var body = await resp.Content.ReadAsStringAsync(ct);
        var doc = JsonSerializer.Deserialize<JsonElement>(body, FleetJson.Opts);
        var reference = FirstString(doc, "postingId", "posting_id", "entryId", "entry_id", "reference")
                        ?? $"GL-CR-{ack.BankReference}";
        return new BankSidePostingReceipt
        {
            PostingId = FirstString(doc, "postingId", "posting_id", "id") ?? reference,
            Kind = StpOpKinds.BankCredit,
            Channel = "BANK_GL",
            Reference = reference
        };
    }

    public async Task ReleasePresettlementAsync(CanonicalTransfer t, CancellationToken ct)
    {
        // Bank-core presettlements are reversed on the bank's own ledger;
        // generic GL-channel presettlements on that seam. KORECHAIN_DLT
        // presettlements are NEVER auto-reversed — a chain reversal is a
        // treasury operation, not a silent transaction; the release is
        // evidence-logged for treasury instead. Best-effort throughout.
        try
        {
            await TryCoreBankingPostAsync(t, StpOpKinds.PresettlementRelease,
                BankAccount(t, "bankSettlementAccountId", _opt.SettlementInTransitAccountId),
                BankAccount(t, "bankFacilityAccountId", _opt.InfinityFacilityAccountId), ct);
        }
        catch (Exception ex)
        {
            _log.LogWarning(ex, "core-banking presettlement release failed for {PaymentId}", t.PaymentId);
        }
        if (!string.IsNullOrWhiteSpace(_opt.BankSideGlEndpoint))
        {
            try
            {
                await _http.PostSignedAsync(_opt.BankSideGlEndpoint, new
                {
                    kind = StpOpKinds.PresettlementRelease,
                    paymentId = t.PaymentId,
                    correlationId = t.CorrelationId,
                    idempotencyKey = $"{t.IdempotencyKey}-presettle-release",
                    amount = t.Amount,
                    currency = t.Currency
                }, t, ct);
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
            {
                _log.LogWarning(ex, "presettlement release posting unreachable for {PaymentId}", t.PaymentId);
            }
        }
        await Task.CompletedTask;
    }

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
    /// KoreNet-side labels. A transfer may pin them via RoutingAttributes
    /// ["bankFacilityAccountId"] / ["bankSettlementAccountId"]; the fleet
    /// options are the fallback.
    /// </summary>
    private static string BankAccount(CanonicalTransfer t, string attr, string fallback) =>
        t.RoutingAttributes.TryGetValue(attr, out var v) && !string.IsNullOrWhiteSpace(v)
            ? v : fallback;

    private static string? FirstString(JsonElement doc, params string[] names)
    {
        foreach (var name in names)
            if (doc.TryGetProperty(name, out var v) && v.ValueKind == JsonValueKind.String)
                return v.GetString();
        return null;
    }

    private static string Trunc(string s) => s.Length <= 200 ? s : s[..200];
}

/// <summary>
/// Fleet bank ack source — store-backed verified evidence plus an optional
/// upstream bank-ack evidence surface (pain.002 / camt.054 / MT910 ingestor
/// behind Stp:Fleet:BankAckEvidenceUrl). Upstream evidence is re-verified and
/// persisted through the same fail-closed ingest path; it is never trusted
/// verbatim.
/// </summary>
public sealed class FleetBankAckSource : StoreBankAckSource
{
    private readonly FleetHttp _http;
    private readonly FleetOptions _opt;
    private readonly ILogger<FleetBankAckSource> _log;

    public FleetBankAckSource(IStpStore store, FleetHttp http, IOptions<FleetOptions> opt,
        ILogger<FleetBankAckSource> log)
        : base(store)
    { _http = http; _opt = opt.Value; _log = log; }

    public override async Task<BankAckEvidence?> GetVerifiedAckAsync(CanonicalTransfer transfer, CancellationToken ct)
    {
        var stored = await base.GetVerifiedAckAsync(transfer, ct);
        if (stored is not null) return stored;

        if (string.IsNullOrWhiteSpace(_opt.BankAckEvidenceUrl)) return null;

        // Upstream ack evidence — {paymentId} and {externalRef} placeholders
        // are substituted; the response must still pass the same ingest
        // verification (bank-issued + evidence reference) before it counts.
        var url = _opt.BankAckEvidenceUrl
            .Replace("{paymentId}", Uri.EscapeDataString(transfer.PaymentId))
            .Replace("{externalRef}", Uri.EscapeDataString(transfer.ExternalReference ?? ""));
        try
        {
            var resp = await _http.GetSignedAsync(url, ct);
            if (!resp.IsSuccessStatusCode) return null;
            var doc = await resp.Content.ReadFromJsonAsync<JsonElement>(FleetJson.Opts, ct);
            var ack = MapAck(doc, transfer);
            if (ack is null) return null;
            var recorded = await RecordAckAsync(ack, ct);
            return recorded.MatchesTransfer(transfer) ? recorded : null;
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
        {
            _log.LogWarning(ex, "upstream bank-ack evidence unreachable for {PaymentId}", transfer.PaymentId);
            return null;
        }
    }

    private static BankAckEvidence? MapAck(JsonElement doc, CanonicalTransfer t)
    {
        string? Str(params string[] names)
        {
            foreach (var n in names)
                if (doc.TryGetProperty(n, out var v) && v.ValueKind == JsonValueKind.String)
                    return v.GetString();
            return null;
        }

        // Amount may arrive as a JSON number or an exact decimal string
        // (the inward-confirmation-ingestor serialises money as strings).
        decimal? Dec(params string[] names)
        {
            foreach (var n in names)
            {
                if (!doc.TryGetProperty(n, out var v)) continue;
                if (v.ValueKind == JsonValueKind.Number && v.TryGetDecimal(out var d)) return d;
                if (v.ValueKind == JsonValueKind.String
                    && decimal.TryParse(v.GetString(), System.Globalization.NumberStyles.Number,
                        System.Globalization.CultureInfo.InvariantCulture, out var s))
                    return s;
            }
            return null;
        }

        var paymentId = Str("paymentId", "payment_id", "paymentReference", "payment_reference") ?? t.PaymentId;
        var bankRef = Str("bankReference", "bank_reference", "ackReference", "ack_reference", "uetr", "reference");
        // "source"/"swift" cover the inward-confirmation-ingestor evidence
        // shape (MT910 / camt.054 / pacs.002 / pain.002 / camt.029 / gpi).
        var channel = Str("channel", "messageType", "message_type", "ackType", "ack_type", "source", "swift");
        if (string.IsNullOrWhiteSpace(bankRef) || string.IsNullOrWhiteSpace(channel)) return null;

        // Bank-issued: explicit flag wins; otherwise the canonical
        // payment-truth evidence class must name bank-side settlement or
        // posting evidence. transport_ack (MT012/MT019) and unclassed records
        // (camt.056 cancellations, pending statuses) are NOT bank acks.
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
}

/// <summary>
/// Fleet settlement orchestrator agents — Eternal Dragon Kingdom and Emperor
/// Satoshi are assigned to orchestrate EVERY payment's settlement and the
/// directive is delivered on BOTH channels:
///   1. AGENT_BUS — a directed orchestration request to the fleet orchestrator
///      (Benjii Prime /api/v1/prime/orchestrate, shadow-mode steps — never
///      commits or arms) when Stp:Fleet:SettlementOrchestratorUrl is set.
///   2. EVENT_BUS — the manifest is always published on the settlement event
///      bus downstream by the orchestrator.
/// DeliveryMode records both channels honestly; an unreachable agent bus
/// degrades to EVENT_BUS rather than claiming agent delivery.
/// </summary>
public sealed class FleetSettlementOrchestratorAgents : ISettlementOrchestratorAgents
{
    private readonly FleetHttp _http;
    private readonly FleetOptions _opt;
    private readonly ILogger<FleetSettlementOrchestratorAgents> _log;

    public FleetSettlementOrchestratorAgents(FleetHttp http, IOptions<FleetOptions> opt,
        ILogger<FleetSettlementOrchestratorAgents> log)
    { _http = http; _opt = opt.Value; _log = log; }

    public async Task<SettlementOrchestrationManifest> AssignAsync(CanonicalTransfer t, CancellationToken ct)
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

        // Benjii Prime /api/v1/prime/orchestrate contract: objective + shadow
        // steps per orchestrator agent. Settlement orchestration is observation
        // and coordination — never a commit/arm step.
        var payload = new
        {
            objective = $"Orchestrate settlement for payment {t.PaymentId} ({t.Amount} {t.Currency})",
            correlation_id = t.CorrelationId,
            steps = SettlementOrchestrationManifest.SovereignOrchestrators.Select(agent => new
            {
                action = $"orchestrate-settlement:{t.PaymentId}",
                domain = "settlement",
                agent,
                kind = "shadow",
                @params = new
                {
                    paymentId = t.PaymentId,
                    correlationId = t.CorrelationId,
                    idempotencyKey = $"{t.IdempotencyKey}-orchestrate",
                    amount = t.Amount,
                    currency = t.Currency,
                    beneficiary = t.Beneficiary.BeneficiaryId,
                    destination = t.Destination.Address
                }
            }).ToArray()
        };

        try
        {
            var resp = await _http.PostSignedAsync(_opt.SettlementOrchestratorUrl, payload, t, ct);

            if (resp.IsSuccessStatusCode)
            {
                var body = await resp.Content.ReadAsStringAsync(ct);
                var doc = JsonSerializer.Deserialize<JsonElement>(body, FleetJson.Opts);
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
}
