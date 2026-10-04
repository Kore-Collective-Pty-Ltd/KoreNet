using KoreNet.Treasury.SA.Core.Entities;
using KoreNet.Persistence.SqlServer.Conventions;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Treasury.SA.Infrastructure.Persistence;

public sealed class TreasuryDbContext : DbContext
{
    public DbSet<LiquidityState> LiquidityStates => Set<LiquidityState>();
    public DbSet<PrefundingEvent> PrefundingEvents => Set<PrefundingEvent>();

    public TreasuryDbContext(DbContextOptions<TreasuryDbContext> options) : base(options) { }

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        var jsonColumnType = Database.IsSqlServer() ? "nvarchar(max)" : "jsonb";

        base.OnModelCreating(modelBuilder);

        modelBuilder.Entity<LiquidityState>(e =>
        {
            e.ToTable("sa_liquidity_state");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.Rail).HasConversion<string>().HasMaxLength(50);
            e.Property(x => x.Bank).HasMaxLength(128);
            e.Property(x => x.Available).HasColumnType("numeric(19,4)");
            e.Property(x => x.Reserved).HasColumnType("numeric(19,4)");
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => new { x.TenantId, x.Bank, x.Rail }).IsUnique();
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.Entity<PrefundingEvent>(e =>
        {
            e.ToTable("sa_prefunding_events");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.Status).HasConversion<string>().HasMaxLength(50);
            e.Property(x => x.EvidenceJson).HasColumnType(jsonColumnType);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => new { x.TenantId, x.TransactionId });
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.ApplySnakeCaseNaming();
    }
}
