using Fabric.Data.Data;
using Fabric.Data.Entities.Ops;
using Microsoft.EntityFrameworkCore;
using Xunit;
using KoreNet.Common.Persistence;

namespace KoreNet.API.Tests;

/// <summary>
/// OpsControlPlaneGrpcService.IngestEvent reads event_dedupe by IdempotencyKey and inserts when the
/// read finds nothing. Those two steps are not atomic, so two concurrent deliveries can both pass the
/// read and both insert. Only a unique index makes the sequence safe.
///
/// DedupeHash being unique is not sufficient: it is derived from EventType, KoreId and CorrelationId,
/// so it cannot separate two deliveries that carry the same caller-supplied IdempotencyKey but differ
/// in CorrelationId - which is exactly the case the API's idempotency contract is meant to cover.
/// </summary>
public sealed class EventDedupeIdempotencyIndexTests
{
    private static FabricDbContext CreateContext()
    {
        // Model building does not open a connection; the string only selects the provider.
        var options = new DbContextOptionsBuilder<FabricDbContext>()
            .UseKoreDb("Host=localhost;Database=model_only;Username=none;Password=none")
            .Options;
        return new FabricDbContext(options);
    }

    [Fact]
    public void IdempotencyKeyIsUniqueOnEventDedupe()
    {
        using var db = CreateContext();
        var entity = db.Model.FindEntityType(typeof(EventDedupeEntity));
        Assert.NotNull(entity);

        var index = entity!.GetIndexes()
            .SingleOrDefault(i => i.Properties.Count == 1
                                  && i.Properties[0].Name == nameof(EventDedupeEntity.IdempotencyKey));

        Assert.NotNull(index);
        Assert.True(index!.IsUnique,
            "IngestEvent branches on IdempotencyKey, so a non-unique index leaves the check-then-insert racing.");
    }

    [Fact]
    public void DedupeHashRemainsUnique()
    {
        using var db = CreateContext();
        var entity = db.Model.FindEntityType(typeof(EventDedupeEntity));

        var index = entity!.GetIndexes()
            .SingleOrDefault(i => i.Properties.Count == 1
                                  && i.Properties[0].Name == nameof(EventDedupeEntity.DedupeHash));

        Assert.NotNull(index);
        Assert.True(index!.IsUnique);
    }

    [Fact]
    public void InboxEventIdRemainsUnique()
    {
        using var db = CreateContext();
        var entity = db.Model.FindEntityType(typeof(EventInboxEntity));

        var index = entity!.GetIndexes()
            .SingleOrDefault(i => i.Properties.Count == 1
                                  && i.Properties[0].Name == nameof(EventInboxEntity.EventId));

        Assert.NotNull(index);
        Assert.True(index!.IsUnique);
    }
}
