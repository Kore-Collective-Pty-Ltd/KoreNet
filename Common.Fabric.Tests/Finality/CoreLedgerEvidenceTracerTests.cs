using System.Net;
using System.Text;
using Common.Fabric.Finality;
using Common.Fabric.Finality.NostroFfc;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace Common.Fabric.Tests.Finality;

public class CoreLedgerEvidenceTracerTests
{
    private const string FullChain = """
    {
      "schema": "coreledger-trace-evidence.v1",
      "trace": { "paymentId": "KNP-1", "correlationId": "corr-1", "uetr": "uetr-1" },
      "routeRules": { "ruleId": "NOSTRO-FFC", "ruleVersion": "1.0.0", "requiresDltCommit": false },
      "instruction": { "instructionId": "INS-1", "instructionHash": "h", "amount": 1000, "currency": "USD",
                       "ffcBeneficiaryAccount": "BEN-ACC", "ffcReference": "FFC-REF", "accountPairingReference": "P" },
      "dispatch": { "dispatchReference": "TRN-1", "destinationProxy": "proxy", "dispatchedAtUtc": "2026-12-07T10:00:00Z", "correlationId": "corr-1" },
      "returns": [],
      "bookingA": { "bookingReference": "BA-1", "servicedAccount": "NOSTRO", "amount": 1000, "currency": "USD", "valueDate": "2026-12-07",
                    "ffcReference": "FFC-REF", "booked": true, "reconciledToNostroMirror": true, "issuer": "CORR", "authenticated": true }
      BOOKING_B
    }
    """;

    private const string BookingB = """
      ,"bookingB": { "bookingReference": "BB-1", "beneficiaryAccount": "BEN-ACC", "amount": 1000, "currency": "USD", "valueDate": "2026-12-07",
                    "ffcReference": "FFC-REF", "linkedBookingAReference": "BA-1", "booked": true, "issuer": "BEN", "authenticated": true },
      "availability": { "reference": "AV-1", "availableAmount": 1000, "currency": "USD", "holdOutstanding": false, "issuer": "BEN", "authenticated": true },
      "reconciliation": { "reconciliationId": "LT-1", "reconciled": true, "undispositionedContradictions": [] },
      "ull": { "reference": "ULL-1", "status": "PaymentFinalityVerified", "decisionHash": null }
    """;

    private sealed class StaticSource(string name, TraceSourceState state, string? json = null) : ICoreLedgerTraceSource
    {
        public string Name => name;
        public Task<TraceSourceResult> ReadAsync(string reference, CancellationToken ct = default) =>
            Task.FromResult(json is null
                ? new TraceSourceResult(name, state, null, null)
                : TraceJson_Parse(name, json));
    }

    private static TraceSourceResult TraceJson_Parse(string name, string json)
    {
        var dir = Directory.CreateTempSubdirectory();
        File.WriteAllText(Path.Combine(dir.FullName, "x.json"), json);
        var r = new EvidenceDirectoryTraceSource(dir.FullName).ReadAsync("x").GetAwaiter().GetResult();
        dir.Delete(true);
        return r with { Source = name };
    }

    private sealed class Pcf(PaymentFinalityLookup lookup) : IPaymentFinalityVectorClient
    {
        public Task<PaymentFinalityLookup> GetAsync(string paymentId, CancellationToken cancellationToken = default) => Task.FromResult(lookup);
    }

    private static CoreLedgerEvidenceTracer Tracer(IPaymentFinalityVectorClient? pcf, params ICoreLedgerTraceSource[] sources) =>
        new(sources, pcf, NullLogger<CoreLedgerEvidenceTracer>.Instance);

    [Fact]
    public async Task BookingAOnly_ReportsNostroFundedFfcPending()
    {
        var t = Tracer(null, new StaticSource("file", TraceSourceState.Found, FullChain.Replace("BOOKING_B", "")));
        var r = await t.TraceAsync("uetr-1");
        Assert.Equal("Nostro funded · FFC pending", r.StrongestSupportedStatus);
        Assert.True(r.Dimensions["bookingA"].Present);
        Assert.False(r.Dimensions["bookingB"].Present);
        Assert.False(r.Dimensions["dlt"].Present);
        Assert.Equal(TraceSourceState.NotConfigured, r.Pcf.State);
        Assert.True(r.ReadOnly);
    }

    [Fact]
    public async Task FullChain_IsFinal()
    {
        var t = Tracer(null, new StaticSource("file", TraceSourceState.Found, FullChain.Replace("BOOKING_B", BookingB)));
        var r = await t.TraceAsync("uetr-1");
        Assert.Equal("Payment finality verified", r.StrongestSupportedStatus);
        Assert.Equal(LedgerFinalityDecisionKind.FINAL, r.Decision!.Decision);
        Assert.Empty(r.Conflicts);
    }

    [Fact]
    public async Task UllOverclaim_IsConflict()
    {
        var t = Tracer(null, new StaticSource("file", TraceSourceState.Found,
            FullChain.Replace("BOOKING_B", ""","ull": { "reference": "ULL-1", "status": "PaymentFinalityVerified", "decisionHash": null }""")));
        var r = await t.TraceAsync("uetr-1");
        Assert.Equal("Nostro funded · FFC pending", r.StrongestSupportedStatus);
        Assert.Contains(r.Conflicts, c => c.StartsWith("ULL records PaymentFinalityVerified"));
    }

    [Fact]
    public async Task NoEvidence_ReportsNoEvidence()
    {
        var t = Tracer(null, new StaticSource("file", TraceSourceState.NotFound), new StaticSource("http", TraceSourceState.Unavailable));
        var r = await t.TraceAsync("uetr-x");
        Assert.Equal("No evidence", r.StrongestSupportedStatus);
        Assert.Null(r.Decision);
        Assert.Contains(r.Missing, m => m.StartsWith("trace key"));
    }

    [Fact]
    public async Task MissingRouteRules_AppliesStrictRules()
    {
        var json = FullChain.Replace("BOOKING_B", BookingB)
            .Replace("""  "routeRules": { "ruleId": "NOSTRO-FFC", "ruleVersion": "1.0.0", "requiresDltCommit": false },""", "");
        var r = await Tracer(null, new StaticSource("file", TraceSourceState.Found, json)).TraceAsync("uetr-1");
        Assert.Equal("UNSPECIFIED-STRICT", r.Decision!.RuleId);
        Assert.NotEqual(LedgerFinalityDecisionKind.FINAL, r.Decision.Decision);
    }

    [Fact]
    public async Task SourceDisagreement_IsConflict()
    {
        var a = FullChain.Replace("BOOKING_B", "");
        var b = a.Replace("\"BA-1\"", "\"BA-2\"");
        var r = await Tracer(null,
            new StaticSource("file", TraceSourceState.Found, a), new StaticSource("http", TraceSourceState.Found, b)).TraceAsync("uetr-1");
        Assert.Contains(r.Conflicts, c => c.StartsWith("bookingA: file and http disagree"));
        Assert.Equal("file", r.Dimensions["bookingA"].Source);
    }

    [Fact]
    public async Task PcfFinalWithoutChain_IsConflict()
    {
        var vector = new PaymentFinalityVector(PaymentFinalityPolicy.SchemaVersion, "V-1", "KNP-1", "uetr-1", "DELIVERY_FINAL", "FINAL", true,
            new[] { "instructionValidity", "instructionAcceptance", "bankProcessing", "interbankSettlement", "beneficiaryCredit", "ledgerReconciliation", "liquidityAvailability", "evidenceAuthenticity", "complianceAuthorization", "finalityAssessment" }.ToDictionary(d => d,
                _ => new FinalityDimension("VERIFIED", new[] { "ev" }, "BANK_ATTESTED", null, "PASS", "HIGH", Array.Empty<string>())),
            Array.Empty<string>());
        var r = await Tracer(new Pcf(new PaymentFinalityLookup(vector, null)),
            new StaticSource("file", TraceSourceState.Found, FullChain.Replace("BOOKING_B", ""))).TraceAsync("uetr-1");
        Assert.True(r.Pcf.PolicyFinal);
        Assert.Contains(r.Conflicts, c => c.StartsWith("PCF reports FINAL"));
        Assert.Equal("Nostro funded · FFC pending", r.StrongestSupportedStatus);
    }

    [Theory]
    [InlineData("../etc/passwd")]
    [InlineData("a/b")]
    public async Task DirectorySource_RejectsUnsafeReferences(string reference)
    {
        var r = await new EvidenceDirectoryTraceSource(Path.GetTempPath()).ReadAsync(reference);
        Assert.Equal(TraceSourceState.Unavailable, r.State);
    }

    [Fact]
    public async Task DirectorySource_RejectsWrongSchema()
    {
        var dir = Directory.CreateTempSubdirectory();
        try
        {
            File.WriteAllText(Path.Combine(dir.FullName, "u.json"), """{ "schema": "other" }""");
            var r = await new EvidenceDirectoryTraceSource(dir.FullName).ReadAsync("u");
            Assert.Equal(TraceSourceState.Unavailable, r.State);
            Assert.Equal(TraceSourceState.NotConfigured, (await new EvidenceDirectoryTraceSource(null).ReadAsync("u")).State);
        }
        finally { dir.Delete(true); }
    }

    private sealed class RecordingHandler(HttpStatusCode code, string body) : HttpMessageHandler
    {
        public List<HttpRequestMessage> Requests { get; } = new();
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct)
        {
            Requests.Add(request);
            return Task.FromResult(new HttpResponseMessage(code) { Content = new StringContent(body, Encoding.UTF8, "application/json") });
        }
    }

    [Fact]
    public async Task HttpSource_IsGetOnly_AndMapsStatuses()
    {
        var ok = new RecordingHandler(HttpStatusCode.OK, FullChain.Replace("BOOKING_B", ""));
        var r = await new HttpEvidenceTraceSource(new HttpClient(ok), "https://evidence.local/trace/{reference}").ReadAsync("uetr-1");
        Assert.Equal(TraceSourceState.Found, r.State);
        var req = Assert.Single(ok.Requests);
        Assert.Equal(HttpMethod.Get, req.Method);
        Assert.Equal("https://evidence.local/trace/uetr-1", req.RequestUri!.ToString());

        var nf = new HttpEvidenceTraceSource(new HttpClient(new RecordingHandler(HttpStatusCode.NotFound, "")), "https://e/{reference}");
        Assert.Equal(TraceSourceState.NotFound, (await nf.ReadAsync("u")).State);
        var err = new HttpEvidenceTraceSource(new HttpClient(new RecordingHandler(HttpStatusCode.BadGateway, "")), "https://e/{reference}");
        Assert.Equal(TraceSourceState.Unavailable, (await err.ReadAsync("u")).State);
        Assert.Equal(TraceSourceState.NotConfigured, (await new HttpEvidenceTraceSource(new HttpClient(ok), null).ReadAsync("u")).State);
    }
}
