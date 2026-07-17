using KoreNet.Payments.SA.Core.Entities;
using KoreNet.Payments.SA.Core.Enums;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace KoreNet.Payments.SA.Infrastructure.Persistence.Configurations;

public sealed class TransactionConfiguration : IEntityTypeConfiguration<Transaction>
{
    public void Configure(EntityTypeBuilder<Transaction> builder)
    {
        builder.ToTable("transactions");

        builder.HasKey(e => e.Id);
        builder.Property(e => e.Id).HasColumnName("id").ValueGeneratedNever();
        builder.Property(e => e.TenantId).HasColumnName("tenant_id").IsRequired();
        builder.Property(e => e.KoreId).HasColumnName("kore_id").HasMaxLength(64).IsRequired();
        builder.Property(e => e.Uetr).HasColumnName("uetr").HasMaxLength(64);
        builder.Property(e => e.Uip).HasColumnName("uip").HasMaxLength(64);
        builder.Property(e => e.ExternalReference).HasColumnName("external_reference").HasMaxLength(256);

        builder.Property(e => e.TransactionType).HasColumnName("transaction_type")
            .HasConversion<string>().HasMaxLength(32).IsRequired();
        builder.Property(e => e.Status).HasColumnName("status")
            .HasConversion<string>().HasMaxLength(32).IsRequired();
        builder.Property(e => e.VisibilityState).HasColumnName("visibility_state")
            .HasConversion<string>().HasMaxLength(32).IsRequired();
        builder.Property(e => e.HoldState).HasColumnName("hold_state")
            .HasConversion<string>().HasMaxLength(32).IsRequired();

        builder.Property(e => e.Amount).HasColumnName("amount")
            .HasColumnType("numeric(19,4)").IsRequired();
        builder.Property(e => e.Currency).HasColumnName("currency")
            .HasMaxLength(3).IsRequired();
        builder.Property(e => e.SettlementAmount).HasColumnName("settlement_amount")
            .HasColumnType("numeric(19,4)");
        builder.Property(e => e.SettlementCurrency).HasColumnName("settlement_currency")
            .HasMaxLength(3);

        builder.Property(e => e.DebtorAccountNumber).HasColumnName("debtor_account_number").HasMaxLength(64);
        builder.Property(e => e.DebtorBranchCode).HasColumnName("debtor_branch_code").HasMaxLength(16);
        builder.Property(e => e.DebtorBankName).HasColumnName("debtor_bank_name").HasMaxLength(128);
        builder.Property(e => e.DebtorAccountHolder).HasColumnName("debtor_account_holder").HasMaxLength(256);

        builder.Property(e => e.CreditorAccountNumber).HasColumnName("creditor_account_number").HasMaxLength(64);
        builder.Property(e => e.CreditorBranchCode).HasColumnName("creditor_branch_code").HasMaxLength(16);
        builder.Property(e => e.CreditorBankName).HasColumnName("creditor_bank_name").HasMaxLength(128);
        builder.Property(e => e.CreditorAccountHolder).HasColumnName("creditor_account_holder").HasMaxLength(256);
        builder.Property(e => e.CreditorSwiftBic).HasColumnName("creditor_swift_bic").HasMaxLength(11);

        builder.Property(e => e.ClearingRail).HasColumnName("clearing_rail")
            .HasConversion<string>().HasMaxLength(32).IsRequired();
        builder.Property(e => e.RemittanceInformation).HasColumnName("remittance_information").HasMaxLength(1024);
        builder.Property(e => e.InstructionId).HasColumnName("instruction_id").HasMaxLength(64);
        builder.Property(e => e.EndToEndId).HasColumnName("end_to_end_id").HasMaxLength(64);

        builder.Property(e => e.ValueDate).HasColumnName("value_date");
        builder.Property(e => e.SettlementDate).HasColumnName("settlement_date");
        builder.Property(e => e.ClearingTimestamp).HasColumnName("clearing_timestamp");
        builder.Property(e => e.SettlementReference).HasColumnName("settlement_reference").HasMaxLength(256);
        builder.Property(e => e.BankservTransactionCode).HasColumnName("bankserv_transaction_code").HasMaxLength(32);
        builder.Property(e => e.EscalationTier).HasColumnName("escalation_tier").HasDefaultValue(0);
        builder.Property(e => e.EscalationReason).HasColumnName("escalation_reason").HasMaxLength(1024);

        builder.Property(e => e.CreatedAt).HasColumnName("created_at").IsRequired();
        builder.Property(e => e.CreatedBy).HasColumnName("created_by").HasMaxLength(256).IsRequired();
        builder.Property(e => e.UpdatedAt).HasColumnName("updated_at");
        builder.Property(e => e.UpdatedBy).HasColumnName("updated_by").HasMaxLength(256);

        builder.Ignore(e => e.DomainEvents);

        builder.HasIndex(e => e.TenantId).HasDatabaseName("ix_transactions_tenant_id");
        builder.HasIndex(e => e.KoreId).IsUnique().HasDatabaseName("ix_transactions_kore_id");
        builder.HasIndex(e => e.Uetr).HasDatabaseName("ix_transactions_uetr");
        builder.HasIndex(e => e.Uip).HasDatabaseName("ix_transactions_uip");
        builder.HasIndex(e => e.ExternalReference).HasDatabaseName("ix_transactions_external_reference");
        builder.HasIndex(e => e.VisibilityState).HasDatabaseName("ix_transactions_visibility_state");
        builder.HasIndex(e => e.Status).HasDatabaseName("ix_transactions_status");
        builder.HasIndex(e => new { e.TenantId, e.Status }).HasDatabaseName("ix_transactions_tenant_status");
        builder.HasIndex(e => new { e.TenantId, e.VisibilityState }).HasDatabaseName("ix_transactions_tenant_visibility");
        builder.HasIndex(e => new { e.TenantId, e.CreatedAt }).HasDatabaseName("ix_transactions_tenant_created");
        builder.HasIndex(e => e.CreditorAccountHolder).HasDatabaseName("ix_transactions_beneficiary_name");
        builder.HasIndex(e => e.CreditorAccountNumber).HasDatabaseName("ix_transactions_beneficiary_account");
        builder.HasIndex(e => new { e.TenantId, e.CreditorAccountHolder }).HasDatabaseName("ix_transactions_tenant_beneficiary");
    }
}
