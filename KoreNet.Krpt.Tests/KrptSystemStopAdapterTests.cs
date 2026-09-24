#if KRPT_SYSTEM_STOP_RUNTIME
using KoreNet.API.Messaging;
using KoreNet.Common.Krpt;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptSystemStopAdapterTests
{
    [Fact]
    public async Task Direct_host_shutdown_captures_signal_without_claiming_dispatch_execution()
    {
        var sink = new AuditSink();
        using var host = new HostBuilder().ConfigureServices(services =>
        {
            services.AddSingleton(Registry());
            services.AddSingleton(new KrptSystemStopHostContext("fixture-tenant", "fixture-service", "fixture-process"));
            services.AddSingleton<IKrptSystemStopAuditSink>(sink);
            services.AddSingleton<KrptSystemStopAdapter>();
            services.AddHostedService(services => services.GetRequiredService<KrptSystemStopAdapter>());
        }).Build();
        await host.StartAsync();
        var lifetime = host.Services.GetRequiredService<IHostApplicationLifetime>();
        Assert.False(lifetime.ApplicationStopping.IsCancellationRequested);
        await host.StopAsync();
        Assert.True(lifetime.ApplicationStopping.IsCancellationRequested);
        var adapter = host.Services.GetRequiredService<KrptSystemStopAdapter>();
        Assert.NotNull(adapter.LastResult);
        Assert.False(adapter.LastResult.Executed);
        Assert.Equal(KrptRefusalReason.ObserveMode, adapter.LastResult.Refusal);
        var audit = Assert.Single(sink.Events);
        Assert.Equal("HOST_STOP_DISPATCH_REFUSED", audit.Status);
        Assert.Equal("fixture-tenant", audit.TenantId);
        Assert.Equal("fixture-process", audit.EntityId);
        Assert.Equal(audit.SourceEventId, audit.CausationId);
        Assert.Equal(adapter.LastResult.CorrelationId, audit.CorrelationId);
    }

    [Fact]
    public async Task Missing_signal_is_not_a_stop_observation()
    {
        var lifetime = new Lifetime();
        var sink = new AuditSink();
        var adapter = Adapter(lifetime, sink);
        await adapter.StartAsync(default);
        await Assert.ThrowsAsync<InvalidOperationException>(() => adapter.StopAsync(default));
        Assert.Empty(sink.Events);
        Assert.Null(adapter.LastResult);
        Assert.Equal(0, lifetime.StopRequests);
    }

    private static KrptSystemStopAdapter Adapter(Lifetime lifetime, AuditSink sink) => new(
        lifetime, Registry(), new("fixture-tenant", "fixture-service", "fixture-process"), sink,
        NullLogger<KrptSystemStopHandler>.Instance, Options.Create(new HostOptions()));

    private static KrptTriggerRegistry Registry()
    {
        var directory = new DirectoryInfo(AppContext.BaseDirectory);
        while (directory is not null)
        {
            var path = Path.Combine(directory.FullName, "config", "krpt", "canonical-trigger-catalog.json");
            if (File.Exists(path)) return KrptTriggerRegistry.LoadFromFile(path);
            directory = directory.Parent;
        }
        throw new FileNotFoundException("Canonical KRPT catalog was not found.");
    }

    private sealed class Lifetime : IHostApplicationLifetime
    {
        public CancellationTokenSource Stopping { get; } = new();
        public CancellationToken ApplicationStarted => CancellationToken.None;
        public CancellationToken ApplicationStopping => Stopping.Token;
        public CancellationToken ApplicationStopped => CancellationToken.None;
        public int StopRequests { get; private set; }
        public void StopApplication()
        {
            StopRequests++;
            Stopping.Cancel();
        }
    }

    private sealed class AuditSink : IKrptSystemStopAuditSink
    {
        public List<KrptSystemStopAudit> Events { get; } = [];
        public Task PublishAsync(KrptSystemStopAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return Task.CompletedTask;
        }
    }
}
#endif