using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data.Models.Sovereign;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.ChangeTracking;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── Sovereign domain (migrated from KoreNet.Sovereign.Core private schema) ──
        // All tables live in the "sovereign" schema (see SovereignConfigurations.cs).
        // The DbSet below is the ONLY member that could not keep its original name:
        //   SovereignDbContext.Disputes -> FabricDbContext.SovereignDisputes
        // (the shared context already exposes DbSet<DisputeEntity> Disputes for Escrow).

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
        public DbSet<Dispute> SovereignDisputes => Set<Dispute>();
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

        // ── Sovereign audit stamping (ported from SovereignDbContext.ApplyAuditInfo) ──
        // Scoped strictly to entities in the Sovereign model namespace so no other
        // module's entities are touched. _currentUserId had no DI source in the old
        // module either (always "SYSTEM"), so the SYSTEM default is preserved.
        private const string SovereignModelNamespace = "Fabric.Data.Data.Models.Sovereign";

        private static bool IsSovereignEntry(EntityEntry entry) =>
            entry.Entity.GetType().Namespace == SovereignModelNamespace;

        private void ApplySovereignAuditInfo()
        {
            var entries = ChangeTracker.Entries()
                .Where(e => e.State == EntityState.Added || e.State == EntityState.Modified)
                .Where(IsSovereignEntry);

            foreach (var entry in entries)
            {
                var now = DateTime.UtcNow;

                if (entry.State == EntityState.Added)
                {
                    SetSovereignPropertyIfExists(entry, "CreatedAtUtc", now);
                    SetSovereignPropertyIfExists(entry, "CreatedBy", "SYSTEM");
                }

                SetSovereignPropertyIfExists(entry, "ModifiedAtUtc", now);
                SetSovereignPropertyIfExists(entry, "ModifiedBy", "SYSTEM");
            }
        }

        private static void SetSovereignPropertyIfExists(EntityEntry entry, string propertyName, object value)
        {
            var property = entry.Properties.FirstOrDefault(p => p.Metadata.Name == propertyName);
            if (property != null && !property.Metadata.IsKey())
            {
                property.CurrentValue = value;
            }
        }

        public override int SaveChanges()
        {
            ApplySovereignAuditInfo();
            return base.SaveChanges();
        }

        public override int SaveChanges(bool acceptAllChangesOnSuccess)
        {
            ApplySovereignAuditInfo();
            return base.SaveChanges(acceptAllChangesOnSuccess);
        }

        public override Task<int> SaveChangesAsync(CancellationToken cancellationToken = default)
        {
            ApplySovereignAuditInfo();
            return base.SaveChangesAsync(cancellationToken);
        }

        public override Task<int> SaveChangesAsync(bool acceptAllChangesOnSuccess, CancellationToken cancellationToken = default)
        {
            ApplySovereignAuditInfo();
            return base.SaveChangesAsync(acceptAllChangesOnSuccess, cancellationToken);
        }
    }
}
