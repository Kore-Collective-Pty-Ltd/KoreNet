extern alias LedgerFinalityHost;

using System.Net;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using Microsoft.Extensions.Hosting;
using Fabric.Data.Data;
using Sentinel.LedgerFinality.Data;
using Sentinel.LedgerFinality.Services;
using Sentinel.LedgerFinality.Workers;
using Xunit;

namespace Sentinel.LedgerFinality.Tests.Integration;

public class RecoveryStartupTests
{
    [Fact]
    public async Task RecoveryStartsWithoutDatabaseAccessOrEnforcementServices()
    {
        using var factory = new RecoveryFactory { RejectDatabaseAccess = true };
        using var client = factory.CreateClient();
        using var response = await client.GetAsync("/health/live");

        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        Assert.Equal(0, factory.DatabaseAccesses);
        Assert.Equal(0, factory.Connections);
        Assert.DoesNotContain(factory.Services.GetServices<IHostedService>(),
            service => service is SlaEvaluatorWorker or ViolationProcessorWorker or PatternAnalysisWorker);
        using var scope = factory.Services.CreateScope();
        Assert.Null(scope.ServiceProvider.GetService<ISentinelAutoExecutionService>());
        Assert.Null(scope.ServiceProvider.GetService<IReplaySettlementService>());
        Assert.Null(scope.ServiceProvider.GetService<IHardSlaClockService>());
        Assert.Null(scope.ServiceProvider.GetService<ILedgerStateMachineService>());
        Assert.Null(scope.ServiceProvider.GetService<IEnforcementSwitchService>());
    }

    [Theory]
    [InlineData("GET", "/health", true, HttpStatusCode.OK)]
    [InlineData("HEAD", "/health", true, HttpStatusCode.OK)]
    [InlineData("GET", "/health/ready", true, HttpStatusCode.OK)]
    [InlineData("GET", "/health/ready", false, HttpStatusCode.ServiceUnavailable)]
    [InlineData("GET", "/health", false, HttpStatusCode.ServiceUnavailable)]
    public async Task RecoveryHealthUsesOnlyConnectivityCheck(
        string method, string path, bool connected, HttpStatusCode expected)
    {
        using var factory = new RecoveryFactory { Connected = connected };
        using var client = factory.CreateClient();
        using var request = new HttpRequestMessage(new HttpMethod(method), path);
        using var response = await client.SendAsync(request);

        Assert.Equal(expected, response.StatusCode);
        Assert.Equal("recovery", Assert.Single(response.Headers.GetValues("X-Sentinel-Startup-Mode")));
        Assert.True(response.Headers.CacheControl?.NoStore);
        Assert.Equal(1, factory.Connections);
    }

    [Theory]
    [InlineData("POST", "/health")]
    [InlineData("PUT", "/health/ready")]
    [InlineData("DELETE", "/health/live")]
    [InlineData("PATCH", "/api/replay")]
    [InlineData("GET", "/api/replay")]
    [InlineData("GET", "/health/ready/extra")]
    [InlineData("OPTIONS", "/health")]
    public async Task RecoveryRejectsEveryNonHealthRequestWithoutDatabaseAccess(string method, string path)
    {
        using var factory = new RecoveryFactory { RejectDatabaseAccess = true };
        using var client = factory.CreateClient();
        using var request = new HttpRequestMessage(new HttpMethod(method), path);
        using var response = await client.SendAsync(request);

        Assert.Equal(HttpStatusCode.ServiceUnavailable, response.StatusCode);
        Assert.Contains("SENTINEL_RECOVERY_STARTUP", await response.Content.ReadAsStringAsync());
        Assert.Equal(0, factory.DatabaseAccesses);
    }

    [Fact]
    public async Task RecoveryReadinessCancelsStalledConnectivityWithoutAffectingLiveness()
    {
        using var factory = new RecoveryFactory { StallConnection = true };
        using var client = factory.CreateClient();
        using var response = await client.GetAsync("/health/ready").WaitAsync(TimeSpan.FromSeconds(8));

        Assert.Equal(HttpStatusCode.ServiceUnavailable, response.StatusCode);
        Assert.True(factory.ConnectionCancelled);
        using var liveness = await client.GetAsync("/health/live");
        Assert.Equal(HttpStatusCode.OK, liveness.StatusCode);
        Assert.Equal(1, factory.Connections);
    }

    [Fact]
    public async Task ConfigurationReloadCannotEnableNormalStartup()
    {
        using var factory = new RecoveryFactory { RejectDatabaseAccess = true };
        using var client = factory.CreateClient();
        var configuration = factory.Services.GetRequiredService<IConfiguration>();
        configuration["LedgerFinality:RecoveryStartup"] = "false";
        ((IConfigurationRoot)configuration).Reload();
        using var response = await client.PostAsync("/health", null);

        Assert.Equal(HttpStatusCode.ServiceUnavailable, response.StatusCode);
        Assert.Equal("recovery", Assert.Single(response.Headers.GetValues("X-Sentinel-Startup-Mode")));
        Assert.Equal(0, factory.DatabaseAccesses);
    }

    [Theory]
    [InlineData("invalid")]
    [InlineData("")]
    [InlineData("1")]
    public void MalformedModeFailsBeforeDatabaseAccess(string mode)
    {
        using var factory = new RecoveryFactory { Mode = mode, RejectDatabaseAccess = true };
        var error = Assert.Throws<InvalidOperationException>(() => factory.CreateClient());
        Assert.Contains("RecoveryStartup", error.ToString());
        Assert.Equal(0, factory.DatabaseAccesses);
    }

    // Owner decision 8c3c954b86 ("Gate all remaining startup EF migrations behind
    // KORENET_STARTUP_MIGRATIONS"): normal startup no longer migrates by default;
    // schema is owned out-of-band by the idempotent SQL runner. Normal mode must
    // therefore start without touching the database facade when the gate is unset.
    [Theory]
    [InlineData(null)]
    [InlineData("false")]
    public void NormalStartupSkipsDatabaseInitializationUnlessMigrationGateEnabled(string? mode)
    {
        Assert.False(
            string.Equals(Environment.GetEnvironmentVariable("KORENET_STARTUP_MIGRATIONS"), "true", StringComparison.OrdinalIgnoreCase),
            "Precondition: KORENET_STARTUP_MIGRATIONS must be unset for this test.");

        using var factory = new RecoveryFactory { Mode = mode, RejectDatabaseAccess = true };
        using var client = factory.CreateClient();

        Assert.Equal(0, factory.DatabaseAccesses);
        Assert.Contains(factory.Services.GetServices<IHostedService>(), service => service is SlaEvaluatorWorker);
    }

    private sealed class RecoveryFactory : WebApplicationFactory<LedgerFinalityHost::Program>
    {
        public string? Mode { get; init; } = "true";
        public bool RejectDatabaseAccess { get; init; }
        public bool Connected { get; init; } = true;
        public bool StallConnection { get; init; }
        public bool ConnectionCancelled;
        public int DatabaseAccesses;
        public int Connections;

        protected override IHost CreateHost(IHostBuilder builder)
        {
            var settings = new Dictionary<string, string?>
            {
                ["LedgerFinality:AutoExecutionEnabled"] = "true",
                ["LedgerFinality:NoApprovalRequired"] = "true",
                ["ConnectionStrings:LedgerFinalityDb"] = "Host=127.0.0.1;Port=1;Database=recovery_test;Username=test"
            };
            if (Mode is not null)
            {
                settings["LedgerFinality:RecoveryStartup"] = Mode;
            }

            builder.ConfigureHostConfiguration(configuration => configuration.AddInMemoryCollection(settings));
            return base.CreateHost(builder);
        }

        protected override void ConfigureWebHost(IWebHostBuilder builder)
        {
            builder.UseEnvironment("Testing");
            builder.ConfigureServices(services =>
            {
                services.RemoveAll<LedgerFinalityDbContext>();
                services.AddScoped<LedgerFinalityDbContext>(_ => new ProbeDbContext(this));
                services.RemoveAll<FabricDbContext>();
                services.AddScoped<FabricDbContext>(_ => new ProbeFabricDbContext(this));
            });
        }
    }

    private sealed class ProbeDbContext(RecoveryFactory factory) : LedgerFinalityDbContext(
        new DbContextOptionsBuilder<LedgerFinalityDbContext>().UseInMemoryDatabase(Guid.NewGuid().ToString()).Options)
    {
        public override DatabaseFacade Database
        {
            get
            {
                Interlocked.Increment(ref factory.DatabaseAccesses);
                if (factory.RejectDatabaseAccess)
                {
                    throw new InvalidOperationException("TEST_DATABASE_ACCESS_BLOCKED");
                }

                return new ProbeDatabase(this, factory);
            }
        }

        public override int SaveChanges(bool acceptAllChangesOnSuccess) =>
            throw new InvalidOperationException("TEST_DATABASE_WRITE_BLOCKED");

        public override Task<int> SaveChangesAsync(bool acceptAllChangesOnSuccess, CancellationToken cancellationToken = default) =>
            throw new InvalidOperationException("TEST_DATABASE_WRITE_BLOCKED");
    }

    private sealed class ProbeFabricDbContext(RecoveryFactory factory) : FabricDbContext(
        new DbContextOptionsBuilder<FabricDbContext>().UseInMemoryDatabase(Guid.NewGuid().ToString()).Options)
    {
        public override DatabaseFacade Database
        {
            get
            {
                Interlocked.Increment(ref factory.DatabaseAccesses);
                if (factory.RejectDatabaseAccess)
                {
                    throw new InvalidOperationException("TEST_DATABASE_ACCESS_BLOCKED");
                }

                return new ProbeDatabase(this, factory);
            }
        }

        public override int SaveChanges(bool acceptAllChangesOnSuccess) =>
            throw new InvalidOperationException("TEST_DATABASE_WRITE_BLOCKED");

        public override Task<int> SaveChangesAsync(bool acceptAllChangesOnSuccess, CancellationToken cancellationToken = default) =>
            throw new InvalidOperationException("TEST_DATABASE_WRITE_BLOCKED");
    }

    private sealed class ProbeDatabase(DbContext context, RecoveryFactory factory) : DatabaseFacade(context)
    {
        public override async Task<bool> CanConnectAsync(CancellationToken cancellationToken = default)
        {
            Interlocked.Increment(ref factory.Connections);
            if (factory.StallConnection)
            {
                var pending = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
                using var registration = cancellationToken.Register(() =>
                {
                    factory.ConnectionCancelled = true;
                    pending.TrySetCanceled(cancellationToken);
                });
                return await pending.Task;
            }

            return factory.Connected;
        }
    }
}
