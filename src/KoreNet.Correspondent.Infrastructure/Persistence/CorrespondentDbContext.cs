namespace KoreNet.Correspondent.Infrastructure.Persistence;

using KoreNet.Correspondent.Domain.Models;
using Microsoft.EntityFrameworkCore;

public sealed class CorrespondentDbContext : DbContext
{
    public CorrespondentDbContext(DbContextOptions<CorrespondentDbContext> options) : base(options) { }

    public DbSet<MirrorStatement> MirrorStatements => Set<MirrorStatement>();
    public DbSet<CanonicalTransaction> CanonicalTransactions => Set<CanonicalTransaction>();
    public DbSet<DeltaLedger> DeltaLedgers => Set<DeltaLedger>();
    public DbSet<Corridor> Corridors => Set<Corridor>();
    public DbSet<CorridorScoreResult> CorridorScoreResults => Set<CorridorScoreResult>();
    public DbSet<CorridorTelemetry> CorridorTelemetries => Set<CorridorTelemetry>();
    public DbSet<CorridorTelemetryRollup> CorridorTelemetryRollups => Set<CorridorTelemetryRollup>();
    public DbSet<ConnectorCertification> ConnectorCertifications => Set<ConnectorCertification>();
    public DbSet<ConnectorExecutionState> ConnectorExecutionStates => Set<ConnectorExecutionState>();
    public DbSet<AlieRouteResult> AlieRouteResults => Set<AlieRouteResult>();
    public DbSet<ExecutionDecision> ExecutionDecisions => Set<ExecutionDecision>();
    public DbSet<EvidencePack> EvidencePacks => Set<EvidencePack>();

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<MirrorStatement>(e =>
        {
            e.HasKey(x => x.Id);
            e.HasIndex(x => x.GliId);
            e.HasMany(x => x.Transactions).WithOne().HasForeignKey(x => x.MirrorStatementId);
        });

        modelBuilder.Entity<CanonicalTransaction>(e =>
        {
            e.HasKey(x => x.Id);
            e.HasIndex(x => x.MirrorStatementId);
        });

        modelBuilder.Entity<DeltaLedger>(e =>
        {
            e.HasKey(x => x.Id);
            e.HasIndex(x => x.GliId);
        });

        modelBuilder.Entity<Corridor>(e =>
        {
            e.HasKey(x => x.Id);
            e.HasIndex(x => new { x.SourceCountry, x.DestinationCountry });
        });

        modelBuilder.Entity<CorridorScoreResult>(e =>
        {
            e.HasKey(x => x.Id);
            e.HasIndex(x => x.CorridorId);
        });

        modelBuilder.Entity<CorridorTelemetry>(e =>
        {
            e.HasKey(x => x.Id);
            e.HasIndex(x => new { x.CorridorId, x.RecordedUtc });
        });

        modelBuilder.Entity<CorridorTelemetryRollup>(e =>
        {
            e.HasKey(x => x.Id);
            e.HasIndex(x => x.CorridorId);
        });

        modelBuilder.Entity<ConnectorCertification>(e =>
        {
            e.HasKey(x => x.Id);
            e.HasIndex(x => x.ConnectorId);
        });

        modelBuilder.Entity<ConnectorExecutionState>(e =>
        {
            e.HasKey(x => x.Id);
            e.HasIndex(x => x.ConnectorId);
        });

        modelBuilder.Entity<AlieRouteResult>(e =>
        {
            e.HasKey(x => x.Id);
            e.HasIndex(x => x.RequestId);
        });

        modelBuilder.Entity<ExecutionDecision>(e =>
        {
            e.HasKey(x => x.Id);
            e.HasIndex(x => x.ExecutionRequestId);
        });

        modelBuilder.Entity<EvidencePack>(e =>
        {
            e.HasKey(x => x.Id);
            e.HasIndex(x => x.RequestId);
        });
    }
}
