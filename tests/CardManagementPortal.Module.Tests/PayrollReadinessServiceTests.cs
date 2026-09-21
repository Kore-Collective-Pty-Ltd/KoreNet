using System.Net;
using CardManagementPortal.Module.Services;
using Microsoft.Extensions.Configuration;
using Xunit;

namespace CardManagementPortal.Module.Tests;

public sealed class PayrollReadinessServiceTests
{
    [Fact]
    public async Task AggregatesOnlyCountsAndStatusesFromCrm()
    {
        var responses = new Dictionary<string, string>
        {
            ["/api/payroll/config"] = "{\"payroll_config_locked\":true,\"purpose_code\":\"SALA\"}",
            ["/api/v1/payroll/roster/export?status=ACTIVE&limit=1&page=1"] = "{\"total\":12,\"employees\":[{\"full_name\":\"must-not-leak\"}]}",
            ["/api/payroll/benefits/summary"] = "{\"schemes\":[{\"scheme_code\":\"MED\"}]}",
            ["/api/payroll/m365-status"] = "{\"total\":12,\"provisioned\":11,\"pending\":1,\"pending_employees\":[{\"email\":\"must-not-leak@example.test\"}]}",
            ["/api/payroll/runs"] = "{\"runs\":[{\"run_ref\":\"PR-1\"}]}"
        };
        var service = CreateService(responses);

        var result = await service.GetAsync(CancellationToken.None);

        Assert.Equal("crm-portal", result.Source);
        Assert.Equal(5, result.Tiles.Count);
        Assert.Equal("DEGRADED", result.Tiles.Single(tile => tile.Id == "mailer-readiness").Status);
        Assert.DoesNotContain("must-not-leak", System.Text.Json.JsonSerializer.Serialize(result));
    }

    [Fact]
    public async Task MissingCredentialFailsClosedBeforeCrmCall()
    {
        var service = new PayrollReadinessService(new Factory(new HttpClient(new Handler([]))), new ConfigurationBuilder().Build());

        await Assert.ThrowsAsync<PayrollReadinessException>(() => service.GetAsync(CancellationToken.None));
    }

    [Fact]
    public async Task MissingAuditRecordsBlocksOverallReadiness()
    {
        var service = CreateService(new Dictionary<string, string>
        {
            ["/api/payroll/config"] = "{\"payroll_config_locked\":true}",
            ["/api/v1/payroll/roster/export?status=ACTIVE&limit=1&page=1"] = "{\"total\":1,\"employees\":[]}",
            ["/api/payroll/benefits/summary"] = "{\"schemes\":[{}]}",
            ["/api/payroll/m365-status"] = "{\"total\":1,\"provisioned\":1,\"pending\":0}",
            ["/api/payroll/runs"] = "{\"runs\":[]}"
        });

        var result = await service.GetAsync(CancellationToken.None);

        Assert.Equal("BLOCKED", result.Tiles.Single(tile => tile.Id == "receipt-audit").Status);
        Assert.Equal("BLOCKED", result.Tiles.Single(tile => tile.Id == "payroll-readiness").Status);
    }

    private static PayrollReadinessService CreateService(Dictionary<string, string> responses)
    {
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["CRM_PAYROLL_SERVICE_KEY"] = "test-service-key"
        }).Build();
        return new PayrollReadinessService(new Factory(new HttpClient(new Handler(responses)) { BaseAddress = new Uri("http://crm.test/") }), configuration);
    }

    private sealed class Factory(HttpClient client) : IHttpClientFactory { public HttpClient CreateClient(string name) => client; }

    private sealed class Handler(Dictionary<string, string> responses) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            Assert.Equal("test-service-key", request.Headers.GetValues("X-KoreNet-Service-Key").Single());
            var path = request.RequestUri!.PathAndQuery;
            return Task.FromResult(responses.TryGetValue(path, out var body)
                ? new HttpResponseMessage(HttpStatusCode.OK) { Content = new StringContent(body) }
                : new HttpResponseMessage(HttpStatusCode.NotFound));
        }
    }
}