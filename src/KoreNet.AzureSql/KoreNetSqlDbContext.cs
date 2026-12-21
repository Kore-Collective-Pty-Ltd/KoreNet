using KoreNet.AzureSql.Entities.Certification;
using KoreNet.AzureSql.Entities.Evidence;
using KoreNet.AzureSql.Entities.Krpt;
using KoreNet.AzureSql.Entities.Mqsga;
using KoreNet.AzureSql.Entities.Ledger;
using KoreNet.AzureSql.Entities.Omega;
using KoreNet.AzureSql.Entities.Payments;
using KoreNet.AzureSql.Entities.Reconciliation;
using KoreNet.AzureSql.Entities.Settlement;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.AzureSql;

/// <summary>
/// The single EF Core context that owns tables in the Azure SQL architecture
/// schemas (PLANE 08).
/// </summary>
/// <remarks>
/// One DDL author per object. Schema namespaces themselves are created by
/// <c>db/azure-sql/001_schemas.sql</c>; everything inside them is owned here.
/// Nothing else may issue DDL against these tables.
/// </remarks>
public class KoreNetSqlDbContext : DbContext
{
    public const string MigrationsHistoryTable = "__EFMigrationsHistory";
    public const string MigrationsHistorySchema = "operations";

    public DbSet<BankStatement> BankStatements => Set<BankStatement>();
    public DbSet<BankStatementEntry> BankStatementEntries => Set<BankStatementEntry>();
    public DbSet<BankStatementCollection> BankStatementCollections => Set<BankStatementCollection>();

    public DbSet<LedgerAccount> LedgerAccounts => Set<LedgerAccount>();
    public DbSet<JournalEntry> JournalEntries => Set<JournalEntry>();
    public DbSet<JournalLine> JournalLines => Set<JournalLine>();

    public DbSet<PaymentInstruction> PaymentInstructions => Set<PaymentInstruction>();
    public DbSet<SettlementRecord> Settlements => Set<SettlementRecord>();
    public DbSet<BankAcknowledgement> BankAcknowledgements => Set<BankAcknowledgement>();
    public DbSet<ReconciliationBreak> ReconciliationBreaks => Set<ReconciliationBreak>();

    public DbSet<EvidenceArtefact> EvidenceArtefacts => Set<EvidenceArtefact>();
    public DbSet<AuditEvent> AuditEvents => Set<AuditEvent>();

    public DbSet<KrptRun> KrptRuns => Set<KrptRun>();
    public DbSet<KrptSignature> KrptSignatures => Set<KrptSignature>();
    public DbSet<ComplianceCheck> ComplianceChecks => Set<ComplianceCheck>();
    public DbSet<ComplianceViolation> ComplianceViolations => Set<ComplianceViolation>();

    public DbSet<OmegaCapability> OmegaCapabilities => Set<OmegaCapability>();
    public DbSet<OmegaStatusHistory> OmegaStatusHistories => Set<OmegaStatusHistory>();
    public DbSet<OmegaEvidenceItem> OmegaEvidenceItems => Set<OmegaEvidenceItem>();
    public DbSet<OmegaDimensionAssessment> OmegaDimensionAssessments => Set<OmegaDimensionAssessment>();
    public DbSet<OmegaGateResult> OmegaGateResults => Set<OmegaGateResult>();
    public DbSet<OmegaCertificationRecord> OmegaCertificationRecords => Set<OmegaCertificationRecord>();
    public DbSet<OmegaSeal> OmegaSeals => Set<OmegaSeal>();
    public DbSet<OmegaRemediationWorkItem> OmegaRemediationWorkItems => Set<OmegaRemediationWorkItem>();
    public DbSet<OmegaDriftSignal> OmegaDriftSignals => Set<OmegaDriftSignal>();
    public DbSet<OmegaScorecardWeight> OmegaScorecardWeights => Set<OmegaScorecardWeight>();

    public DbSet<MqsgaEngagement> MqsgaEngagements => Set<MqsgaEngagement>();
    public DbSet<MqsgaEvidenceReview> MqsgaEvidenceReviews => Set<MqsgaEvidenceReview>();
    public DbSet<MqsgaFinding> MqsgaFindings => Set<MqsgaFinding>();
    public DbSet<MqsgaAttestation> MqsgaAttestations => Set<MqsgaAttestation>();

    public KoreNetSqlDbContext(DbContextOptions<KoreNetSqlDbContext> options)
        : base(options)
    {
    }

    protected override void OnModelCreating(ModelBuilder b)
    {
        base.OnModelCreating(b);

        b.Entity<BankStatement>(e =>
        {
            e.ToTable("bank_statements", "settlement", t =>
            {
                t.HasCheckConstraint(
                    "CK_bank_statements_currency_iso",
                    "[currency] LIKE '[A-Z][A-Z][A-Z]'");
                t.HasCheckConstraint(
                    "CK_bank_statements_totals_nonneg",
                    "[credit_total] >= 0 AND [debit_total] >= 0");
            });

            e.HasKey(x => x.StatementPk);
            e.Property(x => x.StatementPk).HasColumnName("statement_pk").UseIdentityColumn();

            e.Property(x => x.BankBic).HasColumnName("bank_bic")
                .HasMaxLength(11).IsRequired()
                .UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.StatementId).HasColumnName("statement_id")
                .HasMaxLength(140).IsRequired()
                .UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.AccountIdentifier).HasColumnName("account_identifier")
                .HasMaxLength(64).IsRequired()
                .UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.AccountName).HasColumnName("account_name").HasMaxLength(255);
            e.Property(x => x.Currency).HasColumnName("currency")
                .HasColumnType("char(3)").IsRequired()
                .UseCollation(KoreNetCollations.CaseSensitive);

            e.Property(x => x.OpeningBalance).HasColumnName("opening_balance").HasPrecision(38, 2);
            e.Property(x => x.ClosingBalance).HasColumnName("closing_balance").HasPrecision(38, 2);
            e.Property(x => x.CreditTotal).HasColumnName("credit_total").HasPrecision(38, 2).HasDefaultValue(0m);
            e.Property(x => x.DebitTotal).HasColumnName("debit_total").HasPrecision(38, 2).HasDefaultValue(0m);
            e.Property(x => x.EntryCount).HasColumnName("entry_count").HasDefaultValue(0);
            e.Property(x => x.Balanced).HasColumnName("balanced").IsRequired();

            e.Property(x => x.StatementDate).HasColumnName("statement_date");
            e.Property(x => x.PeriodFrom).HasColumnName("period_from");
            e.Property(x => x.PeriodTo).HasColumnName("period_to");

            e.Property(x => x.SourceChannel).HasColumnName("source_channel").HasMaxLength(32).IsRequired();
            e.Property(x => x.SourceFormat).HasColumnName("source_format").HasMaxLength(32).IsRequired();
            e.Property(x => x.SourceFileName).HasColumnName("source_file_name").HasMaxLength(512).IsRequired();
            e.Property(x => x.SourceSha256).HasColumnName("source_sha256")
                .HasColumnType("char(64)").IsRequired()
                .UseCollation(KoreNetCollations.CaseSensitive);

            e.Property(x => x.CollectedAt).HasColumnName("collected_at").IsRequired();
            e.Property(x => x.IngestedAt).HasColumnName("ingested_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");
            e.Property(x => x.CorrelationId).HasColumnName("correlation_id")
                .HasMaxLength(64)
                .UseCollation(KoreNetCollations.CaseSensitive);

            // Structural idempotency: a replayed collection cannot double-post.
            e.HasIndex(x => new { x.BankBic, x.StatementId })
                .IsUnique().HasDatabaseName("UX_bank_statements_identity");

            e.HasIndex(x => new { x.AccountIdentifier, x.StatementDate })
                .HasDatabaseName("IX_bank_statements_account")
                .IsDescending(false, true);
            e.HasIndex(x => new { x.BankBic, x.CollectedAt })
                .HasDatabaseName("IX_bank_statements_bic_collected")
                .IsDescending(false, true);
            e.HasIndex(x => x.BankBic)
                .HasDatabaseName("IX_bank_statements_unbalanced")
                .HasFilter("[balanced] = 0");
        });

        b.Entity<BankStatementEntry>(e =>
        {
            e.ToTable("bank_statement_entries", "settlement", t =>
            {
                t.HasCheckConstraint(
                    "CK_bank_statement_entries_side",
                    "[side] IN ('CREDIT','DEBIT')");
                t.HasCheckConstraint(
                    "CK_bank_statement_entries_amount_positive",
                    "[amount] > 0");
                t.HasCheckConstraint(
                    "CK_bank_statement_entries_currency_iso",
                    "[currency] LIKE '[A-Z][A-Z][A-Z]'");
            });

            e.HasKey(x => x.EntryPk);
            e.Property(x => x.EntryPk).HasColumnName("entry_pk").UseIdentityColumn();
            e.Property(x => x.StatementPk).HasColumnName("statement_pk").IsRequired();

            e.Property(x => x.EntryRef).HasColumnName("entry_ref")
                .HasMaxLength(140).IsRequired()
                .UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Side).HasColumnName("side")
                .HasMaxLength(6).IsRequired()
                .UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Amount).HasColumnName("amount").HasPrecision(38, 2).IsRequired();
            e.Property(x => x.Currency).HasColumnName("currency")
                .HasColumnType("char(3)").IsRequired()
                .UseCollation(KoreNetCollations.CaseSensitive);

            e.Property(x => x.ValueDate).HasColumnName("value_date");
            e.Property(x => x.BookingDate).HasColumnName("booking_date");
            e.Property(x => x.Counterparty).HasColumnName("counterparty").HasMaxLength(255);
            e.Property(x => x.CounterpartyAccount).HasColumnName("counterparty_account")
                .HasMaxLength(64)
                .UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Remittance).HasColumnName("remittance");

            e.Property(x => x.Uetr).HasColumnName("uetr")
                .HasMaxLength(36)
                .UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.EndToEndId).HasColumnName("end_to_end_id")
                .HasMaxLength(140)
                .UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.BankReference).HasColumnName("bank_reference")
                .HasMaxLength(140)
                .UseCollation(KoreNetCollations.CaseSensitive);

            e.HasOne(x => x.Statement)
                .WithMany(x => x.Entries)
                .HasForeignKey(x => x.StatementPk)
                .OnDelete(DeleteBehavior.Cascade);

            e.HasIndex(x => new { x.StatementPk, x.EntryRef })
                .IsUnique().HasDatabaseName("UX_bank_statement_entries_identity");
            e.HasIndex(x => x.StatementPk)
                .HasDatabaseName("IX_bank_statement_entries_statement");
            e.HasIndex(x => x.Uetr)
                .HasDatabaseName("IX_bank_statement_entries_uetr")
                .HasFilter("[uetr] IS NOT NULL");
            e.HasIndex(x => x.EndToEndId)
                .HasDatabaseName("IX_bank_statement_entries_e2e")
                .HasFilter("[end_to_end_id] IS NOT NULL");
        });

        b.Entity<BankStatementCollection>(e =>
        {
            e.ToTable("bank_statement_collections", "settlement", t =>
            {
                t.HasCheckConstraint(
                    "CK_bank_statement_collections_outcome",
                    "[outcome] IN ('INGESTED','NO_STATEMENT','UNBALANCED','PARSE_FAILED','TRANSPORT_FAILED','NOT_CONFIGURED')");
            });

            e.HasKey(x => x.CollectionPk);
            e.Property(x => x.CollectionPk).HasColumnName("collection_pk").UseIdentityColumn();

            e.Property(x => x.BankBic).HasColumnName("bank_bic")
                .HasMaxLength(11).IsRequired()
                .UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.AccountIdentifier).HasColumnName("account_identifier")
                .HasMaxLength(64)
                .UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.SourceChannel).HasColumnName("source_channel").HasMaxLength(32).IsRequired();
            e.Property(x => x.AttemptedAt).HasColumnName("attempted_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");
            e.Property(x => x.Outcome).HasColumnName("outcome")
                .HasMaxLength(32).IsRequired()
                .UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.FilesFound).HasColumnName("files_found").HasDefaultValue(0);
            e.Property(x => x.StatementsIngested).HasColumnName("statements_ingested").HasDefaultValue(0);
            e.Property(x => x.Detail).HasColumnName("detail");
            e.Property(x => x.CorrelationId).HasColumnName("correlation_id")
                .HasMaxLength(64)
                .UseCollation(KoreNetCollations.CaseSensitive);

            e.HasIndex(x => new { x.BankBic, x.AttemptedAt })
                .HasDatabaseName("IX_bank_statement_collections_bic_attempted")
                .IsDescending(false, true);
        });

        ConfigureLedger(b);
        ConfigurePaymentsAndSettlement(b);
        ConfigureEvidence(b);
        ConfigureKrptAndCompliance(b);
        ConfigureOmega(b);
        ConfigureMqsga(b);
    }

    private static void ConfigureMqsga(ModelBuilder b)
    {
        b.Entity<MqsgaEngagement>(e =>
        {
            e.ToTable("mqsga_engagements", "certification", t =>
            {
                t.HasCheckConstraint("CK_mqsga_engagements_status",
                    $"[status] IN ({MqsgaEngagementStatus.SqlInList()})");
                // Separation of duty (directive §11): an engagement whose auditor
                // is the implementer is self-audit and cannot be written.
                t.HasCheckConstraint("CK_mqsga_engagements_independence",
                    "[auditor] <> [implemented_by]");
            });

            e.HasKey(x => x.EngagementPk);
            e.Property(x => x.EngagementPk).HasColumnName("engagement_pk").UseIdentityColumn();
            e.Property(x => x.EngagementId).HasColumnName("engagement_id")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.CapabilityPk).HasColumnName("capability_pk").IsRequired();
            e.Property(x => x.Auditor).HasColumnName("auditor")
                .HasMaxLength(256).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.ImplementedBy).HasColumnName("implemented_by")
                .HasMaxLength(256).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Scope).HasColumnName("scope").HasMaxLength(64).IsRequired();
            e.Property(x => x.Status).HasColumnName("status")
                .HasMaxLength(16).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.OpenedAt).HasColumnName("opened_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");
            e.Property(x => x.ConcludedAt).HasColumnName("concluded_at");
            e.Property(x => x.CorrelationId).HasColumnName("correlation_id")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Detail).HasColumnName("detail");

            e.HasOne(x => x.Capability).WithMany()
                .HasForeignKey(x => x.CapabilityPk).OnDelete(DeleteBehavior.Cascade);
            e.HasIndex(x => x.EngagementId).IsUnique().HasDatabaseName("UX_mqsga_engagements_id");
            e.HasIndex(x => new { x.CapabilityPk, x.Status }).HasDatabaseName("IX_mqsga_engagements_capability");
        });

        b.Entity<MqsgaEvidenceReview>(e =>
        {
            e.ToTable("mqsga_evidence_reviews", "certification", t =>
            {
                t.HasCheckConstraint("CK_mqsga_reviews_outcome",
                    $"[outcome] IN ({MqsgaReviewOutcome.SqlInList()})");
                t.HasCheckConstraint("CK_mqsga_reviews_reviewer_present",
                    "LEN(LTRIM([reviewer])) > 0");
                t.HasCheckConstraint("CK_mqsga_reviews_sha256_length",
                    "[reviewer_sha256] IS NULL OR LEN([reviewer_sha256]) = 64");
            });

            e.HasKey(x => x.ReviewPk);
            e.Property(x => x.ReviewPk).HasColumnName("review_pk").UseIdentityColumn();
            e.Property(x => x.EngagementPk).HasColumnName("engagement_pk").IsRequired();
            e.Property(x => x.EvidencePk).HasColumnName("evidence_pk").IsRequired();
            e.Property(x => x.Outcome).HasColumnName("outcome")
                .HasMaxLength(16).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.ReviewerSha256).HasColumnName("reviewer_sha256")
                .HasColumnType("char(64)").UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Reviewer).HasColumnName("reviewer").HasMaxLength(256).IsRequired();
            e.Property(x => x.ReviewedAt).HasColumnName("reviewed_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");
            e.Property(x => x.CorrelationId).HasColumnName("correlation_id")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Detail).HasColumnName("detail");

            e.HasOne(x => x.Engagement).WithMany(x => x.Reviews)
                .HasForeignKey(x => x.EngagementPk).OnDelete(DeleteBehavior.Cascade);
            e.HasOne(x => x.Evidence).WithMany()
                .HasForeignKey(x => x.EvidencePk).OnDelete(DeleteBehavior.Restrict);
            // One current review per evidence item per engagement.
            e.HasIndex(x => new { x.EngagementPk, x.EvidencePk })
                .IsUnique().HasDatabaseName("UX_mqsga_reviews_evidence");
        });

        b.Entity<MqsgaFinding>(e =>
        {
            e.ToTable("mqsga_findings", "certification", t =>
            {
                t.HasCheckConstraint("CK_mqsga_findings_severity",
                    $"[severity] IN ({MqsgaFindingSeverity.SqlInList()})");
                t.HasCheckConstraint("CK_mqsga_findings_status",
                    $"[status] IN ({MqsgaFindingStatus.SqlInList()})");
                t.HasCheckConstraint("CK_mqsga_findings_resolution_paired",
                    "CASE WHEN [resolved_at] IS NULL THEN 1 ELSE 0 END = "
                    + "CASE WHEN [resolution] IS NULL THEN 0 ELSE 1 END");
            });

            e.HasKey(x => x.FindingPk);
            e.Property(x => x.FindingPk).HasColumnName("finding_pk").UseIdentityColumn();
            e.Property(x => x.EngagementPk).HasColumnName("engagement_pk").IsRequired();
            e.Property(x => x.CapabilityPk).HasColumnName("capability_pk").IsRequired();
            e.Property(x => x.SubjectRef).HasColumnName("subject_ref")
                .HasMaxLength(16).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Severity).HasColumnName("severity")
                .HasMaxLength(16).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Status).HasColumnName("status")
                .HasMaxLength(16).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Title).HasColumnName("title").HasMaxLength(512).IsRequired();
            e.Property(x => x.Detail).HasColumnName("detail");
            e.Property(x => x.RaisedBy).HasColumnName("raised_by").HasMaxLength(256).IsRequired();
            e.Property(x => x.RaisedAt).HasColumnName("raised_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");
            e.Property(x => x.ResolvedAt).HasColumnName("resolved_at");
            e.Property(x => x.Resolution).HasColumnName("resolution").HasMaxLength(1024);
            e.Property(x => x.CorrelationId).HasColumnName("correlation_id")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);

            e.HasOne(x => x.Engagement).WithMany(x => x.Findings)
                .HasForeignKey(x => x.EngagementPk).OnDelete(DeleteBehavior.Cascade);
            e.HasOne(x => x.Capability).WithMany()
                .HasForeignKey(x => x.CapabilityPk).OnDelete(DeleteBehavior.Restrict);
            e.HasIndex(x => new { x.CapabilityPk, x.Status }).HasDatabaseName("IX_mqsga_findings_open");
        });

        b.Entity<MqsgaAttestation>(e =>
        {
            e.ToTable("mqsga_attestations", "certification", t =>
            {
                t.HasCheckConstraint("CK_mqsga_attestations_verdict",
                    $"[verdict] IN ({MqsgaVerdict.SqlInList()})");
                t.HasCheckConstraint("CK_mqsga_attestations_algorithm",
                    "[algorithm] IN ('RS256','ES256','HS256')");
                t.HasCheckConstraint("CK_mqsga_attestations_sha256_length",
                    "LEN([package_sha256]) = 64");
                // Independence (directive §11): the auditor and the implementer
                // are different identities, enforced so it cannot be written around.
                t.HasCheckConstraint("CK_mqsga_attestations_independence",
                    "[auditor] <> [implemented_by]");
            });

            e.HasKey(x => x.AttestationPk);
            e.Property(x => x.AttestationPk).HasColumnName("attestation_pk").UseIdentityColumn();
            e.Property(x => x.EngagementPk).HasColumnName("engagement_pk").IsRequired();
            e.Property(x => x.CapabilityPk).HasColumnName("capability_pk").IsRequired();
            e.Property(x => x.Verdict).HasColumnName("verdict")
                .HasMaxLength(16).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Auditor).HasColumnName("auditor")
                .HasMaxLength(256).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.ImplementedBy).HasColumnName("implemented_by")
                .HasMaxLength(256).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Package).HasColumnName("package").IsRequired();
            e.Property(x => x.PackageSha256).HasColumnName("package_sha256")
                .HasColumnType("char(64)").IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Signature).HasColumnName("signature").HasMaxLength(4096).IsRequired();
            e.Property(x => x.Algorithm).HasColumnName("algorithm")
                .HasMaxLength(8).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.AnchorReference).HasColumnName("anchor_reference").HasMaxLength(256);
            e.Property(x => x.IssuedAt).HasColumnName("issued_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");
            e.Property(x => x.ExpiresAt).HasColumnName("expires_at");
            e.Property(x => x.CorrelationId).HasColumnName("correlation_id")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Detail).HasColumnName("detail");

            e.HasOne(x => x.Engagement).WithMany(x => x.Attestations)
                .HasForeignKey(x => x.EngagementPk).OnDelete(DeleteBehavior.Cascade);
            e.HasOne(x => x.Capability).WithMany()
                .HasForeignKey(x => x.CapabilityPk).OnDelete(DeleteBehavior.Restrict);
            e.HasIndex(x => new { x.CapabilityPk, x.IssuedAt })
                .HasDatabaseName("IX_mqsga_attestations_capability").IsDescending(false, true);
        });
    }

    private static void ConfigureOmega(ModelBuilder b)
    {
        b.Entity<OmegaCapability>(e =>
        {
            e.ToTable("omega_capabilities", "certification", t =>
            {
                t.HasCheckConstraint("CK_omega_capabilities_status",
                    $"[current_status] IN ({OmegaStatus.SqlInList()})");
                t.HasCheckConstraint("CK_omega_capabilities_scope",
                    $"[scope] IN ({OmegaScope.SqlInList()})");
                t.HasCheckConstraint("CK_omega_capabilities_counts",
                    "[dimensions_passing] BETWEEN 0 AND 16 AND [gates_passing] BETWEEN 0 AND 8");
            });

            e.HasKey(x => x.CapabilityPk);
            e.Property(x => x.CapabilityPk).HasColumnName("capability_pk").UseIdentityColumn();
            e.Property(x => x.CapabilityId).HasColumnName("capability_id")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Name).HasColumnName("name").HasMaxLength(128).IsRequired();
            e.Property(x => x.Scope).HasColumnName("scope")
                .HasMaxLength(16).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.CertificationScope).HasColumnName("certification_scope").HasMaxLength(512).IsRequired();
            e.Property(x => x.Version).HasColumnName("version").HasMaxLength(64).IsRequired();
            e.Property(x => x.ImplementationOwner).HasColumnName("implementation_owner").HasMaxLength(256).IsRequired();
            e.Property(x => x.ImplementedBy).HasColumnName("implemented_by")
                .HasMaxLength(256).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.SourceRepositories).HasColumnName("source_repositories").IsRequired();
            e.Property(x => x.ServiceDependencies).HasColumnName("service_dependencies").IsRequired();
            e.Property(x => x.InfrastructureDependencies).HasColumnName("infrastructure_dependencies").IsRequired();
            e.Property(x => x.ApiContracts).HasColumnName("api_contracts").IsRequired();
            e.Property(x => x.EventContracts).HasColumnName("event_contracts").IsRequired();
            e.Property(x => x.DatabaseDependencies).HasColumnName("database_dependencies").IsRequired();
            e.Property(x => x.SecurityRequirements).HasColumnName("security_requirements").IsRequired();
            e.Property(x => x.OperationalRequirements).HasColumnName("operational_requirements").IsRequired();
            e.Property(x => x.RequiredTestSuites).HasColumnName("required_test_suites").IsRequired();
            e.Property(x => x.RequiredAuditControls).HasColumnName("required_audit_controls").IsRequired();
            e.Property(x => x.CurrentStatus).HasColumnName("current_status")
                .HasMaxLength(32).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.QualityScore).HasColumnName("quality_score").HasPrecision(6, 2);
            e.Property(x => x.DimensionsPassing).HasColumnName("dimensions_passing").HasDefaultValue(0);
            e.Property(x => x.GatesPassing).HasColumnName("gates_passing").HasDefaultValue(0);
            e.Property(x => x.LastEvaluatedAt).HasColumnName("last_evaluated_at");
            e.Property(x => x.NextEvaluationDue).HasColumnName("next_evaluation_due");
            e.Property(x => x.CreatedAt).HasColumnName("created_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");
            e.Property(x => x.UpdatedAt).HasColumnName("updated_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");

            e.HasIndex(x => x.CapabilityId).IsUnique().HasDatabaseName("UX_omega_capabilities_id");
            e.HasIndex(x => new { x.Scope, x.CurrentStatus }).HasDatabaseName("IX_omega_capabilities_status");
        });

        b.Entity<OmegaStatusHistory>(e =>
        {
            e.ToTable("omega_status_history", "certification", t =>
            {
                t.HasCheckConstraint("CK_omega_history_to_status",
                    $"[to_status] IN ({OmegaStatus.SqlInList()})");
                t.HasCheckConstraint("CK_omega_history_from_status",
                    $"[from_status] IS NULL OR [from_status] IN ({OmegaStatus.SqlInList()})");
                // An unattributed transition is not an audit record.
                t.HasCheckConstraint("CK_omega_history_actor_present", "LEN(LTRIM([actor])) > 0");
            });

            e.HasKey(x => x.HistoryPk);
            e.Property(x => x.HistoryPk).HasColumnName("history_pk").UseIdentityColumn();
            e.Property(x => x.CapabilityPk).HasColumnName("capability_pk").IsRequired();
            e.Property(x => x.FromStatus).HasColumnName("from_status")
                .HasMaxLength(32).UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.ToStatus).HasColumnName("to_status")
                .HasMaxLength(32).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Reason).HasColumnName("reason").HasMaxLength(1024).IsRequired();
            e.Property(x => x.Actor).HasColumnName("actor").HasMaxLength(256).IsRequired();
            e.Property(x => x.EvidenceRootSha256).HasColumnName("evidence_root_sha256")
                .HasColumnType("char(64)").UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.CorrelationId).HasColumnName("correlation_id")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.OccurredAt).HasColumnName("occurred_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");

            e.HasOne(x => x.Capability).WithMany(x => x.StatusHistory)
                .HasForeignKey(x => x.CapabilityPk).OnDelete(DeleteBehavior.Cascade);
            e.HasIndex(x => new { x.CapabilityPk, x.OccurredAt })
                .HasDatabaseName("IX_omega_history_capability").IsDescending(false, true);
        });

        b.Entity<OmegaEvidenceItem>(e =>
        {
            e.ToTable("omega_evidence_items", "certification", t =>
            {
                t.HasCheckConstraint("CK_omega_evidence_type",
                    $"[evidence_type] IN ({OmegaEvidenceType.SqlInList()})");
                t.HasCheckConstraint("CK_omega_evidence_dimension",
                    $"[dimension] IS NULL OR [dimension] IN ({OmegaDimension.SqlInList()})");
                t.HasCheckConstraint("CK_omega_evidence_provenance",
                    $"[provenance] IN ({EvidenceProvenance.SqlInList()})");
                t.HasCheckConstraint("CK_omega_evidence_sha256_length", "LEN([sha256]) = 64");
                // An evidence item must point at something: the evidence store or an
                // external location. An item pointing at nothing is an assertion.
                t.HasCheckConstraint("CK_omega_evidence_located",
                    "[artefact_pk] IS NOT NULL OR [uri] IS NOT NULL");
            });

            e.HasKey(x => x.EvidencePk);
            e.Property(x => x.EvidencePk).HasColumnName("evidence_pk").UseIdentityColumn();
            e.Property(x => x.CapabilityPk).HasColumnName("capability_pk").IsRequired();
            e.Property(x => x.EvidenceType).HasColumnName("evidence_type")
                .HasMaxLength(32).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Dimension).HasColumnName("dimension")
                .HasMaxLength(4).UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Provenance).HasColumnName("provenance")
                .HasMaxLength(24).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Sha256).HasColumnName("sha256")
                .HasColumnType("char(64)").IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.ArtefactPk).HasColumnName("artefact_pk");
            e.Property(x => x.Uri).HasColumnName("uri").HasMaxLength(1024);
            e.Property(x => x.Scope).HasColumnName("scope").HasMaxLength(256).IsRequired();
            e.Property(x => x.Producer).HasColumnName("producer").HasMaxLength(256).IsRequired();
            e.Property(x => x.Valid).HasColumnName("valid").HasDefaultValue(true);
            e.Property(x => x.RetentionPolicy).HasColumnName("retention_policy").HasMaxLength(64).IsRequired();
            e.Property(x => x.IssuedAt).HasColumnName("issued_at").IsRequired();
            e.Property(x => x.ExpiresAt).HasColumnName("expires_at");
            e.Property(x => x.RecordedAt).HasColumnName("recorded_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");
            e.Property(x => x.CorrelationId).HasColumnName("correlation_id")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Detail).HasColumnName("detail");

            e.HasOne(x => x.Capability).WithMany(x => x.Evidence)
                .HasForeignKey(x => x.CapabilityPk).OnDelete(DeleteBehavior.Cascade);
            e.HasIndex(x => new { x.CapabilityPk, x.Dimension, x.EvidenceType })
                .HasDatabaseName("IX_omega_evidence_capability");
            e.HasIndex(x => x.ExpiresAt).HasDatabaseName("IX_omega_evidence_expiry")
                .HasFilter("[expires_at] IS NOT NULL AND [valid] = 1");
        });

        b.Entity<OmegaDimensionAssessment>(e =>
        {
            e.ToTable("omega_dimension_assessments", "certification", t =>
            {
                t.HasCheckConstraint("CK_omega_assessments_dimension",
                    $"[dimension] IN ({OmegaDimension.SqlInList()})");
                t.HasCheckConstraint("CK_omega_assessments_outcome",
                    $"[outcome] IN ({OmegaOutcome.SqlInList()})");
                // A pass over nothing is the §0.12 failure: checks that could not
                // fail reported as passed. PASS without an evidence root is rejected.
                t.HasCheckConstraint("CK_omega_assessments_pass_has_evidence",
                    "[outcome] <> 'PASS' OR [evidence_root_sha256] IS NOT NULL");
            });

            e.HasKey(x => x.AssessmentPk);
            e.Property(x => x.AssessmentPk).HasColumnName("assessment_pk").UseIdentityColumn();
            e.Property(x => x.CapabilityPk).HasColumnName("capability_pk").IsRequired();
            e.Property(x => x.Dimension).HasColumnName("dimension")
                .HasMaxLength(4).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Outcome).HasColumnName("outcome")
                .HasMaxLength(16).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.EvidenceRootSha256).HasColumnName("evidence_root_sha256")
                .HasColumnType("char(64)").UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.EvaluatedBy).HasColumnName("evaluated_by").HasMaxLength(256).IsRequired();
            e.Property(x => x.EvaluatedAt).HasColumnName("evaluated_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");
            e.Property(x => x.CorrelationId).HasColumnName("correlation_id")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Detail).HasColumnName("detail");

            e.HasOne(x => x.Capability).WithMany(x => x.Assessments)
                .HasForeignKey(x => x.CapabilityPk).OnDelete(DeleteBehavior.Cascade);
            // One current assessment per dimension per capability.
            e.HasIndex(x => new { x.CapabilityPk, x.Dimension })
                .IsUnique().HasDatabaseName("UX_omega_assessments_dimension");
        });

        b.Entity<OmegaGateResult>(e =>
        {
            e.ToTable("omega_gate_results", "certification", t =>
            {
                t.HasCheckConstraint("CK_omega_gates_gate",
                    $"[gate] IN ({OmegaGate.SqlInList()})");
                t.HasCheckConstraint("CK_omega_gates_outcome",
                    $"[outcome] IN ({OmegaOutcome.SqlInList()})");
                // A passed gate stands on an evidence root or, for G8, the signed
                // certification record. Nothing else.
                t.HasCheckConstraint("CK_omega_gates_pass_has_evidence",
                    "[outcome] <> 'PASS' OR [evidence_root_sha256] IS NOT NULL "
                    + "OR [certification_record_pk] IS NOT NULL");
            });

            e.HasKey(x => x.GateResultPk);
            e.Property(x => x.GateResultPk).HasColumnName("gate_result_pk").UseIdentityColumn();
            e.Property(x => x.CapabilityPk).HasColumnName("capability_pk").IsRequired();
            e.Property(x => x.Gate).HasColumnName("gate")
                .HasMaxLength(4).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Outcome).HasColumnName("outcome")
                .HasMaxLength(16).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.EvidenceRootSha256).HasColumnName("evidence_root_sha256")
                .HasColumnType("char(64)").UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.CertificationRecordPk).HasColumnName("certification_record_pk");
            e.Property(x => x.EvaluatedBy).HasColumnName("evaluated_by").HasMaxLength(256).IsRequired();
            e.Property(x => x.EvaluatedAt).HasColumnName("evaluated_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");
            e.Property(x => x.CorrelationId).HasColumnName("correlation_id")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Detail).HasColumnName("detail");

            e.HasOne(x => x.Capability).WithMany(x => x.GateResults)
                .HasForeignKey(x => x.CapabilityPk).OnDelete(DeleteBehavior.Cascade);
            e.HasIndex(x => new { x.CapabilityPk, x.Gate })
                .IsUnique().HasDatabaseName("UX_omega_gates_gate");
        });

        b.Entity<OmegaCertificationRecord>(e =>
        {
            e.ToTable("omega_certification_records", "certification", t =>
            {
                t.HasCheckConstraint("CK_omega_records_decision",
                    $"[decision] IN ({OmegaDecision.SqlInList()})");
                t.HasCheckConstraint("CK_omega_records_root_length",
                    "LEN([evidence_root_sha256]) = 64");
                // A certification is a commitment to evidence; CERTIFIED requires
                // both the seal and the root it sealed.
                t.HasCheckConstraint("CK_omega_records_certified_has_seal",
                    "[decision] <> 'CERTIFIED' OR [seal_pk] IS NOT NULL");
                // No self-certification (directive §17). The deciding party and the
                // implementing party are different identities, enforced here so it
                // cannot be written around.
                t.HasCheckConstraint("CK_omega_records_no_self_cert",
                    "[decided_by] <> [implemented_by]");
            });

            e.HasKey(x => x.RecordPk);
            e.Property(x => x.RecordPk).HasColumnName("record_pk").UseIdentityColumn();
            e.Property(x => x.CapabilityPk).HasColumnName("capability_pk").IsRequired();
            e.Property(x => x.Decision).HasColumnName("decision")
                .HasMaxLength(16).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.DecidedBy).HasColumnName("decided_by")
                .HasMaxLength(256).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.ImplementedBy).HasColumnName("implemented_by")
                .HasMaxLength(256).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.EvidenceRootSha256).HasColumnName("evidence_root_sha256")
                .HasColumnType("char(64)").IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.SealPk).HasColumnName("seal_pk");
            e.Property(x => x.ReassessmentDue).HasColumnName("reassessment_due");
            e.Property(x => x.DecidedAt).HasColumnName("decided_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");
            e.Property(x => x.CorrelationId).HasColumnName("correlation_id")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Detail).HasColumnName("detail");

            e.HasOne(x => x.Capability).WithMany(x => x.Certifications)
                .HasForeignKey(x => x.CapabilityPk).OnDelete(DeleteBehavior.Cascade);
            e.HasOne(x => x.Seal).WithMany()
                .HasForeignKey(x => x.SealPk).OnDelete(DeleteBehavior.Restrict);
            e.HasIndex(x => new { x.CapabilityPk, x.DecidedAt })
                .HasDatabaseName("IX_omega_records_capability").IsDescending(false, true);
        });

        b.Entity<OmegaSeal>(e =>
        {
            e.ToTable("omega_seals", "certification", t =>
            {
                t.HasCheckConstraint("CK_omega_seals_algorithm",
                    "[algorithm] IN ('RS256','ES256','HS256')");
                t.HasCheckConstraint("CK_omega_seals_sha256_length",
                    "LEN([payload_sha256]) = 64");
                t.HasCheckConstraint("CK_omega_seals_signer_present",
                    "LEN(LTRIM([signer])) > 0");
            });

            e.HasKey(x => x.SealPk);
            e.Property(x => x.SealPk).HasColumnName("seal_pk").UseIdentityColumn();
            e.Property(x => x.CapabilityPk).HasColumnName("capability_pk").IsRequired();
            e.Property(x => x.Payload).HasColumnName("payload").IsRequired();
            e.Property(x => x.PayloadSha256).HasColumnName("payload_sha256")
                .HasColumnType("char(64)").IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Signature).HasColumnName("signature").HasMaxLength(4096).IsRequired();
            e.Property(x => x.Algorithm).HasColumnName("algorithm")
                .HasMaxLength(8).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Signer).HasColumnName("signer").HasMaxLength(256).IsRequired();
            e.Property(x => x.AnchorReference).HasColumnName("anchor_reference").HasMaxLength(256);
            e.Property(x => x.IssuedAt).HasColumnName("issued_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");
            e.Property(x => x.ExpiresAt).HasColumnName("expires_at");
            e.Property(x => x.CorrelationId).HasColumnName("correlation_id")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);

            e.HasOne(x => x.Capability).WithMany()
                .HasForeignKey(x => x.CapabilityPk).OnDelete(DeleteBehavior.Cascade);
            e.HasIndex(x => x.PayloadSha256).HasDatabaseName("IX_omega_seals_payload");
        });

        b.Entity<OmegaRemediationWorkItem>(e =>
        {
            e.ToTable("omega_remediation_work_items", "certification", t =>
            {
                t.HasCheckConstraint("CK_omega_work_status",
                    $"[status] IN ({OmegaWorkItemStatus.SqlInList()})");
                // Root cause before progress (directive §7): a failing component is
                // not redeployed until the failure is understood.
                t.HasCheckConstraint("CK_omega_work_root_cause",
                    "[status] = 'OPEN' OR [root_cause] IS NOT NULL");
            });

            e.HasKey(x => x.WorkItemPk);
            e.Property(x => x.WorkItemPk).HasColumnName("work_item_pk").UseIdentityColumn();
            e.Property(x => x.CapabilityPk).HasColumnName("capability_pk").IsRequired();
            e.Property(x => x.FailureRef).HasColumnName("failure_ref").HasMaxLength(8).IsRequired();
            e.Property(x => x.Component).HasColumnName("component").HasMaxLength(256).IsRequired();
            e.Property(x => x.RootCause).HasColumnName("root_cause").HasMaxLength(1024);
            e.Property(x => x.Status).HasColumnName("status")
                .HasMaxLength(16).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Assignee).HasColumnName("assignee").HasMaxLength(256);
            e.Property(x => x.CorrelationId).HasColumnName("correlation_id")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.CreatedAt).HasColumnName("created_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");
            e.Property(x => x.UpdatedAt).HasColumnName("updated_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");
            e.Property(x => x.Detail).HasColumnName("detail");

            e.HasOne(x => x.Capability).WithMany(x => x.WorkItems)
                .HasForeignKey(x => x.CapabilityPk).OnDelete(DeleteBehavior.Cascade);
            e.HasIndex(x => new { x.CapabilityPk, x.Status }).HasDatabaseName("IX_omega_work_capability");
        });

        b.Entity<OmegaDriftSignal>(e =>
        {
            e.ToTable("omega_drift_signals", "certification", t =>
            {
                t.HasCheckConstraint("CK_omega_drift_type",
                    $"[signal_type] IN ({OmegaDriftType.SqlInList()})");
                t.HasCheckConstraint("CK_omega_drift_severity",
                    "[severity] IN ('CRITICAL','HIGH','MEDIUM','LOW')");
                t.HasCheckConstraint("CK_omega_drift_resolution_paired",
                    "CASE WHEN [resolved_at] IS NULL THEN 1 ELSE 0 END = "
                    + "CASE WHEN [resolution] IS NULL THEN 0 ELSE 1 END");
            });

            e.HasKey(x => x.DriftPk);
            e.Property(x => x.DriftPk).HasColumnName("drift_pk").UseIdentityColumn();
            e.Property(x => x.CapabilityPk).HasColumnName("capability_pk").IsRequired();
            e.Property(x => x.SignalType).HasColumnName("signal_type")
                .HasMaxLength(40).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Severity).HasColumnName("severity")
                .HasMaxLength(8).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Source).HasColumnName("source").HasMaxLength(256).IsRequired();
            e.Property(x => x.DetectedAt).HasColumnName("detected_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");
            e.Property(x => x.ResolvedAt).HasColumnName("resolved_at");
            e.Property(x => x.Resolution).HasColumnName("resolution").HasMaxLength(1024);
            e.Property(x => x.CorrelationId).HasColumnName("correlation_id")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Detail).HasColumnName("detail");

            e.HasOne(x => x.Capability).WithMany(x => x.DriftSignals)
                .HasForeignKey(x => x.CapabilityPk).OnDelete(DeleteBehavior.Cascade);
            e.HasIndex(x => new { x.CapabilityPk, x.ResolvedAt })
                .HasDatabaseName("IX_omega_drift_open");
            e.HasIndex(x => new { x.Severity, x.DetectedAt })
                .HasDatabaseName("IX_omega_drift_severity").IsDescending(false, true);
        });

        b.Entity<OmegaScorecardWeight>(e =>
        {
            e.ToTable("omega_scorecard_weights", "certification", t =>
            {
                t.HasCheckConstraint("CK_omega_weights_range",
                    "[weight] > 0 AND [weight] <= 1");
            });

            e.HasKey(x => x.WeightPk);
            e.Property(x => x.WeightPk).HasColumnName("weight_pk").UseIdentityColumn();
            e.Property(x => x.WeightSet).HasColumnName("weight_set")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Group).HasColumnName("group")
                .HasMaxLength(32).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Weight).HasColumnName("weight").HasPrecision(5, 4).IsRequired();
            e.Property(x => x.Dimensions).HasColumnName("dimensions").IsRequired();
            e.Property(x => x.UpdatedBy).HasColumnName("updated_by").HasMaxLength(256).IsRequired();
            e.Property(x => x.UpdatedAt).HasColumnName("updated_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");

            e.HasIndex(x => new { x.WeightSet, x.Group })
                .IsUnique().HasDatabaseName("UX_omega_weights_set_group");
        });
    }

    private static void ConfigureKrptAndCompliance(ModelBuilder b)
    {
        b.Entity<KrptRun>(e =>
        {
            e.ToTable("trigger_runs", "krpt", t =>
            {
                t.HasCheckConstraint("CK_krpt_runs_status", $"[status] IN ({KrptStatus.SqlInList()})");
                t.HasCheckConstraint("CK_krpt_runs_currency_iso", "[currency] LIKE '[A-Z][A-Z][A-Z]'");
                t.HasCheckConstraint("CK_krpt_runs_amount_nonneg", "[amount] >= 0");
                t.HasCheckConstraint("CK_krpt_runs_threshold_positive", "[signature_threshold] > 0");
                // A transfer that points at itself is a no-op dressed as a movement.
                t.HasCheckConstraint(
                    "CK_krpt_runs_target_differs",
                    "[target_vault_id] IS NULL OR [target_vault_id] <> [vault_id]");
                t.HasCheckConstraint(
                    "CK_krpt_runs_executed_dated",
                    "CASE WHEN [status] = 'EXECUTED' THEN 1 ELSE 0 END = "
                    + "CASE WHEN [executed_at] IS NULL THEN 0 ELSE 1 END");
            });

            e.HasKey(x => x.RunPk);
            e.Property(x => x.RunPk).HasColumnName("run_pk").UseIdentityColumn();
            e.Property(x => x.KrptId).HasColumnName("krpt_id")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Version).HasColumnName("version").HasMaxLength(16).IsRequired();
            e.Property(x => x.Issuer).HasColumnName("issuer").HasMaxLength(64).IsRequired();
            e.Property(x => x.VaultId).HasColumnName("vault_id")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.InstructionType).HasColumnName("instruction_type").HasMaxLength(32).IsRequired();
            e.Property(x => x.Amount).HasColumnName("amount").HasPrecision(38, 2);
            e.Property(x => x.Currency).HasColumnName("currency")
                .HasColumnType("char(3)").IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.TargetVaultId).HasColumnName("target_vault_id")
                .HasMaxLength(64).UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.OperationReference).HasColumnName("operation_reference")
                .HasMaxLength(140).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.SignatureThreshold).HasColumnName("signature_threshold").IsRequired();
            e.Property(x => x.Status).HasColumnName("status")
                .HasMaxLength(24).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.CreatedAt).HasColumnName("created_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");
            e.Property(x => x.ExpiresAt).HasColumnName("expires_at");
            e.Property(x => x.ExecutedAt).HasColumnName("executed_at");
            e.Property(x => x.CorrelationId).HasColumnName("correlation_id")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Detail).HasColumnName("detail");

            e.HasIndex(x => x.KrptId).IsUnique().HasDatabaseName("UX_krpt_runs_krpt_id");
            e.HasIndex(x => new { x.VaultId, x.Status }).HasDatabaseName("IX_krpt_runs_vault_status");
        });

        b.Entity<KrptSignature>(e =>
        {
            e.ToTable("signatures", "krpt", t =>
            {
                t.HasCheckConstraint("CK_krpt_signatures_kind", $"[signer_kind] IN ({SignerKind.SqlInList()})");
                t.HasCheckConstraint("CK_krpt_signatures_signer_present", "LEN(LTRIM([signer])) > 0");
            });

            e.HasKey(x => x.SignaturePk);
            e.Property(x => x.SignaturePk).HasColumnName("signature_pk").UseIdentityColumn();
            e.Property(x => x.RunPk).HasColumnName("run_pk").IsRequired();
            e.Property(x => x.Signer).HasColumnName("signer")
                .HasMaxLength(140).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.SignerRole).HasColumnName("signer_role").HasMaxLength(64).IsRequired();
            e.Property(x => x.SignerKind).HasColumnName("signer_kind")
                .HasMaxLength(16).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.SignatureValue).HasColumnName("signature_value")
                .HasMaxLength(512).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.SignedAt).HasColumnName("signed_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");

            e.HasOne(x => x.Run).WithMany(x => x.Signatures)
                .HasForeignKey(x => x.RunPk).OnDelete(DeleteBehavior.Cascade);

            // One signature per signer per run; a signer cannot make quorum alone.
            e.HasIndex(x => new { x.RunPk, x.Signer })
                .IsUnique().HasDatabaseName("UX_krpt_signatures_run_signer");
        });

        b.Entity<ComplianceCheck>(e =>
        {
            e.ToTable("compliance_checks", "certification", t =>
            {
                t.HasCheckConstraint("CK_compliance_checks_status",
                    $"[status] IN ({ComplianceStatus.SqlInList()})");
                t.HasCheckConstraint("CK_compliance_checks_blocking_nonneg",
                    "[blocking_violation_count] >= 0");
                // §18A.3: screening is in-path and blocking. A PASS carrying an open
                // blocking violation would let a sanctions hit be written away.
                t.HasCheckConstraint(
                    "CK_compliance_checks_pass_has_no_blocker",
                    "[status] <> 'PASS' OR [blocking_violation_count] = 0");
            });

            e.HasKey(x => x.CheckPk);
            e.Property(x => x.CheckPk).HasColumnName("check_pk").UseIdentityColumn();
            e.Property(x => x.CheckReference).HasColumnName("check_reference")
                .HasMaxLength(140).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Regulation).HasColumnName("regulation").HasMaxLength(64).IsRequired();
            e.Property(x => x.EntityType).HasColumnName("entity_type").HasMaxLength(64).IsRequired();
            e.Property(x => x.EntityId).HasColumnName("entity_id")
                .HasMaxLength(140).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Status).HasColumnName("status")
                .HasMaxLength(16).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.BlockingViolationCount)
                .HasColumnName("blocking_violation_count").HasDefaultValue(0);
            e.Property(x => x.Score).HasColumnName("score").HasPrecision(9, 4);
            e.Property(x => x.PerformedAt).HasColumnName("performed_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");
            e.Property(x => x.PerformedBy).HasColumnName("performed_by").HasMaxLength(256).IsRequired();
            e.Property(x => x.CorrelationId).HasColumnName("correlation_id")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.EvidenceArtefactPk).HasColumnName("evidence_artefact_pk");
            e.Property(x => x.Detail).HasColumnName("detail");

            e.HasIndex(x => x.CheckReference).IsUnique().HasDatabaseName("UX_compliance_checks_reference");
            e.HasIndex(x => new { x.EntityType, x.EntityId }).HasDatabaseName("IX_compliance_checks_entity");
        });

        b.Entity<ComplianceViolation>(e =>
        {
            e.ToTable("compliance_violations", "certification", t =>
            {
                t.HasCheckConstraint("CK_compliance_violations_severity",
                    $"[severity] IN ({ViolationSeverity.SqlInList()})");
                t.HasCheckConstraint(
                    "CK_compliance_violations_resolution_paired",
                    "CASE WHEN [resolved_at] IS NULL THEN 1 ELSE 0 END = "
                    + "CASE WHEN [resolution] IS NULL THEN 1 ELSE 0 END");
            });

            e.HasKey(x => x.ViolationPk);
            e.Property(x => x.ViolationPk).HasColumnName("violation_pk").UseIdentityColumn();
            e.Property(x => x.CheckPk).HasColumnName("check_pk").IsRequired();
            e.Property(x => x.Regulation).HasColumnName("regulation").HasMaxLength(64).IsRequired();
            e.Property(x => x.ViolationType).HasColumnName("violation_type").HasMaxLength(64).IsRequired();
            e.Property(x => x.Description).HasColumnName("description").HasMaxLength(1024).IsRequired();
            e.Property(x => x.Severity).HasColumnName("severity")
                .HasMaxLength(16).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.RaisedAt).HasColumnName("raised_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");
            e.Property(x => x.ResolvedAt).HasColumnName("resolved_at");
            e.Property(x => x.Resolution).HasColumnName("resolution").HasMaxLength(1024);

            e.HasOne(x => x.Check).WithMany(x => x.Violations)
                .HasForeignKey(x => x.CheckPk).OnDelete(DeleteBehavior.Cascade);

            e.HasIndex(x => new { x.CheckPk, x.Severity }).HasDatabaseName("IX_compliance_violations_check");
        });
    }

    private static void ConfigureEvidence(ModelBuilder b)
    {
        b.Entity<EvidenceArtefact>(e =>
        {
            e.ToTable("artefacts", "evidence", t =>
            {
                t.HasCheckConstraint(
                    "CK_evidence_artefacts_provenance",
                    $"[provenance] IN ({EvidenceProvenance.SqlInList()})");
                t.HasCheckConstraint(
                    "CK_evidence_artefacts_reporting_state",
                    $"[reporting_state] IN ({ReportingState.SqlInList()})");
                t.HasCheckConstraint(
                    "CK_evidence_artefacts_sha256_length",
                    "LEN([source_sha256]) = 64");
                // §16.1(3). An artefact can corroborate an external posting only if it
                // came from outside AND carries a reference the outside party assigned.
                // Otherwise the flag would be an assertion about itself.
                t.HasCheckConstraint(
                    "CK_evidence_artefacts_external_support_earned",
                    "[supports_external_assertion] = 0 OR ("
                    + $"[provenance] IN ({EvidenceProvenance.SqlExternalList()}) AND "
                    + "([bank_reference] IS NOT NULL OR [provider_reference] IS NOT NULL))");
            });

            e.HasKey(x => x.ArtefactPk);
            e.Property(x => x.ArtefactPk).HasColumnName("artefact_pk").UseIdentityColumn();
            e.Property(x => x.ArtefactType).HasColumnName("artefact_type").HasMaxLength(40).IsRequired();
            e.Property(x => x.Provenance).HasColumnName("provenance")
                .HasMaxLength(24).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.SourceSha256).HasColumnName("source_sha256")
                .HasColumnType("char(64)").IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.SourceFileName).HasColumnName("source_file_name").HasMaxLength(512);
            e.Property(x => x.SourceChannel).HasColumnName("source_channel").HasMaxLength(32).IsRequired();
            e.Property(x => x.BankReference).HasColumnName("bank_reference")
                .HasMaxLength(140).UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.ProviderReference).HasColumnName("provider_reference")
                .HasMaxLength(140).UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.SupportsExternalAssertion)
                .HasColumnName("supports_external_assertion").HasDefaultValue(false);
            e.Property(x => x.Uetr).HasColumnName("uetr")
                .HasMaxLength(36).UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.CorrelationId).HasColumnName("correlation_id")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.ReportingState).HasColumnName("reporting_state")
                .HasMaxLength(32).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.OriginatedAt).HasColumnName("originated_at");
            e.Property(x => x.ReceivedAt).HasColumnName("received_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");
            e.Property(x => x.Detail).HasColumnName("detail");

            e.HasIndex(x => x.SourceSha256)
                .IsUnique().HasDatabaseName("UX_evidence_artefacts_sha256");
            e.HasIndex(x => x.Uetr).HasDatabaseName("IX_evidence_artefacts_uetr")
                .HasFilter("[uetr] IS NOT NULL");
            e.HasIndex(x => new { x.Provenance, x.SupportsExternalAssertion })
                .HasDatabaseName("IX_evidence_artefacts_provenance");
        });

        b.Entity<AuditEvent>(e =>
        {
            e.ToTable("audit_events", "evidence", t =>
            {
                // The prod table carries append-only chain triggers (verified
                // 2026-10-30: TR_audit_events_append_only, TR_audit_events_chain_intact).
                // Declaring them stops EF emitting OUTPUT INTO, which triggers reject.
                t.HasTrigger("TR_audit_events_append_only");
                t.HasTrigger("TR_audit_events_chain_intact");
                t.HasCheckConstraint("CK_audit_events_hash_length", "LEN([entry_hash]) = 64");
                t.HasCheckConstraint(
                    "CK_audit_events_previous_hash_length",
                    "[previous_hash] IS NULL OR LEN([previous_hash]) = 64");
                // An unattributed event records that something happened but not who
                // did it, which is not an audit record.
                t.HasCheckConstraint("CK_audit_events_actor_present", "LEN(LTRIM([actor])) > 0");
            });

            e.HasKey(x => x.EventPk);
            e.Property(x => x.EventPk).HasColumnName("event_pk").UseIdentityColumn();
            e.Property(x => x.EventId).HasColumnName("event_id")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.EventType).HasColumnName("event_type").HasMaxLength(64).IsRequired();
            e.Property(x => x.EntityType).HasColumnName("entity_type").HasMaxLength(64).IsRequired();
            e.Property(x => x.EntityId).HasColumnName("entity_id")
                .HasMaxLength(140).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Action).HasColumnName("action").HasMaxLength(64).IsRequired();
            e.Property(x => x.Actor).HasColumnName("actor").HasMaxLength(256).IsRequired();
            e.Property(x => x.CorrelationId).HasColumnName("correlation_id")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Uetr).HasColumnName("uetr")
                .HasMaxLength(36).UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.KoreId).HasColumnName("kore_id")
                .HasMaxLength(64).UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.OccurredAt).HasColumnName("occurred_at").IsRequired();
            e.Property(x => x.RecordedAt).HasColumnName("recorded_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");
            e.Property(x => x.Detail).HasColumnName("detail");
            e.Property(x => x.PreviousHash).HasColumnName("previous_hash")
                .HasColumnType("char(64)").UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.EntryHash).HasColumnName("entry_hash")
                .HasColumnType("char(64)").IsRequired().UseCollation(KoreNetCollations.CaseSensitive);

            e.HasIndex(x => x.EventId).IsUnique().HasDatabaseName("UX_audit_events_event_id");
            e.HasIndex(x => x.EntryHash).IsUnique().HasDatabaseName("UX_audit_events_entry_hash");
            e.HasIndex(x => new { x.EntityType, x.EntityId }).HasDatabaseName("IX_audit_events_entity");
            e.HasIndex(x => x.CorrelationId).HasDatabaseName("IX_audit_events_correlation");
        });
    }

    private static void ConfigureLedger(ModelBuilder b)
    {
        b.Entity<LedgerAccount>(e =>
        {
            e.ToTable("accounts", "ledger", t =>
            {
                t.HasCheckConstraint(
                    "CK_ledger_accounts_purpose",
                    $"[purpose] IN ({AccountPurpose.SqlInList()})");
                t.HasCheckConstraint(
                    "CK_ledger_accounts_currency_iso",
                    "[currency] LIKE '[A-Z][A-Z][A-Z]'");
                // Client money must be attributable, or a shortfall can be detected
                // but not assigned to anyone.
                t.HasCheckConstraint(
                    "CK_ledger_accounts_safeguarding_has_owner",
                    "[purpose] <> 'SAFEGUARDING' OR [beneficial_owner] IS NOT NULL");
            });

            e.HasKey(x => x.AccountPk);
            e.Property(x => x.AccountPk).HasColumnName("account_pk").UseIdentityColumn();
            e.Property(x => x.AccountCode).HasColumnName("account_code")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.AccountName).HasColumnName("account_name")
                .HasMaxLength(255).IsRequired();
            e.Property(x => x.Purpose).HasColumnName("purpose")
                .HasMaxLength(16).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Currency).HasColumnName("currency")
                .HasColumnType("char(3)").IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.KoreId).HasColumnName("kore_id")
                .HasMaxLength(64).UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.BeneficialOwner).HasColumnName("beneficial_owner").HasMaxLength(255);
            e.Property(x => x.IsActive).HasColumnName("is_active").HasDefaultValue(true);
            e.Property(x => x.OpenedAt).HasColumnName("opened_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");
            e.Property(x => x.ClosedAt).HasColumnName("closed_at");

            e.HasIndex(x => x.AccountCode).IsUnique().HasDatabaseName("UX_ledger_accounts_code");
            e.HasIndex(x => new { x.Purpose, x.Currency }).HasDatabaseName("IX_ledger_accounts_purpose");
        });

        b.Entity<JournalEntry>(e =>
        {
            e.ToTable("journal_entries", "ledger", t =>
            {
                // The core invariant. An entry cannot be posted unless it balances.
                t.HasCheckConstraint(
                    "CK_journal_entries_balanced",
                    "[posted_at] IS NULL OR ([debit_total] = [credit_total] AND [debit_total] > 0)");
                t.HasCheckConstraint(
                    "CK_journal_entries_line_count",
                    "[posted_at] IS NULL OR [line_count] >= 2");
                t.HasCheckConstraint(
                    "CK_journal_entries_currency_iso",
                    "[currency] LIKE '[A-Z][A-Z][A-Z]'");
                // §7.1: bank_reference and provider_reference are assigned by the
                // bank and the provider. Copying our own reference into them
                // manufactures a correlation instead of recording one.
                t.HasCheckConstraint(
                    "CK_journal_entries_bank_ref_not_internal",
                    "[bank_reference] IS NULL OR [external_reference] IS NULL "
                    + "OR [bank_reference] <> [external_reference]");
                t.HasCheckConstraint(
                    "CK_journal_entries_provider_ref_not_internal",
                    "[provider_reference] IS NULL OR [external_reference] IS NULL "
                    + "OR [provider_reference] <> [external_reference]");
            });

            e.HasKey(x => x.EntryPk);
            e.Property(x => x.EntryPk).HasColumnName("entry_pk").UseIdentityColumn();
            e.Property(x => x.EntryReference).HasColumnName("entry_reference")
                .HasMaxLength(140).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.EntryType).HasColumnName("entry_type").HasMaxLength(32).IsRequired();
            e.Property(x => x.Currency).HasColumnName("currency")
                .HasColumnType("char(3)").IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.DebitTotal).HasColumnName("debit_total").HasPrecision(38, 2);
            e.Property(x => x.CreditTotal).HasColumnName("credit_total").HasPrecision(38, 2);
            e.Property(x => x.LineCount).HasColumnName("line_count").HasDefaultValue(0);
            e.Property(x => x.OccurredAt).HasColumnName("occurred_at").IsRequired();
            e.Property(x => x.PostedAt).HasColumnName("posted_at");
            e.Property(x => x.Narrative).HasColumnName("narrative").HasMaxLength(512);

            e.Property(x => x.KoreId).HasColumnName("kore_id")
                .HasMaxLength(64).UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Uetr).HasColumnName("uetr")
                .HasMaxLength(36).UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.CorrelationId).HasColumnName("correlation_id")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.ExternalReference).HasColumnName("external_reference")
                .HasMaxLength(140).UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.BankReference).HasColumnName("bank_reference")
                .HasMaxLength(140).UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.ProviderReference).HasColumnName("provider_reference")
                .HasMaxLength(140).UseCollation(KoreNetCollations.CaseSensitive);

            e.HasIndex(x => x.EntryReference).IsUnique().HasDatabaseName("UX_journal_entries_reference");
            e.HasIndex(x => x.CorrelationId).HasDatabaseName("IX_journal_entries_correlation");
            e.HasIndex(x => x.Uetr).HasDatabaseName("IX_journal_entries_uetr")
                .HasFilter("[uetr] IS NOT NULL");
            e.HasIndex(x => x.PostedAt).HasDatabaseName("IX_journal_entries_unposted")
                .HasFilter("[posted_at] IS NULL");
        });

        b.Entity<JournalLine>(e =>
        {
            e.ToTable("journal_lines", "ledger", t =>
            {
                t.HasCheckConstraint(
                    "CK_journal_lines_direction",
                    "[direction] IN ('DEBIT','CREDIT')");
                // Direction carries the sign, so a negative amount would silently
                // invert a posting.
                t.HasCheckConstraint("CK_journal_lines_amount_positive", "[amount] > 0");
                t.HasCheckConstraint(
                    "CK_journal_lines_currency_iso",
                    "[currency] LIKE '[A-Z][A-Z][A-Z]'");
            });

            e.HasKey(x => x.LinePk);
            e.Property(x => x.LinePk).HasColumnName("line_pk").UseIdentityColumn();
            e.Property(x => x.EntryPk).HasColumnName("entry_pk").IsRequired();
            e.Property(x => x.AccountPk).HasColumnName("account_pk").IsRequired();
            e.Property(x => x.Direction).HasColumnName("direction")
                .HasMaxLength(6).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Amount).HasColumnName("amount").HasPrecision(38, 2).IsRequired();
            e.Property(x => x.Currency).HasColumnName("currency")
                .HasColumnType("char(3)").IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.LineNumber).HasColumnName("line_number").IsRequired();
            e.Property(x => x.Narrative).HasColumnName("narrative").HasMaxLength(512);

            e.HasOne(x => x.Entry).WithMany(x => x.Lines)
                .HasForeignKey(x => x.EntryPk).OnDelete(DeleteBehavior.Cascade);
            // Accounts are never deleted out from under a posting.
            e.HasOne(x => x.Account).WithMany(x => x.Lines)
                .HasForeignKey(x => x.AccountPk).OnDelete(DeleteBehavior.Restrict);

            e.HasIndex(x => new { x.EntryPk, x.LineNumber })
                .IsUnique().HasDatabaseName("UX_journal_lines_entry_line");
            e.HasIndex(x => x.AccountPk).HasDatabaseName("IX_journal_lines_account");
        });
    }

    private static void ConfigurePaymentsAndSettlement(ModelBuilder b)
    {
        b.Entity<PaymentInstruction>(e =>
        {
            e.ToTable("payment_instructions", "payments", t =>
            {
                t.HasCheckConstraint("CK_payment_instructions_amount_positive", "[amount] > 0");
                t.HasCheckConstraint(
                    "CK_payment_instructions_currency_iso", "[currency] LIKE '[A-Z][A-Z][A-Z]'");
                t.HasCheckConstraint(
                    "CK_payment_instructions_tier", $"[tier] IN ({EvidenceTier.SqlInList()})");
                t.HasCheckConstraint(
                    "CK_payment_instructions_charge_bearer",
                    $"[charge_bearer] IN ({ChargeBearer.SqlInList()})");
                t.HasCheckConstraint(
                    "CK_payment_instructions_bank_ref_not_internal",
                    "[bank_reference] IS NULL OR [external_reference] IS NULL "
                    + "OR [bank_reference] <> [external_reference]");
                t.HasCheckConstraint(
                    "CK_payment_instructions_provider_ref_not_internal",
                    "[provider_reference] IS NULL OR [external_reference] IS NULL "
                    + "OR [provider_reference] <> [external_reference]");
            });

            e.HasKey(x => x.InstructionPk);
            e.Property(x => x.InstructionPk).HasColumnName("instruction_pk").UseIdentityColumn();
            e.Property(x => x.IdempotencyKey).HasColumnName("idempotency_key")
                .HasMaxLength(128).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.InstructionType).HasColumnName("instruction_type").HasMaxLength(32).IsRequired();
            e.Property(x => x.Status).HasColumnName("status").HasMaxLength(32).IsRequired();
            e.Property(x => x.Tier).HasColumnName("tier")
                .HasMaxLength(16).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Amount).HasColumnName("amount").HasPrecision(38, 4);
            e.Property(x => x.Currency).HasColumnName("currency")
                .HasColumnType("char(3)").IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.SettlementAmount).HasColumnName("settlement_amount").HasPrecision(38, 4);
            e.Property(x => x.SettlementCurrency).HasColumnName("settlement_currency")
                .HasColumnType("char(3)").UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.ChargeBearerCode).HasColumnName("charge_bearer")
                .HasMaxLength(3).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);

            e.Property(x => x.DebtorAccount).HasColumnName("debtor_account")
                .HasMaxLength(64).UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.DebtorName).HasColumnName("debtor_name").HasMaxLength(256);
            e.Property(x => x.DebtorBic).HasColumnName("debtor_bic")
                .HasMaxLength(11).UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.CreditorAccount).HasColumnName("creditor_account")
                .HasMaxLength(64).UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.CreditorName).HasColumnName("creditor_name").HasMaxLength(256);
            e.Property(x => x.CreditorBic).HasColumnName("creditor_bic")
                .HasMaxLength(11).UseCollation(KoreNetCollations.CaseSensitive);

            e.Property(x => x.ClearingRail).HasColumnName("clearing_rail").HasMaxLength(32);
            e.Property(x => x.RemittanceInformation).HasColumnName("remittance_information").HasMaxLength(1024);
            e.Property(x => x.ValueDate).HasColumnName("value_date");

            e.Property(x => x.KoreId).HasColumnName("kore_id")
                .HasMaxLength(64).UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Uetr).HasColumnName("uetr")
                .HasMaxLength(36).UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.CorrelationId).HasColumnName("correlation_id")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.ExternalReference).HasColumnName("external_reference")
                .HasMaxLength(256).UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.BankReference).HasColumnName("bank_reference")
                .HasMaxLength(256).UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.ProviderReference).HasColumnName("provider_reference")
                .HasMaxLength(256).UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.EndToEndId).HasColumnName("end_to_end_id")
                .HasMaxLength(64).UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.InstructionId).HasColumnName("instruction_id")
                .HasMaxLength(64).UseCollation(KoreNetCollations.CaseSensitive);

            e.Property(x => x.CreatedAt).HasColumnName("created_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");
            e.Property(x => x.CreatedBy).HasColumnName("created_by").HasMaxLength(256).IsRequired();
            e.Property(x => x.SourceSystem).HasColumnName("source_system").HasMaxLength(64);

            e.HasIndex(x => x.IdempotencyKey).IsUnique()
                .HasDatabaseName("UX_payment_instructions_idempotency");
            e.HasIndex(x => x.Uetr).HasDatabaseName("IX_payment_instructions_uetr")
                .HasFilter("[uetr] IS NOT NULL");
            e.HasIndex(x => x.CorrelationId).HasDatabaseName("IX_payment_instructions_correlation");
            e.HasIndex(x => new { x.Tier, x.Status }).HasDatabaseName("IX_payment_instructions_tier");
        });

        b.Entity<BankAcknowledgement>(e =>
        {
            e.ToTable("bank_acknowledgements", "settlement", t =>
            {
                t.HasCheckConstraint(
                    "CK_bank_acks_currency_iso",
                    "[currency] IS NULL OR [currency] LIKE '[A-Z][A-Z][A-Z]'");
                // Evidence without source bytes is an assertion.
                t.HasCheckConstraint("CK_bank_acks_sha256_length", "LEN([source_sha256]) = 64");
            });

            e.HasKey(x => x.AcknowledgementPk);
            e.Property(x => x.AcknowledgementPk).HasColumnName("acknowledgement_pk").UseIdentityColumn();
            e.Property(x => x.BankBic).HasColumnName("bank_bic")
                .HasMaxLength(11).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.BankReference).HasColumnName("bank_reference")
                .HasMaxLength(256).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.MessageType).HasColumnName("message_type").HasMaxLength(32).IsRequired();
            e.Property(x => x.Status).HasColumnName("status").HasMaxLength(32).IsRequired();
            e.Property(x => x.ReasonCode).HasColumnName("reason_code").HasMaxLength(32);
            e.Property(x => x.AcknowledgedAmount).HasColumnName("acknowledged_amount").HasPrecision(38, 4);
            e.Property(x => x.Currency).HasColumnName("currency")
                .HasColumnType("char(3)").UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.SourceSha256).HasColumnName("source_sha256")
                .HasColumnType("char(64)").IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.SourceChannel).HasColumnName("source_channel").HasMaxLength(32).IsRequired();
            e.Property(x => x.SourceFileName).HasColumnName("source_file_name").HasMaxLength(512);
            e.Property(x => x.IsInternallyGenerated).HasColumnName("is_internally_generated")
                .HasDefaultValue(false);
            e.Property(x => x.Uetr).HasColumnName("uetr")
                .HasMaxLength(36).UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.EndToEndId).HasColumnName("end_to_end_id")
                .HasMaxLength(64).UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.CorrelationId).HasColumnName("correlation_id")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.ReceivedAt).HasColumnName("received_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");
            e.Property(x => x.BankTimestamp).HasColumnName("bank_timestamp");

            e.HasIndex(x => new { x.BankBic, x.BankReference }).IsUnique()
                .HasDatabaseName("UX_bank_acks_identity");
            e.HasIndex(x => x.Uetr).HasDatabaseName("IX_bank_acks_uetr")
                .HasFilter("[uetr] IS NOT NULL");
        });

        b.Entity<SettlementRecord>(e =>
        {
            e.ToTable("settlements", "settlement", t =>
            {
                t.HasCheckConstraint(
                    "CK_settlements_state", $"[state] IN ({SettlementState.SqlInList()})");
                t.HasCheckConstraint("CK_settlements_amount_positive", "[amount] > 0");
                t.HasCheckConstraint(
                    "CK_settlements_currency_iso", "[currency] LIKE '[A-Z][A-Z][A-Z]'");

                // The constraint that matters most. Internal settlement state is not
                // external bank posting, and may not claim to be without evidence.
                t.HasCheckConstraint(
                    "CK_settlements_evidence_required",
                    $"[state] NOT IN ({SettlementState.SqlEvidenceRequiredList()}) "
                    + "OR [acknowledgement_pk] IS NOT NULL");

                t.HasCheckConstraint(
                    "CK_settlements_finality_dated",
                    "(CASE WHEN [state] = 'FINAL' THEN 1 ELSE 0 END) "
                    + "= (CASE WHEN [became_final_at] IS NULL THEN 0 ELSE 1 END)");
            });

            e.HasKey(x => x.SettlementPk);
            e.Property(x => x.SettlementPk).HasColumnName("settlement_pk").UseIdentityColumn();
            e.Property(x => x.InstructionPk).HasColumnName("instruction_pk").IsRequired();
            e.Property(x => x.SettlementReference).HasColumnName("settlement_reference")
                .HasMaxLength(256).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.State).HasColumnName("state")
                .HasMaxLength(16).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Amount).HasColumnName("amount").HasPrecision(38, 4);
            e.Property(x => x.Currency).HasColumnName("currency")
                .HasColumnType("char(3)").IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.AcknowledgementPk).HasColumnName("acknowledgement_pk");
            e.Property(x => x.SubmittedAt).HasColumnName("submitted_at");
            e.Property(x => x.AcknowledgedAt).HasColumnName("acknowledged_at");
            e.Property(x => x.BecameFinalAt).HasColumnName("became_final_at");
            e.Property(x => x.JournalEntryPk).HasColumnName("journal_entry_pk");
            e.Property(x => x.CorrelationId).HasColumnName("correlation_id")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.CreatedAt).HasColumnName("created_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");
            e.Property(x => x.LastError).HasColumnName("last_error").HasMaxLength(1024);

            e.HasOne(x => x.Acknowledgement).WithMany()
                .HasForeignKey(x => x.AcknowledgementPk).OnDelete(DeleteBehavior.Restrict);

            e.HasIndex(x => x.SettlementReference).IsUnique()
                .HasDatabaseName("UX_settlements_reference");
            e.HasIndex(x => x.InstructionPk).HasDatabaseName("IX_settlements_instruction");
            e.HasIndex(x => x.State).HasDatabaseName("IX_settlements_state");
        });

        b.Entity<ReconciliationBreak>(e =>
        {
            e.ToTable("breaks", "reconciliation", t =>
            {
                t.HasCheckConstraint("CK_breaks_state", $"[state] IN ({BreakState.SqlInList()})");
                // A break cannot be closed without saying why.
                t.HasCheckConstraint(
                    "CK_breaks_terminal_needs_resolution",
                    $"[state] NOT IN ({BreakState.SqlTerminalList()}) "
                    + "OR ([resolution] IS NOT NULL AND [closed_at] IS NOT NULL)");
            });

            e.HasKey(x => x.BreakPk);
            e.Property(x => x.BreakPk).HasColumnName("break_pk").UseIdentityColumn();
            e.Property(x => x.BreakReference).HasColumnName("break_reference")
                .HasMaxLength(128).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.BreakType).HasColumnName("break_type").HasMaxLength(32).IsRequired();
            e.Property(x => x.State).HasColumnName("state")
                .HasMaxLength(16).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Severity).HasColumnName("severity").HasMaxLength(16).IsRequired();
            e.Property(x => x.InstructionPk).HasColumnName("instruction_pk");
            e.Property(x => x.SettlementPk).HasColumnName("settlement_pk");
            e.Property(x => x.StatementEntryPk).HasColumnName("statement_entry_pk");
            e.Property(x => x.InternalAmount).HasColumnName("internal_amount").HasPrecision(38, 4);
            e.Property(x => x.ExternalAmount).HasColumnName("external_amount").HasPrecision(38, 4);
            e.Property(x => x.Variance).HasColumnName("variance").HasPrecision(38, 4);
            e.Property(x => x.Currency).HasColumnName("currency")
                .HasColumnType("char(3)").UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.OpenedAt).HasColumnName("opened_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");
            e.Property(x => x.FirstEscalatedAt).HasColumnName("first_escalated_at");
            e.Property(x => x.ClosedAt).HasColumnName("closed_at");
            e.Property(x => x.Resolution).HasColumnName("resolution").HasMaxLength(1024);
            e.Property(x => x.AssignedTo).HasColumnName("assigned_to").HasMaxLength(256);
            e.Property(x => x.CorrelationId).HasColumnName("correlation_id")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Detail).HasColumnName("detail");

            e.HasIndex(x => x.BreakReference).IsUnique().HasDatabaseName("UX_breaks_reference");
            e.HasIndex(x => new { x.State, x.OpenedAt }).HasDatabaseName("IX_breaks_aging");
        });
    }
}
