using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;

namespace Sentinel.Core.Data;

/// <summary>
/// Backward-compatibility shim. The Sentinel persistence model has been folded
/// into the shared <see cref="FabricDbContext"/> (SQL Server, schema "sentinel").
/// This derived context keeps the legacy DbSet names so out-of-scope consumers
/// (legacy hosts, test projects) continue to compile; new code should inject
/// <see cref="FabricDbContext"/> directly via AddFabricData().
/// </summary>
[Obsolete("Use Fabric.Data.Data.FabricDbContext via AddFabricData().")]
public class SentinelDbContext : FabricDbContext
{
    public SentinelDbContext(DbContextOptions<SentinelDbContext> options)
        : base(options)
    {
    }

    public DbSet<Models.Bond> Bonds => Set<Models.Bond>();
    public DbSet<Models.VaultAccount> VaultAccounts => Set<Models.VaultAccount>();
    public DbSet<Models.MultisigApproval> MultisigApprovals => Set<Models.MultisigApproval>();
    public DbSet<Models.VaultPairing> VaultPairings => Set<Models.VaultPairing>();
    public DbSet<Models.FamilyDirectorEntity> FamilyDirectorEntities => Set<Models.FamilyDirectorEntity>();
    public DbSet<Models.ApiKey> ApiKeys => Set<Models.ApiKey>();
    public DbSet<Models.UserIdentity> UserIdentities => Set<Models.UserIdentity>();
    public DbSet<Models.AccessPermission> AccessPermissions => Set<Models.AccessPermission>();
    public DbSet<Models.KCSASasginIntegration> KCSASasginIntegrations => Set<Models.KCSASasginIntegration>();
    public DbSet<Services.AlertDefinition> AlertDefinitions => Set<Services.AlertDefinition>();
    public DbSet<Services.TriggerDefinition> TriggerDefinitions => Set<Services.TriggerDefinition>();
    public DbSet<Services.AlertExecution> AlertExecutions => Set<Services.AlertExecution>();
    public DbSet<Services.TriggerExecution> TriggerExecutions => Set<Services.TriggerExecution>();
    public DbSet<Services.WatchlistEntity> WatchlistEntities => Set<Services.WatchlistEntity>();
    public DbSet<Models.SuspiciousActivity> SuspiciousActivities => Set<Models.SuspiciousActivity>();
    public DbSet<Services.RemediationExecution> RemediationExecutions => Set<Services.RemediationExecution>();
    public DbSet<Models.EmergencyPaymentRequest> EmergencyPaymentRequests => Set<Models.EmergencyPaymentRequest>();
    public DbSet<Models.ProductionTraceRecord> ProductionTraceRecords => Set<Models.ProductionTraceRecord>();
    public DbSet<Models.SentinelOperator> SentinelOperators => Set<Models.SentinelOperator>();
    public DbSet<Models.AuditSentinelOperator> AuditSentinelOperators => Set<Models.AuditSentinelOperator>();
}
