using System.Net;
using System.Text.Json;
using System.Text.Json.Serialization;
using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Feeds;
using KoreNet.Ksscp.Finality;
using KoreNet.Ksscp.Monetary;
using KoreNet.Ksscp.Onboarding;
using KoreNet.Ksscp.Status;
using KoreNet.Ksscp.Trust;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;
using Microsoft.Extensions.Logging;

namespace KoreNet.Ksscp.Functions;

/// <summary>
/// KSSCP platform endpoints (spec §49–54). Every route calls the same engines the
/// library exposes — the Functions host adds transport, not logic. All responses
/// carry the correlation id; denied/ambiguous requests return structured errors,
/// never silent 200s.
/// </summary>
public sealed class KsscpFunctions
{
    private static readonly JsonSerializerOptions Json = new()
    {
        PropertyNameCaseInsensitive = true,
        Converters = { new JsonStringEnumConverter() }
    };

    private readonly IKoreQuantumHandshake _handshake;
    private readonly IMonetaryLayerRouter _router;
    private readonly IEnumerable<IMonetaryTransport> _transports;
    private readonly IFinalityEvidenceGraph _graph;
    private readonly IFinalityConsensusEngine _consensus;
    private readonly IFinalityCertificateService _certificates;
    private readonly IBankNodeBootstrap _bootstrap;
    private readonly IKsscpCommandCenter _commandCenter;
    private readonly FeedSweepOrchestrator _feedSweep;
    private readonly IServiceProvider _services;
    private readonly ILogger<KsscpFunctions> _log;

    public KsscpFunctions(
        IKoreQuantumHandshake handshake,
        IMonetaryLayerRouter router,
        IEnumerable<IMonetaryTransport> transports,
        IFinalityEvidenceGraph graph,
        IFinalityConsensusEngine consensus,
        IFinalityCertificateService certificates,
        IBankNodeBootstrap bootstrap,
        IKsscpCommandCenter commandCenter,
        FeedSweepOrchestrator feedSweep,
        IServiceProvider services,
        ILogger<KsscpFunctions> log)
    {
        _handshake = handshake;
        _router = router;
        _transports = transports;
        _graph = graph;
        _consensus = consensus;
        _certificates = certificates;
        _bootstrap = bootstrap;
        _commandCenter = commandCenter;
        _feedSweep = feedSweep;
        _services = services;
        _log = log;
    }

    private static async Task<T?> ReadAsync<T>(HttpRequestData req)
        => await JsonSerializer.DeserializeAsync<T>(req.Body, Json);

    private static async Task<HttpResponseData> Respond(
        HttpRequestData req, HttpStatusCode status, object body)
    {
        var resp = req.CreateResponse(status);
        await resp.WriteAsJsonAsync(body);
        return resp;
    }

    private static string Correlation(HttpRequestData req)
        => req.Headers.TryGetValues("X-Correlation-Id", out var v)
            ? v.First() : Guid.NewGuid().ToString("N");

    /// <summary>POST /api/ksscp/handshake — the §22 institutional handshake.</summary>
    [Function("KsscpHandshake")]
    public async Task<HttpResponseData> Handshake(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "ksscp/handshake")] HttpRequestData req,
        CancellationToken ct)
    {
        var ctx = await ReadAsync<HandshakeContext>(req);
        if (ctx is null)
            return await Respond(req, HttpStatusCode.BadRequest,
                new { error = "handshake context required" });
        var verdict = await _handshake.ExecuteAsync(
            ctx with { CorrelationId = Correlation(req) }, ct);
        return await Respond(req,
            verdict.Result is HandshakeResult.Trusted or HandshakeResult.TrustedWithLimitations
                ? HttpStatusCode.OK : HttpStatusCode.Forbidden, verdict);
    }

    /// <summary>POST /api/ksscp/dispatch — dispatch an authorised monetary envelope (§23–24).</summary>
    [Function("KsscpDispatch")]
    public async Task<HttpResponseData> Dispatch(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "ksscp/dispatch")] HttpRequestData req,
        CancellationToken ct)
    {
        var envelope = await ReadAsync<MonetaryLayerEnvelope>(req);
        if (envelope is null)
            return await Respond(req, HttpStatusCode.BadRequest, new { error = "envelope required" });
        try
        {
            var proof = await _router.DispatchAsync(envelope, _transports, Correlation(req), ct);
            return await Respond(req, HttpStatusCode.Accepted, proof);
        }
        catch (InvalidOperationException ex)
        {
            return await Respond(req, HttpStatusCode.Forbidden, new { error = ex.Message });
        }
    }

    /// <summary>POST /api/ksscp/evidence — append internal corroborating evidence to the graph (§36). External authority requires a separate authenticated verifier.</summary>
    [Function("KsscpEvidence")]
    public async Task<HttpResponseData> Evidence(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "ksscp/evidence")] HttpRequestData req,
        CancellationToken ct)
    {
        var evidence = await ReadAsync<FinalityEvidence>(req);
        if (evidence is null || string.IsNullOrWhiteSpace(evidence.KoreId))
            return await Respond(req, HttpStatusCode.BadRequest,
                new { error = "evidence with koreId required" });

        if (evidence.AuthorityClass != EvidenceClass.H)
            return await Respond(req, HttpStatusCode.Forbidden,
                new { error = "Unverified evidence ingress accepts internal corroboration only; authenticated institutional evidence verification is required." });

        var appended = await _graph.AppendAsync(
            evidence with { CorrelationId = evidence.CorrelationId ?? Correlation(req) }, Correlation(req), ct);
        return await Respond(req, HttpStatusCode.Created, appended);
    }

    /// <summary>Service Bus trigger — evidence arriving on the ksscp-evidence topic as a serialized FinalityEvidence.</summary>
    [Function("KsscpEvidenceBus")]
    public async Task EvidenceBus(
        [ServiceBusTrigger("ksscp-evidence", Connection = "KSSCP_EVENTS_BUS_CONNECTION")] string body,
        CancellationToken ct)
    {
        var evidence = JsonSerializer.Deserialize<FinalityEvidence>(body, Json);
        if (evidence is null || string.IsNullOrWhiteSpace(evidence.KoreId))
            throw new InvalidOperationException(
                "ksscp-evidence message lacks a valid evidence record — abandoned for retry/dead-letter");
        if (evidence.AuthorityClass != EvidenceClass.H)
            throw new InvalidOperationException(
                "Unverified evidence authority rejected; authenticated institutional evidence verification is required. Retry/dead-letter under existing bus policy.");
        await _graph.AppendAsync(evidence, evidence.CorrelationId ?? evidence.KoreId, ct);
    }

    /// <summary>GET /api/ksscp/finality/{koreId} — current consensus verdict (§35/§46).</summary>
    [Function("KsscpFinality")]
    public async Task<HttpResponseData> Finality(
        [HttpTrigger(AuthorizationLevel.Function, "get", Route = "ksscp/finality/{koreId}")] HttpRequestData req,
        string koreId, CancellationToken ct)
    {
        var verdict = await _consensus.EvaluateAsync(koreId, ct);
        return await Respond(req, HttpStatusCode.OK, verdict);
    }

    /// <summary>POST /api/ksscp/finality/{koreId}/certificate — issue a §47 certificate (fails closed).</summary>
    [Function("KsscpCertificate")]
    public async Task<HttpResponseData> Certificate(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "ksscp/finality/{koreId}/certificate")] HttpRequestData req,
        string koreId, CancellationToken ct)
    {
        var request = await ReadAsync<CertificateRequest>(req)
            ?? new CertificateRequest();
        try
        {
            var cert = await _certificates.IssueAsync(
                koreId, request.Amount ?? "0", request.Currency ?? "",
                request.Jurisdiction ?? "", request.Rail ?? "",
                request.Originator, request.Beneficiary, ct: ct);
            return await Respond(req, HttpStatusCode.OK, cert);
        }
        catch (InvalidOperationException ex)
        {
            return await Respond(req, HttpStatusCode.Conflict, new { error = ex.Message });
        }
    }

    /// <summary>POST /api/ksscp/onboard — full bank-node bootstrap pipeline (§32).</summary>
    [Function("KsscpOnboard")]
    public async Task<HttpResponseData> Onboard(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "ksscp/onboard")] HttpRequestData req,
        CancellationToken ct)
    {
        var request = await ReadAsync<BankOnboardingRequest>(req);
        if (request is null)
            return await Respond(req, HttpStatusCode.BadRequest, new { error = "onboarding request required" });

        var result = await _bootstrap.BootstrapAsync(request, Correlation(req), ct);
        return await Respond(req,
            result.Activated ? HttpStatusCode.OK : HttpStatusCode.UnprocessableEntity, result);
    }

    /// <summary>GET /api/ksscp/feeds — every provisioned feed binding and its resolution state.</summary>
    [Function("KsscpFeedInventory")]
    public async Task<HttpResponseData> FeedInventory(
        [HttpTrigger(AuthorizationLevel.Function, "get", Route = "ksscp/feeds")] HttpRequestData req,
        CancellationToken ct)
        => await Respond(req, HttpStatusCode.OK, _feedSweep.Inventory().Select(r => new
        {
            bankCode = r.Binding.BankCode,
            bankName = r.Binding.BankName,
            jurisdiction = r.Binding.Jurisdiction,
            channel = r.Channel.Type,
            dimension = r.Binding.TruthDimension,
            state = r.State.ToString(),
            detail = r.Detail
        }));

    /// <summary>POST /api/ksscp/feed/sweep — sweep every provisioned binding (catalog) plus the env drop dir.</summary>
    [Function("KsscpFeedSweep")]
    public async Task<HttpResponseData> FeedSweep(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "ksscp/feed/sweep")] HttpRequestData req,
        CancellationToken ct)
    {
        var report = await _feedSweep.SweepAllAsync(Correlation(req), ct: ct);
        var legacy = await SweepLegacyDirAsync(req, ct);
        return await Respond(req, HttpStatusCode.OK, new { bindings = report, legacyDropDir = legacy });
    }

    /// <summary>POST /api/ksscp/feed/{bankCode}/sweep — sweep a single bank's bindings.</summary>
    [Function("KsscpFeedSweepBank")]
    public async Task<HttpResponseData> FeedSweepBank(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "ksscp/feed/{bankCode}/sweep")] HttpRequestData req,
        string bankCode, CancellationToken ct)
    {
        var report = await _feedSweep.SweepAllAsync(Correlation(req), bankCode, ct);
        if (report.Results.Count == 0)
            return await Respond(req, HttpStatusCode.NotFound,
                new { error = $"no feed binding for '{bankCode}'" });
        return await Respond(req, HttpStatusCode.OK, report);
    }

    /// <summary>Legacy env drop-dir sweep — used when a deployment mounts statements locally.</summary>
    private async Task<object?> SweepLegacyDirAsync(HttpRequestData req, CancellationToken ct)
    {
        var dir = Environment.GetEnvironmentVariable("KSSCP_STATEMENT_WATCH_DIR");
        if (string.IsNullOrWhiteSpace(dir))
            return null;

        var institution = Environment.GetEnvironmentVariable("KSSCP_FEED_INSTITUTION_ID");
        var jurisdiction = Environment.GetEnvironmentVariable("KSSCP_FEED_JURISDICTION");
        if (string.IsNullOrWhiteSpace(institution) || string.IsNullOrWhiteSpace(jurisdiction))
            return new { error = "KSSCP_FEED_INSTITUTION_ID / KSSCP_FEED_JURISDICTION not configured" };

        var feeds = (ITruthFeedService)_services.GetService(typeof(ITruthFeedService))!;
        var ledger = (LedgerTruthService)_services.GetService(typeof(LedgerTruthService))!;
        var source = new DirectoryStatementFeedSource(dir, ledger, feeds, new TruthFeedContext
        {
            InstitutionId = institution,
            SourceSystem = "ksscp-feeds",
            AuthorityClass = EvidenceClass.B,
            Jurisdiction = jurisdiction
        });
        return await source.SweepOnceAsync(Correlation(req), ct);
    }

    /// <summary>GET /api/ksscp/status — §54 command-center snapshot.</summary>
    [Function("KsscpStatus")]
    public async Task<HttpResponseData> Status(
        [HttpTrigger(AuthorizationLevel.Anonymous, "get", Route = "ksscp/status")] HttpRequestData req,
        CancellationToken ct)
        => await Respond(req, HttpStatusCode.OK, await _commandCenter.SnapshotAsync(ct));

    /// <summary>GET /api/ksscp/pairing/{pairingId}/manifest — emit the node manifest for a pairing.</summary>
    [Function("KsscpPairingManifest")]
    public async Task<HttpResponseData> PairingManifest(
        [HttpTrigger(AuthorizationLevel.Function, "get", Route = "ksscp/pairing/{pairingId}/manifest")] HttpRequestData req,
        string pairingId, CancellationToken ct)
    {
        var registries = (Registry.KsscpRegistries)_services.GetService(typeof(Registry.KsscpRegistries))!;
        var pairing = await registries.Trust.GetAsync(pairingId, ct);
        if (pairing is null)
            return await Respond(req, HttpStatusCode.NotFound, new { error = $"pairing {pairingId} not found" });
        if (!pairing.IsEffective(DateTimeOffset.UtcNow))
            return await Respond(req, HttpStatusCode.Gone,
                new { error = $"pairing {pairingId} is not effective" });
        return await Respond(req, HttpStatusCode.OK,
            PairingManifestExporter.FromPairing(pairing));
    }

    /// <summary>Health — identity only, no outbound I/O on a probe path.</summary>
    [Function("KsscpHealth")]
    public async Task<HttpResponseData> Health(
        [HttpTrigger(AuthorizationLevel.Anonymous, "get", Route = "ksscp/health")] HttpRequestData req,
        CancellationToken ct)
        => await Respond(req, HttpStatusCode.OK, new
        {
            status = "ok",
            service = "ksscp-functions",
            constitution = "trust-anchor + neutral-delegate; sovereignty preserved"
        });

    private sealed record CertificateRequest
    {
        public string? Amount { get; init; }
        public string? Currency { get; init; }
        public string? Jurisdiction { get; init; }
        public string? Rail { get; init; }
        public string? Originator { get; init; }
        public string? Beneficiary { get; init; }
    }

}
