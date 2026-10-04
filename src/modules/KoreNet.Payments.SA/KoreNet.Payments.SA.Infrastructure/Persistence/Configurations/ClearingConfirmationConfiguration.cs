using KoreNet.Payments.SA.Core.Entities;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace KoreNet.Payments.SA.Infrastructure.Persistence.Configurations;

public sealed class ClearingConfirmationConfiguration(bool isSqlServer) : IEntityTypeConfiguration<ClearingConfirmation>
{
    public void Configure(EntityTypeBuilder<ClearingConfirmation> builder)
    {
        builder.ToTable("clearing_confirmations");

        builder.HasKey(e => e.Id);
        builder.Property(e => e.Id).HasColumnName("id").ValueGeneratedNever();
        builder.Property(e => e.TenantId).HasColumnName("tenant_id").IsRequired();
        builder.Property(e => e.TransactionId).HasColumnName("transaction_id").IsRequired();
        builder.Property(e => e.ClearingRail).HasColumnName("clearing_rail")
            .HasConversion<string>().HasMaxLength(32).IsRequired();
        builder.Property(e => e.ConfirmationReference).HasColumnName("confirmation_reference")
            .HasMaxLength(256).IsRequired();
        builder.Property(e => e.BankservActionCode).HasColumnName("bankserv_action_code").HasMaxLength(16);
        builder.Property(e => e.SwiftAckNak).HasColumnName("swift_ack_nak").HasMaxLength(16);
        builder.Property(e => e.ConfirmationTimestamp).HasColumnName("confirmation_timestamp").IsRequired();
        builder.Property(e => e.PayloadJson).HasColumnName("payload")
            .HasColumnType(isSqlServer ? "nvarchar(max)" : "jsonb").IsRequired();
        builder.Property(e => e.ResponseCode).HasColumnName("response_code").HasMaxLength(16);
        builder.Property(e => e.ResponseMessage).HasColumnName("response_message").HasMaxLength(512);
        builder.Property(e => e.IsSuccessful).HasColumnName("is_successful").IsRequired();
        builder.Property(e => e.SettlementCycleId).HasColumnName("settlement_cycle_id").HasMaxLength(64);

        builder.Property(e => e.CreatedAt).HasColumnName("created_at").IsRequired();
        builder.Property(e => e.CreatedBy).HasColumnName("created_by").HasMaxLength(256).IsRequired();
        builder.Property(e => e.UpdatedAt).HasColumnName("updated_at");
        builder.Property(e => e.UpdatedBy).HasColumnName("updated_by").HasMaxLength(256);

        builder.Ignore(e => e.DomainEvents);

        builder.HasIndex(e => e.TenantId).HasDatabaseName("ix_clearing_confirmations_tenant_id");
        builder.HasIndex(e => e.TransactionId).HasDatabaseName("ix_clearing_confirmations_transaction_id");
        builder.HasIndex(e => e.ConfirmationReference).HasDatabaseName("ix_clearing_confirmations_reference");
    }
}
