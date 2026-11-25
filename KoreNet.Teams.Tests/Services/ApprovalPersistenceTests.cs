using Fabric.Data.Entities.Teams;
using KoreNet.Config.Options;
using KoreNet.Shared.Teams.Interfaces;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Teams.Extensions;
using KoreNet.Teams.Services;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using Moq;
using Xunit;

namespace KoreNet.Teams.Tests.Services;

public sealed class ApprovalPersistenceTests
{
    private const string Requester = "11111111-1111-4111-8111-111111111111";
    private const string TreasuryActor = "AAAAAAAA-AAAA-4AAA-8AAA-AAAAAAAAAAAA";
    private const string ComplianceActor = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb";
    [Fact]
    public async Task ReadinessFailsWhenPersistenceIsNotConfigured()
    {
        var services = new ServiceCollection();
        services.AddScoped<TeamsApprovalDbContext>(_ => throw new InvalidOperationException("unconfigured"));
        using var provider = services.BuildServiceProvider();
        var check = new TeamsApprovalPersistenceHealthCheck(provider.GetRequiredService<IServiceScopeFactory>());
        Assert.Equal(HealthStatus.Unhealthy, (await check.CheckHealthAsync(new HealthCheckContext())).Status);
    }

    private const string VerifiedConnection =
        "Host=db.example.com;Database=korenet_fabric;Username=u;Password=p;SSL Mode=VerifyFull";

    private static IReadOnlyCollection<string> RegisteredHealthChecks(params (string Key, string? Value)[] settings)
    {
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(settings.Select(s => new KeyValuePair<string, string?>(s.Key, s.Value))).Build();
        var services = new ServiceCollection();
        services.AddSingleton<IConfiguration>(configuration);
        services.AddLogging();
        services.AddTeamsIntegration(configuration);
        using var provider = services.BuildServiceProvider();
        return provider.GetRequiredService<IOptions<HealthCheckServiceOptions>>()
            .Value.Registrations.Select(registration => registration.Name).ToList();
    }

    // An approval database that was never configured must not gate readiness for the whole
    // service; #7357 shipped this gate unconditionally and made the API undeployable.
    [Fact]
    public void ApprovalReadinessGateIsNotRegisteredWhenPersistenceIsUnconfigured()
    {
        Assert.DoesNotContain("teams-approval-persistence",
            RegisteredHealthChecks(("ConnectionStrings:FabricDb", VerifiedConnection)));
        Assert.DoesNotContain("teams-approval-persistence",
            RegisteredHealthChecks(("Teams:ApprovalPersistence:ExpectedDatabase", "korenet_fabric")));
    }

    [Fact]
    public void ApprovalReadinessGateIsRegisteredWhenPersistenceIsConfigured()
    {
        Assert.Contains("teams-approval-persistence", RegisteredHealthChecks(
            ("ConnectionStrings:FabricDb", VerifiedConnection),
            ("Teams:ApprovalPersistence:ExpectedDatabase", "korenet_fabric")));
    }

    // Fail-closed must survive: configured but non-conformant still registers AND fails.
    [Fact]
    public async Task ConfiguredButInvalidApprovalPersistenceStillFailsClosed()
    {
        var settings = new (string, string?)[]
        {
            ("ConnectionStrings:FabricDb", "Host=db.example.com;Database=korenet_fabric;Username=u;Password=p;SSL Mode=Require"),
            ("Teams:ApprovalPersistence:ExpectedDatabase", "korenet_fabric"),
        };
        Assert.Contains("teams-approval-persistence", RegisteredHealthChecks(settings));

        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(settings.Select(s => new KeyValuePair<string, string?>(s.Item1, s.Item2))).Build();
        var services = new ServiceCollection();
        services.AddSingleton<IConfiguration>(configuration);
        services.AddLogging();
        services.AddTeamsIntegration(configuration);
        using var provider = services.BuildServiceProvider();
        var check = new TeamsApprovalPersistenceHealthCheck(provider.GetRequiredService<IServiceScopeFactory>());
        Assert.Equal(HealthStatus.Unhealthy, (await check.CheckHealthAsync(new HealthCheckContext())).Status);
    }
}