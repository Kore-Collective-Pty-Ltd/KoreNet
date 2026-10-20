using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace KoreNet.API.Models;

/// <summary>
/// PostgreSQL entity for persisting the full global BIC directory (~45,000 banks).
/// Each row = one bank/institution with full topology, all 12 banking overlays,
/// 3 omega layers, 27+ rails, all corridors (Infinity/Omega/Omega777),
/// all toggles, validations, messaging, compliance, institutional registrations
/// (AFRA, ACB, central banks, UAK, KoreNation, KoreNow, Life, Clearing House,
/// World Bank, IMF, BIS, UN, Vatican, NATO, AFRA-AID, regulatory bodies, ISOs),
/// mesh networks, sovereignty, ecosystem modules (Sahara, Sahara Sands, RRR,
/// Afri Commodity Nexus, Satoshi, Telecommunications, Clusters, Sovereign Clouds),
/// personas (LaVinci, Codex, Bryan, Lara), agents, ops, GBCC autonomous control.
/// </summary>
[Table("bic_directory")]
public class BicDirectoryEntity
{
    [Key]
    [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
    public long Id { get; set; }

    [Required] [MaxLength(20)]
    public string InstitutionId { get; set; } = string.Empty;

    [Required] [MaxLength(256)]
    public string InstitutionName { get; set; } = string.Empty;

    [Required] [MaxLength(11)]
    public string SwiftBic { get; set; } = string.Empty;

    [Required] [MaxLength(10)]
    public string Country { get; set; } = string.Empty;

    [Required] [MaxLength(5)]
    public string Region { get; set; } = string.Empty;

    [Required] [MaxLength(10)]
    public string PrimaryCurrency { get; set; } = string.Empty;

    [Required] [MaxLength(100)]
    public string PrimaryConnector { get; set; } = string.Empty;

    [Column(TypeName = "nvarchar(max)")]
    public string Corridors { get; set; } = "[]";

    [Column(TypeName = "nvarchar(max)")]
    public string Branches { get; set; } = "[]";

    [Column(TypeName = "nvarchar(max)")]
    public string ConnectorTypes { get; set; } = "[]";

    [Column(TypeName = "nvarchar(max)")]
    public string AuthorizedRoles { get; set; } = "[]";

    // --- Profile ---
    [MaxLength(50)] public string ProfileStatus { get; set; } = "ACTIVE";
    [MaxLength(256)] public string RegisteredTo { get; set; } = "Kore Collective (Pty) Ltd";
    [MaxLength(50)] public string RegistrationNumber { get; set; } = "2024/000001/07";

    // --- KYC / AML / Sanctions / PEP ---
    [MaxLength(50)] public string KycStatus { get; set; } = "FULLY_VERIFIED";
    [MaxLength(50)] public string KycLevel { get; set; } = "ENHANCED_DUE_DILIGENCE";
    [MaxLength(50)] public string AmlStatus { get; set; } = "CLEARED";
    [MaxLength(50)] public string SanctionsScreening { get; set; } = "PASSED";
    [MaxLength(50)] public string PepScreening { get; set; } = "PASSED";
    [MaxLength(20)] public string RiskRating { get; set; } = "LOW";

    // --- Signatory ---
    [MaxLength(256)] public string PrincipalSignatoryName { get; set; } = "Bryan Wayne Maiden";
    [MaxLength(256)] public string PrincipalSignatoryRole { get; set; } = "Contact, Beneficiary, Signatory, Principal, Sole Signatory";
    [MaxLength(50)] public string PrincipalSignatoryPhone { get; set; } = "+27738555959";
    [MaxLength(256)] public string PrincipalSignatoryEmail { get; set; } = "bryan@korecollective.co.za";
    public bool IsSoleSignatory { get; set; } = true;

    // --- Accounts ---
    [MaxLength(100)] public string NormalAccountNumber { get; set; } = string.Empty;
    [MaxLength(100)] public string PersonalAccountNumber { get; set; } = string.Empty;
    [MaxLength(30)] public string CardNumber { get; set; } = string.Empty;
    [MaxLength(30)] public string CardType { get; set; } = "VISA_INFINITE";
    [MaxLength(20)] public string CardStatus { get; set; } = "ACTIVE";
    [MaxLength(20)] public string OnlineAccessStatus { get; set; } = "ACTIVE";
    [MaxLength(256)] public string OnlineAccessUsername { get; set; } = "bryan@korecollective.co.za";

    // === OVERLAY 1: COMPLIANCE ===
    [MaxLength(100)] public string ComplianceLevel { get; set; } = "FULL";
    [Column(TypeName = "nvarchar(max)")] public string ComplianceFrameworks { get; set; } = "[\"FIC_ACT\",\"FATF\",\"AMLD6\",\"BSA_AML\"]";
    [Column(TypeName = "nvarchar(max)")] public string SanctionsLists { get; set; } = "[\"OFAC\",\"EU_SANCTIONS\",\"UN_SANCTIONS\",\"UK_SANCTIONS\"]";
    [Column(TypeName = "nvarchar(max)")] public string BlockedCountries { get; set; } = "[]";

    // === OVERLAY 2: RISK ===
    [MaxLength(30)] public string RiskClassification { get; set; } = "LOW";
    public bool EarlyEscalationEnabled { get; set; } = true;
    public int SlaPostingMaxHours { get; set; } = 4;

    // === OVERLAY 3: LIQUIDITY ===
    [Column(TypeName = "decimal(38,18)")] public decimal WeeklyLimit { get; set; }
    [Column(TypeName = "decimal(38,18)")] public decimal DailyLimit { get; set; }
    [Column(TypeName = "decimal(38,18)")] public decimal SingleTransactionLimit { get; set; }
    public int MultiSigThreshold { get; set; } = 1;

    // === OVERLAY 4: FX ===
    [MaxLength(100)] public string FxSettlementAccount { get; set; } = string.Empty;
    [MaxLength(10)] public string FxBaseCurrency { get; set; } = string.Empty;
    [Column(TypeName = "nvarchar(max)")] public string FxSupportedCurrencies { get; set; } = "[]";

    // === OVERLAY 5: SETTLEMENT ===
    [MaxLength(30)] public string SettlementWindow { get; set; } = "T+0";
    [MaxLength(10)] public string CutoffTime { get; set; } = "23:59";
    [MaxLength(50)] public string Timezone { get; set; } = "UTC";
    public bool UniversalSettlementEnabled { get; set; } = true;

    // === OVERLAY 6: CORRIDOR ===
    public bool InfinityCorridorActive { get; set; } = true;
    public bool OmegaCorridorActive { get; set; } = true;
    public bool Omega777Active { get; set; } = true;
    public bool CrossBorderCorridorActive { get; set; } = true;
    public bool DomesticCorridorActive { get; set; } = true;
    public bool FxCorridorActive { get; set; } = true;
    [Column(TypeName = "nvarchar(max)")] public string ActiveCorridorIds { get; set; } = "[]";

    // === OVERLAY 7: TREASURY ===
    [MaxLength(100)] public string TreasuryDebitSource { get; set; } = string.Empty;
    [MaxLength(100)] public string TreasuryFallbackSource { get; set; } = string.Empty;
    [Column(TypeName = "decimal(38,18)")] public decimal OverdraftLimit { get; set; }
    [MaxLength(30)] public string VaultType { get; set; } = "SOVEREIGN";

    // === OVERLAY 8: CARD ===
    public bool CardIssuanceEnabled { get; set; } = true;
    [MaxLength(50)] public string CardNetwork { get; set; } = "VISA";
    [MaxLength(50)] public string CardTier { get; set; } = "INFINITE";

    // === OVERLAY 9: DIGITAL ===
    public bool MobileAccessEnabled { get; set; } = true;
    public bool ApiAccessEnabled { get; set; } = true;
    public bool OpenBankingEnabled { get; set; } = true;

    // === OVERLAY 10: REGULATORY ===
    [Column(TypeName = "nvarchar(max)")] public string Regulators { get; set; } = "[]";
    [Column(TypeName = "nvarchar(max)")] public string RegulatoryRoutingMatrix { get; set; } = "{}";
    [Column(TypeName = "nvarchar(max)")] public string IsoStandards { get; set; } = "[\"ISO20022\",\"ISO8583\",\"ISO9362\",\"ISO4217\",\"ISO3166\",\"ISO13616\"]";

    // === OVERLAY 11: AML/KYC ===
    [MaxLength(50)] public string AmlComplianceFramework { get; set; } = "FATF";
    [Column(TypeName = "nvarchar(max)")] public string AmlRequirements { get; set; } = "[]";
    public bool EnhancedDueDiligence { get; set; } = true;
    public bool TransactionMonitoringActive { get; set; } = true;
    public bool SuspiciousActivityReportingActive { get; set; } = true;

    // === OVERLAY 12: SWIFT GPI ===
    public bool SwiftGpiEnabled { get; set; } = true;
    public bool UetrSearchable { get; set; } = true;
    public bool UetrClaimable { get; set; } = true;
    public bool GpiTrackerEnabled { get; set; } = true;
    [MaxLength(50)] public string UetrFormat { get; set; } = "UUID_V4_LOWERCASE_HYPHENATED";

    // === OMEGA LAYER 1: IDENTITY ===
    public bool OmegaIdentityActive { get; set; } = true;
    [MaxLength(256)] public string SovereignIdentityId { get; set; } = string.Empty;

    // === OMEGA LAYER 2: MANDATE ===
    public bool OmegaMandateActive { get; set; } = true;
    [MaxLength(100)] public string MandateVersion { get; set; } = "7.7.7";
    [MaxLength(256)] public string MandateAuthority { get; set; } = "Sole Signatory, Mandate Holder, Beneficiary";

    // === OMEGA LAYER 3: TRUST ===
    public bool OmegaTrustActive { get; set; } = true;
    [MaxLength(100)] public string TrustChainId { get; set; } = string.Empty;
    public bool GovernanceLayerActive { get; set; } = true;

    // === RAILS (27+ payment rails permanently syncing) ===
    [Column(TypeName = "nvarchar(max)")] public string ActiveRails { get; set; } = "[]";
    public bool PermanentRailSyncEnabled { get; set; } = true;
    public bool SupportsSWIFT { get; set; } = true;
    public bool SupportsRTGS { get; set; }
    public bool SupportsSAMOS { get; set; }
    public bool SupportsSASWITCH { get; set; }
    public bool SupportsEFT { get; set; }
    public bool SupportsSEPA { get; set; }
    public bool SupportsCHAPS { get; set; }
    public bool SupportsFEDWIRE { get; set; }
    public bool SupportsACH { get; set; }
    public bool SupportsTARGET2 { get; set; }
    public bool SupportsFPS { get; set; }
    public bool SupportsPASA { get; set; }
    public bool SupportsPIX { get; set; }
    public bool SupportsUPI { get; set; }
    public bool SupportsFEDNOW { get; set; }
    public bool SupportsCHIPS { get; set; }
    public bool SupportsBACS { get; set; }
    public bool SupportsCASS { get; set; }
    public bool SupportsRIX { get; set; }
    public bool SupportsBANKGIROT { get; set; }
    public bool SupportsKRONOS2 { get; set; }
    public bool SupportsSUMCLEARING { get; set; }
    public bool SupportsPOPS { get; set; }
    public bool SupportsIPCC { get; set; }
    public bool SupportsSICOI { get; set; }
    public bool SupportsHERMES { get; set; }
    public bool SupportsSORBNET2 { get; set; }
    public bool SupportsELIXIR { get; set; }
    public bool SupportsBLIK { get; set; }
    public bool SupportsCERTIS { get; set; }
    public bool SupportsVIBER { get; set; }

    // === TOGGLES ===
    [Column(TypeName = "nvarchar(max)")] public string Toggles { get; set; } = "{}";
    public int TogglesConfigured { get; set; }
    public bool AutomationOverrideEnabled { get; set; } = true;
    public bool NarrativeSuppressionEnabled { get; set; }

    // === VALIDATIONS ===
    public bool ClearingValidationEnabled { get; set; } = true;
    public bool RailValidationEnabled { get; set; } = true;
    public bool LedgerValidationEnabled { get; set; } = true;
    public bool ReconciliationValidationEnabled { get; set; } = true;
    public bool PasaRailCrossingRequired { get; set; }

    // === MESSAGING ===
    public bool Iso20022Enabled { get; set; } = true;
    public bool SwiftMtEnabled { get; set; } = true;
    public bool EventBusEnabled { get; set; } = true;
    public bool UllBroadcastEnabled { get; set; } = true;
    public bool Mt199NotificationsEnabled { get; set; } = true;
    [Column(TypeName = "nvarchar(max)")] public string MessagingProtocols { get; set; } = "[\"ISO20022\",\"SWIFT_MT\",\"SWIFT_MX\",\"FIN\",\"MT199\"]";

    // === INSTITUTIONAL REGISTRATIONS ===
    public bool AfraRegistered { get; set; } = true;
    public bool AcbRegistered { get; set; } = true;
    public bool CentralBankRegistered { get; set; } = true;
    public bool UnitedAfricanKingdomRegistered { get; set; } = true;
    public bool KoreNationRegistered { get; set; } = true;
    public bool KoreNowActive { get; set; } = true;
    public bool LifeActive { get; set; } = true;
    public bool ClearingHouseRegistered { get; set; } = true;
    public bool WorldBankRegistered { get; set; } = true;
    public bool ImfRegistered { get; set; } = true;
    public bool BisRegistered { get; set; } = true;
    public bool UnRegistered { get; set; } = true;
    public bool VaticanRegistered { get; set; } = true;
    public bool NatoRegistered { get; set; } = true;
    public bool AfraAidActive { get; set; } = true;
    public bool EuroclearRegistered { get; set; } = true;
    public bool ClearstreamRegistered { get; set; } = true;
    public bool BinanceRegistered { get; set; } = true;
    [MaxLength(100)] public string EuroclearParticipantId { get; set; } = string.Empty;
    [MaxLength(100)] public string ClearstreamParticipantId { get; set; } = string.Empty;
    [Column(TypeName = "nvarchar(max)")] public string RegulatoryBodiesRegistered { get; set; } = "[]";
    [Column(TypeName = "nvarchar(max)")] public string IsoRegistrations { get; set; } = "[]";

    // === SOVEREIGNTY ===
    public bool KoreNationSovereigntyRegistered { get; set; } = true;
    [MaxLength(256)] public string SovereigntyJurisdiction { get; set; } = string.Empty;

    // === MESH & SATELLITE ===
    public bool KoreMeshActive { get; set; } = true;
    public bool GlobalMeshMassActive { get; set; } = true;
    public bool KoreSatelliteNetworkActive { get; set; } = true;
    public bool GlobalInfinityMeshActive { get; set; } = true;

    // === ECOSYSTEM MODULES ===
    public bool SaharaActive { get; set; } = true;
    public bool SaharaSandsActive { get; set; } = true;
    public bool RrrActive { get; set; } = true;
    public bool AfriCommodityNexusActive { get; set; }
    public bool SatoshiActive { get; set; }
    public bool TelecommunicationsNetworkActive { get; set; } = true;

    // === CLUSTERS & SOVEREIGN CLOUDS ===
    [Column(TypeName = "nvarchar(max)")] public string ActiveClusters { get; set; } = "[]";
    public bool AllRegionalClustersActive { get; set; } = true;
    public bool SovereignCloudActive { get; set; } = true;

    // === PERSONAS & AGENTS & OPS ===
    public bool LaVinciActive { get; set; } = true;
    public bool CodexActive { get; set; } = true;
    public bool BryanPersonaActive { get; set; } = true;
    public bool LaraPersonaActive { get; set; } = true;
    public bool AllAgentsActive { get; set; } = true;
    public bool AllOpsActive { get; set; } = true;
    public bool GbccAutonomousControl { get; set; }

    // === DEPLOYMENT STATE ===
    public bool FullyActivated { get; set; }
    public bool FullyIntegrated { get; set; }
    public bool TopologyHydrated { get; set; }
    public bool DeploymentComplete { get; set; }
    public bool PreGenesisComplete { get; set; }
    public bool GenesisComplete { get; set; }
    public bool PostGenesisComplete { get; set; }
    public bool RemediationComplete { get; set; }
    public bool SweepComplete { get; set; }
    public bool GlobalEndStateAchieved { get; set; }
    public bool NotificationsSent { get; set; }

    public DateTime? ActivatedAt { get; set; }
    public DateTime? DeployedAt { get; set; }
    public DateTime? HydratedAt { get; set; }
    public DateTime? PreGenesisCompletedAt { get; set; }
    public DateTime? GenesisCompletedAt { get; set; }
    public DateTime? PostGenesisCompletedAt { get; set; }
    public DateTime? RemediationCompletedAt { get; set; }
    public DateTime? SweepCompletedAt { get; set; }
    public DateTime? GlobalEndStateAt { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Per-bank deployment results with all structure counts, activation flags,
/// institutional registrations, mesh, ecosystem, personas, GBCC.
/// </summary>
[Table("bank_deployments")]
public class BankDeploymentEntity
{
    [Key]
    [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
    public long Id { get; set; }

    [Required] [MaxLength(20)]
    public string InstitutionId { get; set; } = string.Empty;

    [Required] [MaxLength(256)]
    public string InstitutionName { get; set; } = string.Empty;

    [Required] [MaxLength(11)]
    public string SwiftBic { get; set; } = string.Empty;

    [Required] [MaxLength(10)]
    public string Country { get; set; } = string.Empty;

    public bool Success { get; set; }

    // --- Deployed structure counts ---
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
    public int RailsActivated { get; set; }
    public int OverlaysApplied { get; set; }

    // --- Activation flags ---
    public bool ProfileActivated { get; set; }
    public bool KycVerified { get; set; }
    public bool NormalAccountOpened { get; set; }
    public bool PersonalAccountOpened { get; set; }
    public bool CardIssued { get; set; }
    public bool OnlineAccessProvisioned { get; set; }
    public bool InfinityCorridorActive { get; set; }
    public bool OmegaCorridorActive { get; set; }
    public bool Omega777Active { get; set; }
    public bool AllRailsSynced { get; set; }
    public bool AllOverlaysApplied { get; set; }
    public bool AllValidationsActive { get; set; }
    public bool AllMessagingActive { get; set; }
    public bool AllComplianceActive { get; set; }

    // --- Institutional registrations ---
    public bool AfraRegistered { get; set; }
    public bool AcbRegistered { get; set; }
    public bool CentralBankRegistered { get; set; }
    public bool KoreNationSovereigntyRegistered { get; set; }
    public bool WorldBankRegistered { get; set; }
    public bool ImfRegistered { get; set; }
    public bool BisRegistered { get; set; }
    public bool UnRegistered { get; set; }
    public bool VaticanRegistered { get; set; }
    public bool NatoRegistered { get; set; }
    public bool AfraAidActive { get; set; }
    public bool LifeActive { get; set; }
    public bool ClearingHouseRegistered { get; set; }

    // --- Mesh, Ecosystem, Personas ---
    public bool KoreMeshActive { get; set; }
    public bool GlobalInfinityMeshActive { get; set; }
    public bool SatoshiActive { get; set; }
    public bool TelecommunicationsActive { get; set; }
    public bool SovereignCloudActive { get; set; }
    public bool AllPersonasActive { get; set; }
    public bool AllAgentsActive { get; set; }
    public bool GbccAutonomousControl { get; set; }

    [MaxLength(256)] public string? LickSignature { get; set; }
    [MaxLength(100)] public string? DeploymentId { get; set; }

    public DateTime DeployedAt { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Global deployment run -- aggregated metrics across all ~45K banks.
/// Lifecycle flags: pre-genesis, genesis, post-genesis, remediation, sweep, GBCC handover, notifications.
/// </summary>
[Table("global_deployment_runs")]
public class GlobalDeploymentRunEntity
{
    [Key]
    [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
    public long Id { get; set; }

    [Required] [MaxLength(100)]
    public string DeploymentId { get; set; } = string.Empty;

    public int TotalBanks { get; set; }
    public int SuccessfulDeployments { get; set; }
    public int FailedDeployments { get; set; }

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
    public int TotalConnectors { get; set; }
    public int TotalCreditLines { get; set; }
    public int TotalLiquidityPools { get; set; }
    public int TotalUetrRailLinks { get; set; }
    public int TotalUvRailLinks { get; set; }
    public int TotalLedgerRailLinks { get; set; }
    public int TotalBankProfiles { get; set; }
    public int TotalCardsIssued { get; set; }
    public int TotalOnlineAccessProvisioned { get; set; }
    public int TotalKycVerified { get; set; }
    public int TotalRailsActivated { get; set; }
    public int TotalOverlaysApplied { get; set; }

    // --- Global activation flags ---
    public bool Omega777FullyActive { get; set; }
    public bool InfinityFullyActive { get; set; }
    public bool OmegaFullyActive { get; set; }
    public bool AllInstitutionalRegistrationsComplete { get; set; }
    public bool KoreNationSovereigntyGlobal { get; set; }
    public bool AfraAidActive { get; set; }
    public bool LifeActive { get; set; }
    public bool ClearingHouseActive { get; set; }
    public bool KoreMeshActive { get; set; }
    public bool GlobalInfinityMeshActive { get; set; }
    public bool SatoshiActive { get; set; }
    public bool TelecommunicationsActive { get; set; }
    public bool SovereignCloudActive { get; set; }
    public bool AllPersonasActive { get; set; }
    public bool AllAgentsActive { get; set; }
    public bool GbccAutonomousControl { get; set; }

    // --- Lifecycle flags ---
    public bool PreGenesisTriggered { get; set; }
    public bool GenesisComplete { get; set; }
    public bool PostGenesisComplete { get; set; }
    public bool RemediationComplete { get; set; }
    public bool SweepComplete { get; set; }
    public bool TopologyEndStateAchieved { get; set; }
    public bool NotificationsSent { get; set; }

    [MaxLength(256)] public string? LickSignature { get; set; }

    public DateTime DeployedAt { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}
