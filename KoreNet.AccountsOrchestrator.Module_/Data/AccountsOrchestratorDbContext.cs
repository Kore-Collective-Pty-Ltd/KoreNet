using Microsoft.EntityFrameworkCore;

namespace KoreNet.AccountsOrchestrator.Module.Data;

/// <summary>
/// DbContext for AccountsOrchestrator module - manages BankCase persistence.
/// Uses Azure PostgreSQL with JSONB for complex nested objects.
/// </summary>
public class AccountsOrchestratorDbContext : DbContext
{
    public AccountsOrchestratorDbContext(DbContextOptions<AccountsOrchestratorDbContext> options) 
        : base(options) 
    { 
    }

    public DbSet<BankCaseEntity> BankCases { get; set; } = null!;
    public DbSet<BankCaseLockEntity> BankCaseLocks { get; set; } = null!;

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);

        // BankCase entity configuration
        modelBuilder.Entity<BankCaseEntity>(entity =>
        {
            entity.HasKey(e => e.Id);

            entity.HasIndex(e => e.BankName);
            entity.HasIndex(e => e.BIC);
            entity.HasIndex(e => e.State);
            entity.HasIndex(e => e.CurrentPhase);
            entity.HasIndex(e => e.CreatedAt);
            entity.HasIndex(e => e.UpdatedAt);
            entity.HasIndex(e => e.HumanAckReceived);
            entity.HasIndex(e => e.IdempotencyKey).IsUnique().HasFilter("idempotency_key IS NOT NULL");

            // Composite indexes for common queries
            entity.HasIndex(e => new { e.State, e.CurrentPhase });
            entity.HasIndex(e => new { e.BankName, e.State });

            // JSONB column for complex nested objects
            entity.Property(e => e.PayloadJson)
                .HasColumnType("jsonb")
                .HasDefaultValue("{}");
        });

        // BankCaseLock entity configuration for distributed locking
        modelBuilder.Entity<BankCaseLockEntity>(entity =>
        {
            entity.HasKey(e => e.BankCaseId);

            entity.HasIndex(e => e.ExpiresAt);
            entity.HasIndex(e => e.WorkerId);
        });
    }
}
