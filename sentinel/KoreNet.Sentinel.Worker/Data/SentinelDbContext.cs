using Microsoft.EntityFrameworkCore;
using KoreNet.Sentinel.Worker.Models;

namespace KoreNet.Sentinel.Worker.Data;

/// <summary>
/// Database context for Sentinel Visibility Watchdog.
/// Uses PostgreSQL with EF Core for persistent storage.
/// </summary>
public class SentinelDbContext : DbContext
{
    public SentinelDbContext(DbContextOptions<SentinelDbContext> options) : base(options)
    {
    }

    public DbSet<PaymentVisibilityState> PaymentVisibilityStates { get; set; } = null!;
    public DbSet<EscalationEventLog> EscalationEventLogs { get; set; } = null!;

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);

        modelBuilder.Entity<PaymentVisibilityState>(entity =>
        {
            entity.HasKey(e => e.Id);
            
            entity.HasIndex(e => e.KoreId).IsUnique();
            entity.HasIndex(e => e.TransferId);
            entity.HasIndex(e => new { e.Rail, e.Bank });
            entity.HasIndex(e => e.SettlementStatus);
            entity.HasIndex(e => e.VisibilityStatus);
            entity.HasIndex(e => e.NextEscalationAt);
            entity.HasIndex(e => e.FirstCreditConfirmedAt);
            entity.HasIndex(e => e.CreatedAt);
            
            entity.Property(e => e.Id)
                .UseIdentityAlwaysColumn();
            
            entity.Property(e => e.EvidenceRefs)
                .HasColumnType("jsonb");
        });

        modelBuilder.Entity<EscalationEventLog>(entity =>
        {
            entity.HasKey(e => e.Id);
            
            entity.HasIndex(e => e.KoreId);
            entity.HasIndex(e => new { e.KoreId, e.Level });
            entity.HasIndex(e => e.SentAt);
            entity.HasIndex(e => e.Channel);
            
            entity.Property(e => e.Id)
                .UseIdentityAlwaysColumn();
            
            entity.Property(e => e.Payload)
                .HasColumnType("jsonb");
        });
    }
}
