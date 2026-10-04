using FluentAssertions;
using KoreNet.Persistence.SqlServer.Abstractions;
using KoreNet.Persistence.SqlServer.Interceptors;
using KoreNet.Persistence.SqlServer.Tests.TestSupport;
using Microsoft.EntityFrameworkCore;
using Xunit;

namespace KoreNet.Persistence.SqlServer.Tests;

public class DomainEventInterceptorTests
{
    private static SubstrateDbContext NewContext()
    {
        var options = new DbContextOptionsBuilder<SubstrateDbContext>()
            .UseInMemoryDatabase($"events-{Guid.NewGuid()}")
            .AddInterceptors(new DomainEventInterceptor())
            .Options;
        return new SubstrateDbContext(options);
    }

    [Fact]
    public async Task Domain_events_are_drained_into_the_outbox()
    {
        await using var db = NewContext();
        var tenant = Guid.NewGuid();
        var widget = new TestWidget { Name = "alpha" };
        widget.SetTenant(tenant);
        var domainEvent = new WidgetCreatedDomainEvent(widget.Id);
        widget.Raise(domainEvent);

        db.Widgets.Add(widget);
        await db.SaveChangesAsync();

        var messages = await db.OutboxMessages.ToListAsync();
        messages.Should().HaveCount(1);

        var message = messages[0];
        message.TenantId.Should().Be(tenant);
        message.EventType.Should().Be("widget.created");
        message.Topic.Should().Be("payments-sa-events");
        message.CorrelationId.Should().Be(domainEvent.EventId.ToString());
        message.IdempotencyKey.Should().Be(domainEvent.EventId.ToString());
        message.Status.Should().Be(OutboxStatus.Pending);
    }

    [Fact]
    public async Task Outbox_payload_is_snake_case_json()
    {
        await using var db = NewContext();
        var widget = new TestWidget { Name = "alpha" };
        var domainEvent = new WidgetCreatedDomainEvent(widget.Id);
        widget.Raise(domainEvent);

        db.Widgets.Add(widget);
        await db.SaveChangesAsync();

        var message = await db.OutboxMessages.SingleAsync();
        message.Payload.Should().Contain("\"event_id\":\"" + domainEvent.EventId + "\"");
        message.Payload.Should().Contain("\"widget_id\":\"" + widget.Id + "\"");
        message.Payload.Should().Contain("\"event_type\":\"widget.created\"");
    }

    [Fact]
    public async Task Entity_event_queue_is_cleared_after_save()
    {
        await using var db = NewContext();
        var widget = new TestWidget { Name = "alpha" };
        widget.Raise(new WidgetCreatedDomainEvent(widget.Id));

        db.Widgets.Add(widget);
        await db.SaveChangesAsync();

        widget.DomainEvents.Should().BeEmpty();
    }

    [Fact]
    public async Task No_outbox_rows_when_nothing_was_raised()
    {
        await using var db = NewContext();
        db.Widgets.Add(new TestWidget { Name = "alpha" });
        await db.SaveChangesAsync();

        (await db.OutboxMessages.CountAsync()).Should().Be(0);
    }

    [Theory]
    [InlineData("transaction", "payments-sa-transactions")]
    [InlineData("compliance", "payments-sa-compliance")]
    [InlineData("settlement", "payments-sa-settlement")]
    [InlineData("visibility", "payments-sa-visibility")]
    [InlineData("other", "payments-sa-events")]
    public async Task Events_route_to_their_domain_topic(string kind, string expectedTopic)
    {
        await using var db = NewContext();
        var widget = new TestWidget { Name = "alpha" };
        IDomainEvent domainEvent = kind switch
        {
            "transaction" => new TransactionPostedEvent(Guid.NewGuid()),
            "compliance" => new ComplianceHoldAppliedEvent(Guid.NewGuid()),
            "settlement" => new SettlementReconciledEvent(Guid.NewGuid()),
            "visibility" => new VisibilityRefreshEvent(Guid.NewGuid()),
            _ => new WidgetCreatedDomainEvent(widget.Id),
        };
        widget.Raise(domainEvent);

        db.Widgets.Add(widget);
        await db.SaveChangesAsync();

        (await db.OutboxMessages.SingleAsync()).Topic.Should().Be(expectedTopic);
    }

    [Fact]
    public async Task Multiple_events_each_produce_an_outbox_row()
    {
        await using var db = NewContext();
        var widget = new TestWidget { Name = "alpha" };
        widget.Raise(new WidgetCreatedDomainEvent(widget.Id));
        widget.Raise(new SettlementReconciledEvent(Guid.NewGuid()));

        db.Widgets.Add(widget);
        await db.SaveChangesAsync();

        var messages = await db.OutboxMessages.OrderBy(m => m.EventType).ToListAsync();
        messages.Should().HaveCount(2);
        messages.Select(m => m.EventType).Should().Contain(["widget.created", "settlement.reconciled"]);
    }
}
