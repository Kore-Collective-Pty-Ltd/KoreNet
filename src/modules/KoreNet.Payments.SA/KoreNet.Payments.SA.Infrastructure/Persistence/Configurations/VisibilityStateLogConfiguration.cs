using KoreNet.Payments.SA.Core.Entities;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace KoreNet.Payments.SA.Infrastructure.Persistence.Configurations;

public sealed class VisibilityStateLogConfiguration : IEntityTypeConfiguration<VisibilityStateLog>
{
    public void Configure(EntityTypeBuilder<VisibilityStateLog> builder)
    {
        builder.ToTable("visibility_state_log");

        builder.HasKey(e => e.Id);
        builder.Property(e => e.Id).HasColumnName("id").ValueGeneratedNever();
        builder.Property(e => e.TenantId).HasColumnName("tenant_id").IsRequired();
        builder.Property(e => e.TransactionId).HasColumnName("transaction_id").IsRequired();
        builder.Property(e => e.PreviousState).HasColumnName("previous_state")
            .HasConversion<string>().HasMaxLength(32).IsRequired();
        builder.Property(e => e.NewState).HasColumnName("new_state")
            .HasConversion<string>().HasMaxLength(32).IsRequired();
        builder.Property(e => e.Reason).HasColumnName("reason").HasMaxLength(1024);
        builder.Property(e => e.Actor).HasColumnName("actor").HasMaxLength(256);
        builder.Property(e => e.CorrelationId).HasColumnName("correlation_id").HasMaxLength(128);
        builder.Property(e => e.TriggerSource).HasColumnName("trigger_source").HasMaxLength(256);
        builder.Property(e => e.CreatedAt).HasColumnName("created_at").IsRequired();
        builder.Property(e => e.CreatedBy).HasColumnName("created_by").HasMaxLength(256).IsRequired();

        builder.HasIndex(e => e.TenantId).HasDatabaseName("ix_visibility_state_log_tenant_id");
        builder.HasIndex(e => e.TransactionId).HasDatabaseName("ix_visibility_state_log_transaction_id");
        builder.HasIndex(e => new { e.TransactionId, e.CreatedAt }).HasDatabaseName("ix_visibility_state_log_txn_created");
    }
}
