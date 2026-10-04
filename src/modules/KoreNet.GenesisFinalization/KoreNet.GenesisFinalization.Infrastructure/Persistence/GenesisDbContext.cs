using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.Persistence.SqlServer.Conventions;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.GenesisFinalization.Infrastructure.Persistence;

public sealed class GenesisDbContext : DbContext
{
    // genesis_core schema
    public DbSet<GenesisRun> GenesisRuns => Set<GenesisRun>();
    public DbSet<GenesisSectionResult> GenesisSectionResults => Set<GenesisSectionResult>();

    // genesis_finalization schema
    public DbSet<InstitutionRecord> InstitutionRecords => Set<InstitutionRecord>();
    public DbSet<SignatoryRecord> SignatoryRecords => Set<SignatoryRecord>();
    public DbSet<AccountRecord> AccountRecords => Set<AccountRecord>();
    public DbSet<TreasuryProfile> TreasuryProfiles => Set<TreasuryProfile>();
    public DbSet<VaultRecord> VaultRecords => Set<VaultRecord>();
    public DbSet<CorridorRecord> CorridorRecords => Set<CorridorRecord>();
    public DbSet<ToggleRecord> ToggleRecords => Set<ToggleRecord>();
    public DbSet<VaultHydrationEvent> VaultHydrationEvents => Set<VaultHydrationEvent>();
    public DbSet<LiquidityRoute> LiquidityRoutes => Set<LiquidityRoute>();

    // genesis_ledger schema
    public DbSet<LedgerMergeJob> LedgerMergeJobs => Set<LedgerMergeJob>();
    public DbSet<LedgerSyncEvent> LedgerSyncEvents => Set<LedgerSyncEvent>();

    // genesis_topology schema
    public DbSet<TopologyGraphEntry> TopologyGraphEntries => Set<TopologyGraphEntry>();

    // genesis_remediation schema
    public DbSet<PaymentRemediationTask> PaymentRemediationTasks => Set<PaymentRemediationTask>();

    // genesis_audit schema
    public DbSet<GenesisAuditEntry> GenesisAuditEntries => Set<GenesisAuditEntry>();

    // genesis_reports schema
    public DbSet<GenesisReport> GenesisReports => Set<GenesisReport>();

    public GenesisDbContext(DbContextOptions<GenesisDbContext> options) : base(options) { }

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        var jsonColumnType = Database.IsSqlServer() ? "nvarchar(max)" : "jsonb";
        var textColumnType = Database.IsSqlServer() ? "nvarchar(max)" : "text";

        base.OnModelCreating(modelBuilder);

        // ========== genesis_core schema ==========

        modelBuilder.Entity<GenesisRun>(e =>
        {
            e.ToTable("genesis_runs", "genesis_core");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.RunLabel).HasMaxLength(512);
            e.Property(x => x.Status).HasConversion<string>().HasMaxLength(64);
            e.Property(x => x.TotalSections).IsRequired();
            e.Property(x => x.CompletedSections);
            e.Property(x => x.FailedSections);
            e.Property(x => x.SummaryJson).HasColumnType(jsonColumnType);
            e.Property(x => x.CreatedBy).HasMaxLength(256);
            e.Property(x => x.UpdatedBy).HasMaxLength(256);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => x.StartedAt);
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.Entity<GenesisSectionResult>(e =>
        {
            e.ToTable("genesis_section_results", "genesis_core");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.RunId).IsRequired();
            e.Property(x => x.Section).HasConversion<string>().HasMaxLength(64);
            e.Property(x => x.Status).HasConversion<string>().HasMaxLength(32);
            e.Property(x => x.DetailJson).HasColumnType(jsonColumnType);
            e.Property(x => x.ErrorJson).HasColumnType(jsonColumnType);
            e.Property(x => x.CreatedBy).HasMaxLength(256);
            e.Property(x => x.UpdatedBy).HasMaxLength(256);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => x.RunId);
            e.HasIndex(x => new { x.RunId, x.Section }).IsUnique();
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        // ========== genesis_finalization schema ==========

        modelBuilder.Entity<InstitutionRecord>(e =>
        {
            e.ToTable("institution_records", "genesis_finalization");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.InstitutionName).HasMaxLength(256).IsRequired();
            e.Property(x => x.Country).HasMaxLength(128);
            e.Property(x => x.Type).HasConversion<string>().HasMaxLength(64);
            e.Property(x => x.MetadataJson).HasColumnType(jsonColumnType);
            e.Property(x => x.CreatedBy).HasMaxLength(256);
            e.Property(x => x.UpdatedBy).HasMaxLength(256);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => x.InstitutionName);
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.Entity<SignatoryRecord>(e =>
        {
            e.ToTable("signatory_records", "genesis_finalization");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.InstitutionId).IsRequired();
            e.Property(x => x.FullName).HasMaxLength(256).IsRequired();
            e.Property(x => x.Role).HasMaxLength(256);
            e.Property(x => x.AuthorityScopesJson).HasColumnType(jsonColumnType);
            e.Property(x => x.MandateDocumentRef).HasMaxLength(256);
            e.Property(x => x.SpecimenSignatureRef).HasMaxLength(256);
            e.Property(x => x.CreatedBy).HasMaxLength(256);
            e.Property(x => x.UpdatedBy).HasMaxLength(256);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => x.InstitutionId);
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.Entity<AccountRecord>(e =>
        {
            e.ToTable("account_records", "genesis_finalization");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.InstitutionId).IsRequired();
            e.Property(x => x.AccountClass).HasConversion<string>().HasMaxLength(64);
            e.Property(x => x.Currency).HasConversion<string>().HasMaxLength(16);
            e.Property(x => x.AccountLabel).HasMaxLength(256);
            e.Property(x => x.AccountNumber).HasMaxLength(128);
            e.Property(x => x.RestrictionsJson).HasColumnType(jsonColumnType);
            e.Property(x => x.MetadataJson).HasColumnType(jsonColumnType);
            e.Property(x => x.CreatedBy).HasMaxLength(256);
            e.Property(x => x.UpdatedBy).HasMaxLength(256);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => x.InstitutionId);
            e.HasIndex(x => new { x.InstitutionId, x.AccountClass, x.Currency }).IsUnique();
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.Entity<TreasuryProfile>(e =>
        {
            e.ToTable("treasury_profiles", "genesis_finalization");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.InstitutionId).IsRequired();
            e.Property(x => x.TreasuryName).HasMaxLength(256).IsRequired();
            e.Property(x => x.Desk).HasConversion<string>().HasMaxLength(64);
            e.Property(x => x.RulesJson).HasColumnType(jsonColumnType);
            e.Property(x => x.CreatedBy).HasMaxLength(256);
            e.Property(x => x.UpdatedBy).HasMaxLength(256);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => x.InstitutionId);
            e.Property(x => x.AccountMappingsJson).HasColumnType(jsonColumnType);
            e.HasIndex(x => x.ParentTreasuryId);
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.Entity<VaultRecord>(e =>
        {
            e.ToTable("vault_records", "genesis_finalization");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.InstitutionId).IsRequired();
            e.Property(x => x.VaultType).HasConversion<string>().HasMaxLength(64);
            e.Property(x => x.VaultName).HasMaxLength(256).IsRequired();
            e.Property(x => x.CapabilitiesJson).HasColumnType(jsonColumnType);
            e.Property(x => x.CurrencyBucketsJson).HasColumnType(jsonColumnType);
            e.Property(x => x.AccountPairingJson).HasColumnType(jsonColumnType);
            e.Property(x => x.LiquidityThresholdsJson).HasColumnType(jsonColumnType);
            e.Property(x => x.RoutingRulesJson).HasColumnType(jsonColumnType);
            e.Property(x => x.ReserveBuffersJson).HasColumnType(jsonColumnType);
            e.Property(x => x.CreatedBy).HasMaxLength(256);
            e.Property(x => x.UpdatedBy).HasMaxLength(256);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => x.InstitutionId);
            e.HasIndex(x => new { x.InstitutionId, x.VaultType }).IsUnique();
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.Entity<CorridorRecord>(e =>
        {
            e.ToTable("corridor_records", "genesis_finalization");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.InstitutionId).IsRequired();
            e.Property(x => x.Correspondent).HasConversion<string>().HasMaxLength(64);
            e.Property(x => x.CorridorName).HasMaxLength(256).IsRequired();
            e.Property(x => x.SupportedRailsJson).HasColumnType(jsonColumnType);
            e.Property(x => x.CurrencyRoutesJson).HasColumnType(jsonColumnType);
            e.Property(x => x.SettlementRulesJson).HasColumnType(jsonColumnType);
            e.Property(x => x.ComplianceProfileJson).HasColumnType(jsonColumnType);
            e.Property(x => x.OperatingWindowsJson).HasColumnType(jsonColumnType);
            e.Property(x => x.AccountMappingsJson).HasColumnType(jsonColumnType);
            e.Property(x => x.CreatedBy).HasMaxLength(256);
            e.Property(x => x.UpdatedBy).HasMaxLength(256);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => x.InstitutionId);
            e.HasIndex(x => new { x.InstitutionId, x.Correspondent }).IsUnique();
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.Entity<ToggleRecord>(e =>
        {
            e.ToTable("toggle_records", "genesis_finalization");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.InstitutionId).IsRequired();
            e.Property(x => x.ToggleName).HasMaxLength(256).IsRequired();
            e.Property(x => x.ToggleType).HasConversion<string>().HasMaxLength(64);
            e.Property(x => x.DependencyGraphJson).HasColumnType(jsonColumnType);
            e.Property(x => x.ApprovalPathJson).HasColumnType(jsonColumnType);
            e.Property(x => x.EnvironmentScope).HasMaxLength(64);
            e.Property(x => x.CreatedBy).HasMaxLength(256);
            e.Property(x => x.UpdatedBy).HasMaxLength(256);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => x.InstitutionId);
            e.HasIndex(x => new { x.InstitutionId, x.ToggleType }).IsUnique();
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.Entity<VaultHydrationEvent>(e =>
        {
            e.ToTable("vault_hydration_events", "genesis_finalization");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.RunId).IsRequired();
            e.Property(x => x.VaultId).IsRequired();
            e.Property(x => x.VaultType).HasConversion<string>().HasMaxLength(64);
            e.Property(x => x.EventType).HasMaxLength(256).IsRequired();
            e.Property(x => x.DetailJson).HasColumnType(jsonColumnType);
            e.Property(x => x.CreatedBy).HasMaxLength(256);
            e.Property(x => x.UpdatedBy).HasMaxLength(256);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => x.RunId);
            e.HasIndex(x => x.VaultId);
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.Entity<LiquidityRoute>(e =>
        {
            e.ToTable("liquidity_routes", "genesis_finalization");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.InstitutionId).IsRequired();
            e.Property(x => x.Direction).HasConversion<string>().HasMaxLength(64);
            e.Property(x => x.RouteName).HasMaxLength(256).IsRequired();
            e.Property(x => x.LiquidityBandsJson).HasColumnType(jsonColumnType);
            e.Property(x => x.ReserveProtectionJson).HasColumnType(jsonColumnType);
            e.Property(x => x.ExposureCapsJson).HasColumnType(jsonColumnType);
            e.Property(x => x.CurrencyPreferencesJson).HasColumnType(jsonColumnType);
            e.Property(x => x.CreatedBy).HasMaxLength(256);
            e.Property(x => x.UpdatedBy).HasMaxLength(256);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => x.InstitutionId);
            e.HasIndex(x => new { x.InstitutionId, x.Direction }).IsUnique();
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        // ========== genesis_ledger schema ==========

        modelBuilder.Entity<LedgerMergeJob>(e =>
        {
            e.ToTable("ledger_merge_jobs", "genesis_ledger");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.RunId).IsRequired();
            e.Property(x => x.LedgerType).HasConversion<string>().HasMaxLength(64);
            e.Property(x => x.Status).HasConversion<string>().HasMaxLength(64);
            e.Property(x => x.MergeStrategyJson).HasColumnType(jsonColumnType);
            e.Property(x => x.ResultJson).HasColumnType(jsonColumnType);
            e.Property(x => x.CreatedBy).HasMaxLength(256);
            e.Property(x => x.UpdatedBy).HasMaxLength(256);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => x.RunId);
            e.HasIndex(x => new { x.RunId, x.LedgerType }).IsUnique();
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.Entity<LedgerSyncEvent>(e =>
        {
            e.ToTable("ledger_sync_events", "genesis_ledger");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.RunId).IsRequired();
            e.Property(x => x.LedgerType).HasConversion<string>().HasMaxLength(64);
            e.Property(x => x.Status).HasConversion<string>().HasMaxLength(64);
            e.Property(x => x.ChecksumValue).HasMaxLength(128);
            e.Property(x => x.DetailJson).HasColumnType(jsonColumnType);
            e.Property(x => x.CreatedBy).HasMaxLength(256);
            e.Property(x => x.UpdatedBy).HasMaxLength(256);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => x.RunId);
            e.HasIndex(x => new { x.RunId, x.LedgerType }).IsUnique();
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        // ========== genesis_topology schema ==========

        modelBuilder.Entity<TopologyGraphEntry>(e =>
        {
            e.ToTable("topology_graph_entries", "genesis_topology");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.RunId).IsRequired();
            e.Property(x => x.GraphType).HasConversion<string>().HasMaxLength(64);
            e.Property(x => x.NodeName).HasMaxLength(256).IsRequired();
            e.Property(x => x.NodeType).HasMaxLength(128);
            e.Property(x => x.ParentNodeName).HasMaxLength(256);
            e.Property(x => x.MetadataJson).HasColumnType(jsonColumnType);
            e.Property(x => x.CreatedBy).HasMaxLength(256);
            e.Property(x => x.UpdatedBy).HasMaxLength(256);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => x.RunId);
            e.HasIndex(x => x.GraphType);
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        // ========== genesis_remediation schema ==========

        modelBuilder.Entity<PaymentRemediationTask>(e =>
        {
            e.ToTable("payment_remediation_tasks", "genesis_remediation");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.RunId).IsRequired();
            e.Property(x => x.AnomalyType).HasConversion<string>().HasMaxLength(64);
            e.Property(x => x.Status).HasConversion<string>().HasMaxLength(64);
            e.Property(x => x.Description).HasMaxLength(2048);
            e.Property(x => x.AffectedEntityRef).HasMaxLength(256);
            e.Property(x => x.RecommendedAction).HasMaxLength(1024);
            e.Property(x => x.ResolutionNotes).HasMaxLength(2048);
            e.Property(x => x.DetailJson).HasColumnType(jsonColumnType);
            e.Property(x => x.CreatedBy).HasMaxLength(256);
            e.Property(x => x.UpdatedBy).HasMaxLength(256);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => x.RunId);
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        // ========== genesis_audit schema ==========

        modelBuilder.Entity<GenesisAuditEntry>(e =>
        {
            e.ToTable("genesis_audit_entries", "genesis_audit");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.RunId).IsRequired();
            e.Property(x => x.Section).HasConversion<string>().HasMaxLength(64);
            e.Property(x => x.Action).HasMaxLength(256).IsRequired();
            e.Property(x => x.EntityType).HasMaxLength(256);
            e.Property(x => x.EntityReference).HasMaxLength(512);
            e.Property(x => x.DetailJson).HasColumnType(jsonColumnType);
            e.Property(x => x.CorrelationId).HasMaxLength(128);
            e.Property(x => x.CreatedBy).HasMaxLength(256);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => x.RunId);
            e.HasIndex(x => x.CorrelationId);
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        // ========== genesis_reports schema ==========

        modelBuilder.Entity<GenesisReport>(e =>
        {
            e.ToTable("genesis_reports", "genesis_reports");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.RunId).IsRequired();
            e.Property(x => x.ReportType).HasMaxLength(128);
            e.Property(x => x.Title).HasMaxLength(512);
            e.Property(x => x.ReadinessState).HasConversion<string>().HasMaxLength(64);
            e.Property(x => x.ContentJson).HasColumnType(jsonColumnType);
            e.Property(x => x.ContentCsv).HasColumnType(textColumnType);
            e.Property(x => x.CreatedBy).HasMaxLength(256);
            e.Property(x => x.UpdatedBy).HasMaxLength(256);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => new { x.RunId, x.ReportType }).IsUnique();
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.ApplySnakeCaseNaming();
    }
}
