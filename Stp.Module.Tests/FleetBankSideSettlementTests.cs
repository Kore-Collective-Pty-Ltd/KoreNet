using System.Globalization;
using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Stp.Module.Fleet;
using Stp.Module.Models;
using Xunit;

namespace Stp.Module.Tests;

public class FleetBankSideSettlementTests
{
    private const string LickKey = "fleet-test-lick-key";

    [Fact]
    public async Task CORE_BANKING_PRESERTTLEMENT_USES_CORE_CONTRACT_AND_VALID_LICK_SIGNATURE()
    {
        string? capturedBody = null;
        var handler = new DelegateHandler(async (req, ct) =>
        {
            capturedBody = req.Content is null ? null : await req.Content.ReadAsStringAsync(ct);
            return JsonResponse(HttpStatusCode.OK,
                "{\"success\":true,\"transactionId\":\"TX-CORE-1\",\"postingState\":\"POSTED\"}");
        });
        using var client = new HttpClient(handler);
        var poster = CreatePoster(client);
        var transfer = StpFixtures.BankTransfer();

        var receipt = await poster.PostPresettlementAsync(transfer, default);

        Assert.Equal("TX-CORE-1", receipt.PostingId);
        Assert.StartsWith("CORE_BANKING:", receipt.Channel);
        Assert.NotNull(capturedBody);

        using var doc = JsonDocument.Parse(capturedBody!);
        var root = doc.RootElement;
        var operation = StpOpKinds.Presettlement.ToLowerInvariant();
        var executionId = $"{transfer.IdempotencyKey}-{operation}";
        Assert.Equal("DEBIT", root.GetProperty("postingType").GetString());
        Assert.Equal($"{transfer.PaymentId}:{operation}", root.GetProperty("paymentId").GetString());
        Assert.Equal(executionId, root.GetProperty("executionId").GetString());
        Assert.Equal(executionId, root.GetProperty("bookingInstructionId").GetString());
        Assert.Equal("infinity-nostro-facility", root.GetProperty("accountId").GetString());
        Assert.Equal("settlement-in-transit", root.GetProperty("counterpartyAccount").GetString());

        var lickTimestamp = root.GetProperty("lickTimestamp").GetInt64();
        var valueDate = root.GetProperty("valueDate").GetDateTime();
        var reference = $"{StpOpKinds.Presettlement}:{transfer.PaymentId}";
        var remittance = $"{StpOpKinds.Presettlement} {transfer.PaymentId} corr {transfer.CorrelationId}";
        var lickPayload = string.Join('|',
            "infinity-nostro-facility",
            root.GetProperty("amount").GetRawText(),
            transfer.Currency,
            "DEBIT",
            valueDate.ToString("O", CultureInfo.InvariantCulture),
            reference,
            "stp-settlement-pipeline",
            "settlement-in-transit",
            transfer.Beneficiary.LegalName,
            remittance,
            executionId,
            string.Empty);
        Assert.Equal(ExpectedLickSignature(lickPayload, lickTimestamp),
            root.GetProperty("lickSignature").GetString());
    }

    [Theory]
    [InlineData("DUPLICATE_COMPLETED", "REJECTED")]
    [InlineData("INDETERMINATE_RESUBMISSION_BLOCKED", "REJECTED")]
    [InlineData(null, "PENDING")]
    [InlineData(null, "UNKNOWN")]
    public async Task CORE_BANKING_AMBIGUOUS_OUTCOME_NEVER_FALLS_BACK(string? rejectReason, string state)
    {
        var calls = 0;
        var reason = rejectReason is null ? "" : $"\"rejectReason\":\"{rejectReason}\",";
        var handler = new DelegateHandler((req, ct) =>
        {
            calls++;
            var body = "{\"success\":false," + reason + "\"postingState\":\"" + state + "\"}";
            return Task.FromResult(JsonResponse(HttpStatusCode.BadRequest, body));
        });
        using var client = new HttpClient(handler);
        var poster = CreatePoster(client);
        var transfer = StpFixtures.BankTransfer();

        await Assert.ThrowsAsync<InvalidOperationException>(() => poster.PostPresettlementAsync(transfer, default));
        Assert.Equal(1, calls); // no GL/DLT failover after an indeterminate core posting
    }

    [Fact]
    public void PYTHON_CANONICAL_JSON_SERIALIZES_TEMPORAL_VALUES_AS_JSON_STRINGS()
    {
        var dateTime = new DateTime(2026, 1, 2, 3, 4, 5, 678, DateTimeKind.Utc);
        var offset = new DateTimeOffset(2026, 1, 2, 3, 4, 5, 678, TimeSpan.Zero);

        var json = FleetHttp.ToPythonCanonicalJson(new { dateTime, offset });
        using var doc = JsonDocument.Parse(json);

        Assert.Equal(dateTime, doc.RootElement.GetProperty("dateTime").GetDateTime());
        Assert.Equal(offset, doc.RootElement.GetProperty("offset").GetDateTimeOffset());
    }

    private static FleetBankSidePoster CreatePoster(HttpClient client)
    {
        var cfg = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["KORE_LICK_HMAC_KEY"] = LickKey
            })
            .Build();
        var http = new FleetHttp(new SingleClientFactory(client), cfg);
        var options = Options.Create(new FleetOptions
        {
            CoreBankingConnectorsUrl = "http://core-connectors.test",
            BankSideConnectorId = "temenos-test"
        });
        return new FleetBankSidePoster(http, options, NullLogger<FleetBankSidePoster>.Instance);
    }

    private static string ExpectedLickSignature(string payload, long timestamp)
    {
        using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(LickKey));
        var sig = hmac.ComputeHash(Encoding.UTF8.GetBytes($"{payload}\n{timestamp}"));
        return Convert.ToHexString(sig).ToLowerInvariant();
    }

    private static HttpResponseMessage JsonResponse(HttpStatusCode status, string body) =>
        new(status) { Content = new StringContent(body, Encoding.UTF8, "application/json") };

    private sealed class DelegateHandler(
        Func<HttpRequestMessage, CancellationToken, Task<HttpResponseMessage>> handler) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken) =>
            handler(request, cancellationToken);
    }

    private sealed class SingleClientFactory(HttpClient client) : IHttpClientFactory
    {
        public HttpClient CreateClient(string name) => client;
    }
}
