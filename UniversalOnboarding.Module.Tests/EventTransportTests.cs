using System.Text.Json.Nodes;
using FluentAssertions;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Services;
using Xunit;

namespace UniversalOnboarding.Module.Tests;

/// <summary>
/// §51 event transport: journal transport persistence, fail-closed provider
/// resolution, publisher retry/poison semantics and the delivery journal.
/// </summary>
public class EventTransportTests : IDisposable
{
    private readonly OnboardingDbContext _db;
    private readonly AuditFabric _fabric;
    private readonly LifecycleEventService _events;

    public EventTransportTests()
    {
        var options = new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseInMemoryDatabase($"event-transport-test-{Guid.NewGuid()}")
            .Options;
        _db = new OnboardingDbContext(options);
        _fabric = new AuditFabric(_db, new DsmHasher());
        _events = new LifecycleEventService(_db, _fabric);
    }

    public void Dispose() => _db.Dispose();

    private static IConfiguration Config(Dictionary<string, string?> values)
        => new ConfigurationBuilder().AddInMemoryCollection(values).Build();

    private async Task<LifecycleEventEntity> PublishAsync(string correlationId = "COR-1")
        => await _events.PublishAsync("DSMGenerated", "OB-1", "TEN-1", correlationId,
            new JsonObject { ["detail"] = "test" });

    // ---------------- factory ----------------

    [Fact]
    public void Factory_UnsetProvider_FailsClosed()
    {
        var factory = new EventTransportFactory(_db, Config(new()));

        var act = () => factory.Create();
        act.Should().Throw<InvalidOperationException>()
            .WithMessage("*EventTransport:Provider*");
    }

    [Fact]
    public void Factory_UnknownProvider_FailsClosed()
    {
        var factory = new EventTransportFactory(_db,
            Config(new() { ["EventTransport:Provider"] = "kafka" }));

        var act = () => factory.Create();
        act.Should().Throw<InvalidOperationException>()
            .WithMessage("*Unknown EventTransport:Provider*");
    }

    [Fact]
    public void Factory_ServiceBusWithoutConnection_FailsClosed()
    {
        var factory = new EventTransportFactory(_db,
            Config(new() { ["EventTransport:Provider"] = "servicebus" }));

        var act = () => factory.Create();
        act.Should().Throw<InvalidOperationException>()
            .WithMessage("*connection string*");
    }

    [Fact]
    public void Factory_JournalProvider_Resolves()
    {
        var factory = new EventTransportFactory(_db,
            Config(new() { ["EventTransport:Provider"] = "journal" }));

        using var transport = factory.Create();
        transport.Name.Should().Be("journal");
    }

    // ---------------- journal transport ----------------

    [Fact]
    public async Task JournalTransport_ReturnsJournalDestination()
    {
        var evt = await PublishAsync();
        using var transport = new JournalEventTransport(_db);

        var result = await transport.PublishAsync(evt, CancellationToken.None);

        result.Destination.Should().Be("audit.event_deliveries");
        result.MessageId.Should().Be($"jrnl-{evt.Id}-{evt.Attempts}");
    }

    // ---------------- publisher drain ----------------

    private OutboxPublisherService Publisher(IServiceProvider sp, IConfiguration cfg)
        => new(sp, cfg, NullLogger<OutboxPublisherService>.Instance);

    private IServiceProvider ScopeProvider(IConfiguration cfg, EventTransportFactory? factoryOverride = null)
    {
        var services = new ServiceCollection();
        services.AddSingleton(cfg);
        services.AddSingleton(_db);
        services.AddScoped(_ => new AuditFabric(_db, new DsmHasher()));
        services.AddScoped<LifecycleEventService>();
        services.AddScoped<EventTransportFactory>(_ => factoryOverride ?? new EventTransportFactory(_db, cfg));
        return services.BuildServiceProvider();
    }

    /// <summary>Factory whose transport always throws — exercises the poison path.</summary>
    private sealed class ThrowingFactory : EventTransportFactory
    {
        public ThrowingFactory(OnboardingDbContext db, IConfiguration cfg) : base(db, cfg) { }

        public override IEventTransport Create() => new ThrowingTransport();

        private sealed class ThrowingTransport : IEventTransport
        {
            public string Name => "servicebus";
            public Task<EventPublishResult> PublishAsync(LifecycleEventEntity evt, CancellationToken ct)
                => throw new InvalidOperationException("broker unreachable");
            public void Dispose() { }
        }
    }

    [Fact]
    public async Task Drain_NoProvider_Idles_EventsStayPending()
    {
        await PublishAsync();
        var cfg = Config(new());
        var publisher = Publisher(ScopeProvider(cfg), cfg);

        await publisher.DrainOnceAsync(CancellationToken.None);

        (await _db.LifecycleEvents.SingleAsync()).PublishStatus.Should().Be("pending");
        _db.Set<EventDeliveryEntity>().Should().BeEmpty();
    }

    [Fact]
    public async Task Drain_JournalProvider_JournalsDelivery_AndMarksPublished()
    {
        var evt = await PublishAsync();
        var cfg = Config(new() { ["EventTransport:Provider"] = "journal" });
        var publisher = Publisher(ScopeProvider(cfg), cfg);

        await publisher.DrainOnceAsync(CancellationToken.None);

        var stored = await _db.LifecycleEvents.SingleAsync();
        stored.PublishStatus.Should().Be("published");
        stored.Attempts.Should().Be(1);

        var delivery = await _db.Set<EventDeliveryEntity>().SingleAsync();
        delivery.EventId.Should().Be(evt.Id);
        delivery.Transport.Should().Be("journal");
        delivery.Outcome.Should().Be("JOURNALED");
        delivery.Destination.Should().Be("audit.event_deliveries");
    }

    [Fact]
    public async Task Drain_TransportFailure_ResetsPending_ThenPoisons()
    {
        await PublishAsync();
        var cfg = Config(new()
        {
            ["EventTransport:Provider"] = "journal",
            ["EventTransport:MaxAttempts"] = "2"
        });
        var sp = ScopeProvider(cfg, new ThrowingFactory(_db, cfg));
        var publisher = Publisher(sp, cfg);

        // Attempt 1 — claim marks published, send throws → reset to pending.
        await publisher.DrainOnceAsync(CancellationToken.None);
        var stored = await _db.LifecycleEvents.SingleAsync();
        stored.PublishStatus.Should().Be("pending");
        stored.Attempts.Should().Be(1);
        (await _db.Set<EventDeliveryEntity>().SingleAsync()).Outcome.Should().Be("FAILED");

        // Attempt 2 — ceiling reached → failed (poison).
        await publisher.DrainOnceAsync(CancellationToken.None);
        stored = await _db.LifecycleEvents.SingleAsync();
        stored.PublishStatus.Should().Be("failed");
        stored.Attempts.Should().Be(2);
        (await _events.FailedCountAsync()).Should().Be(1);
    }

    [Fact]
    public async Task MarkPublishFailed_ResetsPending_UntilCeiling()
    {
        var evt = await PublishAsync();

        // Each cycle: claim (attempts+1, published) → failure resets to pending.
        await _events.ClaimBatchAsync(10, "test", CancellationToken.None);
        (await _events.MarkPublishFailedAsync(evt.Id, "boom", maxAttempts: 3))
            .Should().Be("pending");
        await _events.ClaimBatchAsync(10, "test", CancellationToken.None);
        (await _events.MarkPublishFailedAsync(evt.Id, "boom", maxAttempts: 3))
            .Should().Be("pending");
        await _events.ClaimBatchAsync(10, "test", CancellationToken.None);
        (await _events.MarkPublishFailedAsync(evt.Id, "boom", maxAttempts: 3))
            .Should().Be("failed");
    }
}
