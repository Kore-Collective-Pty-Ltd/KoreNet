using Microsoft.EntityFrameworkCore;
using Sentinel.Core.Models;
using Sentinel.Core.Services;

namespace Sentinel.Core.Data;

public class SentinelDbContext : DbContext
{
    public SentinelDbContext(DbContextOptions<SentinelDbContext> options) : base(options)
    {
    }

    public DbSet<Bond> Bonds { get; set; }
    public DbSet<VaultAccount> VaultAccounts { get; set; }
    public DbSet<MultisigApproval> MultisigApprovals { get; set; }
    public DbSet<VaultPairing> VaultPairings { get; set; }
    public DbSet<FamilyDirectorEntity> FamilyDirectorEntities { get; set; }
    public DbSet<ApiKey> ApiKeys { get; set; }
    public DbSet<UserIdentity> UserIdentities { get; set; }
    public DbSet<AccessPermission> AccessPermissions { get; set; }
    public DbSet<KCSASasginIntegration> KCSASasginIntegrations { get; set; }
    public DbSet<AlertDefinition> AlertDefinitions { get; set; }
    public DbSet<TriggerDefinition> TriggerDefinitions { get; set; }
    public DbSet<AlertExecution> AlertExecutions { get; set; }
    public DbSet<TriggerExecution> TriggerExecutions { get; set; }
    public DbSet<WatchlistEntity> WatchlistEntities { get; set; }
    public DbSet<Services.SuspiciousActivity> SuspiciousActivities { get; set; }
    public DbSet<RemediationExecution> RemediationExecutions { get; set; }
    public DbSet<EmergencyPaymentRequest> EmergencyPaymentRequests { get; set; }
    public DbSet<ProductionTraceRecord> ProductionTraceRecords { get; set; }
    public DbSet<SentinelOperator> SentinelOperators { get; set; }
    public DbSet<AuditSentinelOperator> AuditSentinelOperators { get; set; }

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<Bond>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Type).IsRequired().HasMaxLength(50);
            entity.Property(e => e.Value).HasPrecision(18, 4);
            entity.Property(e => e.Beneficiary).IsRequired().HasMaxLength(255);
            entity.Property(e => e.Guarantor).IsRequired().HasMaxLength(255);
            entity.HasIndex(e => e.Type);
            entity.HasIndex(e => e.IsActive);
        });

        modelBuilder.Entity<VaultAccount>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Address).IsRequired().HasMaxLength(255);
            entity.Property(e => e.Balance).HasPrecision(18, 4);
            entity.Property(e => e.Name).IsRequired().HasMaxLength(100);
            entity.HasIndex(e => e.Address).IsUnique();
        });

        modelBuilder.Entity<MultisigApproval>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Amount).HasPrecision(18, 4);
            entity.Property(e => e.TransactionType).IsRequired().HasMaxLength(50);
            entity.HasIndex(e => e.CreatedAt);
            entity.Ignore(e => e.IsApproved);
        });

        modelBuilder.Entity<VaultPairing>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.VaultId).IsRequired().HasMaxLength(255);
            entity.Property(e => e.ExternalAccountId).IsRequired().HasMaxLength(255);
            entity.Property(e => e.Provider).IsRequired().HasMaxLength(50);
            entity.HasIndex(e => new { e.VaultId, e.ExternalAccountId }).IsUnique();
        });

        modelBuilder.Entity<ApiKey>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.KeyId).IsRequired().HasMaxLength(255);
            entity.Property(e => e.KeyHash).IsRequired().HasMaxLength(255);
            entity.Property(e => e.Name).IsRequired().HasMaxLength(100);
            entity.Property(e => e.Module).IsRequired().HasMaxLength(50);
            entity.Property(e => e.KeyValue).IsRequired().HasMaxLength(255);
            entity.Property(e => e.KeyPreview).HasMaxLength(8);
            entity.Property(e => e.CreatedBy).IsRequired().HasMaxLength(100);
            entity.Property(e => e.Environment).IsRequired().HasMaxLength(50);
            entity.HasIndex(e => e.KeyHash).IsUnique();
            entity.HasIndex(e => e.Module);
            entity.HasIndex(e => e.KeyId).IsUnique();
            entity.Ignore(e => e.Permissions);
        });

        modelBuilder.Entity<UserIdentity>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Username).IsRequired().HasMaxLength(100);
            entity.Property(e => e.Email).IsRequired().HasMaxLength(255);
            entity.HasIndex(e => e.Username).IsUnique();
            entity.HasIndex(e => e.Email).IsUnique();
            entity.Ignore(e => e.Claims);
        });

        modelBuilder.Entity<AccessPermission>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Resource).IsRequired().HasMaxLength(100);
            entity.Property(e => e.Action).IsRequired().HasMaxLength(50);
            entity.Property(e => e.Role).IsRequired().HasMaxLength(50);
            entity.HasIndex(e => new { e.Role, e.Resource, e.Action }).IsUnique();
        });

        modelBuilder.Entity<KCSASasginIntegration>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.FilePath).IsRequired().HasMaxLength(500);
            entity.Property(e => e.AvailableBalance).HasPrecision(18, 4);
        });

        modelBuilder.Entity<EmergencyPaymentRequest>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Amount).HasPrecision(18, 4);
            entity.Property(e => e.Currency).IsRequired().HasMaxLength(3);
            entity.Property(e => e.Destination).IsRequired().HasMaxLength(100);
            entity.Property(e => e.DestinationAccount).IsRequired().HasMaxLength(100);
            entity.Property(e => e.EmergencyReason).IsRequired().HasMaxLength(500);
            entity.Property(e => e.RequestedBy).IsRequired().HasMaxLength(100);
            entity.Property(e => e.Status).IsRequired().HasMaxLength(50);
            entity.Property(e => e.CreatedAt).IsRequired();
            entity.Property(e => e.ExpiresAt).IsRequired();
            entity.Ignore(e => e.IsApproved);
            entity.Ignore(e => e.IsExpired);
        });

        modelBuilder.Entity<ProductionTraceRecord>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.TraceId).IsRequired().HasMaxLength(100);
            entity.Property(e => e.MT103Reference).IsRequired().HasMaxLength(100);
            entity.Property(e => e.TransactionId).IsRequired().HasMaxLength(100);
            entity.Property(e => e.Amount).HasPrecision(18, 4);
            entity.Property(e => e.Status).IsRequired().HasMaxLength(50);
            entity.Property(e => e.TracedAt).IsRequired();
        });

        modelBuilder.Entity<SentinelOperator>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.KoreId).IsRequired().HasMaxLength(34);
            entity.Property(e => e.OperatorName).IsRequired().HasMaxLength(255);
            entity.Property(e => e.Email).IsRequired().HasMaxLength(255);
            entity.Property(e => e.ServicePrincipalId).HasMaxLength(255);
            entity.Property(e => e.AppRegistrationId).HasMaxLength(255);
            entity.Property(e => e.ApprovedBy).HasMaxLength(255);
            entity.Property(e => e.DisabledBy).HasMaxLength(255);
            entity.Property(e => e.DisabledReason).HasMaxLength(1000);
            entity.HasIndex(e => e.KoreId).IsUnique();
            entity.HasIndex(e => e.Email);
            entity.HasIndex(e => e.Status);
            entity.HasIndex(e => e.OperatorType);
            entity.HasIndex(e => e.IsAllowedOperator);
            entity.HasIndex(e => e.CreatedAt);
            entity.Ignore(e => e.Roles);
            entity.Ignore(e => e.AssociatedKoreIdentities);
        });

        modelBuilder.Entity<AuditSentinelOperator>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.KoreId).IsRequired().HasMaxLength(34);
            entity.Property(e => e.OperatorName).IsRequired().HasMaxLength(255);
            entity.Property(e => e.ActionDetails).HasMaxLength(2000);
            entity.Property(e => e.PerformedBy).IsRequired().HasMaxLength(255);
            entity.Property(e => e.PerformedByKoreId).HasMaxLength(34);
            entity.Property(e => e.PreviousStatus).HasMaxLength(50);
            entity.Property(e => e.NewStatus).HasMaxLength(50);
            entity.Property(e => e.KrptActionId).HasMaxLength(100);
            entity.Property(e => e.KrptActionSummary).HasMaxLength(2000);
            entity.Property(e => e.AnomalyDetails).HasMaxLength(2000);
            entity.Property(e => e.IpAddress).HasMaxLength(50);
            entity.Property(e => e.UserAgent).HasMaxLength(500);
            entity.HasIndex(e => e.OperatorId);
            entity.HasIndex(e => e.Action);
            entity.HasIndex(e => e.PerformedAt);
            entity.HasIndex(e => e.AnomalyDetected);
            entity.HasIndex(e => new { e.OperatorId, e.PerformedAt });
            entity.Ignore(e => e.RevokedRoles);
            entity.Ignore(e => e.RevokedApiKeys);
            entity.Ignore(e => e.RevokedAccessTokens);
        });

        base.OnModelCreating(modelBuilder);
    }
}
