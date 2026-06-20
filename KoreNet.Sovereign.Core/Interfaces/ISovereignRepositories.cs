using KoreNet.Sovereign.Core.Domain;
using KoreNet.Sovereign.Core.Enums;

namespace KoreNet.Sovereign.Core.Interfaces;

/// <summary>
/// Base repository interface for sovereign entities.
/// </summary>
public interface ISovereignRepository<T> where T : class
{
    Task<T?> GetByIdAsync(Guid id, CancellationToken ct = default);
    Task<IEnumerable<T>> GetAllAsync(CancellationToken ct = default);
    Task<IEnumerable<T>> GetPagedAsync(int page, int pageSize, CancellationToken ct = default);
    Task<T> AddAsync(T entity, CancellationToken ct = default);
    Task<T> UpdateAsync(T entity, CancellationToken ct = default);
    Task DeleteAsync(Guid id, CancellationToken ct = default);
    Task<int> CountAsync(CancellationToken ct = default);
}

/// <summary>
/// Repository for Sovereign DAO entities.
/// </summary>
public interface ISovereignDaoRepository : ISovereignRepository<SovereignDAO>
{
    Task<SovereignDAO?> GetByNameAsync(string name, CancellationToken ct = default);
    Task<IEnumerable<Chamber>> GetChambersAsync(Guid daoId, CancellationToken ct = default);
    Task<Chamber?> GetChamberByIdAsync(Guid chamberId, CancellationToken ct = default);
    Task<Chamber> AddChamberAsync(Chamber chamber, CancellationToken ct = default);
    Task<Chamber> UpdateChamberAsync(Chamber chamber, CancellationToken ct = default);
    
    Task<IEnumerable<ChamberMember>> GetChamberMembersAsync(Guid chamberId, CancellationToken ct = default);
    Task<ChamberMember?> GetChamberMemberByIdAsync(Guid memberId, CancellationToken ct = default);
    Task<ChamberMember> AddChamberMemberAsync(ChamberMember member, CancellationToken ct = default);
    Task<ChamberMember> UpdateChamberMemberAsync(ChamberMember member, CancellationToken ct = default);
    
    Task<IEnumerable<GovernanceProposal>> GetProposalsAsync(Guid daoId, CancellationToken ct = default);
    Task<IEnumerable<GovernanceProposal>> GetProposalsByStatusAsync(Guid daoId, ProposalStatus status, CancellationToken ct = default);
    Task<GovernanceProposal?> GetProposalByIdAsync(Guid proposalId, CancellationToken ct = default);
    Task<GovernanceProposal> AddProposalAsync(GovernanceProposal proposal, CancellationToken ct = default);
    Task<GovernanceProposal> UpdateProposalAsync(GovernanceProposal proposal, CancellationToken ct = default);
    
    Task<IEnumerable<ChamberVote>> GetVotesForProposalAsync(Guid proposalId, CancellationToken ct = default);
    Task<ChamberVote> AddVoteAsync(ChamberVote vote, CancellationToken ct = default);
    
    Task<IEnumerable<ConstitutionalEvent>> GetConstitutionalEventsAsync(Guid daoId, CancellationToken ct = default);
    Task<ConstitutionalEvent> AddConstitutionalEventAsync(ConstitutionalEvent evt, CancellationToken ct = default);
    
    Task<IEnumerable<EmergencyFramework>> GetEmergencyFrameworksAsync(Guid daoId, CancellationToken ct = default);
    Task<EmergencyFramework?> GetEmergencyFrameworkByIdAsync(Guid frameworkId, CancellationToken ct = default);
    Task<EmergencyFramework> AddEmergencyFrameworkAsync(EmergencyFramework framework, CancellationToken ct = default);
    Task<EmergencyFramework> UpdateEmergencyFrameworkAsync(EmergencyFramework framework, CancellationToken ct = default);
    
    Task<IEnumerable<OversightAppointment>> GetOversightAppointmentsAsync(Guid daoId, CancellationToken ct = default);
    Task<OversightAppointment> AddOversightAppointmentAsync(OversightAppointment appointment, CancellationToken ct = default);
    Task<OversightAppointment> UpdateOversightAppointmentAsync(OversightAppointment appointment, CancellationToken ct = default);
}

/// <summary>
/// Repository for Central Bank entities.
/// </summary>
public interface ICentralBankRepository : ISovereignRepository<CentralBank>
{
    Task<CentralBank?> GetByCodeAsync(string code, CancellationToken ct = default);
    
    Task<IEnumerable<License>> GetLicensesAsync(Guid centralBankId, CancellationToken ct = default);
    Task<IEnumerable<License>> GetLicensesByStatusAsync(Guid centralBankId, LicenseStatus status, CancellationToken ct = default);
    Task<IEnumerable<License>> GetLicensesByTypeAsync(Guid centralBankId, LicenseType type, CancellationToken ct = default);
    Task<License?> GetLicenseByIdAsync(Guid licenseId, CancellationToken ct = default);
    Task<License?> GetLicenseByNumberAsync(string licenseNumber, CancellationToken ct = default);
    Task<License> AddLicenseAsync(License license, CancellationToken ct = default);
    Task<License> UpdateLicenseAsync(License license, CancellationToken ct = default);
    
    Task<IEnumerable<SupervisoryAction>> GetSupervisoryActionsAsync(Guid centralBankId, CancellationToken ct = default);
    Task<IEnumerable<SupervisoryAction>> GetSupervisoryActionsForEntityAsync(string entityId, CancellationToken ct = default);
    Task<SupervisoryAction?> GetSupervisoryActionByIdAsync(Guid actionId, CancellationToken ct = default);
    Task<SupervisoryAction> AddSupervisoryActionAsync(SupervisoryAction action, CancellationToken ct = default);
    Task<SupervisoryAction> UpdateSupervisoryActionAsync(SupervisoryAction action, CancellationToken ct = default);
    
    Task<IEnumerable<ResolutionAction>> GetResolutionActionsAsync(Guid centralBankId, CancellationToken ct = default);
    Task<ResolutionAction?> GetResolutionActionByIdAsync(Guid actionId, CancellationToken ct = default);
    Task<ResolutionAction> AddResolutionActionAsync(ResolutionAction action, CancellationToken ct = default);
    Task<ResolutionAction> UpdateResolutionActionAsync(ResolutionAction action, CancellationToken ct = default);
    
    Task<IEnumerable<MonetaryPolicyDecision>> GetPolicyDecisionsAsync(Guid centralBankId, CancellationToken ct = default);
    Task<MonetaryPolicyDecision> AddPolicyDecisionAsync(MonetaryPolicyDecision decision, CancellationToken ct = default);
    
    Task<IEnumerable<LenderOfLastResortFacility>> GetLolrFacilitiesAsync(Guid centralBankId, CancellationToken ct = default);
    Task<LenderOfLastResortFacility?> GetLolrFacilityByIdAsync(Guid facilityId, CancellationToken ct = default);
    Task<LenderOfLastResortFacility> AddLolrFacilityAsync(LenderOfLastResortFacility facility, CancellationToken ct = default);
    Task<LenderOfLastResortFacility> UpdateLolrFacilityAsync(LenderOfLastResortFacility facility, CancellationToken ct = default);
    
    Task<IEnumerable<CapitalRule>> GetCapitalRulesAsync(Guid centralBankId, CancellationToken ct = default);
    Task<CapitalRule> AddCapitalRuleAsync(CapitalRule rule, CancellationToken ct = default);
}

/// <summary>
/// Repository for Sovereign Treasury entities.
/// </summary>
public interface ISovereignTreasuryRepository : ISovereignRepository<SovereignTreasury>
{
    Task<SovereignTreasury?> GetByCodeAsync(string code, CancellationToken ct = default);
    
    Task<IEnumerable<Budget>> GetBudgetsAsync(Guid treasuryId, CancellationToken ct = default);
    Task<IEnumerable<Budget>> GetBudgetsByCategoryAsync(Guid treasuryId, BudgetCategory category, CancellationToken ct = default);
    Task<Budget?> GetBudgetByIdAsync(Guid budgetId, CancellationToken ct = default);
    Task<Budget> AddBudgetAsync(Budget budget, CancellationToken ct = default);
    Task<Budget> UpdateBudgetAsync(Budget budget, CancellationToken ct = default);
    
    Task<IEnumerable<SovereignGuarantee>> GetGuaranteesAsync(Guid treasuryId, CancellationToken ct = default);
    Task<IEnumerable<SovereignGuarantee>> GetActiveGuaranteesAsync(Guid treasuryId, CancellationToken ct = default);
    Task<SovereignGuarantee?> GetGuaranteeByIdAsync(Guid guaranteeId, CancellationToken ct = default);
    Task<SovereignGuarantee> AddGuaranteeAsync(SovereignGuarantee guarantee, CancellationToken ct = default);
    Task<SovereignGuarantee> UpdateGuaranteeAsync(SovereignGuarantee guarantee, CancellationToken ct = default);
    
    Task<IEnumerable<ReserveAllocation>> GetReserveAllocationsAsync(Guid treasuryId, CancellationToken ct = default);
    Task<ReserveAllocation?> GetReserveAllocationByIdAsync(Guid allocationId, CancellationToken ct = default);
    Task<ReserveAllocation> AddReserveAllocationAsync(ReserveAllocation allocation, CancellationToken ct = default);
    Task<ReserveAllocation> UpdateReserveAllocationAsync(ReserveAllocation allocation, CancellationToken ct = default);
    
    Task<IEnumerable<TreasuryTransaction>> GetTransactionsAsync(Guid treasuryId, DateTime fromUtc, DateTime toUtc, CancellationToken ct = default);
    Task<TreasuryTransaction> AddTransactionAsync(TreasuryTransaction transaction, CancellationToken ct = default);
}

/// <summary>
/// Repository for Commonwealth Reserve entities.
/// </summary>
public interface ICommonwealthReserveRepository : ISovereignRepository<CommonwealthReserve>
{
    Task<CommonwealthReserve?> GetByCodeAsync(string code, CancellationToken ct = default);
    
    Task<IEnumerable<ReserveAsset>> GetAssetsAsync(Guid reserveId, CancellationToken ct = default);
    Task<IEnumerable<ReserveAsset>> GetAssetsByTypeAsync(Guid reserveId, ReserveAssetType type, CancellationToken ct = default);
    Task<ReserveAsset?> GetAssetByIdAsync(Guid assetId, CancellationToken ct = default);
    Task<ReserveAsset> AddAssetAsync(ReserveAsset asset, CancellationToken ct = default);
    Task<ReserveAsset> UpdateAssetAsync(ReserveAsset asset, CancellationToken ct = default);
    
    Task<IEnumerable<ProofOfReserves>> GetProofOfReservesHistoryAsync(Guid reserveId, CancellationToken ct = default);
    Task<ProofOfReserves?> GetProofOfReservesByIdAsync(Guid proofId, CancellationToken ct = default);
    Task<ProofOfReserves> AddProofOfReservesAsync(ProofOfReserves proof, CancellationToken ct = default);
    Task<ProofOfReserves> UpdateProofOfReservesAsync(ProofOfReserves proof, CancellationToken ct = default);
    
    Task<IEnumerable<LiquidityBackstopDrawdown>> GetBackstopDrawdownsAsync(Guid reserveId, CancellationToken ct = default);
    Task<LiquidityBackstopDrawdown?> GetBackstopDrawdownByIdAsync(Guid drawdownId, CancellationToken ct = default);
    Task<LiquidityBackstopDrawdown> AddBackstopDrawdownAsync(LiquidityBackstopDrawdown drawdown, CancellationToken ct = default);
    Task<LiquidityBackstopDrawdown> UpdateBackstopDrawdownAsync(LiquidityBackstopDrawdown drawdown, CancellationToken ct = default);
    
    Task<IEnumerable<ReserveRebalancing>> GetRebalancingsAsync(Guid reserveId, CancellationToken ct = default);
    Task<ReserveRebalancing> AddRebalancingAsync(ReserveRebalancing rebalancing, CancellationToken ct = default);
    Task<ReserveRebalancing> UpdateRebalancingAsync(ReserveRebalancing rebalancing, CancellationToken ct = default);
}

/// <summary>
/// Repository for Custodial Trust entities.
/// </summary>
public interface ICustodialTrustRepository : ISovereignRepository<CustodialTrust>
{
    Task<CustodialTrust?> GetByCodeAsync(string code, CancellationToken ct = default);
    
    Task<IEnumerable<TitleRegistration>> GetTitleRegistrationsAsync(Guid trustId, CancellationToken ct = default);
    Task<IEnumerable<TitleRegistration>> GetTitlesByOwnerAsync(string ownerId, CancellationToken ct = default);
    Task<TitleRegistration?> GetTitleByIdAsync(Guid titleId, CancellationToken ct = default);
    Task<TitleRegistration?> GetTitleByNumberAsync(string titleNumber, CancellationToken ct = default);
    Task<TitleRegistration> AddTitleAsync(TitleRegistration title, CancellationToken ct = default);
    Task<TitleRegistration> UpdateTitleAsync(TitleRegistration title, CancellationToken ct = default);
    
    Task<IEnumerable<BeneficialOwnership>> GetBeneficialOwnershipsAsync(Guid trustId, CancellationToken ct = default);
    Task<IEnumerable<BeneficialOwnership>> GetBeneficialOwnershipsForAssetAsync(string assetId, CancellationToken ct = default);
    Task<BeneficialOwnership?> GetBeneficialOwnershipByIdAsync(Guid ownershipId, CancellationToken ct = default);
    Task<BeneficialOwnership> AddBeneficialOwnershipAsync(BeneficialOwnership ownership, CancellationToken ct = default);
    Task<BeneficialOwnership> UpdateBeneficialOwnershipAsync(BeneficialOwnership ownership, CancellationToken ct = default);
    
    Task<IEnumerable<VaultAttestation>> GetVaultAttestationsAsync(Guid trustId, CancellationToken ct = default);
    Task<VaultAttestation?> GetVaultAttestationByIdAsync(Guid attestationId, CancellationToken ct = default);
    Task<VaultAttestation> AddVaultAttestationAsync(VaultAttestation attestation, CancellationToken ct = default);
    Task<VaultAttestation> UpdateVaultAttestationAsync(VaultAttestation attestation, CancellationToken ct = default);
    
    Task<IEnumerable<RehypothecationControl>> GetRehypothecationControlsAsync(Guid trustId, CancellationToken ct = default);
    Task<RehypothecationControl?> GetRehypothecationControlByIdAsync(Guid controlId, CancellationToken ct = default);
    Task<RehypothecationControl?> GetRehypothecationControlForAssetAsync(string assetId, CancellationToken ct = default);
    Task<RehypothecationControl> AddRehypothecationControlAsync(RehypothecationControl control, CancellationToken ct = default);
    Task<RehypothecationControl> UpdateRehypothecationControlAsync(RehypothecationControl control, CancellationToken ct = default);
}

/// <summary>
/// Repository for Audit Authority entities.
/// </summary>
public interface IAuditAuthorityRepository : ISovereignRepository<AuditAuthority>
{
    Task<AuditAuthority?> GetByCodeAsync(string code, CancellationToken ct = default);
    
    Task<IEnumerable<AuditEngagement>> GetEngagementsAsync(Guid authorityId, CancellationToken ct = default);
    Task<IEnumerable<AuditEngagement>> GetEngagementsByTypeAsync(Guid authorityId, AuditType type, CancellationToken ct = default);
    Task<AuditEngagement?> GetEngagementByIdAsync(Guid engagementId, CancellationToken ct = default);
    Task<AuditEngagement> AddEngagementAsync(AuditEngagement engagement, CancellationToken ct = default);
    Task<AuditEngagement> UpdateEngagementAsync(AuditEngagement engagement, CancellationToken ct = default);
    
    Task<IEnumerable<AuditReport>> GetReportsAsync(Guid authorityId, CancellationToken ct = default);
    Task<IEnumerable<AuditReport>> GetPublicReportsAsync(Guid authorityId, CancellationToken ct = default);
    Task<AuditReport?> GetReportByIdAsync(Guid reportId, CancellationToken ct = default);
    Task<AuditReport> AddReportAsync(AuditReport report, CancellationToken ct = default);
    Task<AuditReport> UpdateReportAsync(AuditReport report, CancellationToken ct = default);
    
    Task<IEnumerable<ForensicInvestigation>> GetForensicInvestigationsAsync(Guid authorityId, CancellationToken ct = default);
    Task<ForensicInvestigation?> GetForensicInvestigationByIdAsync(Guid investigationId, CancellationToken ct = default);
    Task<ForensicInvestigation> AddForensicInvestigationAsync(ForensicInvestigation investigation, CancellationToken ct = default);
    Task<ForensicInvestigation> UpdateForensicInvestigationAsync(ForensicInvestigation investigation, CancellationToken ct = default);
    
    Task<IEnumerable<GovernanceAudit>> GetGovernanceAuditsAsync(Guid authorityId, CancellationToken ct = default);
    Task<GovernanceAudit?> GetGovernanceAuditByIdAsync(Guid auditId, CancellationToken ct = default);
    Task<GovernanceAudit> AddGovernanceAuditAsync(GovernanceAudit audit, CancellationToken ct = default);
    Task<GovernanceAudit> UpdateGovernanceAuditAsync(GovernanceAudit audit, CancellationToken ct = default);
}

/// <summary>
/// Repository for Standards Authority entities.
/// </summary>
public interface IStandardsAuthorityRepository : ISovereignRepository<StandardsAuthority>
{
    Task<StandardsAuthority?> GetByCodeAsync(string code, CancellationToken ct = default);
    
    Task<IEnumerable<Standard>> GetStandardsAsync(Guid authorityId, CancellationToken ct = default);
    Task<IEnumerable<Standard>> GetStandardsByTypeAsync(Guid authorityId, StandardType type, CancellationToken ct = default);
    Task<IEnumerable<Standard>> GetActiveStandardsAsync(Guid authorityId, CancellationToken ct = default);
    Task<Standard?> GetStandardByIdAsync(Guid standardId, CancellationToken ct = default);
    Task<Standard?> GetStandardByCodeAsync(string standardCode, CancellationToken ct = default);
    Task<Standard> AddStandardAsync(Standard standard, CancellationToken ct = default);
    Task<Standard> UpdateStandardAsync(Standard standard, CancellationToken ct = default);
    
    Task<IEnumerable<Certification>> GetCertificationsAsync(Guid authorityId, CancellationToken ct = default);
    Task<IEnumerable<Certification>> GetCertificationsByEntityAsync(string entityId, CancellationToken ct = default);
    Task<Certification?> GetCertificationByIdAsync(Guid certificationId, CancellationToken ct = default);
    Task<Certification> AddCertificationAsync(Certification certification, CancellationToken ct = default);
    Task<Certification> UpdateCertificationAsync(Certification certification, CancellationToken ct = default);
    
    Task<IEnumerable<AuditorAccreditation>> GetAccreditationsAsync(Guid authorityId, CancellationToken ct = default);
    Task<IEnumerable<AuditorAccreditation>> GetAccreditedAuditorsForStandardAsync(Guid standardId, CancellationToken ct = default);
    Task<AuditorAccreditation?> GetAccreditationByIdAsync(Guid accreditationId, CancellationToken ct = default);
    Task<AuditorAccreditation> AddAccreditationAsync(AuditorAccreditation accreditation, CancellationToken ct = default);
    Task<AuditorAccreditation> UpdateAccreditationAsync(AuditorAccreditation accreditation, CancellationToken ct = default);
    
    Task<IEnumerable<ConformityAssessment>> GetAssessmentsAsync(Guid authorityId, CancellationToken ct = default);
    Task<ConformityAssessment?> GetAssessmentByIdAsync(Guid assessmentId, CancellationToken ct = default);
    Task<ConformityAssessment> AddAssessmentAsync(ConformityAssessment assessment, CancellationToken ct = default);
    Task<ConformityAssessment> UpdateAssessmentAsync(ConformityAssessment assessment, CancellationToken ct = default);
}

/// <summary>
/// Repository for Arbitration Court entities.
/// </summary>
public interface IArbitrationCourtRepository : ISovereignRepository<ArbitrationCourt>
{
    Task<ArbitrationCourt?> GetByCodeAsync(string code, CancellationToken ct = default);
    
    Task<IEnumerable<Arbitrator>> GetArbitratorsAsync(Guid courtId, CancellationToken ct = default);
    Task<IEnumerable<Arbitrator>> GetActiveArbitratorsAsync(Guid courtId, CancellationToken ct = default);
    Task<Arbitrator?> GetArbitratorByIdAsync(Guid arbitratorId, CancellationToken ct = default);
    Task<Arbitrator> AddArbitratorAsync(Arbitrator arbitrator, CancellationToken ct = default);
    Task<Arbitrator> UpdateArbitratorAsync(Arbitrator arbitrator, CancellationToken ct = default);
    
    Task<IEnumerable<Dispute>> GetDisputesAsync(Guid courtId, CancellationToken ct = default);
    Task<IEnumerable<Dispute>> GetDisputesByStatusAsync(Guid courtId, DisputeStatus status, CancellationToken ct = default);
    Task<IEnumerable<Dispute>> GetDisputesByTypeAsync(Guid courtId, DisputeType type, CancellationToken ct = default);
    Task<Dispute?> GetDisputeByIdAsync(Guid disputeId, CancellationToken ct = default);
    Task<Dispute?> GetDisputeByCaseNumberAsync(string caseNumber, CancellationToken ct = default);
    Task<Dispute> AddDisputeAsync(Dispute dispute, CancellationToken ct = default);
    Task<Dispute> UpdateDisputeAsync(Dispute dispute, CancellationToken ct = default);
    
    Task<IEnumerable<ArbitrationRuling>> GetRulingsAsync(Guid courtId, CancellationToken ct = default);
    Task<ArbitrationRuling?> GetRulingByIdAsync(Guid rulingId, CancellationToken ct = default);
    Task<ArbitrationRuling> AddRulingAsync(ArbitrationRuling ruling, CancellationToken ct = default);
    Task<ArbitrationRuling> UpdateRulingAsync(ArbitrationRuling ruling, CancellationToken ct = default);
    
    Task<IEnumerable<EnforcementAction>> GetEnforcementActionsAsync(Guid rulingId, CancellationToken ct = default);
    Task<EnforcementAction> AddEnforcementActionAsync(EnforcementAction action, CancellationToken ct = default);
    Task<EnforcementAction> UpdateEnforcementActionAsync(EnforcementAction action, CancellationToken ct = default);
}

/// <summary>
/// Repository for Systemic Insurance Fund entities.
/// </summary>
public interface ISystemicInsuranceFundRepository : ISovereignRepository<SystemicInsuranceFund>
{
    Task<SystemicInsuranceFund?> GetByCodeAsync(string code, CancellationToken ct = default);
    
    Task<IEnumerable<InsuranceCoverage>> GetCoveragesAsync(Guid fundId, CancellationToken ct = default);
    Task<IEnumerable<InsuranceCoverage>> GetActiveCoveragesAsync(Guid fundId, CancellationToken ct = default);
    Task<InsuranceCoverage?> GetCoverageByIdAsync(Guid coverageId, CancellationToken ct = default);
    Task<InsuranceCoverage> AddCoverageAsync(InsuranceCoverage coverage, CancellationToken ct = default);
    Task<InsuranceCoverage> UpdateCoverageAsync(InsuranceCoverage coverage, CancellationToken ct = default);
    
    Task<IEnumerable<InsuranceContribution>> GetContributionsAsync(Guid fundId, CancellationToken ct = default);
    Task<IEnumerable<InsuranceContribution>> GetContributionsByContributorAsync(string contributorId, CancellationToken ct = default);
    Task<InsuranceContribution?> GetContributionByIdAsync(Guid contributionId, CancellationToken ct = default);
    Task<InsuranceContribution> AddContributionAsync(InsuranceContribution contribution, CancellationToken ct = default);
    Task<InsuranceContribution> UpdateContributionAsync(InsuranceContribution contribution, CancellationToken ct = default);
    
    Task<IEnumerable<InsuranceClaim>> GetClaimsAsync(Guid fundId, CancellationToken ct = default);
    Task<IEnumerable<InsuranceClaim>> GetClaimsByStatusAsync(Guid fundId, string status, CancellationToken ct = default);
    Task<InsuranceClaim?> GetClaimByIdAsync(Guid claimId, CancellationToken ct = default);
    Task<InsuranceClaim> AddClaimAsync(InsuranceClaim claim, CancellationToken ct = default);
    Task<InsuranceClaim> UpdateClaimAsync(InsuranceClaim claim, CancellationToken ct = default);
    
    Task<IEnumerable<DefaultWaterfall>> GetWaterfallsAsync(Guid fundId, CancellationToken ct = default);
    Task<DefaultWaterfall?> GetWaterfallByIdAsync(Guid waterfallId, CancellationToken ct = default);
    Task<DefaultWaterfall> AddWaterfallAsync(DefaultWaterfall waterfall, CancellationToken ct = default);
    Task<DefaultWaterfall> UpdateWaterfallAsync(DefaultWaterfall waterfall, CancellationToken ct = default);
    
    Task<IEnumerable<WaterfallExecution>> GetWaterfallExecutionsAsync(Guid waterfallId, CancellationToken ct = default);
    Task<WaterfallExecution> AddWaterfallExecutionAsync(WaterfallExecution execution, CancellationToken ct = default);
    Task<WaterfallExecution> UpdateWaterfallExecutionAsync(WaterfallExecution execution, CancellationToken ct = default);
    
    Task<IEnumerable<PayoutAutomationRule>> GetPayoutRulesAsync(Guid fundId, CancellationToken ct = default);
    Task<PayoutAutomationRule> AddPayoutRuleAsync(PayoutAutomationRule rule, CancellationToken ct = default);
}

/// <summary>
/// Repository for People's Bank Network entities.
/// </summary>
public interface IPeoplesBankNetworkRepository : ISovereignRepository<PeoplesBankNetwork>
{
    Task<PeoplesBankNetwork?> GetByCodeAsync(string code, CancellationToken ct = default);
    
    Task<IEnumerable<NetworkMember>> GetMembersAsync(Guid networkId, CancellationToken ct = default);
    Task<IEnumerable<NetworkMember>> GetMembersByTypeAsync(Guid networkId, PeoplesBankMemberType type, CancellationToken ct = default);
    Task<IEnumerable<NetworkMember>> GetActiveMembersAsync(Guid networkId, CancellationToken ct = default);
    Task<NetworkMember?> GetMemberByIdAsync(Guid memberId, CancellationToken ct = default);
    Task<NetworkMember?> GetMemberByCodeAsync(string memberCode, CancellationToken ct = default);
    Task<NetworkMember> AddMemberAsync(NetworkMember member, CancellationToken ct = default);
    Task<NetworkMember> UpdateMemberAsync(NetworkMember member, CancellationToken ct = default);
    
    Task<IEnumerable<NetworkService>> GetServicesAsync(Guid networkId, CancellationToken ct = default);
    Task<IEnumerable<NetworkService>> GetActiveServicesAsync(Guid networkId, CancellationToken ct = default);
    Task<NetworkService?> GetServiceByIdAsync(Guid serviceId, CancellationToken ct = default);
    Task<NetworkService> AddServiceAsync(NetworkService service, CancellationToken ct = default);
    Task<NetworkService> UpdateServiceAsync(NetworkService service, CancellationToken ct = default);
    
    Task<IEnumerable<NetworkSettlement>> GetSettlementsAsync(Guid networkId, CancellationToken ct = default);
    Task<NetworkSettlement?> GetSettlementByIdAsync(Guid settlementId, CancellationToken ct = default);
    Task<NetworkSettlement> AddSettlementAsync(NetworkSettlement settlement, CancellationToken ct = default);
    Task<NetworkSettlement> UpdateSettlementAsync(NetworkSettlement settlement, CancellationToken ct = default);
    
    Task<IEnumerable<NetworkAgreement>> GetAgreementsAsync(Guid networkId, CancellationToken ct = default);
    Task<NetworkAgreement?> GetAgreementByIdAsync(Guid agreementId, CancellationToken ct = default);
    Task<NetworkAgreement> AddAgreementAsync(NetworkAgreement agreement, CancellationToken ct = default);
    Task<NetworkAgreement> UpdateAgreementAsync(NetworkAgreement agreement, CancellationToken ct = default);
    
    Task<IEnumerable<CorrespondentRelationship>> GetCorrespondentRelationshipsAsync(Guid memberId, CancellationToken ct = default);
    Task<CorrespondentRelationship?> GetCorrespondentRelationshipByIdAsync(Guid relationshipId, CancellationToken ct = default);
    Task<CorrespondentRelationship> AddCorrespondentRelationshipAsync(CorrespondentRelationship relationship, CancellationToken ct = default);
    Task<CorrespondentRelationship> UpdateCorrespondentRelationshipAsync(CorrespondentRelationship relationship, CancellationToken ct = default);
}
