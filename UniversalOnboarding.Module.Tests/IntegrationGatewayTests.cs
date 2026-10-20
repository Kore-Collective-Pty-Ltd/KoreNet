using System.Net;
using System.Text;
using System.Text.Json.Nodes;
using FluentAssertions;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Services;
using UniversalOnboarding.Module.Services.Integrations;
using Xunit;

namespace UniversalOnboarding.Module.Tests;

public class IntegrationGatewayTests
{
    private sealed class StubHandler : HttpMessageHandler
    {
        private readonly HttpStatusCode _status;
        public int Calls;
        public Uri? LastUri;

        public StubHandler(HttpStatusCode status = HttpStatusCode.OK) { _status = status; }

        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct)
        {
            Calls++;
            LastUri = request.RequestUri;
            var json = "{\"ok\":true,\"ref\":\"REF-1\"}";
            return Task.FromResult(new HttpResponseMessage(_status)
            {
                Content = new StringContent(json, Encoding.UTF8, "application/json")
            });
        }
    }

    private static IConfiguration Config(bool configured = true) => new ConfigurationBuilder()
        .AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Integrations:koreid:BaseUrl"] = configured ? "https://koreid.example.test" : null,
            ["Integrations:korecrm:BaseUrl"] = configured ? "https://korecrm.example.test" : null,
            ["Integrations:academy:BaseUrl"] = configured ? "https://academy.example.test" : null,
        })
        .Build();

    private static OnboardingDbContext NewDb() => new(
        new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseInMemoryDatabase(Guid.NewGuid().ToString()).Options);

    [Fact]
    public void Unconfigured_Gateway_FailsClosed()
    {
        using var db = NewDb();
        var act = () => new KoreIdGateway(db, Config(configured: false), null!, new HttpClient(new StubHandler()));
        act.Should().Throw<InvalidOperationException>().WithMessage("*unconfigured*");
    }

    [Fact]
    public async Task Verify_PerformsRealCall_AndJournals()
    {
        using var db = NewDb();
        var handler = new StubHandler();
        var gw = new KoreIdGateway(db, Config(), null!, new HttpClient(handler));

        var result = await gw.VerifyAsync(
            new JsonObject { ["koreId"] = "KID-1" }, "corr-1", CancellationToken.None);

        handler.Calls.Should().Be(1);
        handler.LastUri!.ToString().Should().Be("https://koreid.example.test/api/identity/verify");
        result["ok"]!.GetValue<bool>().Should().BeTrue();

        var journal = await db.Set<IntegrationCallEntity>().SingleAsync();
        journal.Gateway.Should().Be("koreid");
        journal.Operation.Should().Be("verify");
        journal.Outcome.Should().Be("SUCCESS");
        journal.StatusCode.Should().Be(200);
        journal.CorrelationId.Should().Be("corr-1");
    }

    [Fact]
    public async Task Error_Response_StillJournals_WithStatusAndErrorBody()
    {
        using var db = NewDb();
        var handler = new StubHandler(HttpStatusCode.InternalServerError);
        var gw = new KoreCrmGateway(db, Config(), null!, new HttpClient(handler));

        var act = () => gw.UpsertPartyAsync(new JsonObject { ["name"] = "Acme" }, "corr-2", "ONB-1", CancellationToken.None);
        await act.Should().ThrowAsync<HttpRequestException>();

        var journal = await db.Set<IntegrationCallEntity>().SingleAsync();
        journal.Outcome.Should().Be("ERROR");
        journal.StatusCode.Should().Be(500);
        journal.OnboardingId.Should().Be("ONB-1");
    }

    [Fact]
    public async Task Academy_Completion_UsesGet()
    {
        using var db = NewDb();
        var handler = new StubHandler();
        var gw = new KoreAcademyGateway(db, Config(), null!, new HttpClient(handler));

        await gw.CompletionAsync("user@x", "PAY-101", "corr-3", CancellationToken.None);

        Uri.UnescapeDataString(handler.LastUri!.ToString()).Should()
            .Be("https://academy.example.test/api/completions/user@x/PAY-101");
        (await db.Set<IntegrationCallEntity>().SingleAsync()).Operation.Should().Be("completion");
    }

    [Fact]
    public async Task Status_ReportsConfigured_AndUnconfigured()
    {
        using var db = NewDb();
        var sp = new ServiceProviderStub();
        var svc = new IntegrationStatusService(db, Config(), sp);
        var status = System.Text.Json.JsonSerializer.Serialize(svc.Status());
        status.Should().Contain("\"configured\":true");

        var unconfigured = new IntegrationStatusService(db, Config(configured: false), sp);
        System.Text.Json.JsonSerializer.Serialize(unconfigured.Status())
            .Should().Contain("fail-closed");
    }

    private sealed class ServiceProviderStub : IServiceProvider
    {
        public object? GetService(Type serviceType) => null;
    }
}
