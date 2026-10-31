using KoreNet.Persistence.SqlServer.Abstractions;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace KoreNet.Persistence.SqlServer.Configuration;

/// <summary>
/// SqlServer mapping for <see cref="OutboxMessage"/>. Physical names stay
/// snake_case (outbox_messages / tenant_id / ...) for schema parity with the
/// Postgres estate — the KRPT stores and consumer raw SQL address these names
/// verbatim. Dialect deltas vs the Postgres configuration: jsonb payload maps
/// to nvarchar(max) and the filtered unique index uses bracket-quoted T-SQL.
/// </summary>
public class OutboxMessageConfiguration : IEntityTypeConfiguration<OutboxMessage>
{
    public void Configure(EntityTypeBuilder<OutboxMessage> builder)
    {
        builder.ToTable("outbox_messages");

        builder.HasKey(e => e.Id);
        builder.Property(e => e.Id).HasColumnName("id").ValueGeneratedNever();
        builder.Property(e => e.TenantId).HasColumnName("tenant_id").IsRequired();
        builder.Property(e => e.EventType).HasColumnName("event_type").HasMaxLength(256).IsRequired();
        builder.Property(e => e.Topic).HasColumnName("topic").HasMaxLength(256).IsRequired();
        builder.Property(e => e.Payload).HasColumnName("payload").HasColumnType("nvarchar(max)").IsRequired();
        builder.Property(e => e.CorrelationId).HasColumnName("correlation_id").HasMaxLength(128);
        builder.Property(e => e.KoreId).HasColumnName("kore_id").HasMaxLength(128);
        builder.Property(e => e.IdempotencyKey).HasColumnName("idempotency_key").HasMaxLength(256);
        builder.Property(e => e.CreatedAt).HasColumnName("created_at").IsRequired();
        builder.Property(e => e.DispatchedAt).HasColumnName("dispatched_at");
        builder.Property(e => e.FailedAt).HasColumnName("failed_at");
        builder.Property(e => e.Status).HasColumnName("status").HasMaxLength(32).IsRequired().HasDefaultValue(OutboxStatus.Pending);
        builder.Property(e => e.RetryCount).HasColumnName("retry_count").HasDefaultValue(0);
        builder.Property(e => e.ErrorMessage).HasColumnName("error_message").HasMaxLength(2048);

        builder.HasIndex(e => e.Status).HasDatabaseName("ix_outbox_messages_status");
        builder.HasIndex(e => new { e.Status, e.CreatedAt }).HasDatabaseName("ix_outbox_messages_status_created");
        builder.HasIndex(e => e.TenantId).HasDatabaseName("ix_outbox_messages_tenant_id");
        builder.HasIndex(e => e.IdempotencyKey).IsUnique().HasDatabaseName("ix_outbox_messages_idempotency_key")
            .HasFilter("[idempotency_key] IS NOT NULL");
    }
}
