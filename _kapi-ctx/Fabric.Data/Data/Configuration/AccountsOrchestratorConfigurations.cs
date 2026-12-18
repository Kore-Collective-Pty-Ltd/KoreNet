using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace Fabric.Data.Data.Configuration;

/// <summary>AccountsOrchestrator schema — migrated from KoreNet.AccountsOrchestrator.Module's private schema into the shared Fabric store.</summary>
public class BankCaseEntityConfiguration : IEntityTypeConfiguration<BankCaseEntity>
{
    public void Configure(EntityTypeBuilder<BankCaseEntity> entity)
    {
        entity.ToTable("bank_cases", "accounts_orchestrator");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Id).ValueGeneratedNever();

        entity.HasIndex(e => e.BankName);
        entity.HasIndex(e => e.BIC);
        entity.HasIndex(e => e.State);
        entity.HasIndex(e => e.CurrentPhase);
        entity.HasIndex(e => e.CreatedAt);
        entity.HasIndex(e => e.UpdatedAt);
        entity.HasIndex(e => e.HumanAckReceived);
        entity.HasIndex(e => e.IdempotencyKey).IsUnique().HasFilter("[IdempotencyKey] IS NOT NULL");

        // Composite indexes for common queries
        entity.HasIndex(e => new { e.State, e.CurrentPhase });
        entity.HasIndex(e => new { e.BankName, e.State });

        // JSON payload column — was jsonb, now nvarchar(max) JSON text.
        entity.Property(e => e.PayloadJson)
            .HasColumnType("nvarchar(max)")
            .HasDefaultValue("{}");
    }
}

/// <summary>BankCaseLock entity configuration for distributed locking.</summary>
public class BankCaseLockEntityConfiguration : IEntityTypeConfiguration<BankCaseLockEntity>
{
    public void Configure(EntityTypeBuilder<BankCaseLockEntity> entity)
    {
        entity.ToTable("bank_case_locks", "accounts_orchestrator");
        entity.HasKey(e => e.BankCaseId);
        entity.Property(e => e.BankCaseId).ValueGeneratedNever();

        entity.HasIndex(e => e.ExpiresAt);
        entity.HasIndex(e => e.WorkerId);
    }
}
