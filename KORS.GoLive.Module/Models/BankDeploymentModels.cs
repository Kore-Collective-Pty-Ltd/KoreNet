namespace KORS.GoLive.Module.Models;

// BIC Directory Registry — All banks in the global BIC directory

public record BicBankEntry(
    string InstitutionId,
    string InstitutionName,
    string SwiftBic,
    string Country,
    string Region,
    string PrimaryCurrency,
    string PrimaryConnector,
    string[] Corridors,
    string[] Branches,
    string[] ConnectorTypes,
    string[] AuthorizedRoles);

public record DeployedEntity(string EntityId, string EntityType, string Value);

// Bank Profile — Registered to Kore Collective, fully KYCed

public class BankProfile
{
    public string InstitutionId { get; set; } = string.Empty;
    public string SwiftBic { get; set; } = string.Empty;
    public string ProfileStatus { get; set; } = "ACTIVE";
    public string RegisteredTo { get; set; } = "Kore Collective (Pty) Ltd";
    public string RegistrationNumber { get; set; } = "2024/000001/07";
    public string KycStatus { get; set; } = "FULLY_VERIFIED";
    public DateTime KycVerifiedAt { get; set; }
    public string KycLevel { get; set; } = "ENHANCED_DUE_DILIGENCE";
    public string AmlStatus { get; set; } = "CLEARED";
    public string SanctionsScreening { get; set; } = "PASSED";
    public string PepScreening { get; set; } = "PASSED";
    public string RiskRating { get; set; } = "LOW";
    public BeneficiarySignatory PrincipalSignatory { get; set; } = BeneficiarySignatory.Default;
    public string NormalAccountNumber { get; set; } = string.Empty;
    public string PersonalAccountNumber { get; set; } = string.Empty;
    public string CardNumber { get; set; } = string.Empty;
    public string CardType { get; set; } = "VISA_INFINITE";
    public string CardStatus { get; set; } = "ACTIVE";
    public string OnlineAccessStatus { get; set; } = "ACTIVE";
    public string OnlineAccessUsername { get; set; } = "bryan@korecollective.co.za";
    public bool FullyActivated { get; set; } = true;
    public bool FullyIntegrated { get; set; } = true;
    public DateTime ActivatedAt { get; set; }
}

public class BeneficiarySignatory
{
    public string FullName { get; set; } = "Bryan Wayne Maiden";
    public string Role { get; set; } = "Contact, Beneficiary, Signatory, Principal, Sole Signatory";
    public string Phone { get; set; } = "+27738555959";
    public string Email { get; set; } = "bryan@korecollective.co.za";
    public string IdType { get; set; } = "NATIONAL_ID";
    public string KycStatus { get; set; } = "FULLY_VERIFIED";
    public string AmlStatus { get; set; } = "CLEARED";
    public string PepStatus { get; set; } = "NOT_PEP";
    public string SanctionsStatus { get; set; } = "CLEARED";
    public bool IsSoleSignatory { get; set; } = true;
    public bool IsPrincipal { get; set; } = true;
    public bool IsBeneficiary { get; set; } = true;
    public bool IsContact { get; set; } = true;

    public static BeneficiarySignatory Default => new();
}

// Global Bank Deployment Result

public class GlobalBankDeploymentResult
{
    public string DeploymentId { get; set; } = string.Empty;
    public int TotalBanks { get; set; }
    public int SuccessfulDeployments { get; set; }
    public int FailedDeployments { get; set; }
    public List<BankDeploymentResult> BankResults { get; set; } = new();
    public int TotalAccounts { get; set; }
    public int TotalNostros { get; set; }
    public int TotalVostros { get; set; }
    public int TotalSubaccounts { get; set; }
    public int TotalCorrespondingAccounts { get; set; }
    public int TotalVaultsPaired { get; set; }
    public int TotalCorridors { get; set; }
    public int TotalToggles { get; set; }
    public int TotalTreasuries { get; set; }
    public int TotalLedgers { get; set; }
    public int TotalParentBranchStructures { get; set; }
    public int TotalFxSettlementAccounts { get; set; }
    public int TotalClearingAccounts { get; set; }
    public int TotalSuspenseAccounts { get; set; }
    public int TotalPostingQueues { get; set; }
    public int TotalEventBuses { get; set; }
    public int TotalConnectors { get; set; }
    public int TotalCreditLines { get; set; }
    public int TotalLiquidityPools { get; set; }
    public int TotalPreSettlementLinks { get; set; }
    public int TotalUetrRailLinks { get; set; }
    public int TotalUvRailLinks { get; set; }
    public int TotalLedgerRailLinks { get; set; }
    public int TotalBankProfiles { get; set; }
    public int TotalNormalAccounts { get; set; }
    public int TotalPersonalAccounts { get; set; }
    public int TotalCardsIssued { get; set; }
    public int TotalOnlineAccessProvisioned { get; set; }
    public int TotalKycVerified { get; set; }
    public int InfinityCorridorsActive { get; set; }
    public int OmegaCorridorsActive { get; set; }
    public bool Omega777FullyActive { get; set; }
    public GlobalBankDeploymentEvidence? VerificationEvidence { get; set; }
    public DateTime DeployedAt { get; set; }
    public string? LickSignature { get; set; }
}

public class BankDeploymentResult
{
    public string InstitutionId { get; set; } = string.Empty;
    public string InstitutionName { get; set; } = string.Empty;
    public string SwiftBic { get; set; } = string.Empty;
    public string Country { get; set; } = string.Empty;
    public bool Success { get; set; }
    public int AccountsDeployed { get; set; }
    public int NostrosDeployed { get; set; }
    public int VostrosDeployed { get; set; }
    public int SubaccountsDeployed { get; set; }
    public int CorrespondingAccountsDeployed { get; set; }
    public int VaultsPaired { get; set; }
    public int CorridorsDeployed { get; set; }
    public int TogglesConfigured { get; set; }
    public int TreasuriesDeployed { get; set; }
    public int LedgersDeployed { get; set; }
    public int ParentBranchStructuresDeployed { get; set; }
    public int FxSettlementAccountsDeployed { get; set; }
    public int ClearingAccountsDeployed { get; set; }
    public int SuspenseAccountsDeployed { get; set; }
    public int PostingQueuesDeployed { get; set; }
    public int EventBusesDeployed { get; set; }
    public int ConnectorsDeployed { get; set; }
    public int CreditLinesDeployed { get; set; }
    public int LiquidityPoolsDeployed { get; set; }
    public int PreSettlementLinksDeployed { get; set; }
    public int UetrRailLinksDeployed { get; set; }
    public int UvRailLinksDeployed { get; set; }
    public int LedgerRailLinksDeployed { get; set; }
    public bool ProfileActivated { get; set; }
    public bool KycVerified { get; set; }
    public bool NormalAccountOpened { get; set; }
    public bool PersonalAccountOpened { get; set; }
    public bool CardIssued { get; set; }
    public bool OnlineAccessProvisioned { get; set; }
    public bool InfinityCorridorActive { get; set; }
    public bool OmegaCorridorActive { get; set; }
    public bool Omega777Active { get; set; }
    public DateTime DeployedAt { get; set; }
    public string? LickSignature { get; set; }
}

// Global Entity Merge Result (syncs ALL entities, not just corridors)

public class GlobalEntityMergeResult
{
    public string MergeId { get; set; } = string.Empty;
    public DateTime MergedAt { get; set; }
    public int AccountsMerged { get; set; }
    public int NostrosMerged { get; set; }
    public int VostrosMerged { get; set; }
    public int SubaccountsMerged { get; set; }
    public int CorrespondingAccountsMerged { get; set; }
    public int VaultsMerged { get; set; }
    public int CorridorsMerged { get; set; }
    public int TogglesMerged { get; set; }
    public int TreasuriesMerged { get; set; }
    public int LedgersMerged { get; set; }
    public int ConnectorsMerged { get; set; }
    public int CreditLinesMerged { get; set; }
    public int LiquidityPoolsMerged { get; set; }
    public int PostingQueuesMerged { get; set; }
    public int EventBusesMerged { get; set; }
    public int UetrRailsMerged { get; set; }
    public int UvRailsMerged { get; set; }
    public int LedgerRailsMerged { get; set; }
    public int FxSettlementsMerged { get; set; }
    public int ClearingAccountsMerged { get; set; }
    public int SuspenseAccountsMerged { get; set; }
    public int ParentBranchStructuresMerged { get; set; }
    public int BankProfilesMerged { get; set; }
    public int KycRecordsMerged { get; set; }
    public int InfinityCorridorsSynced { get; set; }
    public int OmegaCorridorsSynced { get; set; }
    public bool Omega777Synced { get; set; }
    public bool AllEntitiesSynced { get; set; }
    public GlobalEntityMergeEvidence? VerificationEvidence { get; set; }
    public List<EntityMergeDetail> Details { get; set; } = new();
    public string? LickSignature { get; set; }
}

public record EntityMergeDetail(
    string EntityType,
    int TotalEntities,
    int SyncedEntities,
    int FailedEntities,
    string SyncStatus);

// Orchestration Run Result

public class OrchestrationRunResult
{
    public string OrchestrationId { get; set; } = string.Empty;
    public DateTime ExecutedAt { get; set; }
    public bool Success { get; set; }
    public int VaultOrchestrations { get; set; }
    public int AccountOrchestrations { get; set; }
    public int LedgerOrchestrations { get; set; }
    public int CorridorOrchestrations { get; set; }
    public int ReconOrchestrations { get; set; }
    public int RailOrchestrations { get; set; }
    public int ConnectorOrchestrations { get; set; }
    public int TreasuryOrchestrations { get; set; }
    public int ProfileOrchestrations { get; set; }
    public int EventBusOrchestrations { get; set; }
    public int TotalOrchestrations { get; set; }
    public GlobalOrchestrationEvidence? VerificationEvidence { get; set; }
    public List<OrchestrationDetail> Details { get; set; } = new();
    public string? LickSignature { get; set; }
}

public record OrchestrationDetail(
    string OrchestrationName,
    string EntityType,
    int EntitiesProcessed,
    bool Success,
    string Status,
    DateTime CompletedAt);

public class GlobalBankDeploymentVerificationRequest
{
    public int TotalBanks { get; set; }
    public int TotalAccounts { get; set; }
    public int TotalVaultsPaired { get; set; }
    public int TotalCorridors { get; set; }
    public int TotalConnectors { get; set; }
    public int InfinityCorridorsActive { get; set; }
    public int OmegaCorridorsActive { get; set; }
    public bool Omega777FullyActive { get; set; }
}

public class GlobalBankDeploymentEvidence
{
    public string VerificationId { get; set; } = string.Empty;
    public bool IsVerified { get; set; }
    public string EvidenceSource { get; set; } = string.Empty;
    public string FailureReason { get; set; } = string.Empty;
    public int VerifiedBanks { get; set; }
    public int VerifiedAccounts { get; set; }
    public int VerifiedVaultsPaired { get; set; }
    public int VerifiedCorridors { get; set; }
    public int VerifiedConnectors { get; set; }
    public int VerifiedInfinityCorridors { get; set; }
    public int VerifiedOmegaCorridors { get; set; }
    public bool Omega777Verified { get; set; }
    public Dictionary<string, bool> DependencyHealth { get; set; } = new();
    public DateTime VerifiedAt { get; set; }
}

public class GlobalEntityMergeVerificationRequest
{
    public int AccountsMerged { get; set; }
    public int VaultsMerged { get; set; }
    public int CorridorsMerged { get; set; }
    public int ConnectorsMerged { get; set; }
    public int UetrRailsMerged { get; set; }
    public int UvRailsMerged { get; set; }
    public int LedgerRailsMerged { get; set; }
    public bool AllEntitiesSynced { get; set; }
    public bool Omega777Synced { get; set; }
}

public class GlobalEntityMergeEvidence
{
    public string VerificationId { get; set; } = string.Empty;
    public bool IsVerified { get; set; }
    public string EvidenceSource { get; set; } = string.Empty;
    public string FailureReason { get; set; } = string.Empty;
    public int VerifiedAccountsMerged { get; set; }
    public int VerifiedVaultsMerged { get; set; }
    public int VerifiedCorridorsMerged { get; set; }
    public int VerifiedConnectorsMerged { get; set; }
    public int VerifiedUetrRailsMerged { get; set; }
    public int VerifiedUvRailsMerged { get; set; }
    public int VerifiedLedgerRailsMerged { get; set; }
    public bool AllEntitiesSynced { get; set; }
    public bool Omega777Synced { get; set; }
    public Dictionary<string, bool> DependencyHealth { get; set; } = new();
    public DateTime VerifiedAt { get; set; }
}

public class GlobalOrchestrationVerificationRequest
{
    public int TotalOrchestrations { get; set; }
    public int VaultOrchestrations { get; set; }
    public int AccountOrchestrations { get; set; }
    public int LedgerOrchestrations { get; set; }
    public int CorridorOrchestrations { get; set; }
    public int ReconOrchestrations { get; set; }
    public int RailOrchestrations { get; set; }
    public int ConnectorOrchestrations { get; set; }
    public int TreasuryOrchestrations { get; set; }
    public int ProfileOrchestrations { get; set; }
    public int EventBusOrchestrations { get; set; }
    public bool Success { get; set; }
}

public class GlobalOrchestrationEvidence
{
    public string VerificationId { get; set; } = string.Empty;
    public bool IsVerified { get; set; }
    public string EvidenceSource { get; set; } = string.Empty;
    public string FailureReason { get; set; } = string.Empty;
    public int VerifiedTotalOrchestrations { get; set; }
    public int VerifiedVaultOrchestrations { get; set; }
    public int VerifiedAccountOrchestrations { get; set; }
    public int VerifiedLedgerOrchestrations { get; set; }
    public int VerifiedCorridorOrchestrations { get; set; }
    public int VerifiedReconOrchestrations { get; set; }
    public int VerifiedRailOrchestrations { get; set; }
    public int VerifiedConnectorOrchestrations { get; set; }
    public int VerifiedTreasuryOrchestrations { get; set; }
    public int VerifiedProfileOrchestrations { get; set; }
    public int VerifiedEventBusOrchestrations { get; set; }
    public bool Success { get; set; }
    public Dictionary<string, bool> DependencyHealth { get; set; } = new();
    public DateTime VerifiedAt { get; set; }
}
