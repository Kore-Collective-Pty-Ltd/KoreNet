using System.Text.Json;
using Microsoft.EntityFrameworkCore;

namespace ALIE.Module.Data;

/// <summary>
/// EF Core persistence context for the ALIE (Autonomous Liquidity Intelligence
/// Engine) module. Replaces the previous in-memory ConcurrentDictionary stores so
/// ingested liquidity signals, strategies, intervention decisions/actions, reports
/// and report subscriptions are durable across restarts.
/// </summary>
public sealed class AlieDbContext : DbContext
{
    /// <summary>Shared JSON options used to serialize/deserialize the <c>Document</c> columns.</summary>
    public static readonly JsonSerializerOptions DocumentJson = new(JsonSerializerDefaults.Web);

    public AlieDbContext(DbContextOptions<AlieDbContext> options) : base(options) { }

    public DbSet<LiquiditySignalEntity> Signals { get; set; } = null!;
    public DbSet<LiquidityStrategyEntity> Strategies { get; set; } = null!;
    public DbSet<LiquidityDecisionEntity> Decisions { get; set; } = null!;
    public DbSet<LiquidityActionEntity> Actions { get; set; } = null!;
    public DbSet<LiquidityReportEntity> Reports { get; set; } = null!;
    public DbSet<ReportSubscriptionEntity> Subscriptions { get; set; } = null!;
    public DbSet<LiquidityObjectiveEntity> Objectives { get; set; } = null!;

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);
        modelBuilder.HasDefaultSchema("alie");

        modelBuilder.Entity<LiquiditySignalEntity>(entity =>
        {
            entity.ToTable("signals");
            entity.HasKey(e => e.SignalId);
            entity.Property(e => e.SignalId).ValueGeneratedNever();
            entity.Property(e => e.Type).HasConversion<string>();
            entity.HasIndex(e => e.AssetId);
            entity.HasIndex(e => e.Type);
            entity.HasIndex(e => e.Timestamp);
            entity.HasIndex(e => e.DeduplicationKey).IsUnique();
        });

        modelBuilder.Entity<LiquidityStrategyEntity>(entity =>
        {
            entity.ToTable("strategies");
            entity.HasKey(e => e.StrategyId);
            entity.Property(e => e.StrategyId).ValueGeneratedNever();
            entity.Property(e => e.Type).HasConversion<string>();
            entity.HasIndex(e => e.IsActive);
            entity.HasIndex(e => e.Name);
        });

        modelBuilder.Entity<LiquidityDecisionEntity>(entity =>
        {
            entity.ToTable("decisions");
            entity.HasKey(e => e.DecisionId);
            entity.Property(e => e.DecisionId).ValueGeneratedNever();
            entity.Property(e => e.Status).HasConversion<string>();
            entity.HasIndex(e => e.AssetId);
            entity.HasIndex(e => e.Status);
            entity.HasIndex(e => e.CreatedAt);
        });

        modelBuilder.Entity<LiquidityActionEntity>(entity =>
        {
            entity.ToTable("actions");
            entity.HasKey(e => e.ActionId);
            entity.Property(e => e.ActionId).ValueGeneratedNever();
            entity.Property(e => e.Status).HasConversion<string>();
            entity.HasIndex(e => e.DecisionId);
            entity.HasIndex(e => e.AssetId);
            entity.HasIndex(e => e.Status);
            entity.HasIndex(e => e.ExecutedAt);
        });

        modelBuilder.Entity<LiquidityReportEntity>(entity =>
        {
            entity.ToTable("reports");
            entity.HasKey(e => e.ReportId);
            entity.Property(e => e.ReportId).ValueGeneratedNever();
            entity.Property(e => e.Type).HasConversion<string>();
            entity.HasIndex(e => e.Type);
            entity.HasIndex(e => e.GeneratedAt);
        });

        modelBuilder.Entity<ReportSubscriptionEntity>(entity =>
        {
            entity.ToTable("subscriptions");
            entity.HasKey(e => e.SubscriptionId);
            entity.Property(e => e.SubscriptionId).ValueGeneratedNever();
            entity.HasIndex(e => e.SubscriberId);
            entity.HasIndex(e => e.IsActive);
        });

        modelBuilder.Entity<LiquidityObjectiveEntity>(entity =>
        {
            entity.ToTable("objectives");
            entity.HasKey(e => e.ObjectiveId);
            entity.Property(e => e.ObjectiveId).ValueGeneratedNever();
            entity.HasIndex(e => e.IsActive);
            entity.HasIndex(e => e.Entity);
            entity.HasIndex(e => e.Currency);
        });
    }
}
