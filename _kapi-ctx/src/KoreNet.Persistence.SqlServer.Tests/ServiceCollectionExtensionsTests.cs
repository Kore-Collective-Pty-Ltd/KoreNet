using FluentAssertions;
using KoreNet.Persistence.SqlServer.Extensions;
using KoreNet.Persistence.SqlServer.Interceptors;
using KoreNet.Persistence.SqlServer.MultiTenancy;
using KoreNet.Persistence.SqlServer.Tests.TestSupport;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using Microsoft.Extensions.Options;
using Xunit;

namespace KoreNet.Persistence.SqlServer.Tests;

public class ServiceCollectionExtensionsTests
{
    private const string TestConnection =
        "Server=(local);Database=korenet_test;User Id=x;Password=x;Encrypt=False";

    private static readonly string[] ConnectionEnvVars =
    [
        "KORENET_SQL_CONNECTION_STRING",
        "AZURE_SQL_CONNECTION_STRING",
        "SQLSERVER_CONNECTION_STRING",
        "FABRIC_SQL_CONNECTION_STRING",
    ];

    private static IConfiguration EmptyConfig()
        => new ConfigurationBuilder().AddInMemoryCollection().Build();

    private static IConfiguration ConfigWithConnectionString(string name, string value)
        => new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?> { [$"ConnectionStrings:{name}"] = value })
            .Build();

    /// <summary>Clears every env var the resolver probes; restores on dispose.</summary>
    private static IDisposable ClearConnectionEnvVars()
    {
        var saved = ConnectionEnvVars
            .Select(n => (Name: n, Value: Environment.GetEnvironmentVariable(n)))
            .ToList();
        foreach (var (name, _) in saved)
            Environment.SetEnvironmentVariable(name, null);
        return new RestoreEnv(saved);
    }

    private sealed class RestoreEnv(List<(string Name, string? Value)> saved) : IDisposable
    {
        public void Dispose()
        {
            foreach (var (name, value) in saved)
                Environment.SetEnvironmentVariable(name, value);
        }
    }

    [Fact]
    public void AddKoreNetSqlServer_registers_context_interceptors_and_tenant_accessor()
    {
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddKoreNetSqlServer<DiTestDbContext>(
            ConfigWithConnectionString("SqlServerConnection", TestConnection));

        using var provider = services.BuildServiceProvider();

        provider.GetRequiredService<ITenantContextAccessor>()
            .Should().BeOfType<TenantContextAccessor>();

        using var scope = provider.CreateScope();
        scope.ServiceProvider.GetRequiredService<AuditInterceptor>().Should().NotBeNull();
        scope.ServiceProvider.GetRequiredService<DomainEventInterceptor>().Should().NotBeNull();
        scope.ServiceProvider.GetRequiredService<AuditStampingInterceptor>().Should().NotBeNull();
        scope.ServiceProvider.GetRequiredService<TenantEnforcementInterceptor>().Should().NotBeNull();
        scope.ServiceProvider.GetRequiredService<DiTestDbContext>().Should().NotBeNull();
    }

    [Fact]
    public void Tenant_accessor_is_registered_as_singleton()
    {
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddKoreNetSqlServer<DiTestDbContext>(
            ConfigWithConnectionString("SqlServerConnection", TestConnection));

        using var provider = services.BuildServiceProvider();
        var first = provider.GetRequiredService<ITenantContextAccessor>();
        using var scope = provider.CreateScope();
        var second = scope.ServiceProvider.GetRequiredService<ITenantContextAccessor>();

        second.Should().BeSameAs(first);
    }

    [Fact]
    public void AddKoreNetSqlServer_fails_closed_when_no_connection_string_resolves()
    {
        using var _ = ClearConnectionEnvVars();
        var services = new ServiceCollection();
        services.AddLogging();

        var act = () => services.AddKoreNetSqlServer<DiTestDbContext>(EmptyConfig());

        act.Should().Throw<InvalidOperationException>()
            .WithMessage("*SqlServerConnection*not found*");
    }

    [Fact]
    public void Options_connection_string_is_the_last_resort_fallback()
    {
        using var _ = ClearConnectionEnvVars();
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddKoreNetSqlServer<DiTestDbContext>(
            EmptyConfig(),
            configure: o => o.ConnectionString = TestConnection);

        using var provider = services.BuildServiceProvider();
        using var scope = provider.CreateScope();
        scope.ServiceProvider.GetRequiredService<DiTestDbContext>().Should().NotBeNull();
    }

    [Fact]
    public void Persistence_section_key_is_accepted_for_named_connection()
    {
        using var _ = ClearConnectionEnvVars();
        var config = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["Persistence:SqlServer:AlternateName"] = TestConnection,
            })
            .Build();

        var services = new ServiceCollection();
        services.AddLogging();
        services.AddKoreNetSqlServer<DiTestDbContext>(config, connectionStringName: "AlternateName");

        using var provider = services.BuildServiceProvider();
        using var scope = provider.CreateScope();
        scope.ServiceProvider.GetRequiredService<DiTestDbContext>().Should().NotBeNull();
    }

    [Fact]
    public void AddKoreNetSqlServerHealthCheck_registers_named_ready_db_check()
    {
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddDbContext<HealthCheckDbContext>(o => o.UseSqlServer(TestConnection));
        services.AddKoreNetSqlServerHealthCheck<HealthCheckDbContext>();

        using var provider = services.BuildServiceProvider();
        var registrations = provider
            .GetRequiredService<IOptions<HealthCheckServiceOptions>>()
            .Value.Registrations;

        registrations.Should().Contain(r => r.Name == "sqlserver");
        registrations.Single(r => r.Name == "sqlserver").Tags.Should()
            .Contain(["ready", "db"]);
    }
}
