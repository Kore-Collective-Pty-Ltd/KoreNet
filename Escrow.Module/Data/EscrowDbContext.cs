using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace Escrow.Module.Data;

/// <summary>
/// EF Core persistence context for the Escrow module. Replaces the previous
/// in-memory ConcurrentDictionary stores so escrow agreements, conditions,
/// signatures, disputes and anchors survive process restarts.
/// </summary>
public class EscrowDbContext : DbContext
{
    public EscrowDbContext(DbContextOptions<EscrowDbContext> options) : base(options) { }

    public DbSet<EscrowEntity> Escrows { get; set; } = null!;
    public DbSet<ConditionEntity> Conditions { get; set; } = null!;
    public DbSet<SignatureEntity> Signatures { get; set; } = null!;
    public DbSet<DisputeEntity> Disputes { get; set; } = null!;
    public DbSet<AnchorEntity> Anchors { get; set; } = null!;

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);
        modelBuilder.HasDefaultSchema("escrow");

        modelBuilder.Entity<EscrowEntity>(entity =>
        {
            entity.ToTable("escrows");
            entity.HasKey(e => e.EscrowId);
            entity.Property(e => e.EscrowId).ValueGeneratedNever();
            entity.Property(e => e.Amount).HasPrecision(38, 18);
            entity.Property(e => e.FundedAmount).HasPrecision(38, 18);
            entity.HasIndex(e => e.PayerId);
            entity.HasIndex(e => e.PayeeId);
            entity.HasIndex(e => e.Status);
            entity.HasIndex(e => e.CreatedAt);
        });

        modelBuilder.Entity<ConditionEntity>(entity =>
        {
            entity.ToTable("conditions");
            entity.HasKey(e => e.ConditionId);
            entity.Property(e => e.ConditionId).ValueGeneratedNever();
            entity.HasIndex(e => e.EscrowId);
        });

        modelBuilder.Entity<SignatureEntity>(entity =>
        {
            entity.ToTable("signatures");
            entity.HasKey(e => e.SignatureId);
            entity.Property(e => e.SignatureId).ValueGeneratedNever();
            entity.HasIndex(e => e.EscrowId);
        });

        modelBuilder.Entity<DisputeEntity>(entity =>
        {
            entity.ToTable("disputes");
            entity.HasKey(e => e.DisputeId);
            entity.Property(e => e.DisputeId).ValueGeneratedNever();
            entity.HasIndex(e => e.EscrowId);
        });

        modelBuilder.Entity<AnchorEntity>(entity =>
        {
            entity.ToTable("anchors");
            entity.HasKey(e => e.AnchorId);
            entity.Property(e => e.AnchorId).ValueGeneratedNever();
            entity.HasIndex(e => e.EscrowId);
        });
    }
}
