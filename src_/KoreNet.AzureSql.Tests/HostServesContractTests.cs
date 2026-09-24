using Grpc.Core;
using Grpc.Net.Client;
using KoreNet.AzureSql;
using KoreNet.AzureSql.Grpc;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using FluentAssertions;
using Xunit;

namespace KoreNet.AzureSql.Tests;

/// <summary>
/// Binds a real generated client to the real host over HTTP/2.
/// </summary>
/// <remarks>
/// <see cref="HostRegistrationTests"/> matches text, which passed against a
/// <c>Program.cs</c> that did not compile. This exercises the whole pipeline -
/// channel, routing, service, EF - so "it serves" is demonstrated, not asserted.
/// </remarks>
public sealed class HostServesContractTests
    : IClassFixture<HostServesContractTests.HostFixture>
{
    private readonly HostFixture _fixture;

    public HostServesContractTests(HostFixture fixture) => _fixture = fixture;

    public sealed class HostFixture : WebApplicationFactory<Program>
    {
        private readonly string _store = $"host-{Guid.NewGuid():N}";

        protected override void ConfigureWebHost(IWebHostBuilder builder)
        {
            // Program.cs fails closed on a missing key, so it must be present for
            // the host to build. The registration below replaces the provider, so
            // no connection is ever opened against it.
            Environment.SetEnvironmentVariable(
                "KORENET_SQL_CONNECTION_STRING",
                "Server=tcp:unused,1433;Database=unused;Encrypt=True;");

            builder.UseEnvironment("Development");
            builder.ConfigureServices(services =>
            {
                // Removing only DbContextOptions leaves the SqlServer provider
                // services behind, and EF then refuses two providers in one
                // container. The whole EF block has to go before re-registering.
                var efRegistrations = services
                    .Where(d => d.ServiceType.Namespace?.StartsWith(
                        "Microsoft.EntityFrameworkCore", StringComparison.Ordinal) == true)
                    .ToList();

                foreach (var registration in efRegistrations)
                {
                    services.Remove(registration);
                }

                services.RemoveAll<KoreNetSqlDbContext>();
                services.AddDbContext<KoreNetSqlDbContext>(o =>
                    o.UseInMemoryDatabase(_store));
            });
        }

        public GrpcChannel Channel() => GrpcChannel.ForAddress(
            ClientOptions.BaseAddress,
            new GrpcChannelOptions { HttpHandler = Server.CreateHandler() });
    }

    private KoreNetDataService.KoreNetDataServiceClient Client()
        => new(_fixture.Channel());

    [Fact]
    public async Task Mapped_service_answers_a_real_rpc()
    {
        var response = await Client().ListBankStatementsAsync(
            new ListBankStatementsRequest { BankBic = "FIRNZAJJ", Limit = 10 });

        // An empty store answering is the proof: the call reached the service and
        // came back, rather than failing UNIMPLEMENTED as the dead contract did.
        response.Should().NotBeNull();
        response.Statements.Should().BeEmpty();
        response.TotalCount.Should().Be(0);
    }

    [Fact]
    public async Task Unknown_statement_is_not_found_rather_than_an_empty_success()
    {
        var call = Client().GetBankStatementAsync(new GetBankStatementRequest
        {
            BankBic = "FIRNZAJJ",
            StatementId = "does-not-exist",
        });

        var ex = await Assert.ThrowsAsync<RpcException>(async () => await call);

        // A miss reported as a successful empty record is how a reconciliation
        // gap becomes invisible.
        ex.StatusCode.Should().Be(StatusCode.NotFound);
    }

    [Fact]
    public async Task Readiness_is_served_and_names_its_verdict()
    {
        var response = await _fixture.CreateClient().GetAsync("/readyz");
        var body = await response.Content.ReadAsStringAsync();

        // The in-memory provider is not relational, so there is no connection to
        // open and READY is not meaningful here. What matters is that the
        // endpoint answers and says why - the thing a bare bool hid in-cluster.
        ((int)response.StatusCode).Should().BeOneOf(200, 503);
        body.Should().Contain("azure-sql");

        if ((int)response.StatusCode == 503)
        {
            body.Should().Contain("reason");
            body.Should().Contain("detail");
        }
    }
}
