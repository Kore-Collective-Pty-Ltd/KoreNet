using System.Net;
using System.Net.Http.Headers;
using System.Text;
using System.Xml.Linq;
using Common.Fabric.SettlementTruth;
using RTGSConnector.Module.Iso20022;
using RTGSConnector.Module.Models;

namespace RTGSConnector.Module.Services;

public interface ISarbRtgsClient
{
    Task<SarbRtgsResponse> SubmitAsync(SarbRtgsRequest req, CancellationToken ct = default);
}

/// <summary>
/// Real client against SARB SAMOS RTGS endpoint. Uses ISO 20022 pacs.008 XML
/// over mTLS HTTPS POST. Expected SARB response is pacs.002 (FIToFIPmtStsRpt)
/// with a status code in {ACSP, ACSC, RJCT}. Fail-closed on any validation,
/// transport, or parse error.
/// </summary>
public sealed class SarbRtgsClient : ISarbRtgsClient
{
    private static readonly XNamespace Pacs002Ns =
        "urn:iso:std:iso:20022:tech:xsd:pacs.002.001.10";

    private readonly IHttpClientFactory _http;
    private readonly ILickSigner _signer;
    private readonly IRtgsLedger _ledger;
    private readonly IEventPublisher _events;
    private readonly ILogger<SarbRtgsClient> _log;
    private readonly string _endpoint;
    private readonly string? _clientId;

    public SarbRtgsClient(
        IHttpClientFactory http,
        ILickSigner signer,
        IRtgsLedger ledger,
        IEventPublisher events,
        IConfiguration cfg,
        ILogger<SarbRtgsClient> log)
    {
        _http = http;
        _signer = signer;
        _ledger = ledger;
        _events = events;
        _log = log;
        // No placeholder default — unconfigured rail access fails closed rather than
        // dispatching payment instructions to a guessed public address.
        _endpoint = cfg["SARB_RTGS_ENDPOINT"]
                 ?? Environment.GetEnvironmentVariable("SARB_RTGS_ENDPOINT")
                 ?? "";
        _clientId = cfg["SARB_RTGS_CLIENT_ID"]
                 ?? Environment.GetEnvironmentVariable("SARB_RTGS_CLIENT_ID");
    }

    public async Task<SarbRtgsResponse> SubmitAsync(SarbRtgsRequest req, CancellationToken ct = default)
    {
        Validate(req);

        // Settlement execution is deliberately decoupled from the HTTP request lifetime:
        // once validation passes and the instruction is accepted, the pipeline must run
        // to its evidenced terminal state even if the caller disconnects or its deadline
        // expires. The SQL ledger — not the HTTP response — is the authoritative outcome
        // channel; downstream reconciliation resolves from it. Cancelling mid-flight
        // would strand every execution in fabricated ambiguity.
        ct = CancellationToken.None;

        if (string.IsNullOrWhiteSpace(_endpoint))
            throw new RailNotProvisionedException("SARB_RTGS_ENDPOINT is not configured; refusing to dispatch payment instructions to an unprovisioned rail endpoint.");

        // GUARD — payment-identity dedupe: UETR + instruction hash may never submit
        // twice across retries, concurrent callers, delayed callbacks or failover.
        // The hash binds debtor/creditor BICs, creditor account, amount, currency,
        // branch and purpose — a mutated beneficiary destination is a different
        // instruction, never a silent retry of the authenticated one.
        var instructionHash = RtgsTruthGuards.InstructionHash(
            $"{req.Uetr}|{req.DebtorBic}|{req.CreditorBic}|{req.CreditorAccount}|{req.Amount:F2}|{req.Currency}|{req.BranchCode}|{req.Purpose}");
        var executionId = $"exec-{req.Uetr}-{Guid.NewGuid():N}";
        var gate = await RtgsTruthGuards.DuplicateExecutions.TryBeginAsync(
            new PaymentExecutionIdentity(req.Uetr, instructionHash), executionId, "rtgs-connector-sarb", ct);
        if (!gate.Granted)
        {
            _log.LogWarning("SARB RTGS submission refused by truth guard {Code} for UETR {uetr}: {Detail}",
                gate.Code, req.Uetr, gate.Detail);
            return new SarbRtgsResponse(req.Uetr, $"TRUTH-GUARD-{gate.Code}", ApoState.FAILED,
                null, DateTime.UtcNow, gate.Detail);
        }

        // Compensation discipline (mirrors PasaSettlementClient): pre-dispatch failures are
        // deterministic non-executions — ledger FAILED + gate released as failed, never a
        // phantom in-flight execution. Post-dispatch only indeterminate semantics apply.
        var submitted = false;
        try
        {
        var messageId = $"SAMOS-{DateTime.UtcNow:yyyyMMddHHmmss}-{req.Uetr[..8]}";
        var pacs008   = Pacs008Builder.BuildSarbRtgs(req, messageId, DateTime.UtcNow);

        // LICK-sign canonical payload before dispatch (fail-closed if LICK not configured)
        var canonical = $"{req.Uetr}|{req.DebtorBic}|{req.CreditorBic}|{req.Amount:F2}|{req.Currency}|{messageId}";
        var lick      = _signer.Sign(canonical);

        // persist VISIBLE-state record before network submission
        var created = DateTime.UtcNow;
        await _ledger.UpsertAsync(new SettlementRecord(
            req.Uetr, SettlementRail.SARB_RTGS_SAMOS, req.Amount, req.Currency,
            ApoState.VISIBLE, null, created, created,
            System.Text.Json.JsonSerializer.Serialize(req)));

        await PublishSafeAsync("rtgs-events", "sarb.rtgs.submitted", new
        {
            uetr = req.Uetr, messageId, state = ApoState.VISIBLE.ToString(), lick
        }, req.Uetr);

        var client = _http.CreateClient("sarb");
        using var httpReq = new HttpRequestMessage(HttpMethod.Post, _endpoint)
        {
            Content = new StringContent(pacs008, Encoding.UTF8, "application/xml")
        };
        httpReq.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("application/xml"));
        httpReq.Headers.TryAddWithoutValidation("X-UETR",         req.Uetr);
        httpReq.Headers.TryAddWithoutValidation("X-Message-Id",   messageId);
        httpReq.Headers.TryAddWithoutValidation("X-LICK-Sig",     lick);
        httpReq.Headers.TryAddWithoutValidation("X-Canonical",    canonical);
        if (!string.IsNullOrWhiteSpace(_clientId))
            httpReq.Headers.TryAddWithoutValidation("X-Client-Id", _clientId);
        if (!string.IsNullOrWhiteSpace(req.RequestingIdentity))
            httpReq.Headers.TryAddWithoutValidation("X-Requested-By", req.RequestingIdentity);

        HttpResponseMessage resp;
        try
        {
            submitted = true; // point of no return — beyond here only indeterminate semantics
            resp = await client.SendAsync(httpReq, ct);
        }
        catch (Exception ex)
        {
            _log.LogError(ex, "SARB RTGS transport error for UETR {uetr}", req.Uetr);
            // A transport failure may occur after remote acceptance. Never infer rejection.
            await _ledger.UpdateStateAsync(req.Uetr, ApoState.UNKNOWN);
            // Ambiguous submission outcome — block automatic resubmission until resolved with evidence.
            await RtgsTruthGuards.DuplicateExecutions.MarkIndeterminateAsync(executionId, ct);
            throw new InvalidOperationException("SARB RTGS transport outcome UNKNOWN; reconcile; do not redispatch.", ex);
        }

        var body = await resp.Content.ReadAsStringAsync(ct);

        if (resp.StatusCode is HttpStatusCode.Unauthorized or HttpStatusCode.Forbidden)
        {
            await _ledger.UpdateStateAsync(req.Uetr, ApoState.FAILED);
            await RtgsTruthGuards.DuplicateExecutions.MarkFailedAsync(executionId, ct);
            throw new UnauthorizedAccessException("SARB RTGS rejected credentials (fail-closed).");
        }

        // Parse pacs.002 response
        string statusCode;
        string samosRef;
        string? rejectReason = null;
        try
        {
            var acknowledgement = Pacs002Acknowledgement.Parse(body, req.Uetr);
            statusCode = acknowledgement.Status;
            samosRef = acknowledgement.BankReference;
            rejectReason = acknowledgement.RejectReason;
        }
        catch (Exception ex)
        {
            _log.LogError("SARB RTGS acknowledgement invalid for {CorrelationId}; outcome UNKNOWN", req.Uetr);
            await _ledger.UpdateStateAsync(req.Uetr, ApoState.UNKNOWN);
            // Ambiguous acknowledgement outcome — resubmission stays blocked until resolved with evidence.
            await RtgsTruthGuards.DuplicateExecutions.MarkIndeterminateAsync(executionId, ct);
            await PublishSafeAsync("korenet-settlement-errors", "sarb.rtgs.acknowledgement.unknown", new
            {
                correlationId = req.Uetr, causationId = req.Uetr, timestampUtc = DateTime.UtcNow,
                eventType = "sarb.rtgs.acknowledgement.unknown", severity = "HIGH",
                source = "rtgs-connector", outcome = "UNKNOWN", retryAllowed = false
            }, req.Uetr);
            throw new InvalidOperationException("SARB RTGS acknowledgement invalid; outcome UNKNOWN; do not retry.", ex);
        }

        if (!resp.IsSuccessStatusCode || string.Equals(statusCode, "RJCT", StringComparison.OrdinalIgnoreCase))
        {
            await _ledger.UpdateStateAsync(req.Uetr, ApoState.FAILED, samosRef);
            await RtgsTruthGuards.DuplicateExecutions.MarkFailedAsync(executionId, ct);
            await PublishSafeAsync("rtgs-events", "sarb.rtgs.rejected", new
            {
                uetr = req.Uetr, samosRef, statusCode, rejectReason
            }, req.Uetr);
            return new SarbRtgsResponse(req.Uetr, samosRef, ApoState.FAILED,
                statusCode, DateTime.UtcNow, rejectReason ?? $"HTTP {(int)resp.StatusCode}");
        }

        // ACSP = accepted settlement in process; ACSC = accepted settlement completed
        var newState = statusCode?.ToUpperInvariant() switch
        {
            "ACSC" => ApoState.AVAILABLE,   // settlement completed — still not SPENDABLE until PASA crossing
            "ACSP" => ApoState.DEPENDABLE,
            _      => throw new InvalidOperationException("Unsupported RTGS acknowledgement status.")
        };

        // GUARD — evidence-class recording: pacs.002 acceptance is a TRANSPORT ACK;
        // ACSC additionally evidences RAIL SETTLEMENT. Neither is beneficiary credit —
        // no authenticated beneficiary-credit evidence exists on this path, so the
        // credit leg remains outstanding for reconciliation.
        await RtgsTruthGuards.RecordEvidenceAsync(
            SettlementEvidenceClass.TransportAck, req.Uetr, req.Amount, req.Currency,
            "rtgs-connector-sarb", instructionHash, req.Uetr, req.Uetr, ct);
        if (newState == ApoState.AVAILABLE)
        {
            await RtgsTruthGuards.RecordEvidenceAsync(
                SettlementEvidenceClass.RailSettlement, req.Uetr, req.Amount, req.Currency,
                "rtgs-connector-sarb", instructionHash, req.Uetr, req.Uetr, ct);
        }
        await RtgsTruthGuards.DuplicateExecutions.MarkCompletedAsync(executionId, samosRef, ct);

        // GUARD — durable internal-outcome decision before the internal APO promotion
        // to AVAILABLE may advance the settlement workflow. Fail closed on denial.
        if (newState == ApoState.AVAILABLE)
        {
            var verdict = await RtgsTruthGuards.AuthorizeApoPromotionAsync(
                req.Uetr, ApoState.AVAILABLE, string.IsNullOrWhiteSpace(samosRef) ? messageId : samosRef, req.RequestingIdentity, ct);
            if (!verdict.Allowed)
            {
                _log.LogWarning("SARB RTGS promotion to AVAILABLE denied for UETR {uetr}: {Code} {Detail}",
                    req.Uetr, verdict.Code, verdict.Detail);
                await _ledger.UpdateStateAsync(req.Uetr, ApoState.DEPENDABLE, samosRef);
                await PublishSafeAsync("korenet-settlement-errors", "sarb.rtgs.promotion.denied", new
                {
                    uetr = req.Uetr, samosRef, code = verdict.Code, detail = verdict.Detail,
                    timestampUtc = DateTime.UtcNow, retryAllowed = false
                }, req.Uetr);
                return new SarbRtgsResponse(req.Uetr, samosRef, ApoState.DEPENDABLE,
                    statusCode, DateTime.UtcNow, $"Promotion to AVAILABLE denied by settlement-truth decision: {verdict.Detail}");
            }
        }

        await _ledger.UpdateStateAsync(req.Uetr, newState, samosRef);
        await PublishSafeAsync("rtgs-events", "sarb.rtgs.settled", new
        {
            uetr = req.Uetr, samosRef, statusCode, state = newState.ToString()
        }, req.Uetr);

        return new SarbRtgsResponse(req.Uetr, samosRef, newState,
            statusCode, DateTime.UtcNow);
        }
        catch (Exception) when (!submitted)
        {
            // Pre-dispatch failure: nothing was ever sent to the rail. Record the
            // deterministic non-execution honestly and release the execution gate as
            // failed so a retry is safe — never leave a phantom in-flight execution.
            try { await _ledger.UpdateStateAsync(req.Uetr, ApoState.FAILED); }
            catch (Exception lex) { _log.LogError(lex, "compensation ledger write failed for {uetr}", req.Uetr); }
            try { await RtgsTruthGuards.DuplicateExecutions.MarkFailedAsync(executionId, CancellationToken.None); }
            catch (Exception gex) { _log.LogError(gex, "compensation gate release failed for {uetr}", req.Uetr); }
            throw;
        }
    }

    private static void Validate(SarbRtgsRequest r)
    {
        if (!Guid.TryParse(r.Uetr, out _))
            throw new ArgumentException("UETR must be a valid UUID (fail-closed).");
        if (r.Amount <= 0)
            throw new ArgumentException("Amount must be > 0 (fail-closed).");
        if (!string.Equals(r.Currency, "ZAR", StringComparison.OrdinalIgnoreCase))
            throw new ArgumentException("SARB RTGS SAMOS settles ZAR only (fail-closed).");
        if (string.IsNullOrWhiteSpace(r.DebtorBic) || r.DebtorBic.Length is < 8 or > 11)
            throw new ArgumentException("DebtorBic must be ISO 9362 (8 or 11) (fail-closed).");
        if (string.IsNullOrWhiteSpace(r.CreditorBic) || r.CreditorBic.Length is < 8 or > 11)
            throw new ArgumentException("CreditorBic must be ISO 9362 (8 or 11) (fail-closed).");
        if (string.IsNullOrWhiteSpace(r.BranchCode) || r.BranchCode.Length != 6)
            throw new ArgumentException("BranchCode must be 6-digit SA branch (fail-closed).");
    }
    /// <summary>
    /// Event publication is operational evidence downstream of the authoritative SQL
    /// ledger — a Service Bus transport failure must never abort settlement execution
    /// or corrupt ledger/guard state. Failures are error-logged with the UETR so the
    /// missing emission is itself observable.
    /// </summary>
    private async Task PublishSafeAsync(string topic, string subject, object payload, string uetr)
    {
        try
        {
            await _events.PublishAsync(topic, subject, payload);
        }
        catch (Exception ex)
        {
            _log.LogError(ex, "event publication failed ({Subject}) for UETR {uetr} — ledger remains authoritative", subject, uetr);
        }
    }

}
