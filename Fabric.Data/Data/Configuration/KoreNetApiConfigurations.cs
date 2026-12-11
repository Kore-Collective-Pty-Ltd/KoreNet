using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace Fabric.Data.Data.Configuration;

/// <summary>KoreNet.API schema — migrated from KoreNet.API's private KoreNetDbContext
/// (PostgreSQL) into the shared Fabric store. Ported verbatim from
/// KoreNet.API/Data/KoreNetDbContext.OnModelCreating.</summary>
public class EscrowSettlementEntityConfiguration : IEntityTypeConfiguration<EscrowSettlementEntity>
{
    public void Configure(EntityTypeBuilder<EscrowSettlementEntity> entity)
    {
        entity.ToTable("EscrowSettlements", "korenet");
        entity.HasKey(e => e.EscrowId);
        entity.Property(e => e.Amount).HasColumnType("decimal(38,10)");
        entity.HasIndex(e => e.Uetr);
        entity.HasIndex(e => e.BankInstructionReference);
        entity.HasIndex(e => e.InitiatedAt);
        entity.HasIndex(e => e.FinalStatus);
    }
}

public class TransactionErrorLogConfiguration : IEntityTypeConfiguration<TransactionErrorLog>
{
    public void Configure(EntityTypeBuilder<TransactionErrorLog> entity)
    {
        entity.ToTable("TransactionErrorLogs", "korenet");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => new { e.Context, e.EntityId });
        entity.HasIndex(e => e.CorrelationId);
        entity.HasIndex(e => e.UserEmail);
        entity.HasIndex(e => e.Timestamp);
    }
}

public class BankConsentConfiguration : IEntityTypeConfiguration<BankConsent>
{
    public void Configure(EntityTypeBuilder<BankConsent> entity)
    {
        entity.ToTable("BankConsents", "korenet");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.UserId);
        entity.HasIndex(e => e.ConsentId).IsUnique();
        entity.HasIndex(e => e.RedirectState);
        entity.HasIndex(e => new { e.Provider, e.Status });
        entity.HasIndex(e => e.Status);
        // AdditionalData: former jsonb column — string with no MaxLength maps to nvarchar(max).
    }
}

public class OpenBankingLinkedAccountConfiguration : IEntityTypeConfiguration<OpenBankingLinkedAccount>
{
    public void Configure(EntityTypeBuilder<OpenBankingLinkedAccount> entity)
    {
        entity.ToTable("LinkedBankAccounts", "korenet");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.ConsentId);
        entity.HasIndex(e => new { e.ProviderAccountId, e.Provider }).IsUnique();
        entity.HasOne(e => e.Consent)
            .WithMany(c => c.Accounts)
            .HasForeignKey(e => e.ConsentId)
            .OnDelete(DeleteBehavior.Cascade);
        // SnapshotData: former jsonb column — nvarchar(max).
    }
}

public class BicDirectoryEntityConfiguration : IEntityTypeConfiguration<BicDirectoryEntity>
{
    public void Configure(EntityTypeBuilder<BicDirectoryEntity> entity)
    {
        entity.ToTable("bic_directory", "korenet");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.InstitutionId).IsUnique();
        entity.HasIndex(e => e.SwiftBic).IsUnique();
        entity.HasIndex(e => e.Country);
        entity.HasIndex(e => e.Region);
        entity.HasIndex(e => e.PrimaryCurrency);
        entity.HasIndex(e => new { e.Country, e.Region });
        entity.HasIndex(e => e.DeploymentComplete);
        entity.HasIndex(e => e.FullyActivated);

        // Former PostgreSQL <numeric> columns — explicit precision for SQL Server.
        entity.Property(e => e.WeeklyLimit).HasColumnType("decimal(38,10)");
        entity.Property(e => e.DailyLimit).HasColumnType("decimal(38,10)");
        entity.Property(e => e.SingleTransactionLimit).HasColumnType("decimal(38,10)");
        entity.Property(e => e.OverdraftLimit).HasColumnType("decimal(38,10)");
        // All former jsonb string columns have no MaxLength → nvarchar(max) JSON text.
    }
}

public class BankDeploymentEntityConfiguration : IEntityTypeConfiguration<BankDeploymentEntity>
{
    public void Configure(EntityTypeBuilder<BankDeploymentEntity> entity)
    {
        entity.ToTable("bank_deployments", "korenet");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.InstitutionId);
        entity.HasIndex(e => e.SwiftBic);
        entity.HasIndex(e => e.DeploymentId);
        entity.HasIndex(e => e.Country);
        entity.HasIndex(e => e.DeployedAt);
    }
}

public class GlobalDeploymentRunEntityConfiguration : IEntityTypeConfiguration<GlobalDeploymentRunEntity>
{
    public void Configure(EntityTypeBuilder<GlobalDeploymentRunEntity> entity)
    {
        entity.ToTable("global_deployment_runs", "korenet");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.DeploymentId).IsUnique();
        entity.HasIndex(e => e.DeployedAt);
    }
}

public class OpenBankingPaymentConfiguration : IEntityTypeConfiguration<OpenBankingPayment>
{
    public void Configure(EntityTypeBuilder<OpenBankingPayment> entity)
    {
        entity.ToTable("OpenBankingPayments", "korenet");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.PaymentId).IsUnique();
        entity.HasIndex(e => e.Status);
        entity.HasIndex(e => e.SettlementStatus);
        entity.HasIndex(e => e.CreatedAt);
    }
}
