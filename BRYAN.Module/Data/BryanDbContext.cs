using Microsoft.EntityFrameworkCore;

namespace BRYAN.Module.Data;

public sealed class BryanDbContext : DbContext
{
    public BryanDbContext(DbContextOptions<BryanDbContext> options) : base(options) { }

    public DbSet<BryanRiskScoreEntity> RiskScores => Set<BryanRiskScoreEntity>();

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<BryanRiskScoreEntity>(entity =>
        {
            entity.ToTable("bryan_risk_scores");
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => x.EntityId);
            entity.HasIndex(x => x.CorrelationId);
            entity.Property(x => x.Score).HasPrecision(5, 2);
            entity.Property(x => x.RiskFactorsJson).HasColumnType("jsonb");
        });
    }
}

public sealed class BryanRiskScoreEntity
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string RequestId { get; set; } = string.Empty;
    public string EntityId { get; set; } = string.Empty;
    public decimal Score { get; set; }
    public string RiskBand { get; set; } = string.Empty;
    public string RiskFactorsJson { get; set; } = "[]";
    public string Recommendation { get; set; } = string.Empty;
    public string CorrelationId { get; set; } = string.Empty;
    public DateTimeOffset ScoredAt { get; set; } = DateTimeOffset.UtcNow;
}
