using FluentAssertions;
using KoreNet.Persistence.SqlServer.Abstractions;
using KoreNet.Persistence.SqlServer.Tests.TestSupport;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata;
using Xunit;

namespace KoreNet.Persistence.SqlServer.Tests;

/// <summary>
/// Asserts the EF model metadata produced by the substrate configurations.
/// Table/column/index names are provider-independent mappings; the model is
/// built against the SqlServer provider offline (model construction never
/// opens a connection).
/// </summary>
public class EntityConfigurationTests
{
    private static readonly IModel Model = BuildModel();

    private static IModel BuildModel()
    {
        var options = new DbContextOptionsBuilder<SubstrateDbContext>()
            .UseSqlServer("Server=(local);Database=metadata_only;User Id=x;Password=x;Encrypt=False")
            .Options;
        using var context = new SubstrateDbContext(options);
        return context.Model;
    }

    private static StoreObjectIdentifier StoreObject(IEntityType entity)
        => StoreObjectIdentifier.Table(entity.GetTableName()!, entity.GetSchema());

    [Fact]
    public void OutboxMessage_maps_to_outbox_messages_with_snake_case_columns()
    {
        var entity = Model.FindEntityType(typeof(OutboxMessage));
        entity.Should().NotBeNull();
        entity!.GetTableName().Should().Be("outbox_messages");

        var store = StoreObject(entity);
        var expected = new Dictionary<string, string>
        {
            [nameof(OutboxMessage.Id)] = "id",
            [nameof(OutboxMessage.TenantId)] = "tenant_id",
            [nameof(OutboxMessage.EventType)] = "event_type",
            [nameof(OutboxMessage.Topic)] = "topic",
            [nameof(OutboxMessage.Payload)] = "payload",
            [nameof(OutboxMessage.CorrelationId)] = "correlation_id",
            [nameof(OutboxMessage.KoreId)] = "kore_id",
            [nameof(OutboxMessage.IdempotencyKey)] = "idempotency_key",
            [nameof(OutboxMessage.CreatedAt)] = "created_at",
            [nameof(OutboxMessage.DispatchedAt)] = "dispatched_at",
            [nameof(OutboxMessage.FailedAt)] = "failed_at",
            [nameof(OutboxMessage.Status)] = "status",
            [nameof(OutboxMessage.RetryCount)] = "retry_count",
            [nameof(OutboxMessage.ErrorMessage)] = "error_message",
        };

        foreach (var (propertyName, columnName) in expected)
        {
            entity.FindProperty(propertyName).Should().NotBeNull($"property {propertyName} must exist");
            entity.FindProperty(propertyName)!.GetColumnName(store).Should().Be(columnName);
        }
    }

    [Fact]
    public void OutboxMessage_column_types_and_constraints_match_the_sql_contract()
    {
        var entity = Model.FindEntityType(typeof(OutboxMessage))!;
        var store = StoreObject(entity);

        entity.FindProperty(nameof(OutboxMessage.Payload))!.GetColumnType().Should().Be("nvarchar(max)");
        entity.FindProperty(nameof(OutboxMessage.EventType))!.GetMaxLength().Should().Be(256);
        entity.FindProperty(nameof(OutboxMessage.Topic))!.GetMaxLength().Should().Be(256);
        entity.FindProperty(nameof(OutboxMessage.CorrelationId))!.GetMaxLength().Should().Be(128);
        entity.FindProperty(nameof(OutboxMessage.KoreId))!.GetMaxLength().Should().Be(128);
        entity.FindProperty(nameof(OutboxMessage.IdempotencyKey))!.GetMaxLength().Should().Be(256);
        entity.FindProperty(nameof(OutboxMessage.Status))!.GetMaxLength().Should().Be(32);
        entity.FindProperty(nameof(OutboxMessage.ErrorMessage))!.GetMaxLength().Should().Be(2048);

        entity.FindProperty(nameof(OutboxMessage.EventType))!.IsNullable.Should().BeFalse();
        entity.FindProperty(nameof(OutboxMessage.Topic))!.IsNullable.Should().BeFalse();
        entity.FindProperty(nameof(OutboxMessage.Payload))!.IsNullable.Should().BeFalse();
        entity.FindProperty(nameof(OutboxMessage.Status))!.IsNullable.Should().BeFalse();
        entity.FindProperty(nameof(OutboxMessage.TenantId))!.IsNullable.Should().BeFalse();
        entity.FindProperty(nameof(OutboxMessage.CreatedAt))!.IsNullable.Should().BeFalse();

        entity.FindProperty(nameof(OutboxMessage.Status))!.GetDefaultValue(store).Should().Be(OutboxStatus.Pending);
        entity.FindProperty(nameof(OutboxMessage.RetryCount))!.GetDefaultValue(store).Should().Be(0);

        entity.FindPrimaryKey()!.Properties.Single().Name.Should().Be(nameof(OutboxMessage.Id));
        entity.FindProperty(nameof(OutboxMessage.Id))!.ValueGenerated.Should().Be(ValueGenerated.Never);
    }

    [Fact]
    public void OutboxMessage_indexes_match_the_sql_contract()
    {
        var entity = Model.FindEntityType(typeof(OutboxMessage))!;
        var indexNames = entity.GetIndexes().Select(i => i.GetDatabaseName()).ToList();

        indexNames.Should().Contain([
            "ix_outbox_messages_status",
            "ix_outbox_messages_status_created",
            "ix_outbox_messages_tenant_id",
            "ix_outbox_messages_idempotency_key",
        ]);

        var idempotencyIndex = entity.GetIndexes()
            .Single(i => i.GetDatabaseName() == "ix_outbox_messages_idempotency_key");
        idempotencyIndex.IsUnique.Should().BeTrue();
        idempotencyIndex.GetFilter().Should().Be("[idempotency_key] IS NOT NULL");

        var statusCreated = entity.GetIndexes()
            .Single(i => i.GetDatabaseName() == "ix_outbox_messages_status_created");
        statusCreated.Properties.Select(p => p.Name).Should()
            .Equal([nameof(OutboxMessage.Status), nameof(OutboxMessage.CreatedAt)]);
    }

    [Fact]
    public void IdempotencyRecord_maps_to_idempotency_keys_with_snake_case_columns()
    {
        var entity = Model.FindEntityType(typeof(IdempotencyRecord));
        entity.Should().NotBeNull();
        entity!.GetTableName().Should().Be("idempotency_keys");

        var store = StoreObject(entity);
        var expected = new Dictionary<string, string>
        {
            [nameof(IdempotencyRecord.Id)] = "id",
            [nameof(IdempotencyRecord.MessageId)] = "message_id",
            [nameof(IdempotencyRecord.BusinessKey)] = "business_key",
            [nameof(IdempotencyRecord.ConsumerName)] = "consumer_name",
            [nameof(IdempotencyRecord.ProcessedAt)] = "processed_at",
            [nameof(IdempotencyRecord.ExpiresAt)] = "expires_at",
        };

        foreach (var (propertyName, columnName) in expected)
        {
            entity.FindProperty(propertyName).Should().NotBeNull($"property {propertyName} must exist");
            entity.FindProperty(propertyName)!.GetColumnName(store).Should().Be(columnName);
        }

        entity.FindProperty(nameof(IdempotencyRecord.MessageId))!.GetMaxLength().Should().Be(256);
        entity.FindProperty(nameof(IdempotencyRecord.BusinessKey))!.GetMaxLength().Should().Be(512);
        entity.FindProperty(nameof(IdempotencyRecord.ConsumerName))!.GetMaxLength().Should().Be(256);
        entity.FindProperty(nameof(IdempotencyRecord.MessageId))!.IsNullable.Should().BeFalse();
        entity.FindProperty(nameof(IdempotencyRecord.ConsumerName))!.IsNullable.Should().BeFalse();
        entity.FindProperty(nameof(IdempotencyRecord.BusinessKey))!.IsNullable.Should().BeTrue();
        entity.FindProperty(nameof(IdempotencyRecord.Id))!.ValueGenerated.Should().Be(ValueGenerated.Never);
    }

    [Fact]
    public void IdempotencyRecord_indexes_match_the_sql_contract()
    {
        var entity = Model.FindEntityType(typeof(IdempotencyRecord))!;
        var indexNames = entity.GetIndexes().Select(i => i.GetDatabaseName()).ToList();

        indexNames.Should().Contain([
            "ix_idempotency_keys_message_consumer",
            "ix_idempotency_keys_expires_at",
        ]);

        var nonceIndex = entity.GetIndexes()
            .Single(i => i.GetDatabaseName() == "ix_idempotency_keys_message_consumer");
        nonceIndex.IsUnique.Should().BeTrue();
        nonceIndex.Properties.Select(p => p.Name).Should()
            .Equal([nameof(IdempotencyRecord.MessageId), nameof(IdempotencyRecord.ConsumerName)]);
    }
}
