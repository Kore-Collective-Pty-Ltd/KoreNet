using KoreNet.Sovereign.Core.Domain;
using KoreNet.Sovereign.Core.Enums;

namespace KoreNet.Sovereign.Core.Interfaces;

/// <summary>
/// Service for managing the Sovereign DAO Cooperative.
/// </summary>
public interface ISovereignDaoService
{
    Task<SovereignDAO> GetDaoAsync(Guid id, CancellationToken ct = default);
    Task<SovereignDAO> CreateDaoAsync(SovereignDAO dao, CancellationToken ct = default);
    Task<SovereignDAO> UpdateDaoAsync(SovereignDAO dao, CancellationToken ct = default);
    
    Task<Chamber> GetChamberAsync(Guid id, CancellationToken ct = default);
    Task<Chamber> CreateChamberAsync(Chamber chamber, CancellationToken ct = default);
    Task<ChamberMember> AddMemberAsync(ChamberMember member, CancellationToken ct = default);
    Task<ChamberMember> RemoveMemberAsync(Guid memberId, string reason, CancellationToken ct = default);
    
    Task<GovernanceProposal> GetProposalAsync(Guid id, CancellationToken ct = default);
    Task<GovernanceProposal> SubmitProposalAsync(GovernanceProposal proposal, CancellationToken ct = default);
    Task<ChamberVote> RecordVoteAsync(ChamberVote vote, CancellationToken ct = default);
    Task<GovernanceProposal> ExecuteProposalAsync(Guid proposalId, CancellationToken ct = default);
    Task<IEnumerable<GovernanceProposal>> GetProposalsByStatusAsync(ProposalStatus status, CancellationToken ct = default);
    Task<IEnumerable<ChamberVote>> GetVotesForProposalAsync(Guid proposalId, CancellationToken ct = default);
}

/// <summary>
/// Service for managing the Central Bank.
/// </summary>
public interface ICentralBankService
{
    Task<CentralBank> GetBankAsync(Guid id, CancellationToken ct = default);
    Task<CentralBank> CreateBankAsync(CentralBank bank, CancellationToken ct = default);
    
    Task<License> GetLicenseAsync(Guid id, CancellationToken ct = default);
    Task<License> IssueLicenseAsync(License license, CancellationToken ct = default);
    Task<License> SuspendLicenseAsync(Guid licenseId, string reason, CancellationToken ct = default);
    Task<License> RevokeLicenseAsync(Guid licenseId, string reason, CancellationToken ct = default);
    Task<IEnumerable<License>> GetLicensesByStatusAsync(LicenseStatus status, CancellationToken ct = default);
    
    Task<SupervisoryAction> GetSupervisionAsync(Guid id, CancellationToken ct = default);
    Task<SupervisoryAction> InitiateSupervisionAsync(SupervisoryAction action, CancellationToken ct = default);
    Task<SupervisoryAction> CompleteSupervisionAsync(Guid actionId, string findings, CancellationToken ct = default);
    
    Task<ResolutionAction> GetResolutionAsync(Guid id, CancellationToken ct = default);
    Task<ResolutionAction> InitiateResolutionAsync(ResolutionAction action, CancellationToken ct = default);
    Task<ResolutionAction> CompleteResolutionAsync(Guid actionId, string outcome, CancellationToken ct = default);
    
    Task<LenderOfLastResortFacility> GetLolrFacilityAsync(Guid id, CancellationToken ct = default);
    Task<LenderOfLastResortFacility> CreateLolrFacilityAsync(LenderOfLastResortFacility facility, CancellationToken ct = default);
    Task<LolrDrawdown> DrawdownLolrAsync(Guid facilityId, decimal amount, string purpose, CancellationToken ct = default);
    Task<LolrRepayment> RepayLolrAsync(Guid facilityId, decimal amount, CancellationToken ct = default);
}

/// <summary>
/// Service for managing the Sovereign Treasury.
/// </summary>
public interface ISovereignTreasuryService
{
    Task<SovereignTreasury> GetTreasuryAsync(Guid id, CancellationToken ct = default);
    Task<SovereignTreasury> CreateTreasuryAsync(SovereignTreasury treasury, CancellationToken ct = default);
    
    Task<Budget> GetBudgetAsync(Guid id, CancellationToken ct = default);
    Task<Budget> CreateBudgetAsync(Budget budget, CancellationToken ct = default);
    Task<Budget> ApproveBudgetAsync(Guid budgetId, string approvedBy, CancellationToken ct = default);
    Task<BudgetTransfer> TransferBudgetAsync(Guid fromBudgetId, Guid toBudgetId, decimal amount, string reason, CancellationToken ct = default);
    Task<IEnumerable<Budget>> GetBudgetsByFiscalYearAsync(int fiscalYear, CancellationToken ct = default);
    
    Task<SovereignGuarantee> GetGuaranteeAsync(Guid id, CancellationToken ct = default);
    Task<SovereignGuarantee> IssueGuaranteeAsync(SovereignGuarantee guarantee, CancellationToken ct = default);
    Task<SovereignGuarantee> CallGuaranteeAsync(Guid guaranteeId, decimal amount, string reason, CancellationToken ct = default);
    Task<SovereignGuarantee> ReleaseGuaranteeAsync(Guid guaranteeId, CancellationToken ct = default);
    Task<IEnumerable<SovereignGuarantee>> GetActiveGuaranteesAsync(Guid treasuryId, CancellationToken ct = default);
    
    Task<ReserveAllocation> GetAllocationAsync(Guid id, CancellationToken ct = default);
    Task<ReserveAllocation> CreateAllocationAsync(ReserveAllocation allocation, CancellationToken ct = default);
    Task<ReserveAllocation> ReleaseAllocationAsync(Guid allocationId, CancellationToken ct = default);
    Task<IEnumerable<ReserveAllocation>> GetAllocationsByTreasuryAsync(Guid treasuryId, CancellationToken ct = default);
}

/// <summary>
/// Service for managing the Commonwealth Sovereign Reserve.
/// </summary>
public interface ICommonwealthReserveService
{
    Task<CommonwealthReserve> GetReserveAsync(Guid id, CancellationToken ct = default);
    Task<CommonwealthReserve> CreateReserveAsync(CommonwealthReserve reserve, CancellationToken ct = default);
    
    Task<ReserveAsset> GetAssetAsync(Guid id, CancellationToken ct = default);
    Task<ReserveAsset> AddAssetAsync(ReserveAsset asset, CancellationToken ct = default);
    Task<ReserveAsset> UpdateAssetValuationAsync(Guid assetId, decimal newValue, string valuationSource, CancellationToken ct = default);
    Task<ReserveAsset> DisposeAssetAsync(Guid assetId, string reason, CancellationToken ct = default);
    Task<IEnumerable<ReserveAsset>> GetAssetsByTypeAsync(ReserveAssetType assetType, CancellationToken ct = default);
    
    Task<ProofOfReserves> GetProofOfReservesAsync(Guid id, CancellationToken ct = default);
    Task<ProofOfReserves> GenerateProofOfReservesAsync(Guid reserveId, CancellationToken ct = default);
    Task<ProofOfReserves> PublishProofOfReservesAsync(Guid proofId, CancellationToken ct = default);
    Task<IEnumerable<ProofOfReserves>> GetPublishedProofsAsync(Guid reserveId, CancellationToken ct = default);
    
    Task<LiquidityBackstopDrawdown> GetBackstopDrawdownAsync(Guid id, CancellationToken ct = default);
    Task<LiquidityBackstopDrawdown> RequestBackstopDrawdownAsync(Guid reserveId, decimal amount, string purpose, CancellationToken ct = default);
    Task<LiquidityBackstopDrawdown> ApproveBackstopDrawdownAsync(Guid drawdownId, string approvedBy, CancellationToken ct = default);
    Task<LiquidityBackstopDrawdown> DisburseBackstopAsync(Guid drawdownId, CancellationToken ct = default);
    
    Task<ReserveRebalancing> InitiateRebalancingAsync(Guid reserveId, string reason, CancellationToken ct = default);
    Task<ReserveRebalancing> CompleteRebalancingAsync(Guid rebalancingId, CancellationToken ct = default);
    Task<decimal> GetTotalReserveValueAsync(Guid reserveId, CancellationToken ct = default);
}

/// <summary>
/// Service for managing the Custodial Trust & Title Registry.
/// </summary>
public interface ICustodialTrustService
{
    Task<CustodialTrust> GetTrustAsync(Guid id, CancellationToken ct = default);
    Task<CustodialTrust> CreateTrustAsync(CustodialTrust trust, CancellationToken ct = default);
    
    Task<TitleRegistration> GetTitleAsync(Guid id, CancellationToken ct = default);
    Task<TitleRegistration> RegisterTitleAsync(TitleRegistration title, CancellationToken ct = default);
    Task<TitleRegistration> TransferTitleAsync(Guid titleId, string newOwnerId, string newOwnerName, string reason, CancellationToken ct = default);
    Task<TitleRegistration> CancelTitleAsync(Guid titleId, string reason, CancellationToken ct = default);
    Task<IEnumerable<TitleRegistration>> GetTitlesByOwnerAsync(string ownerId, CancellationToken ct = default);
    
    Task<BeneficialOwnership> GetBeneficialOwnershipAsync(Guid id, CancellationToken ct = default);
    Task<BeneficialOwnership> RegisterBeneficialOwnershipAsync(BeneficialOwnership ownership, CancellationToken ct = default);
    Task<BeneficialOwnership> TerminateBeneficialOwnershipAsync(Guid ownershipId, CancellationToken ct = default);
    Task<IEnumerable<BeneficialOwnership>> GetBeneficialOwnershipsByAssetAsync(string assetId, CancellationToken ct = default);
    
    Task<VaultAttestation> GetVaultAttestationAsync(Guid id, CancellationToken ct = default);
    Task<VaultAttestation> CreateVaultAttestationAsync(VaultAttestation attestation, CancellationToken ct = default);
    Task<VaultAttestation> PublishVaultAttestationAsync(Guid attestationId, CancellationToken ct = default);
    Task<IEnumerable<VaultAttestation>> GetVaultAttestationsByTrustAsync(Guid trustId, CancellationToken ct = default);
    
    Task<RehypothecationControl> GetRehypothecationControlAsync(Guid id, CancellationToken ct = default);
    Task<RehypothecationControl> CreateRehypothecationControlAsync(RehypothecationControl control, CancellationToken ct = default);
    Task<RehypothecationControl> AllowRehypothecationAsync(Guid controlId, decimal limit, string consentedBy, CancellationToken ct = default);
    Task<RehypothecationControl> ProhibitRehypothecationAsync(Guid controlId, CancellationToken ct = default);
    Task<IEnumerable<RehypothecationControl>> GetRehypothecationControlsByAssetAsync(string assetId, CancellationToken ct = default);
}

/// <summary>
/// Service for managing the Independent Audit Authority.
/// Constitutional constraint: Cannot be overridden.
/// </summary>
public interface IAuditAuthorityService
{
    Task<AuditAuthority> GetAuthorityAsync(Guid id, CancellationToken ct = default);
    Task<AuditAuthority> CreateAuthorityAsync(AuditAuthority authority, CancellationToken ct = default);
    
    Task<AuditEngagement> GetEngagementAsync(Guid id, CancellationToken ct = default);
    Task<AuditEngagement> CreateEngagementAsync(AuditEngagement engagement, CancellationToken ct = default);
    Task<AuditEngagement> StartEngagementAsync(Guid engagementId, CancellationToken ct = default);
    Task<AuditEngagement> CompleteEngagementAsync(Guid engagementId, CancellationToken ct = default);
    Task<IEnumerable<AuditEngagement>> GetEngagementsByAuthorityAsync(Guid authorityId, CancellationToken ct = default);
    
    Task<AuditFinding> GetFindingAsync(Guid id, CancellationToken ct = default);
    Task<AuditFinding> RecordFindingAsync(AuditFinding finding, CancellationToken ct = default);
    Task<AuditFinding> ResolveFindingAsync(Guid findingId, string resolution, CancellationToken ct = default);
    Task<IEnumerable<AuditFinding>> GetFindingsByEngagementAsync(Guid engagementId, CancellationToken ct = default);
    Task<IEnumerable<AuditFinding>> GetUnresolvedFindingsAsync(Guid authorityId, CancellationToken ct = default);
    
    Task<AuditReport> GetReportAsync(Guid id, CancellationToken ct = default);
    Task<AuditReport> CreateReportAsync(AuditReport report, CancellationToken ct = default);
    Task<AuditReport> PublishReportAsync(Guid reportId, CancellationToken ct = default);
    Task<IEnumerable<AuditReport>> GetPublishedReportsAsync(Guid authorityId, CancellationToken ct = default);
    
    Task<ForensicInvestigation> GetInvestigationAsync(Guid id, CancellationToken ct = default);
    Task<ForensicInvestigation> InitiateInvestigationAsync(ForensicInvestigation investigation, CancellationToken ct = default);
    Task<ForensicInvestigation> CompleteInvestigationAsync(Guid investigationId, string conclusions, CancellationToken ct = default);
    Task<ForensicInvestigation> SubmitAsEvidenceAsync(Guid investigationId, string courtReference, CancellationToken ct = default);
    Task<IEnumerable<ForensicInvestigation>> GetActiveInvestigationsAsync(Guid authorityId, CancellationToken ct = default);
    
    Task<GovernanceAudit> GetGovernanceAuditAsync(Guid id, CancellationToken ct = default);
    Task<GovernanceAudit> InitiateGovernanceAuditAsync(GovernanceAudit audit, CancellationToken ct = default);
    Task<GovernanceAudit> CompleteGovernanceAuditAsync(Guid auditId, string findings, CancellationToken ct = default);
    Task<IEnumerable<GovernanceAudit>> GetGovernanceAuditsByEntityAsync(Guid entityId, CancellationToken ct = default);
}

/// <summary>
/// Service for managing the Standards & Certification Authority.
/// </summary>
public interface IStandardsAuthorityService
{
    Task<StandardsAuthority> GetAuthorityAsync(Guid id, CancellationToken ct = default);
    Task<StandardsAuthority> CreateAuthorityAsync(StandardsAuthority authority, CancellationToken ct = default);
    
    Task<Standard> GetStandardAsync(Guid id, CancellationToken ct = default);
    Task<Standard> CreateStandardAsync(Standard standard, CancellationToken ct = default);
    Task<Standard> PublishStandardAsync(Guid standardId, CancellationToken ct = default);
    Task<Standard> RetireStandardAsync(Guid standardId, string reason, CancellationToken ct = default);
    Task<IEnumerable<Standard>> GetStandardsByAuthorityAsync(Guid authorityId, CancellationToken ct = default);
    
    Task<Certification> GetCertificationAsync(Guid id, CancellationToken ct = default);
    Task<Certification> IssueCertificationAsync(Certification certification, CancellationToken ct = default);
    Task<Certification> RevokeCertificationAsync(Guid certificationId, string reason, CancellationToken ct = default);
    Task<Certification> RenewCertificationAsync(Guid certificationId, DateTime newExpiryDate, CancellationToken ct = default);
    Task<IEnumerable<Certification>> GetCertificationsByEntityAsync(Guid entityId, CancellationToken ct = default);
    
    Task<AuditorAccreditation> GetAccreditationAsync(Guid id, CancellationToken ct = default);
    Task<AuditorAccreditation> GrantAccreditationAsync(AuditorAccreditation accreditation, CancellationToken ct = default);
    Task<AuditorAccreditation> SuspendAccreditationAsync(Guid accreditationId, string reason, CancellationToken ct = default);
    Task<AuditorAccreditation> RevokeAccreditationAsync(Guid accreditationId, string reason, CancellationToken ct = default);
    Task<IEnumerable<AuditorAccreditation>> GetActiveAccreditationsAsync(Guid authorityId, CancellationToken ct = default);
    
    Task<ConformityAssessment> GetAssessmentAsync(Guid id, CancellationToken ct = default);
    Task<ConformityAssessment> InitiateAssessmentAsync(ConformityAssessment assessment, CancellationToken ct = default);
    Task<ConformityAssessment> CompleteAssessmentAsync(Guid assessmentId, bool isConformant, string findings, CancellationToken ct = default);
    Task<IEnumerable<ConformityAssessment>> GetAssessmentsByStandardAsync(Guid standardId, CancellationToken ct = default);
}

/// <summary>
/// Service for managing the Financial Arbitration Court.
/// </summary>
public interface IArbitrationCourtService
{
    Task<ArbitrationCourt> GetCourtAsync(Guid id, CancellationToken ct = default);
    Task<ArbitrationCourt> CreateCourtAsync(ArbitrationCourt court, CancellationToken ct = default);
    
    Task<Arbitrator> GetArbitratorAsync(Guid id, CancellationToken ct = default);
    Task<Arbitrator> AppointArbitratorAsync(Arbitrator arbitrator, CancellationToken ct = default);
    Task<Arbitrator> SuspendArbitratorAsync(Guid arbitratorId, string reason, CancellationToken ct = default);
    Task<Arbitrator> TerminateArbitratorAsync(Guid arbitratorId, string reason, CancellationToken ct = default);
    Task<IEnumerable<Arbitrator>> GetActiveArbitratorsAsync(Guid courtId, CancellationToken ct = default);
    
    Task<Dispute> GetDisputeAsync(Guid id, CancellationToken ct = default);
    Task<Dispute> FileDisputeAsync(Dispute dispute, CancellationToken ct = default);
    Task<Dispute> AssignArbitratorsAsync(Guid disputeId, List<Guid> arbitratorIds, CancellationToken ct = default);
    Task<Dispute> AcceptDisputeAsync(Guid disputeId, CancellationToken ct = default);
    Task<Dispute> DismissDisputeAsync(Guid disputeId, string reason, CancellationToken ct = default);
    Task<IEnumerable<Dispute>> GetDisputesByStatusAsync(DisputeStatus status, CancellationToken ct = default);
    Task<IEnumerable<Dispute>> GetDisputesByArbitratorAsync(Guid arbitratorId, CancellationToken ct = default);
    
    Task<ArbitrationRuling> GetRulingAsync(Guid id, CancellationToken ct = default);
    Task<ArbitrationRuling> IssueRulingAsync(ArbitrationRuling ruling, CancellationToken ct = default);
    Task<ArbitrationRuling> AppealRulingAsync(Guid rulingId, string appealReason, CancellationToken ct = default);
    Task<ArbitrationRuling> FinalizeRulingAsync(Guid rulingId, CancellationToken ct = default);
    Task<IEnumerable<ArbitrationRuling>> GetRulingsByDisputeAsync(Guid disputeId, CancellationToken ct = default);
    
    Task<EnforcementAction> GetEnforcementAsync(Guid id, CancellationToken ct = default);
    Task<EnforcementAction> InitiateEnforcementAsync(EnforcementAction enforcement, CancellationToken ct = default);
    Task<EnforcementAction> ExecuteEnforcementAsync(Guid enforcementId, CancellationToken ct = default);
    Task<EnforcementAction> CompleteEnforcementAsync(Guid enforcementId, string outcome, CancellationToken ct = default);
    Task<IEnumerable<EnforcementAction>> GetEnforcementsByRulingAsync(Guid rulingId, CancellationToken ct = default);
}

/// <summary>
/// Service for managing the Systemic Insurance Fund.
/// </summary>
public interface ISystemicInsuranceFundService
{
    Task<SystemicInsuranceFund> GetFundAsync(Guid id, CancellationToken ct = default);
    Task<SystemicInsuranceFund> CreateFundAsync(SystemicInsuranceFund fund, CancellationToken ct = default);
    Task<SystemicInsuranceFund> UpdateFundBalanceAsync(Guid fundId, decimal newBalance, CancellationToken ct = default);
    
    Task<InsuranceCoverage> GetCoverageAsync(Guid id, CancellationToken ct = default);
    Task<InsuranceCoverage> CreateCoverageAsync(InsuranceCoverage coverage, CancellationToken ct = default);
    Task<InsuranceCoverage> ActivateCoverageAsync(Guid coverageId, CancellationToken ct = default);
    Task<InsuranceCoverage> SuspendCoverageAsync(Guid coverageId, string reason, CancellationToken ct = default);
    Task<InsuranceCoverage> TerminateCoverageAsync(Guid coverageId, string reason, CancellationToken ct = default);
    Task<IEnumerable<InsuranceCoverage>> GetCoveragesByFundAsync(Guid fundId, CancellationToken ct = default);
    
    Task<InsuranceClaim> GetClaimAsync(Guid id, CancellationToken ct = default);
    Task<InsuranceClaim> FileClaimAsync(InsuranceClaim claim, CancellationToken ct = default);
    Task<InsuranceClaim> AssessClaimAsync(Guid claimId, string assessmentNotes, CancellationToken ct = default);
    Task<InsuranceClaim> ApproveClaimAsync(Guid claimId, decimal approvedAmount, string approvedBy, CancellationToken ct = default);
    Task<InsuranceClaim> RejectClaimAsync(Guid claimId, string reason, CancellationToken ct = default);
    Task<InsuranceClaim> PayClaimAsync(Guid claimId, CancellationToken ct = default);
    Task<IEnumerable<InsuranceClaim>> GetClaimsByStatusAsync(string status, CancellationToken ct = default);
    
    Task<DefaultWaterfall> GetWaterfallAsync(Guid id, CancellationToken ct = default);
    Task<DefaultWaterfall> CreateWaterfallAsync(DefaultWaterfall waterfall, CancellationToken ct = default);
    Task<DefaultWaterfall> ActivateWaterfallAsync(Guid waterfallId, CancellationToken ct = default);
    Task<IEnumerable<DefaultWaterfall>> GetWaterfallsByFundAsync(Guid fundId, CancellationToken ct = default);
    
    Task<WaterfallExecution> GetExecutionAsync(Guid id, CancellationToken ct = default);
    Task<WaterfallExecution> InitiateExecutionAsync(WaterfallExecution execution, CancellationToken ct = default);
    Task<WaterfallExecution> ExecuteTierAsync(Guid executionId, int tierNumber, decimal amount, CancellationToken ct = default);
    Task<WaterfallExecution> CompleteExecutionAsync(Guid executionId, CancellationToken ct = default);
    Task<WaterfallExecution> AbortExecutionAsync(Guid executionId, string reason, CancellationToken ct = default);
    Task<IEnumerable<WaterfallExecution>> GetExecutionsByWaterfallAsync(Guid waterfallId, CancellationToken ct = default);
    
    Task<PayoutAutomationRule> GetPayoutRuleAsync(Guid id, CancellationToken ct = default);
    Task<PayoutAutomationRule> CreatePayoutRuleAsync(PayoutAutomationRule rule, CancellationToken ct = default);
    Task<PayoutAutomationRule> ActivatePayoutRuleAsync(Guid ruleId, CancellationToken ct = default);
    Task<PayoutAutomationRule> DeactivatePayoutRuleAsync(Guid ruleId, CancellationToken ct = default);
    Task<IEnumerable<PayoutAutomationRule>> GetActivePayoutRulesAsync(Guid fundId, CancellationToken ct = default);
}

/// <summary>
/// Service for managing the People's Bank Network.
/// </summary>
public interface IPeoplesBankNetworkService
{
    Task<PeoplesBankNetwork> GetNetworkAsync(Guid id, CancellationToken ct = default);
    Task<PeoplesBankNetwork> CreateNetworkAsync(PeoplesBankNetwork network, CancellationToken ct = default);
    
    Task<NetworkMember> GetMemberBankAsync(Guid id, CancellationToken ct = default);
    Task<NetworkMember> RegisterMemberBankAsync(NetworkMember member, CancellationToken ct = default);
    Task<NetworkMember> ActivateMemberBankAsync(Guid memberId, CancellationToken ct = default);
    Task<NetworkMember> SuspendMemberBankAsync(Guid memberId, string reason, CancellationToken ct = default);
    Task<NetworkMember> TerminateMemberBankAsync(Guid memberId, string reason, CancellationToken ct = default);
    Task<IEnumerable<NetworkMember>> GetMemberBanksByNetworkAsync(Guid networkId, CancellationToken ct = default);
    
    Task<NetworkService> GetServiceAsync(Guid id, CancellationToken ct = default);
    Task<NetworkService> CreateServiceAsync(NetworkService service, CancellationToken ct = default);
    Task<NetworkService> ActivateServiceAsync(Guid serviceId, CancellationToken ct = default);
    Task<NetworkService> SuspendServiceAsync(Guid serviceId, string reason, CancellationToken ct = default);
    Task<IEnumerable<NetworkService>> GetServicesByNetworkAsync(Guid networkId, CancellationToken ct = default);
    
    Task<NetworkSettlement> GetSettlementAsync(Guid id, CancellationToken ct = default);
    Task<NetworkSettlement> InitiateSettlementAsync(NetworkSettlement settlement, CancellationToken ct = default);
    Task<NetworkSettlement> ProcessSettlementAsync(Guid settlementId, CancellationToken ct = default);
    Task<NetworkSettlement> CompleteSettlementAsync(Guid settlementId, CancellationToken ct = default);
    Task<NetworkSettlement> FailSettlementAsync(Guid settlementId, string reason, CancellationToken ct = default);
    Task<IEnumerable<NetworkSettlement>> GetSettlementsByStatusAsync(string status, CancellationToken ct = default);
    
    Task<NetworkAgreement> GetAgreementAsync(Guid id, CancellationToken ct = default);
    Task<NetworkAgreement> CreateAgreementAsync(NetworkAgreement agreement, CancellationToken ct = default);
    Task<NetworkAgreement> ExecuteAgreementAsync(Guid agreementId, CancellationToken ct = default);
    Task<NetworkAgreement> TerminateAgreementAsync(Guid agreementId, string reason, CancellationToken ct = default);
    Task<IEnumerable<NetworkAgreement>> GetAgreementsByMemberAsync(Guid memberId, CancellationToken ct = default);
    
    Task<CorrespondentRelationship> GetCorrespondentAsync(Guid id, CancellationToken ct = default);
    Task<CorrespondentRelationship> EstablishCorrespondentAsync(CorrespondentRelationship relationship, CancellationToken ct = default);
    Task<CorrespondentRelationship> SuspendCorrespondentAsync(Guid relationshipId, string reason, CancellationToken ct = default);
    Task<CorrespondentRelationship> TerminateCorrespondentAsync(Guid relationshipId, string reason, CancellationToken ct = default);
    Task<IEnumerable<CorrespondentRelationship>> GetCorrespondentsByMemberAsync(Guid memberId, CancellationToken ct = default);
}

/// <summary>
/// Service for enforcing constitutional invariants.
/// </summary>
public interface IConstitutionalEnforcementService
{
    Task<ConstitutionalEvent> GetEventAsync(Guid id, CancellationToken ct = default);
    Task<ConstitutionalEvent> RecordEventAsync(ConstitutionalEvent evt, CancellationToken ct = default);
    Task<ConstitutionalEvent> AcknowledgeEventAsync(Guid eventId, string acknowledgedBy, CancellationToken ct = default);
    Task<ConstitutionalEvent> ResolveEventAsync(Guid eventId, string resolution, CancellationToken ct = default);
    Task<IEnumerable<ConstitutionalEvent>> GetUnresolvedEventsAsync(CancellationToken ct = default);
    Task<IEnumerable<ConstitutionalEvent>> GetEventsByTypeAsync(ConstitutionalEventType eventType, CancellationToken ct = default);
    
    Task<EmergencyFramework> GetFrameworkAsync(Guid id, CancellationToken ct = default);
    Task<EmergencyFramework> CreateFrameworkAsync(EmergencyFramework framework, CancellationToken ct = default);
    Task<EmergencyFramework> ActivateFrameworkAsync(Guid frameworkId, string activatedBy, string reason, CancellationToken ct = default);
    Task<EmergencyFramework> DeactivateFrameworkAsync(Guid frameworkId, string deactivatedBy, CancellationToken ct = default);
    Task<IEnumerable<EmergencyFramework>> GetActiveFrameworksAsync(CancellationToken ct = default);
    
    Task<OversightAppointment> GetAppointmentAsync(Guid id, CancellationToken ct = default);
    Task<OversightAppointment> CreateAppointmentAsync(OversightAppointment appointment, CancellationToken ct = default);
    Task<OversightAppointment> ConfirmAppointmentAsync(Guid appointmentId, string confirmedBy, CancellationToken ct = default);
    Task<OversightAppointment> TerminateAppointmentAsync(Guid appointmentId, string reason, CancellationToken ct = default);
    Task<IEnumerable<OversightAppointment>> GetActiveAppointmentsAsync(CancellationToken ct = default);
    Task<IEnumerable<OversightAppointment>> GetAppointmentsByRoleAsync(string role, CancellationToken ct = default);
    
    Task ValidateRecognitionNotSettlementAsync(Guid transactionId, CancellationToken ct = default);
    Task ValidateLegalFinalityForSettlementAsync(Guid transactionId, CancellationToken ct = default);
    Task ValidateDualControlAsync(Guid operationId, List<string> approvers, CancellationToken ct = default);
    Task ValidateTreasuryCannotCompelMonetaryIssuanceAsync(Guid treasuryId, Guid centralBankId, CancellationToken ct = default);
    Task ValidateAuditAuthorityCannotBeOverriddenAsync(Guid auditAuthorityId, CancellationToken ct = default);
    Task ValidatePublicRepositoryImmutabilityAsync(Guid repositoryId, CancellationToken ct = default);
}
