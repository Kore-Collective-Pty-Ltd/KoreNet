using Microsoft.EntityFrameworkCore;

namespace FX.Module.Data;

/// <summary>
/// EF Core persistence context for the FX module. Replaces the previous in-memory
/// ConcurrentDictionary stores so quotes, orders and hedge positions are durable.
/// </summary>
public class FXDbContext : DbContext
{
    public FXDbContext(DbContextOptions<FXDbContext> options) : base(options) { }

    public DbSet<QuoteEntity> Quotes { get; set; } = null!;
    public DbSet<FXOrderEntity> Orders { get; set; } = null!;
    public DbSet<HedgeEntity> Hedges { get; set; } = null!;

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);
        modelBuilder.HasDefaultSchema("fx");

        modelBuilder.Entity<QuoteEntity>(entity =>
        {
            entity.ToTable("quotes");
            entity.HasKey(e => e.QuoteId);
            entity.Property(e => e.QuoteId).ValueGeneratedNever();
            entity.Property(e => e.FromAmount).HasPrecision(38, 18);
            entity.Property(e => e.ToAmount).HasPrecision(38, 18);
            entity.Property(e => e.Rate).HasPrecision(38, 18);
            entity.HasIndex(e => e.ValidUntil);
        });

        modelBuilder.Entity<FXOrderEntity>(entity =>
        {
            entity.ToTable("orders");
            entity.HasKey(e => e.OrderId);
            entity.Property(e => e.OrderId).ValueGeneratedNever();
            entity.Property(e => e.Amount).HasPrecision(38, 18);
            entity.Property(e => e.Rate).HasPrecision(38, 18);
            entity.Property(e => e.TargetRate).HasPrecision(38, 18);
            entity.HasIndex(e => e.Status);
            entity.HasIndex(e => e.BaseCurrency);
            entity.HasIndex(e => e.CreatedAt);
        });

        modelBuilder.Entity<HedgeEntity>(entity =>
        {
            entity.ToTable("hedges");
            entity.HasKey(e => e.HedgeId);
            entity.Property(e => e.HedgeId).ValueGeneratedNever();
            entity.Property(e => e.Amount).HasPrecision(38, 18);
            entity.Property(e => e.Rate).HasPrecision(38, 18);
            entity.Property(e => e.UnrealizedPnL).HasPrecision(38, 18);
            entity.HasIndex(e => e.Status);
        });
    }
}
