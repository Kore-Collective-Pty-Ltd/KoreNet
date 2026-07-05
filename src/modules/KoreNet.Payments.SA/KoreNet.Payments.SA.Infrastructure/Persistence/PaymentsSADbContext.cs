using KoreNet.Payments.SA.Core.Entities;
using KoreNet.Payments.SA.Infrastructure.Persistence.Configurations;
using KoreNet.Persistence.Postgres.Abstractions;
using KoreNet.Persistence.Postgres.Configuration;
using KoreNet.Persistence.Postgres.Conventions;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Payments.SA.Infrastructure.Persistence;

public sealed class PaymentsSADbContext : DbContext
{
    public DbSet<Transaction> Transactions { get; set; } = null!;
    public DbSet<ClearingConfirmation> ClearingConfirmations { get; set; } = null!;
    public DbSet<ComplianceEvent> ComplianceEvents { get; set; } = null!;
    public DbSet<VisibilityStateLog> VisibilityStateLogs { get; set; } = null!;
    public DbSet<OutboxMessage> OutboxMessages { get; set; } = null!;
    public DbSet<IdempotencyRecord> IdempotencyKeys { get; set; } = null!;

    public PaymentsSADbContext(DbContextOptions<PaymentsSADbContext> options)
        : base(options)
    {
    }

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);

        modelBuilder.HasDefaultSchema("payments_sa");

        modelBuilder.ApplyConfiguration(new TransactionConfiguration());
        modelBuilder.ApplyConfiguration(new ClearingConfirmationConfiguration());
        modelBuilder.ApplyConfiguration(new ComplianceEventConfiguration());
        modelBuilder.ApplyConfiguration(new VisibilityStateLogConfiguration());
        modelBuilder.ApplyConfiguration(new OutboxMessageConfiguration());
        modelBuilder.ApplyConfiguration(new IdempotencyRecordConfiguration());

        modelBuilder.ApplySnakeCaseNaming();
    }

    public override int SaveChanges()
    {
        EnforceAppendOnlyRules();
        return base.SaveChanges();
    }

    public override Task<int> SaveChangesAsync(CancellationToken cancellationToken = default)
    {
        EnforceAppendOnlyRules();
        return base.SaveChangesAsync(cancellationToken);
    }

    private void EnforceAppendOnlyRules()
    {
        foreach (var entry in ChangeTracker.Entries())
        {
            if (entry.Entity is ComplianceEvent or VisibilityStateLog)
            {
                if (entry.State is EntityState.Modified or EntityState.Deleted)
                {
                    throw new InvalidOperationException(
                        $"IMMUTABILITY VIOLATION: {entry.Entity.GetType().Name} is append-only. " +
                        $"{entry.State} operations are not permitted.");
                }
            }
        }
    }
}
