using KoreNet.Payments.SA.Core.Entities;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace KoreNet.Payments.SA.Infrastructure.Persistence.Configurations;

public sealed class ComplianceEventConfiguration : IEntityTypeConfiguration<ComplianceEvent>
{
    public void Configure(EntityTypeBuilder<ComplianceEvent> builder)
    {
        builder.ToTable("compliance_events");

        builder.HasKey(e => e.Id);
        builder.Property(e => e.Id).HasColumnName("id").ValueGeneratedNever();
        builder.Property(e => e.TenantId).HasColumnName("tenant_id").IsRequired();
        builder.Property(e => e.TransactionId).HasColumnName("transaction_id").IsRequired();
        builder.Property(e => e.EventType).HasColumnName("event_type")
            .HasConversion<string>().HasMaxLength(32).IsRequired();
        builder.Property(e => e.Outcome).HasColumnName("outcome")
            .HasConversion<string>().HasMaxLength(32).IsRequired();
        builder.Property(e => e.RuleId).HasColumnName("rule_id").HasMaxLength(64);
        builder.Property(e => e.RuleName).HasColumnName("rule_name").HasMaxLength(256);
        builder.Property(e => e.Details).HasColumnName("details").HasMaxLength(4096);
        builder.Property(e => e.RiskScore).HasColumnName("risk_score").HasMaxLength(32);
        builder.Property(e => e.ScreeningProvider).HasColumnName("screening_provider").HasMaxLength(128);
        builder.Property(e => e.ScreeningReference).HasColumnName("screening_reference").HasMaxLength(256);
        builder.Property(e => e.JurisdictionCode).HasColumnName("jurisdiction_code").HasMaxLength(8);
        builder.Property(e => e.RegulatorCode).HasColumnName("regulator_code").HasMaxLength(32);
        builder.Property(e => e.ReviewedBy).HasColumnName("reviewed_by").HasMaxLength(256);
        builder.Property(e => e.ReviewedAt).HasColumnName("reviewed_at");
        builder.Property(e => e.OverrideReason).HasColumnName("override_reason").HasMaxLength(1024);
        builder.Property(e => e.RequiresEscalation).HasColumnName("requires_escalation").HasDefaultValue(false);
        builder.Property(e => e.EscalationTier).HasColumnName("escalation_tier");
        builder.Property(e => e.CreatedAt).HasColumnName("created_at").IsRequired();
        builder.Property(e => e.CreatedBy).HasColumnName("created_by").HasMaxLength(256).IsRequired();

        builder.HasIndex(e => e.TenantId).HasDatabaseName("ix_compliance_events_tenant_id");
        builder.HasIndex(e => e.TransactionId).HasDatabaseName("ix_compliance_events_transaction_id");
        builder.HasIndex(e => new { e.TransactionId, e.EventType }).HasDatabaseName("ix_compliance_events_txn_type");
    }
}
