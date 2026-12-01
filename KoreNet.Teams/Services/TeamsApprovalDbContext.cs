using Fabric.Data.Data;
using Fabric.Data.Entities.Teams;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Teams.Services;

/// <summary>
/// Backward-compatibility shim. The Teams approval persistence model has been
/// folded into the shared <see cref="FabricDbContext"/> (SQL Server, schema
/// "teams" — entities in Fabric.Data/Entities/Teams, the audit-to-outbox mirror
/// in the TeamsApprovalOutboxInterceptor). Keeps the legacy type name and DbSet
/// aliases so services and DI registrations keep compiling unchanged.
/// </summary>
public class TeamsApprovalDbContext : FabricDbContext
{
    public TeamsApprovalDbContext(DbContextOptions<TeamsApprovalDbContext> options)
        : base(options)
    {
    }

    public DbSet<TeamsCaseEntity> Cases => Set<TeamsCaseEntity>();
    public DbSet<TeamsApprovalEntity> Approvals => Set<TeamsApprovalEntity>();
    public DbSet<TeamsApprovalDecisionEntity> Decisions => Set<TeamsApprovalDecisionEntity>();
    public DbSet<TeamsAuditLogEntity> Audit => Set<TeamsAuditLogEntity>();
    public DbSet<TeamsApprovalOutboxEntry> Outbox => Set<TeamsApprovalOutboxEntry>();
    public DbSet<TeamsM365ApprovalRequestEntity> M365Requests => Set<TeamsM365ApprovalRequestEntity>();
    public DbSet<TeamsM365ApprovalStageEntity> M365Stages => Set<TeamsM365ApprovalStageEntity>();
    public DbSet<TeamsM365ApprovalDecisionEntity> M365Decisions => Set<TeamsM365ApprovalDecisionEntity>();
    public DbSet<TeamsM365ApprovalAuditEntity> M365Audit => Set<TeamsM365ApprovalAuditEntity>();
}
