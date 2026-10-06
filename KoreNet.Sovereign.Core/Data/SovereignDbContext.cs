using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.ChangeTracking;
using Microsoft.EntityFrameworkCore.Diagnostics;
using KoreNet.Sovereign.Core.Domain;

namespace KoreNet.Sovereign.Core.Data;

/// <summary>
/// Entity Framework Core DbContext for Kore Nation Sovereign Financial Architecture.
/// Manages all 9 sovereign modules with full audit trail and constitutional invariant enforcement.
/// Production-ready with soft delete, automatic audit timestamps, and optimized indexes.
/// </summary>
public class SovereignDbContext : DbContext
{
    private readonly string _currentUserId;

    public SovereignDbContext(DbContextOptions<SovereignDbContext> options) : base(options)
    {
        _currentUserId = "SYSTEM";
    }

    public SovereignDbContext(DbContextOptions<SovereignDbContext> options, string currentUserId) : base(options)
    {
        _currentUserId = currentUserId ?? "SYSTEM";
    }

    public override int SaveChanges()
    {
        ApplyAuditInfo();
        return base.SaveChanges();
    }

    public override int SaveChanges(bool acceptAllChangesOnSuccess)
    {
        ApplyAuditInfo();
        return base.SaveChanges(acceptAllChangesOnSuccess);
    }

    public override Task<int> SaveChangesAsync(CancellationToken cancellationToken = default)
    {
        ApplyAuditInfo();
        return base.SaveChangesAsync(cancellationToken);
    }

    public override Task<int> SaveChangesAsync(bool acceptAllChangesOnSuccess, CancellationToken cancellationToken = default)
    {
        ApplyAuditInfo();
        return base.SaveChangesAsync(acceptAllChangesOnSuccess, cancellationToken);
    }

    private void ApplyAuditInfo()
    {
        var entries = ChangeTracker.Entries()
            .Where(e => e.State == EntityState.Added || e.State == EntityState.Modified);

        foreach (var entry in entries)
        {
            var now = DateTime.UtcNow;

            if (entry.State == EntityState.Added)
            {
                SetPropertyIfExists(entry, "CreatedAtUtc", now);
                SetPropertyIfExists(entry, "CreatedBy", _currentUserId);
            }

            SetPropertyIfExists(entry, "ModifiedAtUtc", now);
            SetPropertyIfExists(entry, "ModifiedBy", _currentUserId);
        }
    }

    private static void SetPropertyIfExists(EntityEntry entry, string propertyName, object value)
    {
        var property = entry.Properties.FirstOrDefault(p => p.Metadata.Name == propertyName);
        if (property != null && !property.Metadata.IsKey())
        {
            property.CurrentValue = value;
        }
    }

    public void SetDeleted<T>(T entity) where T : class
    {
        var entry = Entry(entity);
        var isActiveProperty = entry.Properties.FirstOrDefault(p => p.Metadata.Name == "IsActive");
        if (isActiveProperty != null)
        {
            isActiveProperty.CurrentValue = false;
            SetPropertyIfExists(entry, "ModifiedAtUtc", DateTime.UtcNow);
            SetPropertyIfExists(entry, "ModifiedBy", _currentUserId);
        }
    }

    public DbSet<SovereignDAO> SovereignDAOs => Set<SovereignDAO>();
    public DbSet<Chamber> Chambers => Set<Chamber>();
    public DbSet<ChamberMember> ChamberMembers => Set<ChamberMember>();
    public DbSet<GovernanceProposal> GovernanceProposals => Set<GovernanceProposal>();
    public DbSet<ChamberVote> ChamberVotes => Set<ChamberVote>();
    public DbSet<ProposalAmendment> ProposalAmendments => Set<ProposalAmendment>();
    public DbSet<ConstitutionalEvent> ConstitutionalEvents => Set<ConstitutionalEvent>();
    public DbSet<EmergencyFramework> EmergencyFrameworks => Set<EmergencyFramework>();
    public DbSet<OversightAppointment> OversightAppointments => Set<OversightAppointment>();

    public DbSet<CentralBank> CentralBanks => Set<CentralBank>();
    public DbSet<License> Licenses => Set<License>();
    public DbSet<LicenseCondition> LicenseConditions => Set<LicenseCondition>();
    public DbSet<LicenseReview> LicenseReviews => Set<LicenseReview>();
    public DbSet<SupervisoryAction> SupervisoryActions => Set<SupervisoryAction>();
    public DbSet<SupervisoryFinding> SupervisoryFindings => Set<SupervisoryFinding>();
    public DbSet<ResolutionAction> ResolutionActions => Set<ResolutionAction>();
    public DbSet<ResolutionMilestone> ResolutionMilestones => Set<ResolutionMilestone>();
    public DbSet<AffectedCreditor> AffectedCreditors => Set<AffectedCreditor>();
    public DbSet<MonetaryPolicyDecision> MonetaryPolicyDecisions => Set<MonetaryPolicyDecision>();
    public DbSet<LenderOfLastResortFacility> LolrFacilities => Set<LenderOfLastResortFacility>();
    public DbSet<LolrDrawdown> LolrDrawdowns => Set<LolrDrawdown>();
    public DbSet<LolrRepayment> LolrRepayments => Set<LolrRepayment>();
    public DbSet<CapitalRule> CapitalRules => Set<CapitalRule>();

    public DbSet<SovereignTreasury> SovereignTreasuries => Set<SovereignTreasury>();
    public DbSet<Budget> Budgets => Set<Budget>();
    public DbSet<BudgetLineItem> BudgetLineItems => Set<BudgetLineItem>();
    public DbSet<BudgetTransfer> BudgetTransfers => Set<BudgetTransfer>();
    public DbSet<SovereignGuarantee> SovereignGuarantees => Set<SovereignGuarantee>();
    public DbSet<GuaranteeEvent> GuaranteeEvents => Set<GuaranteeEvent>();
    public DbSet<ReserveAllocation> ReserveAllocations => Set<ReserveAllocation>();
    public DbSet<TreasuryTransaction> TreasuryTransactions => Set<TreasuryTransaction>();

    public DbSet<CommonwealthReserve> CommonwealthReserves => Set<CommonwealthReserve>();
    public DbSet<ReserveAsset> ReserveAssets => Set<ReserveAsset>();
    public DbSet<AssetValuation> AssetValuations => Set<AssetValuation>();
    public DbSet<ProofOfReserves> ProofOfReservesRecords => Set<ProofOfReserves>();
    public DbSet<ProofOfReservesAssetLine> ProofOfReservesAssetLines => Set<ProofOfReservesAssetLine>();
    public DbSet<LiquidityBackstopDrawdown> LiquidityBackstopDrawdowns => Set<LiquidityBackstopDrawdown>();
    public DbSet<ReserveRebalancing> ReserveRebalancings => Set<ReserveRebalancing>();
    public DbSet<RebalancingTrade> RebalancingTrades => Set<RebalancingTrade>();

    public DbSet<CustodialTrust> CustodialTrusts => Set<CustodialTrust>();
    public DbSet<TitleRegistration> TitleRegistrations => Set<TitleRegistration>();
    public DbSet<TitleEncumbrance> TitleEncumbrances => Set<TitleEncumbrance>();
    public DbSet<TitleTransfer> TitleTransfers => Set<TitleTransfer>();
    public DbSet<BeneficialOwnership> BeneficialOwnerships => Set<BeneficialOwnership>();
    public DbSet<VaultAttestation> VaultAttestations => Set<VaultAttestation>();
    public DbSet<VaultAttestationLine> VaultAttestationLines => Set<VaultAttestationLine>();
    public DbSet<RehypothecationControl> RehypothecationControls => Set<RehypothecationControl>();
    public DbSet<RehypothecationEvent> RehypothecationEvents => Set<RehypothecationEvent>();

    public DbSet<AuditAuthority> AuditAuthorities => Set<AuditAuthority>();
    public DbSet<AuditEngagement> AuditEngagements => Set<AuditEngagement>();
    public DbSet<AuditTeamMember> AuditTeamMembers => Set<AuditTeamMember>();
    public DbSet<AuditFinding> AuditFindings => Set<AuditFinding>();
    public DbSet<AuditEvidence> AuditEvidences => Set<AuditEvidence>();
    public DbSet<AuditReport> AuditReports => Set<AuditReport>();
    public DbSet<ForensicInvestigation> ForensicInvestigations => Set<ForensicInvestigation>();
    public DbSet<ForensicAccessRequest> ForensicAccessRequests => Set<ForensicAccessRequest>();
    public DbSet<GovernanceAudit> GovernanceAudits => Set<GovernanceAudit>();
    public DbSet<GovernanceControl> GovernanceControls => Set<GovernanceControl>();

    public DbSet<StandardsAuthority> StandardsAuthorities => Set<StandardsAuthority>();
    public DbSet<Standard> Standards => Set<Standard>();
    public DbSet<StandardRequirement> StandardRequirements => Set<StandardRequirement>();
    public DbSet<Certification> Certifications => Set<Certification>();
    public DbSet<CertificationCondition> CertificationConditions => Set<CertificationCondition>();
    public DbSet<CertificationAudit> CertificationAudits => Set<CertificationAudit>();
    public DbSet<AuditorAccreditation> AuditorAccreditations => Set<AuditorAccreditation>();
    public DbSet<AccreditationReview> AccreditationReviews => Set<AccreditationReview>();
    public DbSet<ConformityAssessment> ConformityAssessments => Set<ConformityAssessment>();
    public DbSet<RequirementAssessment> RequirementAssessments => Set<RequirementAssessment>();

    public DbSet<ArbitrationCourt> ArbitrationCourts => Set<ArbitrationCourt>();
    public DbSet<Arbitrator> Arbitrators => Set<Arbitrator>();
    public DbSet<Dispute> Disputes => Set<Dispute>();
    public DbSet<DisputeDocument> DisputeDocuments => Set<DisputeDocument>();
    public DbSet<DisputeHearing> DisputeHearings => Set<DisputeHearing>();
    public DbSet<DisputeSubmission> DisputeSubmissions => Set<DisputeSubmission>();
    public DbSet<ArbitrationRuling> ArbitrationRulings => Set<ArbitrationRuling>();
    public DbSet<RulingOrder> RulingOrders => Set<RulingOrder>();
    public DbSet<EnforcementAction> EnforcementActions => Set<EnforcementAction>();

    public DbSet<SystemicInsuranceFund> SystemicInsuranceFunds => Set<SystemicInsuranceFund>();
    public DbSet<InsuranceCoverage> InsuranceCoverages => Set<InsuranceCoverage>();
    public DbSet<CoverageCondition> CoverageConditions => Set<CoverageCondition>();
    public DbSet<InsuranceContribution> InsuranceContributions => Set<InsuranceContribution>();
    public DbSet<InsuranceClaim> InsuranceClaims => Set<InsuranceClaim>();
    public DbSet<ClaimDocument> ClaimDocuments => Set<ClaimDocument>();
    public DbSet<ClaimPayment> ClaimPayments => Set<ClaimPayment>();
    public DbSet<DefaultWaterfall> DefaultWaterfalls => Set<DefaultWaterfall>();
    public DbSet<WaterfallTierConfig> WaterfallTierConfigs => Set<WaterfallTierConfig>();
    public DbSet<WaterfallExecution> WaterfallExecutions => Set<WaterfallExecution>();
    public DbSet<WaterfallTierExecution> WaterfallTierExecutions => Set<WaterfallTierExecution>();
    public DbSet<PayoutAutomationRule> PayoutAutomationRules => Set<PayoutAutomationRule>();

    public DbSet<PeoplesBankNetwork> PeoplesBankNetworks => Set<PeoplesBankNetwork>();
    public DbSet<NetworkMember> NetworkMembers => Set<NetworkMember>();
    public DbSet<MemberContact> MemberContacts => Set<MemberContact>();
    public DbSet<MemberAccount> MemberAccounts => Set<MemberAccount>();
    public DbSet<NetworkService> NetworkServices => Set<NetworkService>();
    public DbSet<NetworkSettlement> NetworkSettlements => Set<NetworkSettlement>();
    public DbSet<SettlementPosition> SettlementPositions => Set<SettlementPosition>();
    public DbSet<SettlementInstruction> SettlementInstructions => Set<SettlementInstruction>();
    public DbSet<NetworkAgreement> NetworkAgreements => Set<NetworkAgreement>();
    public DbSet<AgreementSignature> AgreementSignatures => Set<AgreementSignature>();
    public DbSet<CorrespondentRelationship> CorrespondentRelationships => Set<CorrespondentRelationship>();

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);

        ConfigureSoftDeleteFilters(modelBuilder);
        ConfigureSovereignDAO(modelBuilder);
        ConfigureCentralBank(modelBuilder);
        ConfigureSovereignTreasury(modelBuilder);
        ConfigureCommonwealthReserve(modelBuilder);
        ConfigureCustodialTrust(modelBuilder);
        ConfigureAuditAuthority(modelBuilder);
        ConfigureStandardsAuthority(modelBuilder);
        ConfigureArbitrationCourt(modelBuilder);
        ConfigureSystemicInsuranceFund(modelBuilder);
        ConfigurePeoplesBankNetwork(modelBuilder);
        ConfigureAdditionalIndexes(modelBuilder);
    }

    private static void ConfigureSoftDeleteFilters(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<SovereignDAO>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<Chamber>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<ChamberMember>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<CentralBank>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<CapitalRule>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<SovereignTreasury>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<Budget>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<SovereignGuarantee>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<ReserveAllocation>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<CommonwealthReserve>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<ReserveAsset>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<DefaultWaterfall>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<CustodialTrust>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<TitleRegistration>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<BeneficialOwnership>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<TitleEncumbrance>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<RehypothecationControl>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<AuditAuthority>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<StandardsAuthority>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<Standard>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<PayoutAutomationRule>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<ArbitrationCourt>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<Arbitrator>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<SystemicInsuranceFund>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<InsuranceCoverage>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<PeoplesBankNetwork>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<NetworkMember>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<NetworkService>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<NetworkAgreement>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<CorrespondentRelationship>().HasQueryFilter(e => e.IsActive);
        modelBuilder.Entity<MemberAccount>().HasQueryFilter(e => e.IsActive);
    }

    private static void ConfigureAdditionalIndexes(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<SovereignDAO>().HasIndex(e => e.IsActive);
        modelBuilder.Entity<SovereignDAO>().HasIndex(e => e.CreatedAtUtc);
        
        modelBuilder.Entity<GovernanceProposal>().HasIndex(e => e.Status);
        modelBuilder.Entity<GovernanceProposal>().HasIndex(e => e.SubmittedAtUtc);
        modelBuilder.Entity<GovernanceProposal>().HasIndex(e => e.SponsorId);
        
        modelBuilder.Entity<ConstitutionalEvent>().HasIndex(e => e.EventType);
        modelBuilder.Entity<ConstitutionalEvent>().HasIndex(e => e.DetectedAtUtc);
        modelBuilder.Entity<ConstitutionalEvent>().HasIndex(e => e.IsActive);
        
        modelBuilder.Entity<License>().HasIndex(e => e.Status);
        modelBuilder.Entity<License>().HasIndex(e => e.LicenseeId);
        modelBuilder.Entity<License>().HasIndex(e => e.ExpiryDateUtc);
        
        modelBuilder.Entity<SupervisoryAction>().HasIndex(e => e.ActionType);
        modelBuilder.Entity<SupervisoryAction>().HasIndex(e => e.TargetEntityId);
        
        modelBuilder.Entity<ResolutionAction>().HasIndex(e => e.ActionType);
        modelBuilder.Entity<ResolutionAction>().HasIndex(e => e.TargetEntityId);
        
        modelBuilder.Entity<Budget>().HasIndex(e => e.Category);
        modelBuilder.Entity<Budget>().HasIndex(e => e.FiscalYearStart);
        
        modelBuilder.Entity<SovereignGuarantee>().HasIndex(e => e.Type);
        modelBuilder.Entity<SovereignGuarantee>().HasIndex(e => e.BeneficiaryId);
        
        modelBuilder.Entity<ReserveAsset>().HasIndex(e => e.AssetType);
        modelBuilder.Entity<ReserveAsset>().HasIndex(e => e.ValuationCurrency);
        
        modelBuilder.Entity<ProofOfReserves>().HasIndex(e => e.AttestationDateUtc);
        modelBuilder.Entity<ProofOfReserves>().HasIndex(e => e.IsPublished);
        
        modelBuilder.Entity<TitleRegistration>().HasIndex(e => e.TitleType);
        modelBuilder.Entity<TitleRegistration>().HasIndex(e => e.LegalOwnerId);
        modelBuilder.Entity<TitleRegistration>().HasIndex(e => e.IsActive);
        
        modelBuilder.Entity<BeneficialOwnership>().HasIndex(e => e.BeneficialOwnerId);
        modelBuilder.Entity<BeneficialOwnership>().HasIndex(e => e.LegalOwnerId);
        
        modelBuilder.Entity<AuditEngagement>().HasIndex(e => e.AuditType);
        modelBuilder.Entity<AuditEngagement>().HasIndex(e => e.AuditeeId);
        
        modelBuilder.Entity<AuditReport>().HasIndex(e => e.IsPublished);
        modelBuilder.Entity<AuditReport>().HasIndex(e => e.PublishedAtUtc);
        
        modelBuilder.Entity<ForensicInvestigation>().HasIndex(e => e.IsCompleted);
        modelBuilder.Entity<ForensicInvestigation>().HasIndex(e => e.SubjectId);
        
        modelBuilder.Entity<Certification>().HasIndex(e => e.Status);
        modelBuilder.Entity<Certification>().HasIndex(e => e.CertifiedEntityId);
        modelBuilder.Entity<Certification>().HasIndex(e => e.ExpiryDateUtc);
        
        modelBuilder.Entity<ConformityAssessment>().HasIndex(e => e.IsConformant);
        modelBuilder.Entity<ConformityAssessment>().HasIndex(e => e.AssessedEntityId);
        
        modelBuilder.Entity<Dispute>().HasIndex(e => e.Status);
        modelBuilder.Entity<Dispute>().HasIndex(e => e.Type);
        modelBuilder.Entity<Dispute>().HasIndex(e => e.ClaimantId);
        modelBuilder.Entity<Dispute>().HasIndex(e => e.RespondentId);
        modelBuilder.Entity<Dispute>().HasIndex(e => e.FiledAtUtc);
        
        modelBuilder.Entity<ArbitrationRuling>().HasIndex(e => e.DisputeId);
        modelBuilder.Entity<ArbitrationRuling>().HasIndex(e => e.IssuedAtUtc);
        
        modelBuilder.Entity<EnforcementAction>().HasIndex(e => e.IsExecuted);
        modelBuilder.Entity<EnforcementAction>().HasIndex(e => e.TargetEntityId);
        
        modelBuilder.Entity<InsuranceClaim>().HasIndex(e => e.ClaimStatus);
        modelBuilder.Entity<InsuranceClaim>().HasIndex(e => e.ClaimantId);
        modelBuilder.Entity<InsuranceClaim>().HasIndex(e => e.FiledAtUtc);
        
        modelBuilder.Entity<WaterfallExecution>().HasIndex(e => e.TriggerEvent);
        modelBuilder.Entity<WaterfallExecution>().HasIndex(e => e.TriggerEntityId);
        
        modelBuilder.Entity<NetworkMember>().HasIndex(e => e.MemberType);
        modelBuilder.Entity<NetworkMember>().HasIndex(e => e.JoinedAtUtc);
        
        modelBuilder.Entity<NetworkSettlement>().HasIndex(e => e.SettlementStatus);
        modelBuilder.Entity<NetworkSettlement>().HasIndex(e => e.SettlementDateUtc);
    }

    private static void ConfigureSovereignDAO(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<SovereignDAO>(entity =>
        {
            entity.ToTable("sovereign_daos");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Name).HasMaxLength(256).IsRequired();
            entity.Property(e => e.ConstitutionHash).HasMaxLength(128);
            entity.HasIndex(e => e.Name).IsUnique();
        });

        modelBuilder.Entity<Chamber>(entity =>
        {
            entity.ToTable("chambers");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Name).HasMaxLength(256).IsRequired();
            entity.HasOne<SovereignDAO>().WithMany(d => d.Chambers).HasForeignKey(e => e.DaoId);
        });

        modelBuilder.Entity<ChamberMember>(entity =>
        {
            entity.ToTable("chamber_members");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.EntityId).HasMaxLength(128).IsRequired();
            entity.Property(e => e.EntityName).HasMaxLength(256).IsRequired();
            entity.HasOne<Chamber>().WithMany(c => c.Members).HasForeignKey(e => e.ChamberId);
        });

        modelBuilder.Entity<GovernanceProposal>(entity =>
        {
            entity.ToTable("governance_proposals");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.ProposalNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.Title).HasMaxLength(512).IsRequired();
            entity.Property(e => e.ProposalHash).HasMaxLength(128);
            entity.HasIndex(e => e.ProposalNumber).IsUnique();
            entity.HasOne<SovereignDAO>().WithMany(d => d.Proposals).HasForeignKey(e => e.DaoId);
        });

        modelBuilder.Entity<ChamberVote>(entity =>
        {
            entity.ToTable("chamber_votes");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.VoteHash).HasMaxLength(128);
            entity.Property(e => e.LickSignature).HasMaxLength(512);
            // WO-2026-1005 WS-03: SQL Server rejects multiple cascade paths to
            // chamber_votes (SovereignDAO->Chamber->ChamberVote and
            // SovereignDAO->GovernanceProposal->ChamberVote, error 1785).
            // Keep the Chamber cascade; demote the Proposal FK under SqlServer.
            var proposalFk = entity.HasOne<GovernanceProposal>().WithMany(p => p.Votes).HasForeignKey(e => e.ProposalId);
            if (Database.IsSqlServer())
                proposalFk.OnDelete(DeleteBehavior.NoAction);
        });

        modelBuilder.Entity<ProposalAmendment>(entity =>
        {
            entity.ToTable("proposal_amendments");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.AmendmentNumber).HasMaxLength(64).IsRequired();
            entity.HasOne<GovernanceProposal>().WithMany(p => p.Amendments).HasForeignKey(e => e.ProposalId);
        });

        modelBuilder.Entity<ConstitutionalEvent>(entity =>
        {
            entity.ToTable("constitutional_events");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.EventNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.EventHash).HasMaxLength(128);
            entity.HasIndex(e => e.EventNumber).IsUnique();
            entity.HasOne<SovereignDAO>().WithMany(d => d.ConstitutionalEvents).HasForeignKey(e => e.DaoId);
        });

        modelBuilder.Entity<EmergencyFramework>(entity =>
        {
            entity.ToTable("emergency_frameworks");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.FrameworkName).HasMaxLength(256).IsRequired();
            entity.HasOne<SovereignDAO>().WithMany(d => d.EmergencyFrameworks).HasForeignKey(e => e.DaoId);
        });

        modelBuilder.Entity<OversightAppointment>(entity =>
        {
            entity.ToTable("oversight_appointments");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Position).HasMaxLength(256).IsRequired();
            entity.Property(e => e.AppointmentHash).HasMaxLength(128);
        });
    }

    private static void ConfigureCentralBank(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<CentralBank>(entity =>
        {
            entity.ToTable("central_banks");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Name).HasMaxLength(256).IsRequired();
            entity.Property(e => e.Code).HasMaxLength(16).IsRequired();
            entity.HasIndex(e => e.Code).IsUnique();
        });

        modelBuilder.Entity<License>(entity =>
        {
            entity.ToTable("licenses");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.LicenseNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.LicenseHash).HasMaxLength(128);
            entity.HasIndex(e => e.LicenseNumber).IsUnique();
            entity.HasOne<CentralBank>().WithMany(b => b.IssuedLicenses).HasForeignKey(e => e.CentralBankId);
        });

        modelBuilder.Entity<LicenseCondition>(entity =>
        {
            entity.ToTable("license_conditions");
            entity.HasKey(e => e.Id);
            entity.HasOne<License>().WithMany(l => l.Conditions).HasForeignKey(e => e.LicenseId);
        });

        modelBuilder.Entity<LicenseReview>(entity =>
        {
            entity.ToTable("license_reviews");
            entity.HasKey(e => e.Id);
            entity.HasOne<License>().WithMany(l => l.Reviews).HasForeignKey(e => e.LicenseId);
        });

        modelBuilder.Entity<SupervisoryAction>(entity =>
        {
            entity.ToTable("supervisory_actions");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.ActionNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.ActionHash).HasMaxLength(128);
            entity.HasIndex(e => e.ActionNumber).IsUnique();
            entity.HasOne<CentralBank>().WithMany(b => b.SupervisoryActions).HasForeignKey(e => e.CentralBankId);
        });

        modelBuilder.Entity<SupervisoryFinding>(entity =>
        {
            entity.ToTable("supervisory_findings");
            entity.HasKey(e => e.Id);
            entity.HasOne<SupervisoryAction>().WithMany(a => a.DetailedFindings).HasForeignKey(e => e.SupervisoryActionId);
        });

        modelBuilder.Entity<ResolutionAction>(entity =>
        {
            entity.ToTable("resolution_actions");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.ActionNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.ActionHash).HasMaxLength(128);
            entity.HasIndex(e => e.ActionNumber).IsUnique();
            entity.HasOne<CentralBank>().WithMany(b => b.ResolutionActions).HasForeignKey(e => e.CentralBankId);
        });

        modelBuilder.Entity<ResolutionMilestone>(entity =>
        {
            entity.ToTable("resolution_milestones");
            entity.HasKey(e => e.Id);
            entity.HasOne<ResolutionAction>().WithMany(a => a.Milestones).HasForeignKey(e => e.ResolutionActionId);
        });

        modelBuilder.Entity<AffectedCreditor>(entity =>
        {
            entity.ToTable("affected_creditors");
            entity.HasKey(e => e.Id);
            entity.HasOne<ResolutionAction>().WithMany(a => a.AffectedCreditors).HasForeignKey(e => e.ResolutionActionId);
        });

        modelBuilder.Entity<MonetaryPolicyDecision>(entity =>
        {
            entity.ToTable("monetary_policy_decisions");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.DecisionNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.DecisionHash).HasMaxLength(128);
            entity.HasIndex(e => e.DecisionNumber).IsUnique();
            entity.HasOne<CentralBank>().WithMany(b => b.PolicyDecisions).HasForeignKey(e => e.CentralBankId);
        });

        modelBuilder.Entity<LenderOfLastResortFacility>(entity =>
        {
            entity.ToTable("lolr_facilities");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.FacilityNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.FacilityHash).HasMaxLength(128);
            entity.HasIndex(e => e.FacilityNumber).IsUnique();
            entity.HasOne<CentralBank>().WithMany(b => b.LolrFacilities).HasForeignKey(e => e.CentralBankId);
        });

        modelBuilder.Entity<LolrDrawdown>(entity =>
        {
            entity.ToTable("lolr_drawdowns");
            entity.HasKey(e => e.Id);
            entity.HasOne<LenderOfLastResortFacility>().WithMany(f => f.Drawdowns).HasForeignKey(e => e.FacilityId);
        });

        modelBuilder.Entity<LolrRepayment>(entity =>
        {
            entity.ToTable("lolr_repayments");
            entity.HasKey(e => e.Id);
            entity.HasOne<LenderOfLastResortFacility>().WithMany(f => f.Repayments).HasForeignKey(e => e.FacilityId);
        });

        modelBuilder.Entity<CapitalRule>(entity =>
        {
            entity.ToTable("capital_rules");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.RuleCode).HasMaxLength(64).IsRequired();
            entity.HasIndex(e => e.RuleCode).IsUnique();
        });
    }

    private static void ConfigureSovereignTreasury(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<SovereignTreasury>(entity =>
        {
            entity.ToTable("sovereign_treasuries");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Name).HasMaxLength(256).IsRequired();
            entity.Property(e => e.Code).HasMaxLength(16).IsRequired();
            entity.HasIndex(e => e.Code).IsUnique();
        });

        modelBuilder.Entity<Budget>(entity =>
        {
            entity.ToTable("budgets");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.BudgetCode).HasMaxLength(64).IsRequired();
            entity.Property(e => e.BudgetHash).HasMaxLength(128);
            entity.HasIndex(e => e.BudgetCode).IsUnique();
            entity.HasOne<SovereignTreasury>().WithMany(t => t.Budgets).HasForeignKey(e => e.TreasuryId);
        });

        modelBuilder.Entity<BudgetLineItem>(entity =>
        {
            entity.ToTable("budget_line_items");
            entity.HasKey(e => e.Id);
            entity.HasOne<Budget>().WithMany(b => b.LineItems).HasForeignKey(e => e.BudgetId);
        });

        modelBuilder.Entity<BudgetTransfer>(entity =>
        {
            entity.ToTable("budget_transfers");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.TransferHash).HasMaxLength(128);
            entity.HasOne<Budget>().WithMany(b => b.Transfers).HasForeignKey(e => e.SourceBudgetId);
        });

        modelBuilder.Entity<SovereignGuarantee>(entity =>
        {
            entity.ToTable("sovereign_guarantees");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.GuaranteeNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.GuaranteeHash).HasMaxLength(128);
            entity.HasIndex(e => e.GuaranteeNumber).IsUnique();
            entity.HasOne<SovereignTreasury>().WithMany(t => t.Guarantees).HasForeignKey(e => e.TreasuryId);
        });

        modelBuilder.Entity<GuaranteeEvent>(entity =>
        {
            entity.ToTable("guarantee_events");
            entity.HasKey(e => e.Id);
            entity.HasOne<SovereignGuarantee>().WithMany(g => g.Events).HasForeignKey(e => e.GuaranteeId);
        });

        modelBuilder.Entity<ReserveAllocation>(entity =>
        {
            entity.ToTable("reserve_allocations");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.AllocationCode).HasMaxLength(64).IsRequired();
            entity.Property(e => e.AllocationHash).HasMaxLength(128);
            entity.HasIndex(e => e.AllocationCode).IsUnique();
            entity.HasOne<SovereignTreasury>().WithMany(t => t.ReserveAllocations).HasForeignKey(e => e.TreasuryId);
        });

        modelBuilder.Entity<TreasuryTransaction>(entity =>
        {
            entity.ToTable("treasury_transactions");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.TransactionReference).HasMaxLength(64).IsRequired();
            entity.Property(e => e.TransactionHash).HasMaxLength(128);
            entity.HasIndex(e => e.TransactionReference).IsUnique();
            entity.HasOne<SovereignTreasury>().WithMany(t => t.Transactions).HasForeignKey(e => e.TreasuryId);
        });
    }

    private static void ConfigureCommonwealthReserve(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<CommonwealthReserve>(entity =>
        {
            entity.ToTable("commonwealth_reserves");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Name).HasMaxLength(256).IsRequired();
            entity.Property(e => e.Code).HasMaxLength(16).IsRequired();
            entity.HasIndex(e => e.Code).IsUnique();
        });

        modelBuilder.Entity<ReserveAsset>(entity =>
        {
            entity.ToTable("reserve_assets");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.AssetCode).HasMaxLength(64).IsRequired();
            entity.Property(e => e.AssetHash).HasMaxLength(128);
            entity.HasIndex(e => e.AssetCode).IsUnique();
            entity.HasOne<CommonwealthReserve>().WithMany(r => r.Assets).HasForeignKey(e => e.ReserveId);
        });

        modelBuilder.Entity<AssetValuation>(entity =>
        {
            entity.ToTable("asset_valuations");
            entity.HasKey(e => e.Id);
            entity.HasOne<ReserveAsset>().WithMany(a => a.ValuationHistory).HasForeignKey(e => e.AssetId);
        });

        modelBuilder.Entity<ProofOfReserves>(entity =>
        {
            entity.ToTable("proof_of_reserves");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.AttestationNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.AttestationHash).HasMaxLength(128);
            entity.Property(e => e.MerkleRoot).HasMaxLength(128);
            entity.HasIndex(e => e.AttestationNumber).IsUnique();
            entity.HasOne<CommonwealthReserve>().WithMany(r => r.ProofOfReservesHistory).HasForeignKey(e => e.ReserveId);
        });

        modelBuilder.Entity<ProofOfReservesAssetLine>(entity =>
        {
            entity.ToTable("proof_of_reserves_asset_lines");
            entity.HasKey(e => e.Id);
            entity.HasOne<ProofOfReserves>().WithMany(p => p.AssetLines).HasForeignKey(e => e.ProofOfReservesId);
        });

        modelBuilder.Entity<LiquidityBackstopDrawdown>(entity =>
        {
            entity.ToTable("liquidity_backstop_drawdowns");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.DrawdownNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.DrawdownHash).HasMaxLength(128);
            entity.HasIndex(e => e.DrawdownNumber).IsUnique();
            entity.HasOne<CommonwealthReserve>().WithMany(r => r.BackstopDrawdowns).HasForeignKey(e => e.ReserveId);
        });

        modelBuilder.Entity<ReserveRebalancing>(entity =>
        {
            entity.ToTable("reserve_rebalancings");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.RebalancingNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.RebalancingHash).HasMaxLength(128);
            entity.HasIndex(e => e.RebalancingNumber).IsUnique();
            entity.HasOne<CommonwealthReserve>().WithMany(r => r.Rebalancings).HasForeignKey(e => e.ReserveId);
        });

        modelBuilder.Entity<RebalancingTrade>(entity =>
        {
            entity.ToTable("rebalancing_trades");
            entity.HasKey(e => e.Id);
            entity.HasOne<ReserveRebalancing>().WithMany(r => r.Trades).HasForeignKey(e => e.RebalancingId);
        });
    }

    private static void ConfigureCustodialTrust(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<CustodialTrust>(entity =>
        {
            entity.ToTable("custodial_trusts");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Name).HasMaxLength(256).IsRequired();
            entity.Property(e => e.Code).HasMaxLength(16).IsRequired();
            entity.HasIndex(e => e.Code).IsUnique();
        });

        modelBuilder.Entity<TitleRegistration>(entity =>
        {
            entity.ToTable("title_registrations");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.TitleNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.TitleHash).HasMaxLength(128);
            entity.HasIndex(e => e.TitleNumber).IsUnique();
            entity.HasOne<CustodialTrust>().WithMany(t => t.TitleRegistry).HasForeignKey(e => e.CustodialTrustId);
        });

        modelBuilder.Entity<TitleEncumbrance>(entity =>
        {
            entity.ToTable("title_encumbrances");
            entity.HasKey(e => e.Id);
            entity.HasOne<TitleRegistration>().WithMany(t => t.Encumbrances).HasForeignKey(e => e.TitleRegistrationId);
        });

        modelBuilder.Entity<TitleTransfer>(entity =>
        {
            entity.ToTable("title_transfers");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.TransferNumber).HasMaxLength(64).IsRequired();
            entity.HasOne<TitleRegistration>().WithMany(t => t.TransferHistory).HasForeignKey(e => e.TitleRegistrationId);
        });

        modelBuilder.Entity<BeneficialOwnership>(entity =>
        {
            entity.ToTable("beneficial_ownerships");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.OwnershipNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.OwnershipHash).HasMaxLength(128);
            entity.HasIndex(e => e.OwnershipNumber).IsUnique();
            entity.HasOne<CustodialTrust>().WithMany(t => t.BeneficialOwnerships).HasForeignKey(e => e.CustodialTrustId);
        });

        modelBuilder.Entity<VaultAttestation>(entity =>
        {
            entity.ToTable("vault_attestations");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.AttestationNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.AttestationHash).HasMaxLength(128);
            entity.Property(e => e.MerkleRoot).HasMaxLength(128);
            entity.HasIndex(e => e.AttestationNumber).IsUnique();
            entity.HasOne<CustodialTrust>().WithMany(t => t.VaultAttestations).HasForeignKey(e => e.CustodialTrustId);
        });

        modelBuilder.Entity<VaultAttestationLine>(entity =>
        {
            entity.ToTable("vault_attestation_lines");
            entity.HasKey(e => e.Id);
            entity.HasOne<VaultAttestation>().WithMany(a => a.AssetLines).HasForeignKey(e => e.VaultAttestationId);
        });

        modelBuilder.Entity<RehypothecationControl>(entity =>
        {
            entity.ToTable("rehypothecation_controls");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.ControlNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.ControlHash).HasMaxLength(128);
            entity.HasIndex(e => e.ControlNumber).IsUnique();
            entity.HasOne<CustodialTrust>().WithMany(t => t.RehypothecationControls).HasForeignKey(e => e.CustodialTrustId);
        });

        modelBuilder.Entity<RehypothecationEvent>(entity =>
        {
            entity.ToTable("rehypothecation_events");
            entity.HasKey(e => e.Id);
            entity.HasOne<RehypothecationControl>().WithMany(c => c.Events).HasForeignKey(e => e.RehypothecationControlId);
        });
    }

    private static void ConfigureAuditAuthority(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<AuditAuthority>(entity =>
        {
            entity.ToTable("audit_authorities");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Name).HasMaxLength(256).IsRequired();
            entity.Property(e => e.Code).HasMaxLength(16).IsRequired();
            entity.HasIndex(e => e.Code).IsUnique();
        });

        modelBuilder.Entity<AuditEngagement>(entity =>
        {
            entity.ToTable("audit_engagements");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.EngagementNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.EngagementHash).HasMaxLength(128);
            entity.HasIndex(e => e.EngagementNumber).IsUnique();
            entity.HasOne<AuditAuthority>().WithMany(a => a.Engagements).HasForeignKey(e => e.AuditAuthorityId);
        });

        modelBuilder.Entity<AuditTeamMember>(entity =>
        {
            entity.ToTable("audit_team_members");
            entity.HasKey(e => e.Id);
            entity.HasOne<AuditEngagement>().WithMany(e => e.TeamMembers).HasForeignKey(e => e.EngagementId);
        });

        modelBuilder.Entity<AuditFinding>(entity =>
        {
            entity.ToTable("audit_findings");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.FindingNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.FindingHash).HasMaxLength(128);
            entity.HasOne<AuditEngagement>().WithMany(e => e.Findings).HasForeignKey(e => e.EngagementId);
        });

        modelBuilder.Entity<AuditEvidence>(entity =>
        {
            entity.ToTable("audit_evidences");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.EvidenceNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.EvidenceHash).HasMaxLength(128);
            entity.HasOne<AuditEngagement>().WithMany(e => e.Evidence).HasForeignKey(e => e.EngagementId);
        });

        modelBuilder.Entity<AuditReport>(entity =>
        {
            entity.ToTable("audit_reports");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.ReportNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.ReportHash).HasMaxLength(128);
            entity.HasIndex(e => e.ReportNumber).IsUnique();
            entity.HasOne<AuditAuthority>().WithMany(a => a.Reports).HasForeignKey(e => e.AuditAuthorityId);
        });

        modelBuilder.Entity<ForensicInvestigation>(entity =>
        {
            entity.ToTable("forensic_investigations");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.InvestigationNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.InvestigationHash).HasMaxLength(128);
            entity.HasIndex(e => e.InvestigationNumber).IsUnique();
            entity.HasOne<AuditAuthority>().WithMany(a => a.ForensicInvestigations).HasForeignKey(e => e.AuditAuthorityId);
        });

        modelBuilder.Entity<ForensicAccessRequest>(entity =>
        {
            entity.ToTable("forensic_access_requests");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.RequestNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.RequestHash).HasMaxLength(128);
            entity.HasOne<ForensicInvestigation>().WithMany(i => i.AccessRequests).HasForeignKey(e => e.InvestigationId);
        });

        modelBuilder.Entity<GovernanceAudit>(entity =>
        {
            entity.ToTable("governance_audits");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.AuditNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.AuditHash).HasMaxLength(128);
            entity.HasIndex(e => e.AuditNumber).IsUnique();
            entity.HasOne<AuditAuthority>().WithMany(a => a.GovernanceAudits).HasForeignKey(e => e.AuditAuthorityId);
        });

        modelBuilder.Entity<GovernanceControl>(entity =>
        {
            entity.ToTable("governance_controls");
            entity.HasKey(e => e.Id);
            entity.HasOne<GovernanceAudit>().WithMany(a => a.ControlsAssessed).HasForeignKey(e => e.GovernanceAuditId);
        });
    }

    private static void ConfigureStandardsAuthority(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<StandardsAuthority>(entity =>
        {
            entity.ToTable("standards_authorities");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Name).HasMaxLength(256).IsRequired();
            entity.Property(e => e.Code).HasMaxLength(16).IsRequired();
            entity.HasIndex(e => e.Code).IsUnique();
        });

        modelBuilder.Entity<Standard>(entity =>
        {
            entity.ToTable("standards");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.StandardCode).HasMaxLength(64).IsRequired();
            entity.Property(e => e.StandardHash).HasMaxLength(128);
            entity.HasIndex(e => e.StandardCode).IsUnique();
            entity.HasOne<StandardsAuthority>().WithMany(a => a.Standards).HasForeignKey(e => e.StandardsAuthorityId);
        });

        modelBuilder.Entity<StandardRequirement>(entity =>
        {
            entity.ToTable("standard_requirements");
            entity.HasKey(e => e.Id);
            entity.HasOne<Standard>().WithMany(s => s.Requirements).HasForeignKey(e => e.StandardId);
        });

        modelBuilder.Entity<Certification>(entity =>
        {
            entity.ToTable("certifications");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.CertificationNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.CertificationHash).HasMaxLength(128);
            entity.HasIndex(e => e.CertificationNumber).IsUnique();
            entity.HasOne<StandardsAuthority>().WithMany(a => a.Certifications).HasForeignKey(e => e.StandardsAuthorityId);
        });

        modelBuilder.Entity<CertificationCondition>(entity =>
        {
            entity.ToTable("certification_conditions");
            entity.HasKey(e => e.Id);
            entity.HasOne<Certification>().WithMany(c => c.Conditions).HasForeignKey(e => e.CertificationId);
        });

        modelBuilder.Entity<CertificationAudit>(entity =>
        {
            entity.ToTable("certification_audits");
            entity.HasKey(e => e.Id);
            entity.HasOne<Certification>().WithMany(c => c.Audits).HasForeignKey(e => e.CertificationId);
        });

        modelBuilder.Entity<AuditorAccreditation>(entity =>
        {
            entity.ToTable("auditor_accreditations");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.AccreditationNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.AccreditationHash).HasMaxLength(128);
            entity.HasIndex(e => e.AccreditationNumber).IsUnique();
            entity.HasOne<StandardsAuthority>().WithMany(a => a.Accreditations).HasForeignKey(e => e.StandardsAuthorityId);
        });

        modelBuilder.Entity<AccreditationReview>(entity =>
        {
            entity.ToTable("accreditation_reviews");
            entity.HasKey(e => e.Id);
            entity.HasOne<AuditorAccreditation>().WithMany(a => a.Reviews).HasForeignKey(e => e.AccreditationId);
        });

        modelBuilder.Entity<ConformityAssessment>(entity =>
        {
            entity.ToTable("conformity_assessments");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.AssessmentNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.AssessmentHash).HasMaxLength(128);
            entity.HasIndex(e => e.AssessmentNumber).IsUnique();
            entity.HasOne<StandardsAuthority>().WithMany(a => a.Assessments).HasForeignKey(e => e.StandardsAuthorityId);
        });

        modelBuilder.Entity<RequirementAssessment>(entity =>
        {
            entity.ToTable("requirement_assessments");
            entity.HasKey(e => e.Id);
            entity.HasOne<ConformityAssessment>().WithMany(a => a.RequirementAssessments).HasForeignKey(e => e.ConformityAssessmentId);
        });
    }

    private static void ConfigureArbitrationCourt(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<ArbitrationCourt>(entity =>
        {
            entity.ToTable("arbitration_courts");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Name).HasMaxLength(256).IsRequired();
            entity.Property(e => e.Code).HasMaxLength(16).IsRequired();
            entity.HasIndex(e => e.Code).IsUnique();
        });

        modelBuilder.Entity<Arbitrator>(entity =>
        {
            entity.ToTable("arbitrators");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.ArbitratorNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.ArbitratorHash).HasMaxLength(128);
            entity.HasIndex(e => e.ArbitratorNumber).IsUnique();
            entity.HasOne<ArbitrationCourt>().WithMany(c => c.Arbitrators).HasForeignKey(e => e.ArbitrationCourtId);
        });

        modelBuilder.Entity<Dispute>(entity =>
        {
            entity.ToTable("disputes");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.CaseNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.DisputeHash).HasMaxLength(128);
            entity.HasIndex(e => e.CaseNumber).IsUnique();
            entity.HasOne<ArbitrationCourt>().WithMany(c => c.Disputes).HasForeignKey(e => e.ArbitrationCourtId);
        });

        modelBuilder.Entity<DisputeDocument>(entity =>
        {
            entity.ToTable("dispute_documents");
            entity.HasKey(e => e.Id);
            entity.HasOne<Dispute>().WithMany(d => d.Documents).HasForeignKey(e => e.DisputeId);
        });

        modelBuilder.Entity<DisputeHearing>(entity =>
        {
            entity.ToTable("dispute_hearings");
            entity.HasKey(e => e.Id);
            entity.HasOne<Dispute>().WithMany(d => d.Hearings).HasForeignKey(e => e.DisputeId);
        });

        modelBuilder.Entity<DisputeSubmission>(entity =>
        {
            entity.ToTable("dispute_submissions");
            entity.HasKey(e => e.Id);
            entity.HasOne<Dispute>().WithMany(d => d.Submissions).HasForeignKey(e => e.DisputeId);
        });

        modelBuilder.Entity<ArbitrationRuling>(entity =>
        {
            entity.ToTable("arbitration_rulings");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.RulingNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.RulingHash).HasMaxLength(128);
            entity.HasIndex(e => e.RulingNumber).IsUnique();
            entity.HasOne<ArbitrationCourt>().WithMany(c => c.Rulings).HasForeignKey(e => e.ArbitrationCourtId);
        });

        modelBuilder.Entity<RulingOrder>(entity =>
        {
            entity.ToTable("ruling_orders");
            entity.HasKey(e => e.Id);
            entity.HasOne<ArbitrationRuling>().WithMany(r => r.Orders).HasForeignKey(e => e.RulingId);
        });

        modelBuilder.Entity<EnforcementAction>(entity =>
        {
            entity.ToTable("enforcement_actions");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.ActionNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.ActionHash).HasMaxLength(128);
            entity.HasIndex(e => e.ActionNumber).IsUnique();
            entity.HasOne<ArbitrationRuling>().WithMany(r => r.EnforcementActions).HasForeignKey(e => e.RulingId);
        });
    }

    private static void ConfigureSystemicInsuranceFund(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<SystemicInsuranceFund>(entity =>
        {
            entity.ToTable("systemic_insurance_funds");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Name).HasMaxLength(256).IsRequired();
            entity.Property(e => e.Code).HasMaxLength(16).IsRequired();
            entity.HasIndex(e => e.Code).IsUnique();
        });

        modelBuilder.Entity<InsuranceCoverage>(entity =>
        {
            entity.ToTable("insurance_coverages");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.CoverageCode).HasMaxLength(64).IsRequired();
            entity.Property(e => e.CoverageHash).HasMaxLength(128);
            entity.HasIndex(e => e.CoverageCode).IsUnique();
            entity.HasOne<SystemicInsuranceFund>().WithMany(f => f.Coverages).HasForeignKey(e => e.InsuranceFundId);
        });

        modelBuilder.Entity<CoverageCondition>(entity =>
        {
            entity.ToTable("coverage_conditions");
            entity.HasKey(e => e.Id);
            entity.HasOne<InsuranceCoverage>().WithMany(c => c.Conditions).HasForeignKey(e => e.CoverageId);
        });

        modelBuilder.Entity<InsuranceContribution>(entity =>
        {
            entity.ToTable("insurance_contributions");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.ContributionNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.ContributionHash).HasMaxLength(128);
            entity.HasIndex(e => e.ContributionNumber).IsUnique();
            entity.HasOne<SystemicInsuranceFund>().WithMany(f => f.Contributions).HasForeignKey(e => e.InsuranceFundId);
        });

        modelBuilder.Entity<InsuranceClaim>(entity =>
        {
            entity.ToTable("insurance_claims");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.ClaimNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.ClaimHash).HasMaxLength(128);
            entity.HasIndex(e => e.ClaimNumber).IsUnique();
            entity.HasOne<SystemicInsuranceFund>().WithMany(f => f.Claims).HasForeignKey(e => e.InsuranceFundId);
        });

        modelBuilder.Entity<ClaimDocument>(entity =>
        {
            entity.ToTable("claim_documents");
            entity.HasKey(e => e.Id);
            entity.HasOne<InsuranceClaim>().WithMany(c => c.Documents).HasForeignKey(e => e.ClaimId);
        });

        modelBuilder.Entity<ClaimPayment>(entity =>
        {
            entity.ToTable("claim_payments");
            entity.HasKey(e => e.Id);
            entity.HasOne<InsuranceClaim>().WithMany(c => c.Payments).HasForeignKey(e => e.ClaimId);
        });

        modelBuilder.Entity<DefaultWaterfall>(entity =>
        {
            entity.ToTable("default_waterfalls");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.WaterfallCode).HasMaxLength(64).IsRequired();
            entity.Property(e => e.WaterfallHash).HasMaxLength(128);
            entity.HasIndex(e => e.WaterfallCode).IsUnique();
            entity.HasOne<SystemicInsuranceFund>().WithMany(f => f.Waterfalls).HasForeignKey(e => e.InsuranceFundId);
        });

        modelBuilder.Entity<WaterfallTierConfig>(entity =>
        {
            entity.ToTable("waterfall_tier_configs");
            entity.HasKey(e => e.Id);
            entity.HasOne<DefaultWaterfall>().WithMany(w => w.Tiers).HasForeignKey(e => e.WaterfallId);
        });

        modelBuilder.Entity<WaterfallExecution>(entity =>
        {
            entity.ToTable("waterfall_executions");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.ExecutionNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.ExecutionHash).HasMaxLength(128);
            entity.HasIndex(e => e.ExecutionNumber).IsUnique();
        });

        modelBuilder.Entity<WaterfallTierExecution>(entity =>
        {
            entity.ToTable("waterfall_tier_executions");
            entity.HasKey(e => e.Id);
            entity.HasOne<WaterfallExecution>().WithMany(e => e.TierExecutions).HasForeignKey(e => e.WaterfallExecutionId);
        });

        modelBuilder.Entity<PayoutAutomationRule>(entity =>
        {
            entity.ToTable("payout_automation_rules");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.RuleCode).HasMaxLength(64).IsRequired();
            entity.Property(e => e.RuleHash).HasMaxLength(128);
            entity.HasIndex(e => e.RuleCode).IsUnique();
        });
    }

    private static void ConfigurePeoplesBankNetwork(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<PeoplesBankNetwork>(entity =>
        {
            entity.ToTable("peoples_bank_networks");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Name).HasMaxLength(256).IsRequired();
            entity.Property(e => e.Code).HasMaxLength(16).IsRequired();
            entity.HasIndex(e => e.Code).IsUnique();
        });

        modelBuilder.Entity<NetworkMember>(entity =>
        {
            entity.ToTable("network_members");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.MemberCode).HasMaxLength(64).IsRequired();
            entity.Property(e => e.MemberHash).HasMaxLength(128);
            entity.HasIndex(e => e.MemberCode).IsUnique();
            entity.HasOne<PeoplesBankNetwork>().WithMany(n => n.Members).HasForeignKey(e => e.NetworkId);
        });

        modelBuilder.Entity<MemberContact>(entity =>
        {
            entity.ToTable("member_contacts");
            entity.HasKey(e => e.Id);
            entity.HasOne<NetworkMember>().WithMany(m => m.Contacts).HasForeignKey(e => e.MemberId);
        });

        modelBuilder.Entity<MemberAccount>(entity =>
        {
            entity.ToTable("member_accounts");
            entity.HasKey(e => e.Id);
            entity.HasOne<NetworkMember>().WithMany(m => m.Accounts).HasForeignKey(e => e.MemberId);
        });

        modelBuilder.Entity<NetworkService>(entity =>
        {
            entity.ToTable("network_services");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.ServiceCode).HasMaxLength(64).IsRequired();
            entity.Property(e => e.ServiceHash).HasMaxLength(128);
            entity.HasIndex(e => e.ServiceCode).IsUnique();
            entity.HasOne<PeoplesBankNetwork>().WithMany(n => n.Services).HasForeignKey(e => e.NetworkId);
        });

        modelBuilder.Entity<NetworkSettlement>(entity =>
        {
            entity.ToTable("network_settlements");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.SettlementNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.SettlementHash).HasMaxLength(128);
            entity.HasIndex(e => e.SettlementNumber).IsUnique();
            entity.HasOne<PeoplesBankNetwork>().WithMany(n => n.Settlements).HasForeignKey(e => e.NetworkId);
        });

        modelBuilder.Entity<SettlementPosition>(entity =>
        {
            entity.ToTable("settlement_positions");
            entity.HasKey(e => e.Id);
            entity.HasOne<NetworkSettlement>().WithMany(s => s.Positions).HasForeignKey(e => e.SettlementId);
        });

        modelBuilder.Entity<SettlementInstruction>(entity =>
        {
            entity.ToTable("settlement_instructions");
            entity.HasKey(e => e.Id);
            entity.HasOne<NetworkSettlement>().WithMany(s => s.Instructions).HasForeignKey(e => e.SettlementId);
        });

        modelBuilder.Entity<NetworkAgreement>(entity =>
        {
            entity.ToTable("network_agreements");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.AgreementNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.AgreementHash).HasMaxLength(128);
            entity.HasIndex(e => e.AgreementNumber).IsUnique();
            entity.HasOne<PeoplesBankNetwork>().WithMany(n => n.Agreements).HasForeignKey(e => e.NetworkId);
        });

        modelBuilder.Entity<AgreementSignature>(entity =>
        {
            entity.ToTable("agreement_signatures");
            entity.HasKey(e => e.Id);
            entity.HasOne<NetworkAgreement>().WithMany(a => a.Signatures).HasForeignKey(e => e.AgreementId);
        });

        modelBuilder.Entity<CorrespondentRelationship>(entity =>
        {
            entity.ToTable("correspondent_relationships");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.RelationshipCode).HasMaxLength(64).IsRequired();
            entity.Property(e => e.RelationshipHash).HasMaxLength(128);
            entity.HasIndex(e => e.RelationshipCode).IsUnique();
        });
    }
}
