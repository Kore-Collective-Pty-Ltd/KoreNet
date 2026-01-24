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
    Task<ChamberMember> AddMemberToChamberAsync(Guid chamberId, ChamberMember member, CancellationToken ct = default);
    Task<ChamberMember> SuspendMemberAsync(Guid memberId, string reason, CancellationToken ct = default);
    
    Task<GovernanceProposal> GetProposalAsync(Guid id, CancellationToken ct = default);
    Task<GovernanceProposal> SubmitProposalAsync(GovernanceProposal proposal, CancellationToken ct = default);
    Task<GovernanceProposal> StartDeliberationAsync(Guid proposalId, CancellationToken ct = default);
    Task<GovernanceProposal> StartVotingAsync(Guid proposalId, DateTime votingEndUtc, CancellationToken ct = default);
    Task<ChamberVote> CastVoteAsync(Guid proposalId, ChamberVote vote, CancellationToken ct = default);
    Task<GovernanceProposal> TallyVotesAsync(Guid proposalId, CancellationToken ct = default);
    Task<GovernanceProposal> EnactProposalAsync(Guid proposalId, CancellationToken ct = default);
    Task<GovernanceProposal> VetoProposalAsync(Guid proposalId, string vetoedBy, string reason, CancellationToken ct = default);
    
    Task<EmergencyFramework> ActivateEmergencyFrameworkAsync(Guid frameworkId, string activatedBy, string reason, CancellationToken ct = default);
    Task<EmergencyFramework> DeactivateEmergencyFrameworkAsync(Guid frameworkId, CancellationToken ct = default);
    
    Task<ConstitutionalEvent> RecordConstitutionalEventAsync(ConstitutionalEvent evt, CancellationToken ct = default);
    Task<bool> ValidateConstitutionalInvariantAsync(ConstitutionalInvariant invariant, CancellationToken ct = default);
}

/// <summary>
/// Service for managing the Central Bank.
/// </summary>
public interface ICentralBankService
{
    Task<CentralBank> GetCentralBankAsync(Guid id, CancellationToken ct = default);
    Task<CentralBank> CreateCentralBankAsync(CentralBank bank, CancellationToken ct = default);
    
    Task<License> GetLicenseAsync(Guid id, CancellationToken ct = default);
    Task<License> ApplyForLicenseAsync(License license, CancellationToken ct = default);
    Task<License> GrantLicenseAsync(Guid licenseId, DateTime effectiveDate, DateTime? expiryDate, CancellationToken ct = default);
    Task<License> SuspendLicenseAsync(Guid licenseId, string reason, CancellationToken ct = default);
    Task<License> RevokeLicenseAsync(Guid licenseId, string reason, CancellationToken ct = default);
    Task<License> ReinstateLicenseAsync(Guid licenseId, CancellationToken ct = default);
    Task<IEnumerable<License>> GetLicensesByStatusAsync(LicenseStatus status, CancellationToken ct = default);
    
    Task<SupervisoryAction> InitiateSupervisoryActionAsync(SupervisoryAction action, CancellationToken ct = default);
    Task<SupervisoryAction> CompleteSupervisoryActionAsync(Guid actionId, string findings, bool isCompliant, CancellationToken ct = default);
    Task<IEnumerable<SupervisoryAction>> GetSupervisoryActionsForEntityAsync(string entityId, CancellationToken ct = default);
    
    Task<ResolutionAction> InitiateResolutionAsync(ResolutionAction action, CancellationToken ct = default);
    Task<ResolutionAction> UpdateResolutionMilestoneAsync(Guid actionId, Guid milestoneId, bool isCompleted, string evidence, CancellationToken ct = default);
    Task<ResolutionAction> CompleteResolutionAsync(Guid actionId, CancellationToken ct = default);
    
    Task<MonetaryPolicyDecision> RecordPolicyDecisionAsync(MonetaryPolicyDecision decision, CancellationToken ct = default);
    
    Task<LenderOfLastResortFacility> GrantLolrFacilityAsync(LenderOfLastResortFacility facility, CancellationToken ct = default);
    Task<LolrDrawdown> RecordDrawdownAsync(Guid facilityId, LolrDrawdown drawdown, CancellationToken ct = default);
    Task<LolrRepayment> RecordRepaymentAsync(Guid facilityId, LolrRepayment repayment, CancellationToken ct = default);
    
    Task<CapitalRule> CreateCapitalRuleAsync(CapitalRule rule, CancellationToken ct = default);
    Task<bool> ValidateCapitalAdequacyAsync(string entityId, CancellationToken ct = default);
}

/// <summary>
/// Service for managing the Sovereign Treasury.
/// </summary>
public interface ISovereignTreasuryService
{
    Task<SovereignTreasury> GetTreasuryAsync(Guid id, CancellationToken ct = default);
    Task<SovereignTreasury> CreateTreasuryAsync(SovereignTreasury treasury, CancellationToken ct = default);
    Task<SovereignTreasury> UpdateTreasuryCeilingAsync(Guid treasuryId, decimal newCeiling, Guid proposalId, CancellationToken ct = default);
    
    Task<Budget> GetBudgetAsync(Guid id, CancellationToken ct = default);
    Task<Budget> CreateBudgetAsync(Budget budget, CancellationToken ct = default);
    Task<Budget> ApproveBudgetAsync(Guid budgetId, Guid proposalId, string approvedBy, CancellationToken ct = default);
    Task<Budget> FreezeBudgetAsync(Guid budgetId, string reason, CancellationToken ct = default);
    Task<Budget> UnfreezeBudgetAsync(Guid budgetId, CancellationToken ct = default);
    Task<BudgetTransfer> TransferBetweenBudgetsAsync(Guid sourceBudgetId, Guid destBudgetId, decimal amount, string justification, string approvedBy, CancellationToken ct = default);
    Task<bool> ValidateBudgetAvailabilityAsync(Guid budgetId, decimal amount, CancellationToken ct = default);
    
    Task<SovereignGuarantee> GetGuaranteeAsync(Guid id, CancellationToken ct = default);
    Task<SovereignGuarantee> IssueGuaranteeAsync(SovereignGuarantee guarantee, CancellationToken ct = default);
    Task<SovereignGuarantee> CallGuaranteeAsync(Guid guaranteeId, decimal amount, CancellationToken ct = default);
    Task<SovereignGuarantee> PayGuaranteeAsync(Guid guaranteeId, decimal amount, CancellationToken ct = default);
    Task<SovereignGuarantee> ExpireGuaranteeAsync(Guid guaranteeId, CancellationToken ct = default);
    Task<IEnumerable<SovereignGuarantee>> GetActiveGuaranteesAsync(CancellationToken ct = default);
    
    Task<ReserveAllocation> AllocateReservesAsync(ReserveAllocation allocation, CancellationToken ct = default);
    Task<ReserveAllocation> UtilizeReservesAsync(Guid allocationId, decimal amount, CancellationToken ct = default);
    Task<ReserveAllocation> RevokeAllocationAsync(Guid allocationId, string reason, CancellationToken ct = default);
    
    Task<TreasuryTransaction> RecordTransactionAsync(TreasuryTransaction transaction, CancellationToken ct = default);
    Task<IEnumerable<TreasuryTransaction>> GetTransactionsAsync(Guid treasuryId, DateTime fromUtc, DateTime toUtc, CancellationToken ct = default);
    
    Task<bool> ValidateTreasuryCeilingAsync(Guid treasuryId, decimal proposedAmount, CancellationToken ct = default);
    Task<bool> ValidateDebtCeilingAsync(Guid treasuryId, decimal proposedDebt, CancellationToken ct = default);
}

/// <summary>
/// Service for managing the Commonwealth Sovereign Reserve.
/// </summary>
public interface ICommonwealthReserveService
{
    Task<CommonwealthReserve> GetReserveAsync(Guid id, CancellationToken ct = default);
    Task<CommonwealthReserve> CreateReserveAsync(CommonwealthReserve reserve, CancellationToken ct = default);
    Task<CommonwealthReserve> UpdateReserveValuationAsync(Guid reserveId, CancellationToken ct = default);
    
    Task<ReserveAsset> GetAssetAsync(Guid id, CancellationToken ct = default);
    Task<ReserveAsset> AddAssetAsync(ReserveAsset asset, CancellationToken ct = default);
    Task<ReserveAsset> UpdateAssetValuationAsync(Guid assetId, decimal unitValue, string valuationSource, CancellationToken ct = default);
    Task<ReserveAsset> DisposeAssetAsync(Guid assetId, string reason, CancellationToken ct = default);
    Task<IEnumerable<ReserveAsset>> GetAssetsByTypeAsync(Guid reserveId, ReserveAssetType type, CancellationToken ct = default);
    
    Task<ProofOfReserves> InitiateProofOfReservesAsync(Guid reserveId, string auditorId, string auditorName, CancellationToken ct = default);
    Task<ProofOfReserves> CompleteProofOfReservesAsync(Guid proofId, string findings, ProofOfReservesStatus status, CancellationToken ct = default);
    Task<ProofOfReserves> PublishProofOfReservesAsync(Guid proofId, CancellationToken ct = default);
    Task<IEnumerable<ProofOfReserves>> GetProofOfReservesHistoryAsync(Guid reserveId, CancellationToken ct = default);
    
    Task<LiquidityBackstopDrawdown> RequestBackstopDrawdownAsync(LiquidityBackstopDrawdown drawdown, CancellationToken ct = default);
    Task<LiquidityBackstopDrawdown> ApproveBackstopDrawdownAsync(Guid drawdownId, decimal approvedAmount, string approvedBy, CancellationToken ct = default);
    Task<LiquidityBackstopDrawdown> DisburseBackstopAsync(Guid drawdownId, CancellationToken ct = default);
    Task<LiquidityBackstopDrawdown> RepayBackstopAsync(Guid drawdownId, decimal amount, decimal interest, CancellationToken ct = default);
    
    Task<ReserveRebalancing> InitiateRebalancingAsync(ReserveRebalancing rebalancing, CancellationToken ct = default);
    Task<ReserveRebalancing> ExecuteRebalancingAsync(Guid rebalancingId, CancellationToken ct = default);
    
    Task<bool> ValidateReserveAdequacyAsync(Guid reserveId, CancellationToken ct = default);
    Task<decimal> CalculateReserveRatioAsync(Guid reserveId, CancellationToken ct = default);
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
    Task<TitleRegistration> TransferTitleAsync(Guid titleId, string newOwnerId, string newOwnerName, string reason, decimal? consideration, CancellationToken ct = default);
    Task<TitleRegistration> AddEncumbranceAsync(Guid titleId, TitleEncumbrance encumbrance, CancellationToken ct = default);
    Task<TitleRegistration> ReleaseEncumbranceAsync(Guid titleId, Guid encumbranceId, CancellationToken ct = default);
    Task<TitleRegistration> CancelTitleAsync(Guid titleId, string reason, CancellationToken ct = default);
    Task<IEnumerable<TitleRegistration>> GetTitlesByOwnerAsync(string ownerId, CancellationToken ct = default);
    
    Task<BeneficialOwnership> GetBeneficialOwnershipAsync(Guid id, CancellationToken ct = default);
    Task<BeneficialOwnership> RegisterBeneficialOwnershipAsync(BeneficialOwnership ownership, CancellationToken ct = default);
    Task<BeneficialOwnership> UpdateBeneficialOwnershipAsync(BeneficialOwnership ownership, CancellationToken ct = default);
    Task<BeneficialOwnership> TerminateBeneficialOwnershipAsync(Guid ownershipId, CancellationToken ct = default);
    Task<IEnumerable<BeneficialOwnership>> GetBeneficialOwnersForAssetAsync(string assetId, CancellationToken ct = default);
    Task<IEnumerable<BeneficialOwnership>> GetUltimateBeneficialOwnersAsync(string assetId, CancellationToken ct = default);
    
    Task<VaultAttestation> InitiateVaultAttestationAsync(VaultAttestation attestation, CancellationToken ct = default);
    Task<VaultAttestation> CompleteVaultAttestationAsync(Guid attestationId, string findings, bool hasDiscrepancies, CancellationToken ct = default);
    Task<VaultAttestation> PublishVaultAttestationAsync(Guid attestationId, CancellationToken ct = default);
    
    Task<RehypothecationControl> GetRehypothecationControlAsync(Guid id, CancellationToken ct = default);
    Task<RehypothecationControl> CreateRehypothecationControlAsync(RehypothecationControl control, CancellationToken ct = default);
    Task<RehypothecationControl> UpdateRehypothecationStatusAsync(Guid controlId, RehypothecationStatus status, CancellationToken ct = default);
    Task<bool> ValidateRehypothecationAllowedAsync(string assetId, decimal amount, CancellationToken ct = default);
    Task<RehypothecationEvent> RecordRehypothecationEventAsync(Guid controlId, RehypothecationEvent evt, CancellationToken ct = default);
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
    Task<AuditEngagement> InitiateEngagementAsync(AuditEngagement engagement, CancellationToken ct = default);
    Task<AuditEngagement> AssignTeamMemberAsync(Guid engagementId, AuditTeamMember member, CancellationToken ct = default);
    Task<AuditEngagement> StartFieldworkAsync(Guid engagementId, CancellationToken ct = default);
    Task<AuditEngagement> CompleteFieldworkAsync(Guid engagementId, CancellationToken ct = default);
    Task<AuditEngagement> CompleteEngagementAsync(Guid engagementId, CancellationToken ct = default);
    
    Task<AuditFinding> RecordFindingAsync(Guid engagementId, AuditFinding finding, CancellationToken ct = default);
    Task<AuditFinding> UpdateFindingRemediationAsync(Guid findingId, bool isRemediated, string evidence, CancellationToken ct = default);
    Task<AuditFinding> RecordManagementResponseAsync(Guid findingId, string response, CancellationToken ct = default);
    
    Task<AuditEvidence> CollectEvidenceAsync(Guid engagementId, AuditEvidence evidence, CancellationToken ct = default);
    Task<bool> ValidateEvidenceChainAsync(Guid engagementId, CancellationToken ct = default);
    
    Task<AuditReport> GenerateReportAsync(Guid engagementId, AuditReportClassification classification, CancellationToken ct = default);
    Task<AuditReport> SignReportAsync(Guid reportId, string signedById, string signedByName, CancellationToken ct = default);
    Task<AuditReport> PublishReportAsync(Guid reportId, CancellationToken ct = default);
    Task<IEnumerable<AuditReport>> GetPublicReportsAsync(CancellationToken ct = default);
    
    Task<ForensicInvestigation> InitiateForensicInvestigationAsync(ForensicInvestigation investigation, CancellationToken ct = default);
    Task<ForensicAccessRequest> RequestForensicAccessAsync(Guid investigationId, ForensicAccessRequest request, CancellationToken ct = default);
    Task<ForensicInvestigation> CompleteForensicInvestigationAsync(Guid investigationId, string findings, string conclusions, CancellationToken ct = default);
    Task<ForensicInvestigation> ReferToLawEnforcementAsync(Guid investigationId, string reference, CancellationToken ct = default);
    
    Task<GovernanceAudit> InitiateGovernanceAuditAsync(GovernanceAudit audit, CancellationToken ct = default);
    Task<GovernanceAudit> AssessGovernanceControlAsync(Guid auditId, GovernanceControl control, CancellationToken ct = default);
    Task<GovernanceAudit> CompleteGovernanceAuditAsync(Guid auditId, string assessment, CancellationToken ct = default);
}

/// <summary>
/// Service for managing the Standards & Certification Authority.
/// </summary>
public interface IStandardsAuthorityService
{
    Task<StandardsAuthority> GetAuthorityAsync(Guid id, CancellationToken ct = default);
    Task<StandardsAuthority> CreateAuthorityAsync(StandardsAuthority authority, CancellationToken ct = default);
    
    Task<Standard> GetStandardAsync(Guid id, CancellationToken ct = default);
    Task<Standard> PublishStandardAsync(Standard standard, CancellationToken ct = default);
    Task<Standard> SupersedeStandardAsync(Guid standardId, Guid newStandardId, CancellationToken ct = default);
    Task<IEnumerable<Standard>> GetActiveStandardsAsync(CancellationToken ct = default);
    Task<IEnumerable<Standard>> GetStandardsByTypeAsync(StandardType type, CancellationToken ct = default);
    
    Task<Certification> GetCertificationAsync(Guid id, CancellationToken ct = default);
    Task<Certification> ApplyForCertificationAsync(Certification certification, CancellationToken ct = default);
    Task<Certification> GrantCertificationAsync(Guid certificationId, DateTime expiryDate, CancellationToken ct = default);
    Task<Certification> SuspendCertificationAsync(Guid certificationId, string reason, CancellationToken ct = default);
    Task<Certification> RevokeCertificationAsync(Guid certificationId, string reason, CancellationToken ct = default);
    Task<Certification> RenewCertificationAsync(Guid certificationId, DateTime newExpiryDate, CancellationToken ct = default);
    Task<IEnumerable<Certification>> GetCertificationsByEntityAsync(string entityId, CancellationToken ct = default);
    
    Task<AuditorAccreditation> GetAccreditationAsync(Guid id, CancellationToken ct = default);
    Task<AuditorAccreditation> ApplyForAccreditationAsync(AuditorAccreditation accreditation, CancellationToken ct = default);
    Task<AuditorAccreditation> GrantAccreditationAsync(Guid accreditationId, DateTime expiryDate, CancellationToken ct = default);
    Task<AuditorAccreditation> SuspendAccreditationAsync(Guid accreditationId, string reason, CancellationToken ct = default);
    Task<AuditorAccreditation> RevokeAccreditationAsync(Guid accreditationId, string reason, CancellationToken ct = default);
    Task<IEnumerable<AuditorAccreditation>> GetAccreditedAuditorsForStandardAsync(Guid standardId, CancellationToken ct = default);
    
    Task<ConformityAssessment> ConductAssessmentAsync(ConformityAssessment assessment, CancellationToken ct = default);
    Task<ConformityAssessment> RecordRequirementAssessmentAsync(Guid assessmentId, RequirementAssessment reqAssessment, CancellationToken ct = default);
    Task<ConformityAssessment> CompleteAssessmentAsync(Guid assessmentId, bool isConformant, CancellationToken ct = default);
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
    Task<Arbitrator> TerminateArbitratorAsync(Guid arbitratorId, CancellationToken ct = default);
    Task<IEnumerable<Arbitrator>> GetActiveArbitratorsAsync(Guid courtId, CancellationToken ct = default);
    
    Task<Dispute> GetDisputeAsync(Guid id, CancellationToken ct = default);
    Task<Dispute> FileDisputeAsync(Dispute dispute, CancellationToken ct = default);
    Task<Dispute> AcknowledgeDisputeAsync(Guid disputeId, CancellationToken ct = default);
    Task<Dispute> AssignArbitratorsAsync(Guid disputeId, List<Guid> arbitratorIds, Guid presidingArbitratorId, CancellationToken ct = default);
    Task<Dispute> SubmitResponseAsync(Guid disputeId, string respondentResponse, CancellationToken ct = default);
    Task<Dispute> ScheduleHearingAsync(Guid disputeId, DisputeHearing hearing, CancellationToken ct = default);
    Task<Dispute> CompleteHearingAsync(Guid disputeId, Guid hearingId, string transcriptReference, CancellationToken ct = default);
    Task<Dispute> SettleDisputeAsync(Guid disputeId, string settlementTerms, CancellationToken ct = default);
    Task<Dispute> DismissDisputeAsync(Guid disputeId, string reason, CancellationToken ct = default);
    Task<IEnumerable<Dispute>> GetDisputesByStatusAsync(DisputeStatus status, CancellationToken ct = default);
    
    Task<DisputeDocument> SubmitDocumentAsync(Guid disputeId, DisputeDocument document, CancellationToken ct = default);
    Task<DisputeSubmission> SubmitWrittenSubmissionAsync(Guid disputeId, DisputeSubmission submission, CancellationToken ct = default);
    
    Task<ArbitrationRuling> IssueRulingAsync(ArbitrationRuling ruling, CancellationToken ct = default);
    Task<ArbitrationRuling> AppealRulingAsync(Guid rulingId, Guid appealDisputeId, CancellationToken ct = default);
    Task<RulingOrder> RecordOrderComplianceAsync(Guid rulingId, Guid orderId, string evidence, CancellationToken ct = default);
    
    Task<EnforcementAction> InitiateEnforcementAsync(Guid rulingId, EnforcementAction action, CancellationToken ct = default);
    Task<EnforcementAction> ExecuteEnforcementAsync(Guid actionId, string result, CancellationToken ct = default);
}

/// <summary>
/// Service for managing the Systemic Insurance Fund.
/// </summary>
public interface ISystemicInsuranceFundService
{
    Task<SystemicInsuranceFund> GetFundAsync(Guid id, CancellationToken ct = default);
    Task<SystemicInsuranceFund> CreateFundAsync(SystemicInsuranceFund fund, CancellationToken ct = default);
    Task<SystemicInsuranceFund> UpdateFundValuationAsync(Guid fundId, CancellationToken ct = default);
    
    Task<InsuranceCoverage> GetCoverageAsync(Guid id, CancellationToken ct = default);
    Task<InsuranceCoverage> CreateCoverageAsync(InsuranceCoverage coverage, CancellationToken ct = default);
    Task<InsuranceCoverage> UpdateCoverageAsync(InsuranceCoverage coverage, CancellationToken ct = default);
    Task<InsuranceCoverage> DeactivateCoverageAsync(Guid coverageId, CancellationToken ct = default);
    Task<IEnumerable<InsuranceCoverage>> GetActiveCoveragesAsync(Guid fundId, CancellationToken ct = default);
    
    Task<InsuranceContribution> RecordContributionAsync(InsuranceContribution contribution, CancellationToken ct = default);
    Task<InsuranceContribution> MarkContributionPaidAsync(Guid contributionId, string paymentReference, CancellationToken ct = default);
    Task<IEnumerable<InsuranceContribution>> GetContributionsByContributorAsync(string contributorId, CancellationToken ct = default);
    Task<decimal> CalculateContributionDueAsync(string contributorId, string contributorType, CancellationToken ct = default);
    
    Task<InsuranceClaim> GetClaimAsync(Guid id, CancellationToken ct = default);
    Task<InsuranceClaim> FileClaimAsync(InsuranceClaim claim, CancellationToken ct = default);
    Task<InsuranceClaim> AcknowledgeClaimAsync(Guid claimId, CancellationToken ct = default);
    Task<InsuranceClaim> AssessClaimAsync(Guid claimId, string assessorId, string assessorName, string notes, CancellationToken ct = default);
    Task<InsuranceClaim> ApproveClaimAsync(Guid claimId, decimal approvedAmount, CancellationToken ct = default);
    Task<InsuranceClaim> RejectClaimAsync(Guid claimId, string reason, CancellationToken ct = default);
    Task<InsuranceClaim> PayClaimAsync(Guid claimId, decimal amount, CancellationToken ct = default);
    Task<IEnumerable<InsuranceClaim>> GetClaimsByStatusAsync(string status, CancellationToken ct = default);
    
    Task<DefaultWaterfall> GetWaterfallAsync(Guid id, CancellationToken ct = default);
    Task<DefaultWaterfall> CreateWaterfallAsync(DefaultWaterfall waterfall, CancellationToken ct = default);
    Task<WaterfallExecution> ExecuteWaterfallAsync(Guid waterfallId, decimal totalLoss, string triggerEvent, string triggerEntityId, CancellationToken ct = default);
    Task<WaterfallTierExecution> ApproveTierExecutionAsync(Guid executionId, WaterfallTier tier, string approvedBy, CancellationToken ct = default);
    
    Task<PayoutAutomationRule> CreatePayoutRuleAsync(PayoutAutomationRule rule, CancellationToken ct = default);
    Task<bool> EvaluateAutomaticPayoutAsync(Guid claimId, CancellationToken ct = default);
    
    Task<bool> ValidateFundAdequacyAsync(Guid fundId, CancellationToken ct = default);
    Task<decimal> CalculateFundRatioAsync(Guid fundId, CancellationToken ct = default);
}

/// <summary>
/// Service for managing the People's Bank Network.
/// </summary>
public interface IPeoplesBankNetworkService
{
    Task<PeoplesBankNetwork> GetNetworkAsync(Guid id, CancellationToken ct = default);
    Task<PeoplesBankNetwork> CreateNetworkAsync(PeoplesBankNetwork network, CancellationToken ct = default);
    
    Task<NetworkMember> GetMemberAsync(Guid id, CancellationToken ct = default);
    Task<NetworkMember> AddMemberAsync(NetworkMember member, CancellationToken ct = default);
    Task<NetworkMember> UpdateMemberAsync(NetworkMember member, CancellationToken ct = default);
    Task<NetworkMember> SuspendMemberAsync(Guid memberId, string reason, CancellationToken ct = default);
    Task<NetworkMember> ReinstateMemberAsync(Guid memberId, CancellationToken ct = default);
    Task<NetworkMember> TerminateMemberAsync(Guid memberId, string reason, CancellationToken ct = default);
    Task<IEnumerable<NetworkMember>> GetMembersByTypeAsync(Guid networkId, PeoplesBankMemberType type, CancellationToken ct = default);
    Task<IEnumerable<NetworkMember>> GetActiveMembersAsync(Guid networkId, CancellationToken ct = default);
    
    Task<NetworkService> GetServiceAsync(Guid id, CancellationToken ct = default);
    Task<NetworkService> CreateServiceAsync(NetworkService service, CancellationToken ct = default);
    Task<NetworkService> UpdateServiceAsync(NetworkService service, CancellationToken ct = default);
    Task<NetworkService> DeactivateServiceAsync(Guid serviceId, CancellationToken ct = default);
    Task<IEnumerable<NetworkService>> GetActiveServicesAsync(Guid networkId, CancellationToken ct = default);
    
    Task<NetworkSettlement> GetSettlementAsync(Guid id, CancellationToken ct = default);
    Task<NetworkSettlement> InitiateSettlementAsync(NetworkSettlement settlement, CancellationToken ct = default);
    Task<NetworkSettlement> CalculatePositionsAsync(Guid settlementId, CancellationToken ct = default);
    Task<NetworkSettlement> ExecuteSettlementAsync(Guid settlementId, CancellationToken ct = default);
    Task<NetworkSettlement> CompleteSettlementAsync(Guid settlementId, CancellationToken ct = default);
    Task<NetworkSettlement> FailSettlementAsync(Guid settlementId, string reason, CancellationToken ct = default);
    
    Task<NetworkAgreement> GetAgreementAsync(Guid id, CancellationToken ct = default);
    Task<NetworkAgreement> CreateAgreementAsync(NetworkAgreement agreement, CancellationToken ct = default);
    Task<NetworkAgreement> SignAgreementAsync(Guid agreementId, AgreementSignature signature, CancellationToken ct = default);
    Task<NetworkAgreement> TerminateAgreementAsync(Guid agreementId, string reason, CancellationToken ct = default);
    
    Task<CorrespondentRelationship> EstablishCorrespondentRelationshipAsync(CorrespondentRelationship relationship, CancellationToken ct = default);
    Task<CorrespondentRelationship> TerminateCorrespondentRelationshipAsync(Guid relationshipId, CancellationToken ct = default);
    Task<IEnumerable<CorrespondentRelationship>> GetCorrespondentRelationshipsAsync(Guid memberId, CancellationToken ct = default);
}

/// <summary>
/// Service for enforcing constitutional invariants across all sovereign modules.
/// </summary>
public interface IConstitutionalEnforcementService
{
    Task<bool> ValidateInvariantAsync(ConstitutionalInvariant invariant, object context, CancellationToken ct = default);
    Task<bool> ValidateAllInvariantsAsync(object context, CancellationToken ct = default);
    Task<ConstitutionalEvent> RecordViolationAsync(ConstitutionalInvariant invariant, string description, string evidence, CancellationToken ct = default);
    Task<bool> EnforceDualControlAsync(string operationType, string initiatorId, string approverId, CancellationToken ct = default);
    Task<bool> EnforceRecognitionNotSettlementAsync(Guid transactionId, CancellationToken ct = default);
    Task<bool> EnforceNoSettlementWithoutFinalityAsync(Guid transactionId, CancellationToken ct = default);
    Task<bool> EnforceTreasuryCannotCompelIssuanceAsync(Guid treasuryId, Guid centralBankId, CancellationToken ct = default);
    Task<bool> EnforceAuditAuthorityInviolableAsync(Guid auditAuthorityId, CancellationToken ct = default);
    Task<bool> EnforcePublicRepositoryImmutableAsync(string repositoryHash, CancellationToken ct = default);
}
