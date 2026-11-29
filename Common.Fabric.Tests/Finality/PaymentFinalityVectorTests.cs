using System.Net;
using System.Text;
using Common.Fabric.Finality;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace Common.Fabric.Tests.Finality;

public class PaymentFinalityVectorTests
{
    private static string Dim(string status) =>
        $"{{\"status\":\"{status}\",\"evidenceReferences\":[],\"sourceAuthority\":null,\"timestamp\":null," +
        $"\"verificationOutcome\":\"INCONCLUSIVE\",\"assurance\":\"NONE\",\"outstandingConditions\":[\"x\"],\"duplicatesCollapsed\":0}}";

    private static readonly string[] Names =
    {
        "instructionValidity", "instructionAcceptance", "bankProcessing", "interbankSettlement",
        "beneficiaryCredit", "ledgerReconciliation", "liquidityAvailability", "evidenceAuthenticity",
        "complianceAuthorization", "finalityAssessment",
    };

    private static string Vector(string finality, bool final, Func<string, string> status, string schema = "payment-finality-vector.v1") =>
        $"{{\"schemaVersion\":\"{schema}\",\"vectorId\":\"abc\",\"paymentId\":\"P1\",\"uetr\":null,\"bank\":\"default\"," +
        $"\"convergenceState\":\"PARTIALLY_CONVERGED\",\"finalityState\":\"{finality}\",\"final\":{(final ? "true" : "false")}," +
        "\"dimensions\":{" + string.Join(",", Names.Select(n => $"\"{n}\":{Dim(status(n))}")) + "}," +
        "\"escalations\":[],\"evaluatedAt\":\"2026-11-02T00:00:00Z\"}";

    private static async Task<PaymentFinalityLookup> Fetch(HttpStatusCode code, string body)
    {
        var http = new HttpClient(new Stub(code, body)) { BaseAddress = new Uri("http://pcf/") };
        return await new PaymentFinalityVectorClient(http, NullLogger<PaymentFinalityVectorClient>.Instance).GetAsync("P1");
    }

    [Fact]
    public async Task AllDimensionsLabelledVerifiedWithoutProof_AreNotFinalOrSpendable()
    {
        var lookup = await Fetch(HttpStatusCode.OK, Vector("FINAL", true, _ => "VERIFIED"));
        Assert.False(PaymentFinalityPolicy.IsFinal(lookup.Vector));
        Assert.False(PaymentFinalityPolicy.IsLiquiditySpendable(lookup.Vector));
    }

    [Fact]
    public async Task MismatchedPaymentIdentity_IsRejected()
    {
        var lookup = await Fetch(HttpStatusCode.OK,
            Vector("FINAL", true, _ => "VERIFIED").Replace("\"paymentId\":\"P1\"", "\"paymentId\":\"P2\""));
        Assert.Null(lookup.Vector);
        Assert.NotNull(lookup.Unavailable);
    }

    [Fact]
    public async Task MissingRequiredDimension_IsNotFinal()
    {
        var lookup = await Fetch(HttpStatusCode.OK, Vector("FINAL", true, _ => "VERIFIED"));
        var vector = lookup.Vector! with
        {
            ConvergenceState = "DELIVERY_FINAL",
            Dimensions = new Dictionary<string, FinalityDimension>
            {
                ["beneficiaryCredit"] = new("VERIFIED", new[] { "offline-ref" }, "BANK_CONFIRMED",
                    null, "PASS", "HIGH", Array.Empty<string>())
            }
        };
        Assert.False(PaymentFinalityPolicy.IsFinal(vector));
        Assert.False(PaymentFinalityPolicy.IsLiquiditySpendable(vector));
    }

    [Fact]
    public async Task ScenarioC_InternalPostedWithoutCreditEvidence_IsNotSpendable()
    {
        var lookup = await Fetch(HttpStatusCode.OK,
            Vector("NOT_FINAL", false, n => n is "beneficiaryCredit" or "liquidityAvailability" ? "PENDING_EVIDENCE" : "VERIFIED"));
        Assert.False(PaymentFinalityPolicy.IsFinal(lookup.Vector));
        Assert.False(PaymentFinalityPolicy.IsLiquiditySpendable(lookup.Vector));
        Assert.NotEmpty(PaymentFinalityPolicy.OutstandingConditions(lookup.Vector, "beneficiaryCredit"));
    }

    [Fact]
    public async Task ScenarioE_DisputedSettlement_BlocksSpendability()
    {
        var lookup = await Fetch(HttpStatusCode.OK,
            Vector("DISPUTED", false, n => n is "interbankSettlement" or "finalityAssessment" ? "DISPUTED" : "VERIFIED"));
        Assert.False(PaymentFinalityPolicy.IsLiquiditySpendable(lookup.Vector));
        Assert.False(PaymentFinalityPolicy.IsFinal(lookup.Vector));
    }

    [Fact]
    public async Task FinalFlagWithUnverifiedDimension_IsNotFinal()
    {
        var lookup = await Fetch(HttpStatusCode.OK, Vector("FINAL", true, n => n == "evidenceAuthenticity" ? "INSUFFICIENT_EVIDENCE" : "VERIFIED"));
        Assert.False(PaymentFinalityPolicy.IsFinal(lookup.Vector));
    }

    [Theory]
    [InlineData(HttpStatusCode.ServiceUnavailable, "{}")]
    [InlineData(HttpStatusCode.OK, "not json")]
    [InlineData(HttpStatusCode.OK, "{\"schemaVersion\":\"v0\",\"dimensions\":{}}")]
    public async Task ScenarioB_UnavailableOrUnknownVector_FailsClosed(HttpStatusCode code, string body)
    {
        var lookup = await Fetch(code, body);
        Assert.Null(lookup.Vector);
        Assert.NotNull(lookup.Unavailable);
        Assert.False(PaymentFinalityPolicy.IsLiquiditySpendable(lookup.Vector));
        Assert.Equal("finality vector unavailable", Assert.Single(PaymentFinalityPolicy.OutstandingConditions(null, "liquidityAvailability")));
    }

    private sealed class Stub(HttpStatusCode code, string body) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            Assert.EndsWith("/payments/P1/finality-vector", request.RequestUri!.AbsolutePath);
            return Task.FromResult(new HttpResponseMessage(code) { Content = new StringContent(body, Encoding.UTF8, "application/json") });
        }
    }
}
