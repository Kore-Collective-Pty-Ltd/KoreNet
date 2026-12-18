using Microsoft.EntityFrameworkCore;
using MLG.AnomalyHunt.Module.Entities;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── MLG Anomaly Hunt domain (migrated from MLG.AnomalyHunt.Module private
        // schema) ────────────────────────────────────────────────────────────
        // DbSet names are Mlg-prefixed to avoid collisions with other module
        // domains converging on the shared context.
        public DbSet<MLGAccountEntity> MlgAccounts { get; set; }
        public DbSet<MLGTransactionEntity> MlgTransactions { get; set; }
        public DbSet<MLGStatusEventEntity> MlgStatusEvents { get; set; }
        public DbSet<MLGNotificationEntity> MlgNotifications { get; set; }
        public DbSet<MLGRejectionEntity> MlgRejections { get; set; }
        public DbSet<MLGCreditEntity> MlgCredits { get; set; }
        public DbSet<MLGEvidenceArtifactEntity> MlgEvidenceArtifacts { get; set; }
        public DbSet<MLGCaseEntity> MlgCases { get; set; }
        public DbSet<MLGCaseTimelineEventEntity> MlgCaseTimelineEvents { get; set; }
        public DbSet<MLGCorrelationEntity> MlgCorrelations { get; set; }
        public DbSet<MLGIngestionJobEntity> MlgIngestionJobs { get; set; }
        public DbSet<MLGDetectionRunEntity> MlgDetectionRuns { get; set; }
    }
}
