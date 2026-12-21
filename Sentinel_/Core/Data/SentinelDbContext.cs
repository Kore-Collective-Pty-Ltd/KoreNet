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
    public DbSet<SuspiciousActivity> SuspiciousActivities { get; set; }
    public DbSet<RemediationExecution> RemediationExecutions { get; set; }
    public DbSet<EmergencyPaymentRequest> EmergencyPaymentRequests { get; set; }
    public DbSet<ProductionTraceRecord> ProductionTraceRecords { get; set; }
    public DbSet<SovereignAgent> SovereignAgents { get; set; }
    public DbSet<FullSovereignProductionState> SovereignProductionStates { get; set; }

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

        modelBuilder.Entity<SovereignAgent>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.AgentId).IsRequired().HasMaxLength(100);
            entity.Property(e => e.Callsign).IsRequired().HasMaxLength(100);
            entity.Property(e => e.KoreId).IsRequired().HasMaxLength(100);
            entity.Property(e => e.Rank).HasMaxLength(50);
            entity.Property(e => e.Designation).HasMaxLength(200);
            entity.Property(e => e.AuthorityLevel).HasMaxLength(50);
            entity.Property(e => e.Domain).HasMaxLength(200);
            entity.Property(e => e.Capabilities).HasConversion(
                v => System.Text.Json.JsonSerializer.Serialize(v, (System.Text.Json.JsonSerializerOptions)null),
                v => System.Text.Json.JsonSerializer.Deserialize<List<string>>(v, (System.Text.Json.JsonSerializerOptions)null) ?? new List<string>());
            entity.Property(e => e.LICKVariants).HasConversion(
                v => System.Text.Json.JsonSerializer.Serialize(v, (System.Text.Json.JsonSerializerOptions)null),
                v => System.Text.Json.JsonSerializer.Deserialize<List<string>>(v, (System.Text.Json.JsonSerializerOptions)null) ?? new List<string>());
            entity.Property(e => e.OversightPermissions).HasConversion(
                v => System.Text.Json.JsonSerializer.Serialize(v, (System.Text.Json.JsonSerializerOptions)null),
                v => System.Text.Json.JsonSerializer.Deserialize<List<string>>(v, (System.Text.Json.JsonSerializerOptions)null) ?? new List<string>());
            entity.HasIndex(e => e.AgentId).IsUnique();
            entity.HasIndex(e => e.KoreId).IsUnique();
            entity.HasIndex(e => e.IsActive);
        });

        modelBuilder.Entity<FullSovereignProductionState>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.State).IsRequired().HasMaxLength(50);
            entity.Property(e => e.ActiveLICKVariants).HasConversion(
                v => System.Text.Json.JsonSerializer.Serialize(v, (System.Text.Json.JsonSerializerOptions)null),
                v => System.Text.Json.JsonSerializer.Deserialize<List<string>>(v, (System.Text.Json.JsonSerializerOptions)null) ?? new List<string>());
            entity.Property(e => e.ActiveModes).HasConversion(
                v => System.Text.Json.JsonSerializer.Serialize(v, (System.Text.Json.JsonSerializerOptions)null),
                v => System.Text.Json.JsonSerializer.Deserialize<List<string>>(v, (System.Text.Json.JsonSerializerOptions)null) ?? new List<string>());
            entity.OwnsOne(e => e.Orchestration, o =>
            {
                o.Property(x => x.Status).HasMaxLength(50);
                o.Property(x => x.Level).HasMaxLength(200);
            });
            entity.OwnsOne(e => e.Integration, i =>
            {
                i.Property(x => x.Status).HasMaxLength(50);
                i.Property(x => x.Ecosystems).HasConversion(
                    v => System.Text.Json.JsonSerializer.Serialize(v, (System.Text.Json.JsonSerializerOptions)null),
                    v => System.Text.Json.JsonSerializer.Deserialize<List<string>>(v, (System.Text.Json.JsonSerializerOptions)null) ?? new List<string>());
            });
            entity.OwnsOne(e => e.CrossIntegration, ci =>
            {
                ci.Property(x => x.Status).HasMaxLength(50);
                ci.Property(x => x.IntegratedPairs).HasConversion(
                    v => System.Text.Json.JsonSerializer.Serialize(v, (System.Text.Json.JsonSerializerOptions)null),
                    v => System.Text.Json.JsonSerializer.Deserialize<List<string>>(v, (System.Text.Json.JsonSerializerOptions)null) ?? new List<string>());
            });
            entity.OwnsOne(e => e.Validation, v =>
            {
                v.Property(x => x.Status).HasMaxLength(50);
            });
            entity.OwnsOne(e => e.Monitoring, m =>
            {
                m.Property(x => x.Status).HasMaxLength(50);
                m.Property(x => x.MonitorTypes).HasConversion(
                    v => System.Text.Json.JsonSerializer.Serialize(v, (System.Text.Json.JsonSerializerOptions)null),
                    v => System.Text.Json.JsonSerializer.Deserialize<List<string>>(v, (System.Text.Json.JsonSerializerOptions)null) ?? new List<string>());
            });
            entity.OwnsOne(e => e.Deployment, d =>
            {
                d.Property(x => x.Status).HasMaxLength(50);
                d.Property(x => x.Environment).HasMaxLength(50);
                d.Property(x => x.InfrastructureMode).HasMaxLength(50);
            });
        });

        base.OnModelCreating(modelBuilder);
    }
}
