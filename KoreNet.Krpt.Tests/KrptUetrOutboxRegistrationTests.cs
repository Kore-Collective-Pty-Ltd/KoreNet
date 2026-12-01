using System.Security.Claims;
using KoreNet.API.Controllers;
using KoreNet.API.Messaging;
using KoreNet.Common.Krpt;
using KoreReconcile.Core.Validation;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging.Abstractions;
using MSTeamsNotification.Module.Services;
using KoreNet.Common.Persistence;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptUetrOutboxRegistrationTests
{
    [Fact]
    public void DefaultRegistersConcreteSynchronousSinkAndNoAcceptanceOrReplay()
    {
        var services = new ServiceCollection();
        services.AddKrptUetrAuditDelivery(Config(), _ => throw new InvalidOperationException("Transport must not be resolved at registration."));
        Assert.Single(services, descriptor => descriptor.ServiceType == typeof(KrptUetrAuditSink));
        Assert.Single(services, descriptor => descriptor.ServiceType == typeof(IKrptUetrAuditSink));
        Assert.DoesNotContain(services, descriptor => descriptor.ServiceType == typeof(KrptUetrAuditAcceptance) ||
            descriptor.ServiceType == typeof(KrptUetrOutboxAuditSink) || descriptor.ServiceType == typeof(IHostedService));
    }

    [Theory]
    [InlineData("Enabled", "true")]
    [InlineData("Enabled", "typo")]
    [InlineData("MaxAttempts", "0")]
    [InlineData("MaxAttempts", "11")]
    [InlineData("DeliveryTimeoutSeconds", "0")]
    [InlineData("DeliveryTimeoutSeconds", "31")]
    [InlineData("AttemptTimeoutSeconds", "5")]
    [InlineData("AttemptTimeoutSeconds", "121")]
    [InlineData("PollIntervalSeconds", "0")]
    [InlineData("PollIntervalSeconds", "301")]
    [InlineData("MaxAttempts", "infinite")]
    [InlineData("TenantId", "untrusted")]
    [InlineData("Mode", "DurableAcceptance")]
    [InlineData("Enabled:Nested", "true")]
    public void UnsafeConfigurationFailsBeforePartialRegistration(string key, string value)
    {
        var services = new ServiceCollection();
        Assert.Throws<InvalidOperationException>(() => services.AddKrptUetrAuditDelivery(Config(key, value), _ => null!));
        Assert.Empty(services);
    }

    [Fact]
    public void DuplicateInterfaceRegistrationIsNotSilentlyReplaced()
    {
        var services = new ServiceCollection();
        services.AddTransient<IKrptUetrAuditSink>(_ => null!);
        Assert.Throws<InvalidOperationException>(() => services.AddKrptUetrAuditDelivery(Config(), _ => null!));
        Assert.Single(services);
    }

    [Fact]
    public void BindingRejectsAbsentDatabaseOwnershipAndAmbiguousMappings()
    {
        using var noDatabase = KoreDb.CreateDataSource("Server=localhost", "sqlserver");
        using var source = KoreDb.CreateDataSource("Server=localhost;Database=isolated_contract_test", "sqlserver");
        var tenantId = Guid.NewGuid();
        var tenants = new Dictionary<string, Guid> { ["tenant-a"] = tenantId };
        Assert.Throws<ArgumentException>(() => new KrptUetrOutboxHostBinding(noDatabase, tenants, "test-contract"));
        Assert.Throws<ArgumentException>(() => new KrptUetrOutboxHostBinding(source, tenants, ""));
        Assert.Throws<ArgumentException>(() => new KrptUetrOutboxHostBinding(source, new Dictionary<string, Guid>(), "test-contract"));
        tenants.Add("tenant-b", tenantId);
        Assert.Throws<ArgumentException>(() => new KrptUetrOutboxHostBinding(source, tenants, "test-contract"));
    }

    [Fact]
    public void TenantBindingUsesExactlyOneAuthenticatedClaimAndSnapshotsMapping()
    {
        using var source = KoreDb.CreateDataSource("Server=localhost;Database=isolated_contract_test", "sqlserver");
        var tenantId = Guid.NewGuid();
        var mapping = new Dictionary<string, Guid> { ["tenant-a"] = tenantId };
        var binding = new KrptUetrOutboxHostBinding(source, mapping, "test-contract");
        mapping["tenant-a"] = Guid.NewGuid();
        Assert.Equal(tenantId, binding.ResolveTenant(Principal(true, "tenant-a")));
        Assert.Throws<UnauthorizedAccessException>(() => binding.ResolveTenant(Principal(false, "tenant-a")));
        Assert.Throws<UnauthorizedAccessException>(() => binding.ResolveTenant(Principal(true)));
        Assert.Throws<UnauthorizedAccessException>(() => binding.ResolveTenant(Principal(true, "tenant-a", "tenant-a")));
        Assert.Throws<UnauthorizedAccessException>(() => binding.ResolveTenant(Principal(true, "tenant-b")));
        Assert.Throws<UnauthorizedAccessException>(() => binding.ResolveTenant(Principal(true, "TENANT-A")));
        Assert.Throws<UnauthorizedAccessException>(() => binding.ResolveTenant(new ClaimsPrincipal(new ClaimsIdentity([new Claim("tid", "tenant-a")], "isolated-test"))));
    }

    internal static IConfiguration Config(string? key = null, string? value = null) =>
        new ConfigurationBuilder().AddInMemoryCollection(key is null ? [] :
            new Dictionary<string, string?> { [$"Krpt:Uetr:Outbox:{key}"] = value }).Build();

    internal static ClaimsPrincipal Principal(bool authenticated, params string[] tenants) => new(
        new ClaimsIdentity(tenants.Select(tenant => new Claim("tenant", tenant)), authenticated ? "isolated-test" : null));

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task DefaultControllerSuccessStillRequiresSynchronousAuditDelivery(bool failAudit)
    {
        var publisher = new Publisher { FailAudit = failAudit };
        var teams = new Teams();
        using var provider = CreateProvider(publisher, teams);
        var sink = Assert.IsType<KrptUetrAuditSink>(provider.GetRequiredService<IKrptUetrAuditSink>());
        var controller = new KrptUetrController(KrptConformanceTests.LoadRegistry(), sink,
            NullLogger<KrptUetrMatchedHandler>.Instance)
        {
            ControllerContext = new ControllerContext
            {
                HttpContext = new DefaultHttpContext { User = Principal(true, "tenant-a"), TraceIdentifier = "isolated-uetr-request" },
            },
        };
        var evidence = new KrptUetrObservation(null, "evidence-1", "source-1", "tenant-a", "entity-1", DateTimeOffset.UtcNow);
        if (failAudit)
        {
            var error = await Assert.ThrowsAsync<InvalidOperationException>(() => controller.Missing(evidence, default));
            Assert.DoesNotContain("private-transport-detail", error.ToString());
            Assert.Contains("korenet-infrastructure-errors", publisher.Topics);
            Assert.NotEmpty(teams.Alerts);
        }
        else
        {
            var response = await controller.Missing(evidence, default);
            Assert.True(Assert.IsType<KrptDispatchResult>(Assert.IsType<OkObjectResult>(response.Result).Value).Executed);
            Assert.NotEmpty(publisher.Topics);
        }
        Assert.Null(provider.GetService<KrptUetrAuditAcceptance>());
    }

    internal static ServiceProvider CreateProvider(Publisher publisher, Teams teams, KrptUetrOutboxHostBinding? binding = null)
    {
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Krpt:Uetr:TeamsChannelId"] = "isolated-test-channel",
            ["Krpt:Uetr:Outbox:Enabled"] = binding is null ? "false" : "true",
            ["Krpt:Uetr:Outbox:MaxAttempts"] = "2",
            ["Krpt:Uetr:Outbox:DeliveryTimeoutSeconds"] = "1",
            ["Krpt:Uetr:Outbox:AttemptTimeoutSeconds"] = "5",
            ["Krpt:Uetr:Outbox:PollIntervalSeconds"] = "1",
        }).Build();
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddSingleton<ITeamsNotificationService>(teams);
        services.AddKrptUetrAuditDelivery(configuration, _ => publisher, binding);
        return services.BuildServiceProvider(new ServiceProviderOptions { ValidateScopes = true, ValidateOnBuild = true });
    }

    internal sealed class Publisher : IEventPublisher
    {
        public List<string> Topics { get; } = [];
        public bool FailAudit { get; set; }
        public bool FailReporting { get; set; }

        public Task PublishAsync(string topic, object payload,
            System.Collections.Generic.IReadOnlyDictionary<string, object> applicationProperties,
            CancellationToken ct = default) => PublishAsync(topic, payload, ct);
        public Task PublishAsync(string topic, object payload, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            Topics.Add(topic);
            if (topic == "korenet-infrastructure-errors" ? FailReporting : FailAudit)
                throw new IOException("private-transport-detail");
            return Task.CompletedTask;
        }

        public Task<bool> HealthAsync(CancellationToken ct = default) => Task.FromResult(true);
    }

    internal sealed class Teams : ITeamsNotificationService
    {
        public List<TeamsAlert> Alerts { get; } = [];
        public bool Fail { get; set; }
        public Task<bool> SendAlertAsync(TeamsAlert alert)
        {
            Alerts.Add(alert);
            return Task.FromResult(!Fail);
        }
        public Task<bool> SendNotificationAsync(TeamsNotification notification) => throw new NotSupportedException();
        public Task<bool> SendAdaptiveCardAsync(AdaptiveCardNotification notification) => throw new NotSupportedException();
        public Task<IEnumerable<NotificationChannel>> GetChannelsAsync() => throw new NotSupportedException();
        public Task<bool> RegisterChannelAsync(ChannelRegistration registration) => throw new NotSupportedException();
        public Task<bool> RemoveChannelAsync(string channelId) => throw new NotSupportedException();
        public Task<bool> TestChannelAsync(string channelId) => throw new NotSupportedException();
        public Task<IEnumerable<NotificationTemplate>> GetTemplatesAsync() => throw new NotSupportedException();
        public Task<bool> CreateTemplateAsync(NotificationTemplate template) => throw new NotSupportedException();
        public Task<bool> UpdateTemplateAsync(NotificationTemplate template) => throw new NotSupportedException();
        public Task<bool> DeleteTemplateAsync(string templateId) => throw new NotSupportedException();
        public Task<NotificationHistory> GetNotificationHistoryAsync(DateTime from, DateTime to) => throw new NotSupportedException();
        public Task<NotificationStats> GetNotificationStatsAsync(DateTime from, DateTime to) => throw new NotSupportedException();
        public Task<bool> SendBatchNotificationsAsync(IEnumerable<TeamsNotification> notifications) => throw new NotSupportedException();
    }
}
