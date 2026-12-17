using Fabric.Data.Entities.Teams;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Diagnostics;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── Teams durability domain (migrated from KoreNet.Teams private context) ──
        // DbSet names are Teams-prefixed to match the already-folded Teams entities
        // and to avoid collisions on the shared context.
        public DbSet<TeamsM365ApprovalRequestEntity> TeamsM365Requests { get; set; }
        public DbSet<TeamsM365ApprovalStageEntity> TeamsM365Stages { get; set; }
        public DbSet<TeamsM365ApprovalDecisionEntity> TeamsM365Decisions { get; set; }
        public DbSet<TeamsM365ApprovalAuditEntity> TeamsM365Audit { get; set; }
        public DbSet<TeamsApprovalOutboxEntry> TeamsApprovalOutbox { get; set; }
        public DbSet<TeamsCardNonceEntity> TeamsCardNonces { get; set; }
        public DbSet<TeamsCardProgramGateEntity> TeamsCardProgramGates { get; set; }
        public DbSet<TeamsCardProgramEvidenceEntity> TeamsCardProgramEvidence { get; set; }

        private static readonly TeamsApprovalOutboxInterceptor s_teamsOutboxInterceptor = new();

        protected override void OnConfiguring(DbContextOptionsBuilder optionsBuilder)
        {
            optionsBuilder.AddInterceptors(s_teamsOutboxInterceptor);
            base.OnConfiguring(optionsBuilder);
        }
    }

    /// <summary>
    /// Mirrors <see cref="TeamsAuditLogEntity"/> inserts into <c>teams.teams_approval_outbox</c>
    /// inside the same transaction — the fold-in replacement for the
    /// <c>TeamsApprovalDbContext.SaveChangesAsync</c> override. Scoped strictly to Teams
    /// audit rows so no other module's entities are touched.
    /// </summary>
    internal sealed class TeamsApprovalOutboxInterceptor : SaveChangesInterceptor
    {
        private static void MirrorOutbox(DbContext? context)
        {
            if (context is null)
            {
                return;
            }

            var audits = context.ChangeTracker.Entries<TeamsAuditLogEntity>()
                .Where(entry => entry.State == EntityState.Added)
                .Select(entry => entry.Entity)
                .ToArray();
            if (audits.Length == 0)
            {
                return;
            }

            var outbox = context.Set<TeamsApprovalOutboxEntry>();
            foreach (var audit in audits)
            {
                if (!outbox.Local.Any(entry => entry.Id == audit.Id))
                {
                    outbox.Add(new TeamsApprovalOutboxEntry
                    {
                        Id = audit.Id,
                        CorrelationId = audit.CorrelationId,
                        EventType = audit.Action,
                        IsError = !audit.Success,
                        CreatedAt = audit.Timestamp,
                        NextAttemptAt = audit.Timestamp
                    });
                }
            }
        }

        public override InterceptionResult<int> SavingChanges(
            DbContextEventData eventData, InterceptionResult<int> result)
        {
            MirrorOutbox(eventData.Context);
            return base.SavingChanges(eventData, result);
        }

        public override ValueTask<InterceptionResult<int>> SavingChangesAsync(
            DbContextEventData eventData, InterceptionResult<int> result,
            CancellationToken cancellationToken = default)
        {
            MirrorOutbox(eventData.Context);
            return base.SavingChangesAsync(eventData, result, cancellationToken);
        }
    }
}
