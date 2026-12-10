using Fabric.Data.Data.Models.Sovereign;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace Fabric.Data.Data.Configuration;

/// <summary>
/// Sovereign module schema — migrated from KoreNet.Sovereign.Core's private
/// SovereignDbContext.OnModelCreating into the shared Fabric store.
/// All tables live in the "sovereign" schema; soft-delete query filters and
/// index set are preserved 1:1 from the original PostgreSQL model.
/// </summary>
public sealed class SovereignDAOSchemaConfiguration : IEntityTypeConfiguration<SovereignDAO>, IEntityTypeConfiguration<Chamber>, IEntityTypeConfiguration<ChamberMember>, IEntityTypeConfiguration<GovernanceProposal>, IEntityTypeConfiguration<ChamberVote>, IEntityTypeConfiguration<ProposalAmendment>, IEntityTypeConfiguration<ConstitutionalEvent>, IEntityTypeConfiguration<EmergencyFramework>, IEntityTypeConfiguration<OversightAppointment>
{
    public void Configure(EntityTypeBuilder<SovereignDAO> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
        entity.HasIndex(e => e.IsActive);
        entity.HasIndex(e => e.CreatedAtUtc);
            entity.ToTable("sovereign_daos", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Name).HasMaxLength(256).IsRequired();
            entity.Property(e => e.ConstitutionHash).HasMaxLength(128);
            entity.HasIndex(e => e.Name).IsUnique();
    }

    public void Configure(EntityTypeBuilder<Chamber> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
            entity.ToTable("chambers", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Name).HasMaxLength(256).IsRequired();
            entity.HasOne<SovereignDAO>().WithMany(d => d.Chambers).HasForeignKey(e => e.DaoId);
    }

    public void Configure(EntityTypeBuilder<ChamberMember> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
            entity.ToTable("chamber_members", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.EntityId).HasMaxLength(128).IsRequired();
            entity.Property(e => e.EntityName).HasMaxLength(256).IsRequired();
            entity.HasOne<Chamber>().WithMany(c => c.Members).HasForeignKey(e => e.ChamberId);
    }

    public void Configure(EntityTypeBuilder<GovernanceProposal> entity)
    {
        entity.HasIndex(e => e.Status);
        entity.HasIndex(e => e.SubmittedAtUtc);
        entity.HasIndex(e => e.SponsorId);
            entity.ToTable("governance_proposals", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.ProposalNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.Title).HasMaxLength(512).IsRequired();
            entity.Property(e => e.ProposalHash).HasMaxLength(128);
            entity.HasIndex(e => e.ProposalNumber).IsUnique();
            entity.HasOne<SovereignDAO>().WithMany(d => d.Proposals).HasForeignKey(e => e.DaoId);
    }

    public void Configure(EntityTypeBuilder<ChamberVote> entity)
    {
            entity.ToTable("chamber_votes", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.VoteHash).HasMaxLength(128);
            entity.Property(e => e.LickSignature).HasMaxLength(512);
            entity.HasOne<GovernanceProposal>().WithMany(p => p.Votes).HasForeignKey(e => e.ProposalId);
    }

    public void Configure(EntityTypeBuilder<ProposalAmendment> entity)
    {
            entity.ToTable("proposal_amendments", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.AmendmentNumber).HasMaxLength(64).IsRequired();
            entity.HasOne<GovernanceProposal>().WithMany(p => p.Amendments).HasForeignKey(e => e.ProposalId);
    }

    public void Configure(EntityTypeBuilder<ConstitutionalEvent> entity)
    {
        entity.HasIndex(e => e.EventType);
        entity.HasIndex(e => e.DetectedAtUtc);
        entity.HasIndex(e => e.IsActive);
            entity.ToTable("constitutional_events", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.EventNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.EventHash).HasMaxLength(128);
            entity.HasIndex(e => e.EventNumber).IsUnique();
            entity.HasOne<SovereignDAO>().WithMany(d => d.ConstitutionalEvents).HasForeignKey(e => e.DaoId);
    }

    public void Configure(EntityTypeBuilder<EmergencyFramework> entity)
    {
            entity.ToTable("emergency_frameworks", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.FrameworkName).HasMaxLength(256).IsRequired();
            entity.HasOne<SovereignDAO>().WithMany(d => d.EmergencyFrameworks).HasForeignKey(e => e.DaoId);
    }

    public void Configure(EntityTypeBuilder<OversightAppointment> entity)
    {
            entity.ToTable("oversight_appointments", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Position).HasMaxLength(256).IsRequired();
            entity.Property(e => e.AppointmentHash).HasMaxLength(128);
    }

}

public sealed class CentralBankSchemaConfiguration : IEntityTypeConfiguration<CentralBank>, IEntityTypeConfiguration<License>, IEntityTypeConfiguration<LicenseCondition>, IEntityTypeConfiguration<LicenseReview>, IEntityTypeConfiguration<SupervisoryAction>, IEntityTypeConfiguration<SupervisoryFinding>, IEntityTypeConfiguration<ResolutionAction>, IEntityTypeConfiguration<ResolutionMilestone>, IEntityTypeConfiguration<AffectedCreditor>, IEntityTypeConfiguration<MonetaryPolicyDecision>, IEntityTypeConfiguration<LenderOfLastResortFacility>, IEntityTypeConfiguration<LolrDrawdown>, IEntityTypeConfiguration<LolrRepayment>, IEntityTypeConfiguration<CapitalRule>
{
    public void Configure(EntityTypeBuilder<CentralBank> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
            entity.ToTable("central_banks", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Name).HasMaxLength(256).IsRequired();
            entity.Property(e => e.Code).HasMaxLength(16).IsRequired();
            entity.HasIndex(e => e.Code).IsUnique();
    }

    public void Configure(EntityTypeBuilder<License> entity)
    {
        entity.HasIndex(e => e.Status);
        entity.HasIndex(e => e.LicenseeId);
        entity.HasIndex(e => e.ExpiryDateUtc);
            entity.ToTable("licenses", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.LicenseNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.LicenseHash).HasMaxLength(128);
            entity.HasIndex(e => e.LicenseNumber).IsUnique();
            entity.HasOne<CentralBank>().WithMany(b => b.IssuedLicenses).HasForeignKey(e => e.CentralBankId);
    }

    public void Configure(EntityTypeBuilder<LicenseCondition> entity)
    {
            entity.ToTable("license_conditions", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<License>().WithMany(l => l.Conditions).HasForeignKey(e => e.LicenseId);
    }

    public void Configure(EntityTypeBuilder<LicenseReview> entity)
    {
            entity.ToTable("license_reviews", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<License>().WithMany(l => l.Reviews).HasForeignKey(e => e.LicenseId);
    }

    public void Configure(EntityTypeBuilder<SupervisoryAction> entity)
    {
        entity.HasIndex(e => e.ActionType);
        entity.HasIndex(e => e.TargetEntityId);
            entity.ToTable("supervisory_actions", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.ActionNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.ActionHash).HasMaxLength(128);
            entity.HasIndex(e => e.ActionNumber).IsUnique();
            entity.HasOne<CentralBank>().WithMany(b => b.SupervisoryActions).HasForeignKey(e => e.CentralBankId);
    }

    public void Configure(EntityTypeBuilder<SupervisoryFinding> entity)
    {
            entity.ToTable("supervisory_findings", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<SupervisoryAction>().WithMany(a => a.DetailedFindings).HasForeignKey(e => e.SupervisoryActionId);
    }

    public void Configure(EntityTypeBuilder<ResolutionAction> entity)
    {
        entity.HasIndex(e => e.ActionType);
        entity.HasIndex(e => e.TargetEntityId);
            entity.ToTable("resolution_actions", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.ActionNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.ActionHash).HasMaxLength(128);
            entity.HasIndex(e => e.ActionNumber).IsUnique();
            entity.HasOne<CentralBank>().WithMany(b => b.ResolutionActions).HasForeignKey(e => e.CentralBankId);
    }

    public void Configure(EntityTypeBuilder<ResolutionMilestone> entity)
    {
            entity.ToTable("resolution_milestones", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<ResolutionAction>().WithMany(a => a.Milestones).HasForeignKey(e => e.ResolutionActionId);
    }

    public void Configure(EntityTypeBuilder<AffectedCreditor> entity)
    {
            entity.ToTable("affected_creditors", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<ResolutionAction>().WithMany(a => a.AffectedCreditors).HasForeignKey(e => e.ResolutionActionId);
    }

    public void Configure(EntityTypeBuilder<MonetaryPolicyDecision> entity)
    {
            entity.ToTable("monetary_policy_decisions", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.DecisionNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.DecisionHash).HasMaxLength(128);
            entity.HasIndex(e => e.DecisionNumber).IsUnique();
            entity.HasOne<CentralBank>().WithMany(b => b.PolicyDecisions).HasForeignKey(e => e.CentralBankId);
    }

    public void Configure(EntityTypeBuilder<LenderOfLastResortFacility> entity)
    {
            entity.ToTable("lolr_facilities", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.FacilityNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.FacilityHash).HasMaxLength(128);
            entity.HasIndex(e => e.FacilityNumber).IsUnique();
            entity.HasOne<CentralBank>().WithMany(b => b.LolrFacilities).HasForeignKey(e => e.CentralBankId);
    }

    public void Configure(EntityTypeBuilder<LolrDrawdown> entity)
    {
            entity.ToTable("lolr_drawdowns", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<LenderOfLastResortFacility>().WithMany(f => f.Drawdowns).HasForeignKey(e => e.FacilityId);
    }

    public void Configure(EntityTypeBuilder<LolrRepayment> entity)
    {
            entity.ToTable("lolr_repayments", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<LenderOfLastResortFacility>().WithMany(f => f.Repayments).HasForeignKey(e => e.FacilityId);
    }

    public void Configure(EntityTypeBuilder<CapitalRule> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
            entity.ToTable("capital_rules", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.RuleCode).HasMaxLength(64).IsRequired();
            entity.HasIndex(e => e.RuleCode).IsUnique();
    }

}

public sealed class SovereignTreasurySchemaConfiguration : IEntityTypeConfiguration<SovereignTreasury>, IEntityTypeConfiguration<Budget>, IEntityTypeConfiguration<BudgetLineItem>, IEntityTypeConfiguration<BudgetTransfer>, IEntityTypeConfiguration<SovereignGuarantee>, IEntityTypeConfiguration<GuaranteeEvent>, IEntityTypeConfiguration<ReserveAllocation>, IEntityTypeConfiguration<TreasuryTransaction>
{
    public void Configure(EntityTypeBuilder<SovereignTreasury> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
            entity.ToTable("sovereign_treasuries", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Name).HasMaxLength(256).IsRequired();
            entity.Property(e => e.Code).HasMaxLength(16).IsRequired();
            entity.HasIndex(e => e.Code).IsUnique();
    }

    public void Configure(EntityTypeBuilder<Budget> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
        entity.HasIndex(e => e.Category);
        entity.HasIndex(e => e.FiscalYearStart);
            entity.ToTable("budgets", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.BudgetCode).HasMaxLength(64).IsRequired();
            entity.Property(e => e.BudgetHash).HasMaxLength(128);
            entity.HasIndex(e => e.BudgetCode).IsUnique();
            entity.HasOne<SovereignTreasury>().WithMany(t => t.Budgets).HasForeignKey(e => e.TreasuryId);
    }

    public void Configure(EntityTypeBuilder<BudgetLineItem> entity)
    {
            entity.ToTable("budget_line_items", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<Budget>().WithMany(b => b.LineItems).HasForeignKey(e => e.BudgetId);
    }

    public void Configure(EntityTypeBuilder<BudgetTransfer> entity)
    {
            entity.ToTable("budget_transfers", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.TransferHash).HasMaxLength(128);
            entity.HasOne<Budget>().WithMany(b => b.Transfers).HasForeignKey(e => e.SourceBudgetId);
    }

    public void Configure(EntityTypeBuilder<SovereignGuarantee> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
        entity.HasIndex(e => e.Type);
        entity.HasIndex(e => e.BeneficiaryId);
            entity.ToTable("sovereign_guarantees", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.GuaranteeNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.GuaranteeHash).HasMaxLength(128);
            entity.HasIndex(e => e.GuaranteeNumber).IsUnique();
            entity.HasOne<SovereignTreasury>().WithMany(t => t.Guarantees).HasForeignKey(e => e.TreasuryId);
    }

    public void Configure(EntityTypeBuilder<GuaranteeEvent> entity)
    {
            entity.ToTable("guarantee_events", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<SovereignGuarantee>().WithMany(g => g.Events).HasForeignKey(e => e.GuaranteeId);
    }

    public void Configure(EntityTypeBuilder<ReserveAllocation> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
            entity.ToTable("reserve_allocations", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.AllocationCode).HasMaxLength(64).IsRequired();
            entity.Property(e => e.AllocationHash).HasMaxLength(128);
            entity.HasIndex(e => e.AllocationCode).IsUnique();
            entity.HasOne<SovereignTreasury>().WithMany(t => t.ReserveAllocations).HasForeignKey(e => e.TreasuryId);
    }

    public void Configure(EntityTypeBuilder<TreasuryTransaction> entity)
    {
            entity.ToTable("treasury_transactions", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.TransactionReference).HasMaxLength(64).IsRequired();
            entity.Property(e => e.TransactionHash).HasMaxLength(128);
            entity.HasIndex(e => e.TransactionReference).IsUnique();
            entity.HasOne<SovereignTreasury>().WithMany(t => t.Transactions).HasForeignKey(e => e.TreasuryId);
    }

}

public sealed class CommonwealthReserveSchemaConfiguration : IEntityTypeConfiguration<CommonwealthReserve>, IEntityTypeConfiguration<ReserveAsset>, IEntityTypeConfiguration<AssetValuation>, IEntityTypeConfiguration<ProofOfReserves>, IEntityTypeConfiguration<ProofOfReservesAssetLine>, IEntityTypeConfiguration<LiquidityBackstopDrawdown>, IEntityTypeConfiguration<ReserveRebalancing>, IEntityTypeConfiguration<RebalancingTrade>
{
    public void Configure(EntityTypeBuilder<CommonwealthReserve> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
            entity.ToTable("commonwealth_reserves", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Name).HasMaxLength(256).IsRequired();
            entity.Property(e => e.Code).HasMaxLength(16).IsRequired();
            entity.HasIndex(e => e.Code).IsUnique();
    }

    public void Configure(EntityTypeBuilder<ReserveAsset> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
        entity.HasIndex(e => e.AssetType);
        entity.HasIndex(e => e.ValuationCurrency);
            entity.ToTable("reserve_assets", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.AssetCode).HasMaxLength(64).IsRequired();
            entity.Property(e => e.AssetHash).HasMaxLength(128);
            entity.HasIndex(e => e.AssetCode).IsUnique();
            entity.HasOne<CommonwealthReserve>().WithMany(r => r.Assets).HasForeignKey(e => e.ReserveId);
    }

    public void Configure(EntityTypeBuilder<AssetValuation> entity)
    {
            entity.ToTable("asset_valuations", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<ReserveAsset>().WithMany(a => a.ValuationHistory).HasForeignKey(e => e.AssetId);
    }

    public void Configure(EntityTypeBuilder<ProofOfReserves> entity)
    {
        entity.HasIndex(e => e.AttestationDateUtc);
        entity.HasIndex(e => e.IsPublished);
            entity.ToTable("proof_of_reserves", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.AttestationNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.AttestationHash).HasMaxLength(128);
            entity.Property(e => e.MerkleRoot).HasMaxLength(128);
            entity.HasIndex(e => e.AttestationNumber).IsUnique();
            entity.HasOne<CommonwealthReserve>().WithMany(r => r.ProofOfReservesHistory).HasForeignKey(e => e.ReserveId);
    }

    public void Configure(EntityTypeBuilder<ProofOfReservesAssetLine> entity)
    {
            entity.ToTable("proof_of_reserves_asset_lines", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<ProofOfReserves>().WithMany(p => p.AssetLines).HasForeignKey(e => e.ProofOfReservesId);
    }

    public void Configure(EntityTypeBuilder<LiquidityBackstopDrawdown> entity)
    {
            entity.ToTable("liquidity_backstop_drawdowns", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.DrawdownNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.DrawdownHash).HasMaxLength(128);
            entity.HasIndex(e => e.DrawdownNumber).IsUnique();
            entity.HasOne<CommonwealthReserve>().WithMany(r => r.BackstopDrawdowns).HasForeignKey(e => e.ReserveId);
    }

    public void Configure(EntityTypeBuilder<ReserveRebalancing> entity)
    {
            entity.ToTable("reserve_rebalancings", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.RebalancingNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.RebalancingHash).HasMaxLength(128);
            entity.HasIndex(e => e.RebalancingNumber).IsUnique();
            entity.HasOne<CommonwealthReserve>().WithMany(r => r.Rebalancings).HasForeignKey(e => e.ReserveId);
    }

    public void Configure(EntityTypeBuilder<RebalancingTrade> entity)
    {
            entity.ToTable("rebalancing_trades", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<ReserveRebalancing>().WithMany(r => r.Trades).HasForeignKey(e => e.RebalancingId);
    }

}

public sealed class CustodialTrustSchemaConfiguration : IEntityTypeConfiguration<CustodialTrust>, IEntityTypeConfiguration<TitleRegistration>, IEntityTypeConfiguration<TitleEncumbrance>, IEntityTypeConfiguration<TitleTransfer>, IEntityTypeConfiguration<BeneficialOwnership>, IEntityTypeConfiguration<VaultAttestation>, IEntityTypeConfiguration<VaultAttestationLine>, IEntityTypeConfiguration<RehypothecationControl>, IEntityTypeConfiguration<RehypothecationEvent>
{
    public void Configure(EntityTypeBuilder<CustodialTrust> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
            entity.ToTable("custodial_trusts", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Name).HasMaxLength(256).IsRequired();
            entity.Property(e => e.Code).HasMaxLength(16).IsRequired();
            entity.HasIndex(e => e.Code).IsUnique();
    }

    public void Configure(EntityTypeBuilder<TitleRegistration> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
        entity.HasIndex(e => e.TitleType);
        entity.HasIndex(e => e.LegalOwnerId);
        entity.HasIndex(e => e.IsActive);
            entity.ToTable("title_registrations", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.TitleNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.TitleHash).HasMaxLength(128);
            entity.HasIndex(e => e.TitleNumber).IsUnique();
            entity.HasOne<CustodialTrust>().WithMany(t => t.TitleRegistry).HasForeignKey(e => e.CustodialTrustId);
    }

    public void Configure(EntityTypeBuilder<TitleEncumbrance> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
            entity.ToTable("title_encumbrances", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<TitleRegistration>().WithMany(t => t.Encumbrances).HasForeignKey(e => e.TitleRegistrationId);
    }

    public void Configure(EntityTypeBuilder<TitleTransfer> entity)
    {
            entity.ToTable("title_transfers", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.TransferNumber).HasMaxLength(64).IsRequired();
            entity.HasOne<TitleRegistration>().WithMany(t => t.TransferHistory).HasForeignKey(e => e.TitleRegistrationId);
    }

    public void Configure(EntityTypeBuilder<BeneficialOwnership> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
        entity.HasIndex(e => e.BeneficialOwnerId);
        entity.HasIndex(e => e.LegalOwnerId);
            entity.ToTable("beneficial_ownerships", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.OwnershipNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.OwnershipHash).HasMaxLength(128);
            entity.HasIndex(e => e.OwnershipNumber).IsUnique();
            entity.HasOne<CustodialTrust>().WithMany(t => t.BeneficialOwnerships).HasForeignKey(e => e.CustodialTrustId);
    }

    public void Configure(EntityTypeBuilder<VaultAttestation> entity)
    {
            entity.ToTable("vault_attestations", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.AttestationNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.AttestationHash).HasMaxLength(128);
            entity.Property(e => e.MerkleRoot).HasMaxLength(128);
            entity.HasIndex(e => e.AttestationNumber).IsUnique();
            entity.HasOne<CustodialTrust>().WithMany(t => t.VaultAttestations).HasForeignKey(e => e.CustodialTrustId);
    }

    public void Configure(EntityTypeBuilder<VaultAttestationLine> entity)
    {
            entity.ToTable("vault_attestation_lines", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<VaultAttestation>().WithMany(a => a.AssetLines).HasForeignKey(e => e.VaultAttestationId);
    }

    public void Configure(EntityTypeBuilder<RehypothecationControl> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
            entity.ToTable("rehypothecation_controls", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.ControlNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.ControlHash).HasMaxLength(128);
            entity.HasIndex(e => e.ControlNumber).IsUnique();
            entity.HasOne<CustodialTrust>().WithMany(t => t.RehypothecationControls).HasForeignKey(e => e.CustodialTrustId);
    }

    public void Configure(EntityTypeBuilder<RehypothecationEvent> entity)
    {
            entity.ToTable("rehypothecation_events", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<RehypothecationControl>().WithMany(c => c.Events).HasForeignKey(e => e.RehypothecationControlId);
    }

}

public sealed class AuditAuthoritySchemaConfiguration : IEntityTypeConfiguration<AuditAuthority>, IEntityTypeConfiguration<AuditEngagement>, IEntityTypeConfiguration<AuditTeamMember>, IEntityTypeConfiguration<AuditFinding>, IEntityTypeConfiguration<AuditEvidence>, IEntityTypeConfiguration<AuditReport>, IEntityTypeConfiguration<ForensicInvestigation>, IEntityTypeConfiguration<ForensicAccessRequest>, IEntityTypeConfiguration<GovernanceAudit>, IEntityTypeConfiguration<GovernanceControl>
{
    public void Configure(EntityTypeBuilder<AuditAuthority> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
            entity.ToTable("audit_authorities", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Name).HasMaxLength(256).IsRequired();
            entity.Property(e => e.Code).HasMaxLength(16).IsRequired();
            entity.HasIndex(e => e.Code).IsUnique();
    }

    public void Configure(EntityTypeBuilder<AuditEngagement> entity)
    {
        entity.HasIndex(e => e.AuditType);
        entity.HasIndex(e => e.AuditeeId);
            entity.ToTable("audit_engagements", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.EngagementNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.EngagementHash).HasMaxLength(128);
            entity.HasIndex(e => e.EngagementNumber).IsUnique();
            entity.HasOne<AuditAuthority>().WithMany(a => a.Engagements).HasForeignKey(e => e.AuditAuthorityId);
    }

    public void Configure(EntityTypeBuilder<AuditTeamMember> entity)
    {
            entity.ToTable("audit_team_members", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<AuditEngagement>().WithMany(e => e.TeamMembers).HasForeignKey(e => e.EngagementId);
    }

    public void Configure(EntityTypeBuilder<AuditFinding> entity)
    {
            entity.ToTable("audit_findings", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.FindingNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.FindingHash).HasMaxLength(128);
            entity.HasOne<AuditEngagement>().WithMany(e => e.Findings).HasForeignKey(e => e.EngagementId);
    }

    public void Configure(EntityTypeBuilder<AuditEvidence> entity)
    {
            entity.ToTable("audit_evidences", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.EvidenceNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.EvidenceHash).HasMaxLength(128);
            entity.HasOne<AuditEngagement>().WithMany(e => e.Evidence).HasForeignKey(e => e.EngagementId);
    }

    public void Configure(EntityTypeBuilder<AuditReport> entity)
    {
        entity.HasIndex(e => e.IsPublished);
        entity.HasIndex(e => e.PublishedAtUtc);
            entity.ToTable("audit_reports", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.ReportNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.ReportHash).HasMaxLength(128);
            entity.HasIndex(e => e.ReportNumber).IsUnique();
            entity.HasOne<AuditAuthority>().WithMany(a => a.Reports).HasForeignKey(e => e.AuditAuthorityId);
    }

    public void Configure(EntityTypeBuilder<ForensicInvestigation> entity)
    {
        entity.HasIndex(e => e.IsCompleted);
        entity.HasIndex(e => e.SubjectId);
            entity.ToTable("forensic_investigations", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.InvestigationNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.InvestigationHash).HasMaxLength(128);
            entity.HasIndex(e => e.InvestigationNumber).IsUnique();
            entity.HasOne<AuditAuthority>().WithMany(a => a.ForensicInvestigations).HasForeignKey(e => e.AuditAuthorityId);
    }

    public void Configure(EntityTypeBuilder<ForensicAccessRequest> entity)
    {
            entity.ToTable("forensic_access_requests", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.RequestNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.RequestHash).HasMaxLength(128);
            entity.HasOne<ForensicInvestigation>().WithMany(i => i.AccessRequests).HasForeignKey(e => e.InvestigationId);
    }

    public void Configure(EntityTypeBuilder<GovernanceAudit> entity)
    {
            entity.ToTable("governance_audits", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.AuditNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.AuditHash).HasMaxLength(128);
            entity.HasIndex(e => e.AuditNumber).IsUnique();
            entity.HasOne<AuditAuthority>().WithMany(a => a.GovernanceAudits).HasForeignKey(e => e.AuditAuthorityId);
    }

    public void Configure(EntityTypeBuilder<GovernanceControl> entity)
    {
            entity.ToTable("governance_controls", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<GovernanceAudit>().WithMany(a => a.ControlsAssessed).HasForeignKey(e => e.GovernanceAuditId);
    }

}

public sealed class StandardsAuthoritySchemaConfiguration : IEntityTypeConfiguration<StandardsAuthority>, IEntityTypeConfiguration<Standard>, IEntityTypeConfiguration<StandardRequirement>, IEntityTypeConfiguration<Certification>, IEntityTypeConfiguration<CertificationCondition>, IEntityTypeConfiguration<CertificationAudit>, IEntityTypeConfiguration<AuditorAccreditation>, IEntityTypeConfiguration<AccreditationReview>, IEntityTypeConfiguration<ConformityAssessment>, IEntityTypeConfiguration<RequirementAssessment>
{
    public void Configure(EntityTypeBuilder<StandardsAuthority> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
            entity.ToTable("standards_authorities", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Name).HasMaxLength(256).IsRequired();
            entity.Property(e => e.Code).HasMaxLength(16).IsRequired();
            entity.HasIndex(e => e.Code).IsUnique();
    }

    public void Configure(EntityTypeBuilder<Standard> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
            entity.ToTable("standards", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.StandardCode).HasMaxLength(64).IsRequired();
            entity.Property(e => e.StandardHash).HasMaxLength(128);
            entity.HasIndex(e => e.StandardCode).IsUnique();
            entity.HasOne<StandardsAuthority>().WithMany(a => a.Standards).HasForeignKey(e => e.StandardsAuthorityId);
    }

    public void Configure(EntityTypeBuilder<StandardRequirement> entity)
    {
            entity.ToTable("standard_requirements", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<Standard>().WithMany(s => s.Requirements).HasForeignKey(e => e.StandardId);
    }

    public void Configure(EntityTypeBuilder<Certification> entity)
    {
        entity.HasIndex(e => e.Status);
        entity.HasIndex(e => e.CertifiedEntityId);
        entity.HasIndex(e => e.ExpiryDateUtc);
            entity.ToTable("certifications", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.CertificationNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.CertificationHash).HasMaxLength(128);
            entity.HasIndex(e => e.CertificationNumber).IsUnique();
            entity.HasOne<StandardsAuthority>().WithMany(a => a.Certifications).HasForeignKey(e => e.StandardsAuthorityId);
    }

    public void Configure(EntityTypeBuilder<CertificationCondition> entity)
    {
            entity.ToTable("certification_conditions", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<Certification>().WithMany(c => c.Conditions).HasForeignKey(e => e.CertificationId);
    }

    public void Configure(EntityTypeBuilder<CertificationAudit> entity)
    {
            entity.ToTable("certification_audits", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<Certification>().WithMany(c => c.Audits).HasForeignKey(e => e.CertificationId);
    }

    public void Configure(EntityTypeBuilder<AuditorAccreditation> entity)
    {
            entity.ToTable("auditor_accreditations", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.AccreditationNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.AccreditationHash).HasMaxLength(128);
            entity.HasIndex(e => e.AccreditationNumber).IsUnique();
            entity.HasOne<StandardsAuthority>().WithMany(a => a.Accreditations).HasForeignKey(e => e.StandardsAuthorityId);
    }

    public void Configure(EntityTypeBuilder<AccreditationReview> entity)
    {
            entity.ToTable("accreditation_reviews", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<AuditorAccreditation>().WithMany(a => a.Reviews).HasForeignKey(e => e.AccreditationId);
    }

    public void Configure(EntityTypeBuilder<ConformityAssessment> entity)
    {
        entity.HasIndex(e => e.IsConformant);
        entity.HasIndex(e => e.AssessedEntityId);
            entity.ToTable("conformity_assessments", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.AssessmentNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.AssessmentHash).HasMaxLength(128);
            entity.HasIndex(e => e.AssessmentNumber).IsUnique();
            entity.HasOne<StandardsAuthority>().WithMany(a => a.Assessments).HasForeignKey(e => e.StandardsAuthorityId);
    }

    public void Configure(EntityTypeBuilder<RequirementAssessment> entity)
    {
            entity.ToTable("requirement_assessments", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<ConformityAssessment>().WithMany(a => a.RequirementAssessments).HasForeignKey(e => e.ConformityAssessmentId);
    }

}

public sealed class ArbitrationCourtSchemaConfiguration : IEntityTypeConfiguration<ArbitrationCourt>, IEntityTypeConfiguration<Arbitrator>, IEntityTypeConfiguration<Dispute>, IEntityTypeConfiguration<DisputeDocument>, IEntityTypeConfiguration<DisputeHearing>, IEntityTypeConfiguration<DisputeSubmission>, IEntityTypeConfiguration<ArbitrationRuling>, IEntityTypeConfiguration<RulingOrder>, IEntityTypeConfiguration<EnforcementAction>
{
    public void Configure(EntityTypeBuilder<ArbitrationCourt> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
            entity.ToTable("arbitration_courts", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Name).HasMaxLength(256).IsRequired();
            entity.Property(e => e.Code).HasMaxLength(16).IsRequired();
            entity.HasIndex(e => e.Code).IsUnique();
    }

    public void Configure(EntityTypeBuilder<Arbitrator> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
            entity.ToTable("arbitrators", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.ArbitratorNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.ArbitratorHash).HasMaxLength(128);
            entity.HasIndex(e => e.ArbitratorNumber).IsUnique();
            entity.HasOne<ArbitrationCourt>().WithMany(c => c.Arbitrators).HasForeignKey(e => e.ArbitrationCourtId);
    }

    public void Configure(EntityTypeBuilder<Dispute> entity)
    {
        entity.HasIndex(e => e.Status);
        entity.HasIndex(e => e.Type);
        entity.HasIndex(e => e.ClaimantId);
        entity.HasIndex(e => e.RespondentId);
        entity.HasIndex(e => e.FiledAtUtc);
            entity.ToTable("disputes", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.CaseNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.DisputeHash).HasMaxLength(128);
            entity.HasIndex(e => e.CaseNumber).IsUnique();
            entity.HasOne<ArbitrationCourt>().WithMany(c => c.Disputes).HasForeignKey(e => e.ArbitrationCourtId);
    }

    public void Configure(EntityTypeBuilder<DisputeDocument> entity)
    {
            entity.ToTable("dispute_documents", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<Dispute>().WithMany(d => d.Documents).HasForeignKey(e => e.DisputeId);
    }

    public void Configure(EntityTypeBuilder<DisputeHearing> entity)
    {
            entity.ToTable("dispute_hearings", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<Dispute>().WithMany(d => d.Hearings).HasForeignKey(e => e.DisputeId);
    }

    public void Configure(EntityTypeBuilder<DisputeSubmission> entity)
    {
            entity.ToTable("dispute_submissions", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<Dispute>().WithMany(d => d.Submissions).HasForeignKey(e => e.DisputeId);
    }

    public void Configure(EntityTypeBuilder<ArbitrationRuling> entity)
    {
        entity.HasIndex(e => e.DisputeId);
        entity.HasIndex(e => e.IssuedAtUtc);
            entity.ToTable("arbitration_rulings", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.RulingNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.RulingHash).HasMaxLength(128);
            entity.HasIndex(e => e.RulingNumber).IsUnique();
            entity.HasOne<ArbitrationCourt>().WithMany(c => c.Rulings).HasForeignKey(e => e.ArbitrationCourtId);
    }

    public void Configure(EntityTypeBuilder<RulingOrder> entity)
    {
            entity.ToTable("ruling_orders", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<ArbitrationRuling>().WithMany(r => r.Orders).HasForeignKey(e => e.RulingId);
    }

    public void Configure(EntityTypeBuilder<EnforcementAction> entity)
    {
        entity.HasIndex(e => e.IsExecuted);
        entity.HasIndex(e => e.TargetEntityId);
            entity.ToTable("enforcement_actions", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.ActionNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.ActionHash).HasMaxLength(128);
            entity.HasIndex(e => e.ActionNumber).IsUnique();
            entity.HasOne<ArbitrationRuling>().WithMany(r => r.EnforcementActions).HasForeignKey(e => e.RulingId);
    }

}

public sealed class SystemicInsuranceFundSchemaConfiguration : IEntityTypeConfiguration<SystemicInsuranceFund>, IEntityTypeConfiguration<InsuranceCoverage>, IEntityTypeConfiguration<CoverageCondition>, IEntityTypeConfiguration<InsuranceContribution>, IEntityTypeConfiguration<InsuranceClaim>, IEntityTypeConfiguration<ClaimDocument>, IEntityTypeConfiguration<ClaimPayment>, IEntityTypeConfiguration<DefaultWaterfall>, IEntityTypeConfiguration<WaterfallTierConfig>, IEntityTypeConfiguration<WaterfallExecution>, IEntityTypeConfiguration<WaterfallTierExecution>, IEntityTypeConfiguration<PayoutAutomationRule>
{
    public void Configure(EntityTypeBuilder<SystemicInsuranceFund> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
            entity.ToTable("systemic_insurance_funds", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Name).HasMaxLength(256).IsRequired();
            entity.Property(e => e.Code).HasMaxLength(16).IsRequired();
            entity.HasIndex(e => e.Code).IsUnique();
    }

    public void Configure(EntityTypeBuilder<InsuranceCoverage> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
            entity.ToTable("insurance_coverages", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.CoverageCode).HasMaxLength(64).IsRequired();
            entity.Property(e => e.CoverageHash).HasMaxLength(128);
            entity.HasIndex(e => e.CoverageCode).IsUnique();
            entity.HasOne<SystemicInsuranceFund>().WithMany(f => f.Coverages).HasForeignKey(e => e.InsuranceFundId);
    }

    public void Configure(EntityTypeBuilder<CoverageCondition> entity)
    {
            entity.ToTable("coverage_conditions", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<InsuranceCoverage>().WithMany(c => c.Conditions).HasForeignKey(e => e.CoverageId);
    }

    public void Configure(EntityTypeBuilder<InsuranceContribution> entity)
    {
            entity.ToTable("insurance_contributions", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.ContributionNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.ContributionHash).HasMaxLength(128);
            entity.HasIndex(e => e.ContributionNumber).IsUnique();
            entity.HasOne<SystemicInsuranceFund>().WithMany(f => f.Contributions).HasForeignKey(e => e.InsuranceFundId);
    }

    public void Configure(EntityTypeBuilder<InsuranceClaim> entity)
    {
        entity.HasIndex(e => e.ClaimStatus);
        entity.HasIndex(e => e.ClaimantId);
        entity.HasIndex(e => e.FiledAtUtc);
            entity.ToTable("insurance_claims", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.ClaimNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.ClaimHash).HasMaxLength(128);
            entity.HasIndex(e => e.ClaimNumber).IsUnique();
            entity.HasOne<SystemicInsuranceFund>().WithMany(f => f.Claims).HasForeignKey(e => e.InsuranceFundId);
    }

    public void Configure(EntityTypeBuilder<ClaimDocument> entity)
    {
            entity.ToTable("claim_documents", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<InsuranceClaim>().WithMany(c => c.Documents).HasForeignKey(e => e.ClaimId);
    }

    public void Configure(EntityTypeBuilder<ClaimPayment> entity)
    {
            entity.ToTable("claim_payments", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<InsuranceClaim>().WithMany(c => c.Payments).HasForeignKey(e => e.ClaimId);
    }

    public void Configure(EntityTypeBuilder<DefaultWaterfall> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
            entity.ToTable("default_waterfalls", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.WaterfallCode).HasMaxLength(64).IsRequired();
            entity.Property(e => e.WaterfallHash).HasMaxLength(128);
            entity.HasIndex(e => e.WaterfallCode).IsUnique();
            entity.HasOne<SystemicInsuranceFund>().WithMany(f => f.Waterfalls).HasForeignKey(e => e.InsuranceFundId);
    }

    public void Configure(EntityTypeBuilder<WaterfallTierConfig> entity)
    {
            entity.ToTable("waterfall_tier_configs", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<DefaultWaterfall>().WithMany(w => w.Tiers).HasForeignKey(e => e.WaterfallId);
    }

    public void Configure(EntityTypeBuilder<WaterfallExecution> entity)
    {
        entity.HasIndex(e => e.TriggerEvent);
        entity.HasIndex(e => e.TriggerEntityId);
            entity.ToTable("waterfall_executions", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.ExecutionNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.ExecutionHash).HasMaxLength(128);
            entity.HasIndex(e => e.ExecutionNumber).IsUnique();
    }

    public void Configure(EntityTypeBuilder<WaterfallTierExecution> entity)
    {
            entity.ToTable("waterfall_tier_executions", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<WaterfallExecution>().WithMany(e => e.TierExecutions).HasForeignKey(e => e.WaterfallExecutionId);
    }

    public void Configure(EntityTypeBuilder<PayoutAutomationRule> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
            entity.ToTable("payout_automation_rules", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.RuleCode).HasMaxLength(64).IsRequired();
            entity.Property(e => e.RuleHash).HasMaxLength(128);
            entity.HasIndex(e => e.RuleCode).IsUnique();
    }

}

public sealed class PeoplesBankNetworkSchemaConfiguration : IEntityTypeConfiguration<PeoplesBankNetwork>, IEntityTypeConfiguration<NetworkMember>, IEntityTypeConfiguration<MemberContact>, IEntityTypeConfiguration<MemberAccount>, IEntityTypeConfiguration<NetworkService>, IEntityTypeConfiguration<NetworkSettlement>, IEntityTypeConfiguration<SettlementPosition>, IEntityTypeConfiguration<SettlementInstruction>, IEntityTypeConfiguration<NetworkAgreement>, IEntityTypeConfiguration<AgreementSignature>, IEntityTypeConfiguration<CorrespondentRelationship>, IEntityTypeConfiguration<ServiceSubscription>
{
    public void Configure(EntityTypeBuilder<PeoplesBankNetwork> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
            entity.ToTable("peoples_bank_networks", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Name).HasMaxLength(256).IsRequired();
            entity.Property(e => e.Code).HasMaxLength(16).IsRequired();
            entity.HasIndex(e => e.Code).IsUnique();
    }

    public void Configure(EntityTypeBuilder<NetworkMember> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
        entity.HasIndex(e => e.MemberType);
        entity.HasIndex(e => e.JoinedAtUtc);
            entity.ToTable("network_members", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.MemberCode).HasMaxLength(64).IsRequired();
            entity.Property(e => e.MemberHash).HasMaxLength(128);
            entity.HasIndex(e => e.MemberCode).IsUnique();
            entity.HasOne<PeoplesBankNetwork>().WithMany(n => n.Members).HasForeignKey(e => e.NetworkId);
    }

    public void Configure(EntityTypeBuilder<MemberContact> entity)
    {
            entity.ToTable("member_contacts", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<NetworkMember>().WithMany(m => m.Contacts).HasForeignKey(e => e.MemberId);
    }

    public void Configure(EntityTypeBuilder<MemberAccount> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
            entity.ToTable("member_accounts", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<NetworkMember>().WithMany(m => m.Accounts).HasForeignKey(e => e.MemberId);
    }

    public void Configure(EntityTypeBuilder<NetworkService> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
            entity.ToTable("network_services", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.ServiceCode).HasMaxLength(64).IsRequired();
            entity.Property(e => e.ServiceHash).HasMaxLength(128);
            entity.HasIndex(e => e.ServiceCode).IsUnique();
            entity.HasOne<PeoplesBankNetwork>().WithMany(n => n.Services).HasForeignKey(e => e.NetworkId);
    }

    public void Configure(EntityTypeBuilder<NetworkSettlement> entity)
    {
        entity.HasIndex(e => e.SettlementStatus);
        entity.HasIndex(e => e.SettlementDateUtc);
            entity.ToTable("network_settlements", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.SettlementNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.SettlementHash).HasMaxLength(128);
            entity.HasIndex(e => e.SettlementNumber).IsUnique();
            entity.HasOne<PeoplesBankNetwork>().WithMany(n => n.Settlements).HasForeignKey(e => e.NetworkId);
    }

    public void Configure(EntityTypeBuilder<SettlementPosition> entity)
    {
            entity.ToTable("settlement_positions", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<NetworkSettlement>().WithMany(s => s.Positions).HasForeignKey(e => e.SettlementId);
    }

    public void Configure(EntityTypeBuilder<SettlementInstruction> entity)
    {
            entity.ToTable("settlement_instructions", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<NetworkSettlement>().WithMany(s => s.Instructions).HasForeignKey(e => e.SettlementId);
    }

    public void Configure(EntityTypeBuilder<NetworkAgreement> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
            entity.ToTable("network_agreements", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.AgreementNumber).HasMaxLength(64).IsRequired();
            entity.Property(e => e.AgreementHash).HasMaxLength(128);
            entity.HasIndex(e => e.AgreementNumber).IsUnique();
            entity.HasOne<PeoplesBankNetwork>().WithMany(n => n.Agreements).HasForeignKey(e => e.NetworkId);
    }

    public void Configure(EntityTypeBuilder<AgreementSignature> entity)
    {
            entity.ToTable("agreement_signatures", "sovereign");
            entity.HasKey(e => e.Id);
            entity.HasOne<NetworkAgreement>().WithMany(a => a.Signatures).HasForeignKey(e => e.AgreementId);
    }

    public void Configure(EntityTypeBuilder<CorrespondentRelationship> entity)
    {
        entity.HasQueryFilter(e => e.IsActive);
            entity.ToTable("correspondent_relationships", "sovereign");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.RelationshipCode).HasMaxLength(64).IsRequired();
            entity.Property(e => e.RelationshipHash).HasMaxLength(128);
            entity.HasIndex(e => e.RelationshipCode).IsUnique();
    }

    // Convention-mapped navigation target (MemberBank.ServiceSubscriptions);
    // not in the original DbSet list but still persisted by EF — pin it into
    // the sovereign schema so it does not fall back to dbo.
    public void Configure(EntityTypeBuilder<ServiceSubscription> entity)
    {
        entity.ToTable("service_subscriptions", "sovereign");
        entity.HasKey(e => e.Id);
        entity.HasOne<MemberBank>().WithMany(m => m.ServiceSubscriptions).HasForeignKey(e => e.MemberBankId);
    }

}
