using KoreNet.Persistence.Postgres.Abstractions;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace KoreNet.Persistence.Postgres.Configuration;

public class IdempotencyRecordConfiguration : IEntityTypeConfiguration<IdempotencyRecord>
{
    public void Configure(EntityTypeBuilder<IdempotencyRecord> builder)
    {
        builder.ToTable("idempotency_keys");

        builder.HasKey(e => e.Id);
        builder.Property(e => e.Id).HasColumnName("id").ValueGeneratedNever();
        builder.Property(e => e.MessageId).HasColumnName("message_id").HasMaxLength(256).IsRequired();
        builder.Property(e => e.BusinessKey).HasColumnName("business_key").HasMaxLength(512);
        builder.Property(e => e.ConsumerName).HasColumnName("consumer_name").HasMaxLength(256).IsRequired();
        builder.Property(e => e.ProcessedAt).HasColumnName("processed_at").IsRequired();
        builder.Property(e => e.ExpiresAt).HasColumnName("expires_at").IsRequired();

        builder.HasIndex(e => new { e.MessageId, e.ConsumerName })
            .IsUnique()
            .HasDatabaseName("ix_idempotency_keys_message_consumer");

        builder.HasIndex(e => e.ExpiresAt).HasDatabaseName("ix_idempotency_keys_expires_at");
    }
}
