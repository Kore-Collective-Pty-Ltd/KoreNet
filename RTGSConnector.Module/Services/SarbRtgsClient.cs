using System.Net;
using System.Net.Http.Headers;
using System.Text;
using System.Xml.Linq;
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
        _endpoint = cfg["SARB_RTGS_ENDPOINT"]
                 ?? Environment.GetEnvironmentVariable("SARB_RTGS_ENDPOINT")
                 ?? "https://samos.resbank.co.za/rtgs/pacs008";
        _clientId = cfg["SARB_RTGS_CLIENT_ID"]
                 ?? Environment.GetEnvironmentVariable("SARB_RTGS_CLIENT_ID");
    }

    public async Task<SarbRtgsResponse> SubmitAsync(SarbRtgsRequest req, CancellationToken ct = default)
    {
        Validate(req);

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

        await _events.PublishAsync("rtgs-events", "sarb.rtgs.submitted", new
        {
            uetr = req.Uetr, messageId, state = ApoState.VISIBLE.ToString(), lick
        });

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
            resp = await client.SendAsync(httpReq, ct);
        }
        catch (Exception ex)
        {
            _log.LogError(ex, "SARB RTGS transport error for UETR {uetr}", req.Uetr);
            // A transport failure may occur after remote acceptance. Never infer rejection.
            await _ledger.UpdateStateAsync(req.Uetr, ApoState.UNKNOWN);
            throw new InvalidOperationException("SARB RTGS transport outcome UNKNOWN; reconcile; do not redispatch.", ex);
        }

        var body = await resp.Content.ReadAsStringAsync(ct);

        if (resp.StatusCode is HttpStatusCode.Unauthorized or HttpStatusCode.Forbidden)
        {
            await _ledger.UpdateStateAsync(req.Uetr, ApoState.FAILED);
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
            await _events.PublishAsync("korenet-settlement-errors", "sarb.rtgs.acknowledgement.unknown", new
            {
                correlationId = req.Uetr, causationId = req.Uetr, timestampUtc = DateTime.UtcNow,
                eventType = "sarb.rtgs.acknowledgement.unknown", severity = "HIGH",
                source = "rtgs-connector", outcome = "UNKNOWN", retryAllowed = false
            });
            throw new InvalidOperationException("SARB RTGS acknowledgement invalid; outcome UNKNOWN; do not retry.", ex);
        }

        if (!resp.IsSuccessStatusCode || string.Equals(statusCode, "RJCT", StringComparison.OrdinalIgnoreCase))
        {
            await _ledger.UpdateStateAsync(req.Uetr, ApoState.FAILED, samosRef);
            await _events.PublishAsync("rtgs-events", "sarb.rtgs.rejected", new
            {
                uetr = req.Uetr, samosRef, statusCode, rejectReason
            });
            return new SarbRtgsResponse(req.Uetr, samosRef, ApoState.FAILED,
                statusCode, DateTime.UtcNow, rejectReason ?? $"HTTP {(int)resp.StatusCode}");
        }

        // ACSP = accepted settlement in process; ACSC = accepted settlement completed
        var newState = statusCode?.ToUpperInvariant() switch
        {
            "ACSC" => ApoState.DEPENDABLE,  // rail completion does not establish beneficiary credit or availability
            "ACSP" => ApoState.DEPENDABLE,
            _      => throw new InvalidOperationException("Unsupported RTGS acknowledgement status.")
        };
        await _ledger.UpdateStateAsync(req.Uetr, newState, samosRef);
        await _events.PublishAsync("rtgs-events", "sarb.rtgs.settled", new
        {
            uetr = req.Uetr, samosRef, statusCode, state = newState.ToString(), beneficiaryCreditVerified = false, retryAllowed = false
        });

        return new SarbRtgsResponse(req.Uetr, samosRef, newState,
            statusCode, DateTime.UtcNow);
    }

    private static void Validate(SarbRtgsRequest r)
    {
        if (!Guid.TryParse(r.Uetr, out _))
            throw new ArgumentException("UETR must be a valid UUID (fail-closed).");
        if (string.IsNullOrWhiteSpace(r.CreditorAccount) || string.IsNullOrWhiteSpace(r.DebtorAccount))
            throw new ArgumentException("Debtor and creditor accounts are required (fail-closed).");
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
}
