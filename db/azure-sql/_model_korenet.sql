IF SCHEMA_ID(N'fabric') IS NULL EXEC(N'CREATE SCHEMA [fabric];');
GO


CREATE TABLE [fabric].[bank_deployments] (
    [Id] bigint NOT NULL IDENTITY,
    [InstitutionId] nvarchar(20) NOT NULL,
    [InstitutionName] nvarchar(256) NOT NULL,
    [SwiftBic] nvarchar(11) NOT NULL,
    [Country] nvarchar(10) NOT NULL,
    [Success] bit NOT NULL,
    [AccountsDeployed] int NOT NULL,
    [NostrosDeployed] int NOT NULL,
    [VostrosDeployed] int NOT NULL,
    [SubaccountsDeployed] int NOT NULL,
    [CorrespondingAccountsDeployed] int NOT NULL,
    [VaultsPaired] int NOT NULL,
    [CorridorsDeployed] int NOT NULL,
    [TogglesConfigured] int NOT NULL,
    [TreasuriesDeployed] int NOT NULL,
    [LedgersDeployed] int NOT NULL,
    [ParentBranchStructuresDeployed] int NOT NULL,
    [FxSettlementAccountsDeployed] int NOT NULL,
    [ClearingAccountsDeployed] int NOT NULL,
    [SuspenseAccountsDeployed] int NOT NULL,
    [PostingQueuesDeployed] int NOT NULL,
    [EventBusesDeployed] int NOT NULL,
    [ConnectorsDeployed] int NOT NULL,
    [CreditLinesDeployed] int NOT NULL,
    [LiquidityPoolsDeployed] int NOT NULL,
    [PreSettlementLinksDeployed] int NOT NULL,
    [UetrRailLinksDeployed] int NOT NULL,
    [UvRailLinksDeployed] int NOT NULL,
    [LedgerRailLinksDeployed] int NOT NULL,
    [RailsActivated] int NOT NULL,
    [OverlaysApplied] int NOT NULL,
    [ProfileActivated] bit NOT NULL,
    [KycVerified] bit NOT NULL,
    [NormalAccountOpened] bit NOT NULL,
    [PersonalAccountOpened] bit NOT NULL,
    [CardIssued] bit NOT NULL,
    [OnlineAccessProvisioned] bit NOT NULL,
    [InfinityCorridorActive] bit NOT NULL,
    [OmegaCorridorActive] bit NOT NULL,
    [Omega777Active] bit NOT NULL,
    [AllRailsSynced] bit NOT NULL,
    [AllOverlaysApplied] bit NOT NULL,
    [AllValidationsActive] bit NOT NULL,
    [AllMessagingActive] bit NOT NULL,
    [AllComplianceActive] bit NOT NULL,
    [AfraRegistered] bit NOT NULL,
    [AcbRegistered] bit NOT NULL,
    [CentralBankRegistered] bit NOT NULL,
    [KoreNationSovereigntyRegistered] bit NOT NULL,
    [WorldBankRegistered] bit NOT NULL,
    [ImfRegistered] bit NOT NULL,
    [BisRegistered] bit NOT NULL,
    [UnRegistered] bit NOT NULL,
    [VaticanRegistered] bit NOT NULL,
    [NatoRegistered] bit NOT NULL,
    [AfraAidActive] bit NOT NULL,
    [LifeActive] bit NOT NULL,
    [ClearingHouseRegistered] bit NOT NULL,
    [KoreMeshActive] bit NOT NULL,
    [GlobalInfinityMeshActive] bit NOT NULL,
    [SatoshiActive] bit NOT NULL,
    [TelecommunicationsActive] bit NOT NULL,
    [SovereignCloudActive] bit NOT NULL,
    [AllPersonasActive] bit NOT NULL,
    [AllAgentsActive] bit NOT NULL,
    [GbccAutonomousControl] bit NOT NULL,
    [LickSignature] nvarchar(256) NULL,
    [DeploymentId] nvarchar(100) NULL,
    [DeployedAt] datetime2 NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_bank_deployments] PRIMARY KEY ([Id])
);
GO


CREATE TABLE [fabric].[BankConsents] (
    [Id] uniqueidentifier NOT NULL,
    [UserId] nvarchar(256) NOT NULL,
    [ConsentId] nvarchar(256) NOT NULL,
    [Provider] nvarchar(100) NOT NULL,
    [BankName] nvarchar(256) NULL,
    [Scope] nvarchar(1000) NULL,
    [Status] nvarchar(50) NOT NULL,
    [AuthorizationUrl] nvarchar(2000) NULL,
    [RedirectState] nvarchar(256) NULL,
    [RedirectNonce] nvarchar(256) NULL,
    [AccessToken] nvarchar(2000) NULL,
    [RefreshToken] nvarchar(2000) NULL,
    [TokenExpiry] datetime2 NULL,
    [ExpiresAt] datetime2 NULL,
    [AdditionalData] nvarchar(max) NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_BankConsents] PRIMARY KEY ([Id])
);
GO


CREATE TABLE [fabric].[bic_directory] (
    [Id] bigint NOT NULL IDENTITY,
    [InstitutionId] nvarchar(20) NOT NULL,
    [InstitutionName] nvarchar(256) NOT NULL,
    [SwiftBic] nvarchar(11) NOT NULL,
    [Country] nvarchar(10) NOT NULL,
    [Region] nvarchar(5) NOT NULL,
    [PrimaryCurrency] nvarchar(10) NOT NULL,
    [PrimaryConnector] nvarchar(100) NOT NULL,
    [Corridors] nvarchar(max) NOT NULL,
    [Branches] nvarchar(max) NOT NULL,
    [ConnectorTypes] nvarchar(max) NOT NULL,
    [AuthorizedRoles] nvarchar(max) NOT NULL,
    [ProfileStatus] nvarchar(50) NOT NULL,
    [RegisteredTo] nvarchar(256) NOT NULL,
    [RegistrationNumber] nvarchar(50) NOT NULL,
    [KycStatus] nvarchar(50) NOT NULL,
    [KycLevel] nvarchar(50) NOT NULL,
    [AmlStatus] nvarchar(50) NOT NULL,
    [SanctionsScreening] nvarchar(50) NOT NULL,
    [PepScreening] nvarchar(50) NOT NULL,
    [RiskRating] nvarchar(20) NOT NULL,
    [PrincipalSignatoryName] nvarchar(256) NOT NULL,
    [PrincipalSignatoryRole] nvarchar(256) NOT NULL,
    [PrincipalSignatoryPhone] nvarchar(50) NOT NULL,
    [PrincipalSignatoryEmail] nvarchar(256) NOT NULL,
    [IsSoleSignatory] bit NOT NULL,
    [NormalAccountNumber] nvarchar(100) NOT NULL,
    [PersonalAccountNumber] nvarchar(100) NOT NULL,
    [CardNumber] nvarchar(30) NOT NULL,
    [CardType] nvarchar(30) NOT NULL,
    [CardStatus] nvarchar(20) NOT NULL,
    [OnlineAccessStatus] nvarchar(20) NOT NULL,
    [OnlineAccessUsername] nvarchar(256) NOT NULL,
    [ComplianceLevel] nvarchar(100) NOT NULL,
    [ComplianceFrameworks] nvarchar(max) NOT NULL,
    [SanctionsLists] nvarchar(max) NOT NULL,
    [BlockedCountries] nvarchar(max) NOT NULL,
    [RiskClassification] nvarchar(30) NOT NULL,
    [EarlyEscalationEnabled] bit NOT NULL,
    [SlaPostingMaxHours] int NOT NULL,
    [WeeklyLimit] decimal(38,18) NOT NULL,
    [DailyLimit] decimal(38,18) NOT NULL,
    [SingleTransactionLimit] decimal(38,18) NOT NULL,
    [MultiSigThreshold] int NOT NULL,
    [FxSettlementAccount] nvarchar(100) NOT NULL,
    [FxBaseCurrency] nvarchar(10) NOT NULL,
    [FxSupportedCurrencies] nvarchar(max) NOT NULL,
    [SettlementWindow] nvarchar(30) NOT NULL,
    [CutoffTime] nvarchar(10) NOT NULL,
    [Timezone] nvarchar(50) NOT NULL,
    [UniversalSettlementEnabled] bit NOT NULL,
    [InfinityCorridorActive] bit NOT NULL,
    [OmegaCorridorActive] bit NOT NULL,
    [Omega777Active] bit NOT NULL,
    [CrossBorderCorridorActive] bit NOT NULL,
    [DomesticCorridorActive] bit NOT NULL,
    [FxCorridorActive] bit NOT NULL,
    [ActiveCorridorIds] nvarchar(max) NOT NULL,
    [TreasuryDebitSource] nvarchar(100) NOT NULL,
    [TreasuryFallbackSource] nvarchar(100) NOT NULL,
    [OverdraftLimit] decimal(38,18) NOT NULL,
    [VaultType] nvarchar(30) NOT NULL,
    [CardIssuanceEnabled] bit NOT NULL,
    [CardNetwork] nvarchar(50) NOT NULL,
    [CardTier] nvarchar(50) NOT NULL,
    [MobileAccessEnabled] bit NOT NULL,
    [ApiAccessEnabled] bit NOT NULL,
    [OpenBankingEnabled] bit NOT NULL,
    [Regulators] nvarchar(max) NOT NULL,
    [RegulatoryRoutingMatrix] nvarchar(max) NOT NULL,
    [IsoStandards] nvarchar(max) NOT NULL,
    [AmlComplianceFramework] nvarchar(50) NOT NULL,
    [AmlRequirements] nvarchar(max) NOT NULL,
    [EnhancedDueDiligence] bit NOT NULL,
    [TransactionMonitoringActive] bit NOT NULL,
    [SuspiciousActivityReportingActive] bit NOT NULL,
    [SwiftGpiEnabled] bit NOT NULL,
    [UetrSearchable] bit NOT NULL,
    [UetrClaimable] bit NOT NULL,
    [GpiTrackerEnabled] bit NOT NULL,
    [UetrFormat] nvarchar(50) NOT NULL,
    [OmegaIdentityActive] bit NOT NULL,
    [SovereignIdentityId] nvarchar(256) NOT NULL,
    [OmegaMandateActive] bit NOT NULL,
    [MandateVersion] nvarchar(100) NOT NULL,
    [MandateAuthority] nvarchar(256) NOT NULL,
    [OmegaTrustActive] bit NOT NULL,
    [TrustChainId] nvarchar(100) NOT NULL,
    [GovernanceLayerActive] bit NOT NULL,
    [ActiveRails] nvarchar(max) NOT NULL,
    [PermanentRailSyncEnabled] bit NOT NULL,
    [SupportsSWIFT] bit NOT NULL,
    [SupportsRTGS] bit NOT NULL,
    [SupportsSAMOS] bit NOT NULL,
    [SupportsSASWITCH] bit NOT NULL,
    [SupportsEFT] bit NOT NULL,
    [SupportsSEPA] bit NOT NULL,
    [SupportsCHAPS] bit NOT NULL,
    [SupportsFEDWIRE] bit NOT NULL,
    [SupportsACH] bit NOT NULL,
    [SupportsTARGET2] bit NOT NULL,
    [SupportsFPS] bit NOT NULL,
    [SupportsPASA] bit NOT NULL,
    [SupportsPIX] bit NOT NULL,
    [SupportsUPI] bit NOT NULL,
    [SupportsFEDNOW] bit NOT NULL,
    [SupportsCHIPS] bit NOT NULL,
    [SupportsBACS] bit NOT NULL,
    [SupportsCASS] bit NOT NULL,
    [SupportsRIX] bit NOT NULL,
    [SupportsBANKGIROT] bit NOT NULL,
    [SupportsKRONOS2] bit NOT NULL,
    [SupportsSUMCLEARING] bit NOT NULL,
    [SupportsPOPS] bit NOT NULL,
    [SupportsIPCC] bit NOT NULL,
    [SupportsSICOI] bit NOT NULL,
    [SupportsHERMES] bit NOT NULL,
    [SupportsSORBNET2] bit NOT NULL,
    [SupportsELIXIR] bit NOT NULL,
    [SupportsBLIK] bit NOT NULL,
    [SupportsCERTIS] bit NOT NULL,
    [SupportsVIBER] bit NOT NULL,
    [Toggles] nvarchar(max) NOT NULL,
    [TogglesConfigured] int NOT NULL,
    [AutomationOverrideEnabled] bit NOT NULL,
    [NarrativeSuppressionEnabled] bit NOT NULL,
    [ClearingValidationEnabled] bit NOT NULL,
    [RailValidationEnabled] bit NOT NULL,
    [LedgerValidationEnabled] bit NOT NULL,
    [ReconciliationValidationEnabled] bit NOT NULL,
    [PasaRailCrossingRequired] bit NOT NULL,
    [Iso20022Enabled] bit NOT NULL,
    [SwiftMtEnabled] bit NOT NULL,
    [EventBusEnabled] bit NOT NULL,
    [UllBroadcastEnabled] bit NOT NULL,
    [Mt199NotificationsEnabled] bit NOT NULL,
    [MessagingProtocols] nvarchar(max) NOT NULL,
    [AfraRegistered] bit NOT NULL,
    [AcbRegistered] bit NOT NULL,
    [CentralBankRegistered] bit NOT NULL,
    [UnitedAfricanKingdomRegistered] bit NOT NULL,
    [KoreNationRegistered] bit NOT NULL,
    [KoreNowActive] bit NOT NULL,
    [LifeActive] bit NOT NULL,
    [ClearingHouseRegistered] bit NOT NULL,
    [WorldBankRegistered] bit NOT NULL,
    [ImfRegistered] bit NOT NULL,
    [BisRegistered] bit NOT NULL,
    [UnRegistered] bit NOT NULL,
    [VaticanRegistered] bit NOT NULL,
    [NatoRegistered] bit NOT NULL,
    [AfraAidActive] bit NOT NULL,
    [EuroclearRegistered] bit NOT NULL,
    [ClearstreamRegistered] bit NOT NULL,
    [BinanceRegistered] bit NOT NULL,
    [EuroclearParticipantId] nvarchar(100) NOT NULL,
    [ClearstreamParticipantId] nvarchar(100) NOT NULL,
    [RegulatoryBodiesRegistered] nvarchar(max) NOT NULL,
    [IsoRegistrations] nvarchar(max) NOT NULL,
    [KoreNationSovereigntyRegistered] bit NOT NULL,
    [SovereigntyJurisdiction] nvarchar(256) NOT NULL,
    [KoreMeshActive] bit NOT NULL,
    [GlobalMeshMassActive] bit NOT NULL,
    [KoreSatelliteNetworkActive] bit NOT NULL,
    [GlobalInfinityMeshActive] bit NOT NULL,
    [SaharaActive] bit NOT NULL,
    [SaharaSandsActive] bit NOT NULL,
    [RrrActive] bit NOT NULL,
    [AfriCommodityNexusActive] bit NOT NULL,
    [SatoshiActive] bit NOT NULL,
    [TelecommunicationsNetworkActive] bit NOT NULL,
    [ActiveClusters] nvarchar(max) NOT NULL,
    [AllRegionalClustersActive] bit NOT NULL,
    [SovereignCloudActive] bit NOT NULL,
    [LaVinciActive] bit NOT NULL,
    [CodexActive] bit NOT NULL,
    [BryanPersonaActive] bit NOT NULL,
    [LaraPersonaActive] bit NOT NULL,
    [AllAgentsActive] bit NOT NULL,
    [AllOpsActive] bit NOT NULL,
    [GbccAutonomousControl] bit NOT NULL,
    [FullyActivated] bit NOT NULL,
    [FullyIntegrated] bit NOT NULL,
    [TopologyHydrated] bit NOT NULL,
    [DeploymentComplete] bit NOT NULL,
    [PreGenesisComplete] bit NOT NULL,
    [GenesisComplete] bit NOT NULL,
    [PostGenesisComplete] bit NOT NULL,
    [RemediationComplete] bit NOT NULL,
    [SweepComplete] bit NOT NULL,
    [GlobalEndStateAchieved] bit NOT NULL,
    [NotificationsSent] bit NOT NULL,
    [ActivatedAt] datetime2 NULL,
    [DeployedAt] datetime2 NULL,
    [HydratedAt] datetime2 NULL,
    [PreGenesisCompletedAt] datetime2 NULL,
    [GenesisCompletedAt] datetime2 NULL,
    [PostGenesisCompletedAt] datetime2 NULL,
    [RemediationCompletedAt] datetime2 NULL,
    [SweepCompletedAt] datetime2 NULL,
    [GlobalEndStateAt] datetime2 NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_bic_directory] PRIMARY KEY ([Id])
);
GO


CREATE TABLE [fabric].[EscrowSettlements] (
    [EscrowId] nvarchar(450) NOT NULL,
    [Amount] decimal(18,2) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [Purpose] nvarchar(max) NOT NULL,
    [BeneficiaryAccountName] nvarchar(max) NOT NULL,
    [BeneficiaryAccountNumber] nvarchar(max) NOT NULL,
    [BeneficiaryBankName] nvarchar(max) NOT NULL,
    [BeneficiaryRoutingNumber] nvarchar(max) NOT NULL,
    [EscrowContractHash] nvarchar(max) NOT NULL,
    [TreasuryHoldId] nvarchar(max) NOT NULL,
    [Uetr] nvarchar(450) NOT NULL,
    [BankInstructionReference] nvarchar(450) NOT NULL,
    [ClientPortalRef] nvarchar(max) NOT NULL,
    [FinalStatus] nvarchar(450) NOT NULL,
    [ErrorMessage] nvarchar(max) NOT NULL,
    [InitiatedAt] datetime2 NOT NULL,
    [CompletedAt] datetime2 NULL,
    [VaultDebitSucceeded] bit NOT NULL,
    [SwiftDispatchSucceeded] bit NOT NULL,
    [BankCreditConfirmed] bit NOT NULL,
    [TreasurySignerName] nvarchar(max) NOT NULL,
    [TreasurySignature] nvarchar(max) NOT NULL,
    [TreasurySignedAt] datetime2 NULL,
    [LegalSignerName] nvarchar(max) NOT NULL,
    [LegalSignature] nvarchar(max) NOT NULL,
    [LegalSignedAt] datetime2 NULL,
    [ComprehensivePdfPath] nvarchar(max) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_EscrowSettlements] PRIMARY KEY ([EscrowId])
);
GO


CREATE TABLE [fabric].[global_deployment_runs] (
    [Id] bigint NOT NULL IDENTITY,
    [DeploymentId] nvarchar(100) NOT NULL,
    [TotalBanks] int NOT NULL,
    [SuccessfulDeployments] int NOT NULL,
    [FailedDeployments] int NOT NULL,
    [TotalAccounts] int NOT NULL,
    [TotalNostros] int NOT NULL,
    [TotalVostros] int NOT NULL,
    [TotalSubaccounts] int NOT NULL,
    [TotalCorrespondingAccounts] int NOT NULL,
    [TotalVaultsPaired] int NOT NULL,
    [TotalCorridors] int NOT NULL,
    [TotalToggles] int NOT NULL,
    [TotalTreasuries] int NOT NULL,
    [TotalLedgers] int NOT NULL,
    [TotalConnectors] int NOT NULL,
    [TotalCreditLines] int NOT NULL,
    [TotalLiquidityPools] int NOT NULL,
    [TotalUetrRailLinks] int NOT NULL,
    [TotalUvRailLinks] int NOT NULL,
    [TotalLedgerRailLinks] int NOT NULL,
    [TotalBankProfiles] int NOT NULL,
    [TotalCardsIssued] int NOT NULL,
    [TotalOnlineAccessProvisioned] int NOT NULL,
    [TotalKycVerified] int NOT NULL,
    [TotalRailsActivated] int NOT NULL,
    [TotalOverlaysApplied] int NOT NULL,
    [Omega777FullyActive] bit NOT NULL,
    [InfinityFullyActive] bit NOT NULL,
    [OmegaFullyActive] bit NOT NULL,
    [AllInstitutionalRegistrationsComplete] bit NOT NULL,
    [KoreNationSovereigntyGlobal] bit NOT NULL,
    [AfraAidActive] bit NOT NULL,
    [LifeActive] bit NOT NULL,
    [ClearingHouseActive] bit NOT NULL,
    [KoreMeshActive] bit NOT NULL,
    [GlobalInfinityMeshActive] bit NOT NULL,
    [SatoshiActive] bit NOT NULL,
    [TelecommunicationsActive] bit NOT NULL,
    [SovereignCloudActive] bit NOT NULL,
    [AllPersonasActive] bit NOT NULL,
    [AllAgentsActive] bit NOT NULL,
    [GbccAutonomousControl] bit NOT NULL,
    [PreGenesisTriggered] bit NOT NULL,
    [GenesisComplete] bit NOT NULL,
    [PostGenesisComplete] bit NOT NULL,
    [RemediationComplete] bit NOT NULL,
    [SweepComplete] bit NOT NULL,
    [TopologyEndStateAchieved] bit NOT NULL,
    [NotificationsSent] bit NOT NULL,
    [LickSignature] nvarchar(256) NULL,
    [DeployedAt] datetime2 NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_global_deployment_runs] PRIMARY KEY ([Id])
);
GO


CREATE TABLE [fabric].[OpenBankingPayments] (
    [Id] bigint NOT NULL IDENTITY,
    [PaymentId] nvarchar(128) NOT NULL,
    [Status] nvarchar(64) NOT NULL,
    [SettlementStatus] nvarchar(64) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NULL,
    CONSTRAINT [PK_OpenBankingPayments] PRIMARY KEY ([Id])
);
GO


CREATE TABLE [fabric].[TransactionErrorLogs] (
    [Id] int NOT NULL IDENTITY,
    [Context] nvarchar(50) NOT NULL,
    [EntityId] nvarchar(200) NOT NULL,
    [Operation] nvarchar(100) NOT NULL,
    [StatusCode] int NULL,
    [ErrorCode] nvarchar(100) NULL,
    [ErrorMessage] nvarchar(2000) NULL,
    [PayloadHash] nvarchar(64) NULL,
    [CorrelationId] nvarchar(100) NULL,
    [UserEmail] nvarchar(200) NULL,
    [Timestamp] datetime2 NOT NULL,
    [AdditionalData] nvarchar(500) NULL,
    CONSTRAINT [PK_TransactionErrorLogs] PRIMARY KEY ([Id])
);
GO


CREATE TABLE [fabric].[LinkedBankAccounts] (
    [Id] uniqueidentifier NOT NULL,
    [ConsentId] uniqueidentifier NOT NULL,
    [ProviderAccountId] nvarchar(256) NOT NULL,
    [Provider] nvarchar(100) NOT NULL,
    [Name] nvarchar(256) NULL,
    [AccountNumber] nvarchar(100) NULL,
    [SortCode] nvarchar(100) NULL,
    [Iban] nvarchar(100) NULL,
    [Currency] nvarchar(10) NULL,
    [AccountType] nvarchar(50) NULL,
    [AvailableBalance] decimal(18,2) NULL,
    [BookedBalance] decimal(18,2) NULL,
    [LastRefreshedAt] datetime2 NULL,
    [SnapshotData] nvarchar(max) NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_LinkedBankAccounts] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_LinkedBankAccounts_BankConsents_ConsentId] FOREIGN KEY ([ConsentId]) REFERENCES [fabric].[BankConsents] ([Id])
);
GO


CREATE INDEX [IX_bank_deployments_Country] ON [fabric].[bank_deployments] ([Country]);
GO


CREATE INDEX [IX_bank_deployments_DeployedAt] ON [fabric].[bank_deployments] ([DeployedAt]);
GO


CREATE INDEX [IX_bank_deployments_DeploymentId] ON [fabric].[bank_deployments] ([DeploymentId]);
GO


CREATE INDEX [IX_bank_deployments_InstitutionId] ON [fabric].[bank_deployments] ([InstitutionId]);
GO


CREATE INDEX [IX_bank_deployments_SwiftBic] ON [fabric].[bank_deployments] ([SwiftBic]);
GO


CREATE UNIQUE INDEX [IX_BankConsents_ConsentId] ON [fabric].[BankConsents] ([ConsentId]);
GO


CREATE INDEX [IX_BankConsents_Provider_Status] ON [fabric].[BankConsents] ([Provider], [Status]);
GO


CREATE INDEX [IX_BankConsents_RedirectState] ON [fabric].[BankConsents] ([RedirectState]);
GO


CREATE INDEX [IX_BankConsents_Status] ON [fabric].[BankConsents] ([Status]);
GO


CREATE INDEX [IX_BankConsents_UserId] ON [fabric].[BankConsents] ([UserId]);
GO


CREATE INDEX [IX_bic_directory_Country] ON [fabric].[bic_directory] ([Country]);
GO


CREATE INDEX [IX_bic_directory_Country_Region] ON [fabric].[bic_directory] ([Country], [Region]);
GO


CREATE INDEX [IX_bic_directory_DeploymentComplete] ON [fabric].[bic_directory] ([DeploymentComplete]);
GO


CREATE INDEX [IX_bic_directory_FullyActivated] ON [fabric].[bic_directory] ([FullyActivated]);
GO


CREATE UNIQUE INDEX [IX_bic_directory_InstitutionId] ON [fabric].[bic_directory] ([InstitutionId]);
GO


CREATE INDEX [IX_bic_directory_PrimaryCurrency] ON [fabric].[bic_directory] ([PrimaryCurrency]);
GO


CREATE INDEX [IX_bic_directory_Region] ON [fabric].[bic_directory] ([Region]);
GO


CREATE UNIQUE INDEX [IX_bic_directory_SwiftBic] ON [fabric].[bic_directory] ([SwiftBic]);
GO


CREATE INDEX [IX_EscrowSettlements_BankInstructionReference] ON [fabric].[EscrowSettlements] ([BankInstructionReference]);
GO


CREATE INDEX [IX_EscrowSettlements_FinalStatus] ON [fabric].[EscrowSettlements] ([FinalStatus]);
GO


CREATE INDEX [IX_EscrowSettlements_InitiatedAt] ON [fabric].[EscrowSettlements] ([InitiatedAt]);
GO


CREATE INDEX [IX_EscrowSettlements_Uetr] ON [fabric].[EscrowSettlements] ([Uetr]);
GO


CREATE INDEX [IX_global_deployment_runs_DeployedAt] ON [fabric].[global_deployment_runs] ([DeployedAt]);
GO


CREATE UNIQUE INDEX [IX_global_deployment_runs_DeploymentId] ON [fabric].[global_deployment_runs] ([DeploymentId]);
GO


CREATE INDEX [IX_LinkedBankAccounts_ConsentId] ON [fabric].[LinkedBankAccounts] ([ConsentId]);
GO


CREATE UNIQUE INDEX [IX_LinkedBankAccounts_ProviderAccountId_Provider] ON [fabric].[LinkedBankAccounts] ([ProviderAccountId], [Provider]);
GO


CREATE INDEX [IX_OpenBankingPayments_CreatedAt] ON [fabric].[OpenBankingPayments] ([CreatedAt]);
GO


CREATE UNIQUE INDEX [IX_OpenBankingPayments_PaymentId] ON [fabric].[OpenBankingPayments] ([PaymentId]);
GO


CREATE INDEX [IX_OpenBankingPayments_SettlementStatus] ON [fabric].[OpenBankingPayments] ([SettlementStatus]);
GO


CREATE INDEX [IX_OpenBankingPayments_Status] ON [fabric].[OpenBankingPayments] ([Status]);
GO


CREATE INDEX [IX_TransactionErrorLogs_Context_EntityId] ON [fabric].[TransactionErrorLogs] ([Context], [EntityId]);
GO


CREATE INDEX [IX_TransactionErrorLogs_CorrelationId] ON [fabric].[TransactionErrorLogs] ([CorrelationId]);
GO


CREATE INDEX [IX_TransactionErrorLogs_Timestamp] ON [fabric].[TransactionErrorLogs] ([Timestamp]);
GO


CREATE INDEX [IX_TransactionErrorLogs_UserEmail] ON [fabric].[TransactionErrorLogs] ([UserEmail]);
GO


