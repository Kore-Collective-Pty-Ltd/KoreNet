using System.Net;
using System.Text;
using KoreOps.PNR.Module.Models;
using KoreOps.PNR.Module.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreOps.PNR.Module.Tests;

public sealed class PnrEmergencyPayrollPaymentRailExecutorTests
{
    [Fact]
    public async Task SendMt199Async_uses_swift_pacs_mt199_endpoint_by_default()
    {
        var handler = new CapturingHandler("{\"success\":true}");
        var executor = CreateExecutor(handler);

        var result = await executor.SendMt199Async(CreateRelease(), "PAYROLL ACK REQUEST", "MT199-001", CancellationToken.None);

        Assert.True(result.Success, result.Error);
        Assert.NotNull(handler.RequestUri);
        Assert.Equal("http://korenet-api.default.svc/api/v1/swift-pacs/mt199/generate", handler.RequestUri.ToString());
    }

    [Fact]
    public async Task ExecuteEftAsync_uses_transfer_domestic_eft_endpoint_by_default()
    {
        var handler = new CapturingHandler("{\"eftReference\":\"EFT-001\"}");
        var executor = CreateExecutor(handler);

        var result = await executor.ExecuteEftAsync(CreateRelease(), CreateEftLine(), "BATCH-001", CancellationToken.None);

        Assert.True(result.Success, result.Error);
        Assert.NotNull(handler.RequestUri);
        Assert.Equal("http://korenet-api.default.svc/api/Transfer/domestic-eft", handler.RequestUri.ToString());
    }

    [Fact]
    public async Task ExecutePacs008Async_uses_swift_pacs_generation_endpoint_by_default()
    {
        var handler = new CapturingHandler("{\"data\":{\"messageId\":\"PACS-001\",\"uetr\":\"UETR-001\"}}");
        var executor = CreateExecutor(handler);

        var result = await executor.ExecutePacs008Async(CreateRelease(), CreatePacsLine(), CancellationToken.None);

        Assert.True(result.Success, result.Error);
        Assert.NotNull(handler.RequestUri);
        Assert.Equal("http://korenet-api.default.svc/api/v1/swift-pacs/pacs008/generate", handler.RequestUri.ToString());
    }

    private static PnrEmergencyPayrollPaymentRailExecutor CreateExecutor(CapturingHandler handler)
    {
        var config = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["PnrEmergencyPayroll:KoreNetApiBaseUrl"] = "http://korenet-api.default.svc",
                ["PnrEmergencyPayroll:DryRun"] = "false"
            })
            .Build();

        return new PnrEmergencyPayrollPaymentRailExecutor(
            new HttpClient(handler) { BaseAddress = new Uri("http://korenet-api.default.svc") },
            config,
            NullLogger<PnrEmergencyPayrollPaymentRailExecutor>.Instance);
    }

    private static EmergencyPayrollRelease CreateRelease() => new()
    {
        TicketId = "0759d640-a6c3-4e2b-8332-69c649aac473",
        CorrelationId = Guid.NewGuid(),
        BatchName = "EMERGENCY PAYROLL",
        PayrollRosterHash = "00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff",
        SourceSsiRef = "INVESTEC-NOSTRO-MARJORIE-20B",
        SourceAccountLabel = "Investec Marjorie Nostro"
    };

    private static EmergencyPayrollPaymentLine CreateEftLine() => new()
    {
        BeneficiaryId = "EMP001",
        Amount = 100m,
        Currency = "ZAR",
        Rail = EmergencyPayrollRail.Eft,
        DestinationAccountNumber = "BENEFICIARY-ACCOUNT-TOKEN",
        DestinationAccountHolder = "EMP001",
        DestinationBankName = "Beneficiary Bank"
    };

    private static EmergencyPayrollPaymentLine CreatePacsLine() => new()
    {
        BeneficiaryId = "EMP002",
        Amount = 200m,
        Currency = "ZAR",
        Rail = EmergencyPayrollRail.Pacs008,
        BeneficiaryBic = "SBZAZAJJ",
        SsiRef = "BENEFICIARY-SSI-TOKEN"
    };

    private sealed class CapturingHandler : HttpMessageHandler
    {
        private readonly string _responseBody;

        public CapturingHandler(string responseBody)
        {
            _responseBody = responseBody;
        }

        public Uri? RequestUri { get; private set; }

        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            RequestUri = request.RequestUri;
            return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
            {
                Content = new StringContent(_responseBody, Encoding.UTF8, "application/json")
            });
        }
    }
}
