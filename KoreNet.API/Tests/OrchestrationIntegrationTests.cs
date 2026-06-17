using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.Extensions.DependencyInjection;
using KoreNet.API.Services;
using System.Net.Http;
using System.Threading.Tasks;
using Xunit;

namespace KoreNet.API.Tests
{
    public class OrchestrationIntegrationTests : IClassFixture<TestWebApplicationFactory>
    {
        private readonly TestWebApplicationFactory _factory;
        private readonly HttpClient _client;

        public OrchestrationIntegrationTests(TestWebApplicationFactory factory)
        {
            _factory = factory;
            _client = factory.CreateClient(new WebApplicationFactoryClientOptions
            {
                AllowAutoRedirect = false
            });
        }

        [Fact]
        public async Task MetricsEndpoint_ShouldReturnPrometheusFormat()
        {
            var response = await _client.GetAsync("/metrics");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            
            Assert.Contains("# HELP", content);
            Assert.Contains("# TYPE", content);
        }

        [Fact]
        public async Task MetricsEndpoint_ShouldIncludeHttpMetrics()
        {
            await _client.GetAsync("/api/koreid/generate?type=Standard&entityType=corporate&verificationLevel=enhanced&legalName=Test%20Corp&jurisdiction=US");

            var response = await _client.GetAsync("/metrics");
            var content = await response.Content.ReadAsStringAsync();

            Assert.Contains("http_requests", content);
        }

        [Fact]
        public async Task ApiMetricsController_ShouldRedirectToMetricsEndpoint()
        {
            var response = await _client.GetAsync("/api/metrics");

            Assert.Equal(System.Net.HttpStatusCode.Redirect, response.StatusCode);
        }
    }
}
