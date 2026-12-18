using System.Net;
using System.Text;
using System.Text.Json;
using Common.Fabric.Audit;
using KoreNet.API.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class PayShapCreditAcknowledgementTests
{
    private sealed class SwitchResponseHandler(string? defect) : HttpMessageHandler
    {
        public int Calls { get; private set; }

        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            Calls++;
            using var submitted = JsonDocument.Parse(await request.Content!.ReadAsStringAsync(cancellationToken));
            var fields = new Dictionary<string, object?>
            {
                ["txnId"] = "switch-issued-reference",
                ["uetr"] = submitted.RootElement.GetProperty("uetr").GetString(),
                ["status"] = "ACCEPTED"
            };
            if (defect == "mismatch") fields["uetr"] = Guid.Empty.ToString();
            else if (defect == "blank") fields["txnId"] = " ";
            else if (defect == "null") fields["txnId"] = null;
            else if (defect == "numeric") fields["status"] = 200;
            else if (defect is not null) fields.Remove(defect);
            return new HttpResponseMessage(HttpStatusCode.OK)
            {
                Content = new StringContent(JsonSerializer.Serialize(fields), Encoding.UTF8, "application/json")
            };
        }
    }

    private static BankservAfricaPayShapConnector Connector(HttpClient client) => new(
        client, NullLogger<BankservAfricaPayShapConnector>.Instance,
        new Mock<IAuditTrail>().Object,
        new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["PayShap:ApiKey"] = "offline-test-key",
            ["PayShap:ApiSecret"] = "offline-test-secret",
            ["PayShap:BankBic"] = "TESTZAJJ"
        }).Build());

    [Theory]
    [InlineData("txnId")]
    [InlineData("uetr")]
    [InlineData("status")]
    [InlineData("mismatch")]
    [InlineData("blank")]
    [InlineData("null")]
    [InlineData("numeric")]
    public async Task IncompleteOrMismatchedAcknowledgementDoesNotInventAcceptance(string defect)
    {
        using var handler = new SwitchResponseHandler(defect);
        using var client = new HttpClient(handler) { BaseAddress = new Uri("https://switch.invalid") };
        var exception = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Connector(client).SubmitCreditTransferAsync(new PayShapPaymentRequest { Amount = 1.00m }, CancellationToken.None));
        Assert.Contains("UNKNOWN", exception.Message);
        Assert.Contains("do not retry", exception.Message);
        Assert.Equal(1, handler.Calls);
    }

    [Fact]
    public async Task PreservesSwitchValuesWithoutInventingSettlementStatus()
    {
        using var handler = new SwitchResponseHandler(null);
        using var client = new HttpClient(handler) { BaseAddress = new Uri("https://switch.invalid") };
        var result = await Connector(client).SubmitCreditTransferAsync(
            new PayShapPaymentRequest { Amount = 1.00m }, CancellationToken.None);
        Assert.Equal("switch-issued-reference", result.TxnId);
        Assert.Equal("ACCEPTED", result.Status);
        Assert.Equal(string.Empty, result.SettlementStatus);
        Assert.True(Guid.TryParse(result.Uetr, out _));
        Assert.Equal(1, handler.Calls);
    }
}