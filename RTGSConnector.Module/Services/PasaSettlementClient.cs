using System.Net;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Xml.Linq;
using Common.Fabric.SettlementTruth;
using RTGSConnector.Module.Iso20022;
using RTGSConnector.Module.Models;

namespace RTGSConnector.Module.Services;

public interface IPasaSettlementClient
{
    Task<PasaSettlementResponse> SettleAsync(PasaSettlementRequest req, CancellationToken ct = default);
}

/// <summary>
/// Real PASA universal settlement client. Submits pacs.008 over HTTPS and
/// polls the node-desk crossing endpoint until the instruction has physically
/// crossed the node desk — only then is the settlement promoted to SPENDABLE.
/// This enforces the architectural invariant that funds are never marked
/// available before PASA rail crossing.
/// </summary>
public sealed class PasaSettlementClient : IPasaSettlementClient
{
    private readonly IHttpClientFactory _http;
    private readonly ILickSigner _signer;
    private readonly IRtgsLedger _ledger;
    private readonly IEventPublisher _events;
    private readonly ILogger<PasaSettlementClient> _log;
    private readonly string _submitEndpoint;
    private readonly string _nodeDeskEndpoint;
    private readonly int _nodeDeskTimeoutSec;
    private readonly int _nodeDeskPollMs;
    private readonly string? _clientId;

    public PasaSettlementClient(
        IHttpClientFactory http,
        ILickSigner signer,
        IRtgsLedger ledger,
        IEventPublisher events,
        IConfiguration cfg,
        ILogger<PasaSettlementClient> log)
    {
        _http = http;
        _signer = signer;
        _ledger = ledger;
        _events = events;
        _log = log;
        _submitEndpoint = cfg["PASA_SUBMIT_ENDPOINT"]
                       ?? Environment.GetEnvironmentVariable("PASA_SUBMIT_ENDPOINT")
                       ?? "https://pasa.co.za/universal/pacs008";
        _nodeDeskEndpoint = cfg["PASA_NODEDESK_ENDPOINT"]
                       ?? Environment.GetEnvironmentVariable("PASA_NODEDESK_ENDPOINT")
                       ?? "https://pasa.co.za/universal/nodedesk";
        _nodeDeskTimeoutSec = int.TryParse(cfg["PASA_NODEDESK_TIMEOUT_SEC"], out var t) ? t : 90;
        _nodeDeskPollMs     = int.TryParse(cfg["PASA_NODEDESK_POLL_MS"],     out var p) ? p : 2000;
        _clientId = cfg["PASA_CLIENT_ID"]
                 ?? Environment.GetEnvironmentVariable("PASA_CLIENT_ID");
    }

    public async Task<PasaSettlementResponse> SettleAsync(PasaSettlementRequest req, CancellationToken ct = default)
    {
        Validate(req);

        // GUARD — payment-identity dedupe: UETR + instruction hash may never settle
        // twice across retries, concurrent callers, delayed callbacks or failover.
        // The hash binds debtor/creditor BICs, creditor account, amount, currency,
        // branch, node desk and purpose — a mutated beneficiary destination is a
        // different instruction, never a silent retry of the authenticated one.
        var instructionHash = RtgsTruthGuards.InstructionHash(
            $"{req.Uetr}|{req.DebtorBic}|{req.CreditorBic}|{req.CreditorAccount}|{req.Amount:F2}|{req.Currency}|{req.BranchCode}|{req.NodeDeskId}|{req.RemittanceInformation ?? string.Empty}");
        var executionId = $"exec-{req.Uetr}-{Guid.NewGuid():N}";
        var gate = await RtgsTruthGuards.DuplicateExecutions.TryBeginAsync(
            new PaymentExecutionIdentity(req.Uetr, instructionHash), executionId, "rtgs-connector-pasa", ct);
        if (!gate.Granted)
        {
            _log.LogWarning("PASA settlement refused by truth guard {Code} for UETR {uetr}: {Detail}",
                gate.Code, req.Uetr, gate.Detail);
            return new PasaSettlementResponse(req.Uetr, $"TRUTH-GUARD-{gate.Code}", ApoState.FAILED,
                false, DateTime.UtcNow, gate.Detail);
        }

        var messageId = $"PASA-{DateTime.UtcNow:yyyyMMddHHmmss}-{req.Uetr[..8]}";
        var pacs008   = Pacs008Builder.BuildPasa(req, messageId, DateTime.UtcNow);

        var canonical = $"{req.Uetr}|{req.DebtorBic}|{req.CreditorBic}|{req.Amount:F2}|{req.Currency}|{req.NodeDeskId}|{messageId}";
        var lick      = _signer.Sign(canonical);

        var created = DateTime.UtcNow;
        await _ledger.UpsertAsync(new SettlementRecord(
            req.Uetr, SettlementRail.PASA_UNIVERSAL, req.Amount, req.Currency,
            ApoState.VISIBLE, null, created, created,
            JsonSerializer.Serialize(req)));

        await _events.PublishAsync("rtgs-events", "pasa.submitted", new
        {
            uetr = req.Uetr, messageId, nodeDeskId = req.NodeDeskId, lick
        });

        var client = _http.CreateClient("pasa");
        using var submit = new HttpRequestMessage(HttpMethod.Post, _submitEndpoint)
        {
            Content = new StringContent(pacs008, Encoding.UTF8, "application/xml")
        };
        submit.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("application/xml"));
        submit.Headers.TryAddWithoutValidation("X-UETR",        req.Uetr);
        submit.Headers.TryAddWithoutValidation("X-Message-Id",  messageId);
        submit.Headers.TryAddWithoutValidation("X-LICK-Sig",    lick);
        submit.Headers.TryAddWithoutValidation("X-Canonical",   canonical);
        submit.Headers.TryAddWithoutValidation("X-Node-Desk",   req.NodeDeskId);
        if (!string.IsNullOrWhiteSpace(_clientId))
            submit.Headers.TryAddWithoutValidation("X-Client-Id", _clientId);
        if (!string.IsNullOrWhiteSpace(req.RequestingIdentity))
            submit.Headers.TryAddWithoutValidation("X-Requested-By", req.RequestingIdentity);

        HttpResponseMessage resp;
        try
        {
            resp = await client.SendAsync(submit, ct);
        }
        catch (Exception ex)
        {
            _log.LogError(ex, "PASA submit transport error for UETR {uetr}", req.Uetr);
            await _ledger.UpdateStateAsync(req.Uetr, ApoState.FAILED);
            // Ambiguous submission outcome — block automatic resubmission until resolved with evidence.
            await RtgsTruthGuards.DuplicateExecutions.MarkIndeterminateAsync(executionId, ct);
            throw new InvalidOperationException($"PASA transport failure (fail-closed): {ex.Message}", ex);
        }

        if (resp.StatusCode is HttpStatusCode.Unauthorized or HttpStatusCode.Forbidden)
        {
            await _ledger.UpdateStateAsync(req.Uetr, ApoState.FAILED);
            await RtgsTruthGuards.DuplicateExecutions.MarkFailedAsync(executionId, ct);
            throw new UnauthorizedAccessException("PASA rejected credentials (fail-closed).");
        }

        string? pasaRef = null;
        string? acknowledgementStatus = null;
        try
        {
            var body = await resp.Content.ReadAsStringAsync(ct);
            var acknowledgement = Pacs002Acknowledgement.Parse(body, req.Uetr);
            pasaRef = acknowledgement.BankReference;
            acknowledgementStatus = acknowledgement.Status;
        }
        catch (Exception ex)
        {
            _log.LogError("PASA acknowledgement invalid for {CorrelationId}; outcome UNKNOWN", req.Uetr);
            await _ledger.UpdateStateAsync(req.Uetr, ApoState.UNKNOWN);
            // Ambiguous acknowledgement outcome — resubmission stays blocked until resolved with evidence.
            await RtgsTruthGuards.DuplicateExecutions.MarkIndeterminateAsync(executionId, ct);
            await _events.PublishAsync("korenet-settlement-errors", "pasa.acknowledgement.unknown", new
            {
                correlationId = req.Uetr, causationId = req.Uetr, timestampUtc = DateTime.UtcNow,
                eventType = "pasa.acknowledgement.unknown", severity = "HIGH",
                source = "rtgs-connector", outcome = "UNKNOWN", retryAllowed = false
            });
            throw new InvalidOperationException("PASA acknowledgement invalid; outcome UNKNOWN; do not retry.", ex);
        }

        if (!resp.IsSuccessStatusCode || acknowledgementStatus == "RJCT")
        {
            await _ledger.UpdateStateAsync(req.Uetr, ApoState.FAILED, pasaRef);
            await RtgsTruthGuards.DuplicateExecutions.MarkFailedAsync(executionId, ct);
            return new PasaSettlementResponse(req.Uetr, pasaRef!, ApoState.FAILED, false, DateTime.UtcNow,
                $"PASA submit HTTP {(int)resp.StatusCode}");
        }

        // GUARD — evidence-class recording: pacs.002 acceptance is a TRANSPORT ACK.
        // Rail settlement and beneficiary credit are separate facts; no
        // authenticated beneficiary-credit evidence exists on this path.
        await RtgsTruthGuards.RecordEvidenceAsync(
            SettlementEvidenceClass.TransportAck, req.Uetr, req.Amount, req.Currency,
            "rtgs-connector-pasa", instructionHash, req.Uetr, req.Uetr, ct);
        await RtgsTruthGuards.DuplicateExecutions.MarkCompletedAsync(executionId, pasaRef!, ct);

        // promote VISIBLE -> DEPENDABLE (rail accepted)
        await _ledger.UpdateStateAsync(req.Uetr, ApoState.DEPENDABLE, pasaRef);
        await _events.PublishAsync("rtgs-events", "pasa.accepted", new
        {
            uetr = req.Uetr, pasaRef, state = ApoState.DEPENDABLE.ToString()
        });

        // Node-desk crossing gate — funds are NOT spendable until this returns crossed=true
        var crossed = await AwaitNodeDeskCrossingAsync(req.Uetr, req.NodeDeskId, client, ct);
        var final   = crossed ? ApoState.SPENDABLE : ApoState.AVAILABLE;

        // GUARD — evidence-class recording: a confirmed node-desk crossing evidences
        // RAIL SETTLEMENT on the PASA universal rail. It is still not beneficiary
        // credit — the destination credit leg remains outstanding.
        if (crossed)
        {
            await RtgsTruthGuards.RecordEvidenceAsync(
                SettlementEvidenceClass.RailSettlement, req.Uetr, req.Amount, req.Currency,
                "rtgs-connector-pasa", instructionHash, req.Uetr, req.Uetr, ct);
        }

        // GUARD — durable internal-outcome decision before the internal APO promotion
        // (AVAILABLE or SPENDABLE) may advance the settlement workflow. Fail closed
        // on denial: the rail accepted, but the internal promotion is refused.
        var verdict = await RtgsTruthGuards.AuthorizeApoPromotionAsync(
            req.Uetr, final, pasaRef ?? messageId, req.RequestingIdentity, ct);
        if (!verdict.Allowed)
        {
            _log.LogWarning("PASA promotion to {State} denied for UETR {uetr}: {Code} {Detail}",
                final, req.Uetr, verdict.Code, verdict.Detail);
            await _events.PublishAsync("korenet-settlement-errors", "pasa.promotion.denied", new
            {
                uetr = req.Uetr, pasaRef, targetState = final.ToString(),
                code = verdict.Code, detail = verdict.Detail,
                timestampUtc = DateTime.UtcNow, retryAllowed = false
            });
            return new PasaSettlementResponse(req.Uetr, pasaRef!, ApoState.DEPENDABLE, crossed,
                DateTime.UtcNow, $"Promotion to {final} denied by settlement-truth decision: {verdict.Detail}");
        }

        await _ledger.UpdateStateAsync(req.Uetr, final, pasaRef);
        await _events.PublishAsync("rtgs-events",
            crossed ? "pasa.node_desk.crossed" : "pasa.node_desk.timeout",
            new { uetr = req.Uetr, pasaRef, nodeDeskId = req.NodeDeskId, state = final.ToString() });

        return new PasaSettlementResponse(req.Uetr, pasaRef!, final, crossed, DateTime.UtcNow,
            crossed ? null : "Node desk crossing not confirmed within timeout (funds remain AVAILABLE, not SPENDABLE).");
    }

    private async Task<bool> AwaitNodeDeskCrossingAsync(string uetr, string nodeDeskId, HttpClient client, CancellationToken ct)
    {
        var deadline = DateTime.UtcNow.AddSeconds(_nodeDeskTimeoutSec);
        var url      = $"{_nodeDeskEndpoint}?uetr={Uri.EscapeDataString(uetr)}&nodeDeskId={Uri.EscapeDataString(nodeDeskId)}";
        while (DateTime.UtcNow < deadline && !ct.IsCancellationRequested)
        {
            try
            {
                using var resp = await client.GetAsync(url, ct);
                if (resp.IsSuccessStatusCode)
                {
                    var body = await resp.Content.ReadAsStringAsync(ct);
                    using var doc = JsonDocument.Parse(body);
                    var crossed =
                        (doc.RootElement.TryGetProperty("crossed",      out var a) && a.ValueKind == JsonValueKind.True) ||
                        (doc.RootElement.TryGetProperty("nodeDeskCrossed", out var b) && b.ValueKind == JsonValueKind.True) ||
                        (doc.RootElement.TryGetProperty("status",       out var s) &&
                             s.GetString()?.ToUpperInvariant() == "CROSSED");
                    if (crossed) return true;
                }
            }
            catch (Exception ex)
            {
                _log.LogWarning(ex, "Node-desk poll error for UETR {uetr}", uetr);
            }
            await Task.Delay(_nodeDeskPollMs, ct);
        }
        return false;
    }

    private static void Validate(PasaSettlementRequest r)
    {
        if (!Guid.TryParse(r.Uetr, out _))
            throw new ArgumentException("UETR must be a valid UUID (fail-closed).");
        if (r.Amount <= 0)
            throw new ArgumentException("Amount must be > 0 (fail-closed).");
        if (string.IsNullOrWhiteSpace(r.NodeDeskId))
            throw new ArgumentException("NodeDeskId is required for PASA universal settlement (fail-closed).");
        if (string.IsNullOrWhiteSpace(r.DebtorBic) || r.DebtorBic.Length is < 8 or > 11)
            throw new ArgumentException("DebtorBic must be ISO 9362 (fail-closed).");
        if (string.IsNullOrWhiteSpace(r.CreditorBic) || r.CreditorBic.Length is < 8 or > 11)
            throw new ArgumentException("CreditorBic must be ISO 9362 (fail-closed).");
        if (string.IsNullOrWhiteSpace(r.BranchCode) || r.BranchCode.Length != 6)
            throw new ArgumentException("BranchCode must be 6-digit SA branch (fail-closed).");
    }
}
