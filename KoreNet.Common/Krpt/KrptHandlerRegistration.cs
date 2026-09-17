using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

/// <summary>
/// Registers the KRPT trigger handlers compiled into this assembly and the dispatcher that
/// fronts them. The set is written out rather than reflected so a handler that is added but
/// never wired fails the inventory test instead of quietly appearing at runtime.
/// </summary>
public static class KrptHandlerRegistration
{
    /// <summary>
    /// Handlers depend only on the registry and their family audit sink, both of which the caller
    /// must register. Nothing here actuates: a handler accepts Validate and refuses the mode its
    /// trigger declares, so registration widens observability rather than authority.
    /// </summary>
    public static IServiceCollection AddKrptTriggerHandlers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        services.AddSingleton<IKrptTriggerHandler, KrptAcbClearingAcceptHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptAcbClearingRejectHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptAcbClearingRequestHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptAcbDisputeHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptAcbLiquidityHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptAcbNettingHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptAcbParticipantRegisterHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptAcbParticipantVerifyHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptAcbReconciliationHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptAcbSettlementHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptAcbSuspendHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptBankContactedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptBankDiscoveredHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptBankDueDiligenceHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptBankLegalOnboardingHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptBankLiveHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptBankOffboardedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptBankPilotHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptBankSandboxHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptBankSuspendedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptBankTechnicalOnboardingHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptBlock07ApproveRecordHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptBlock07CommitRecordHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptBlock07CreateRecordHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptBlock07SealRecordHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptBlock07ValidateRecordHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptBlock07VerifyRecordHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptBridgeConnectHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptBridgeDisconnectHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptBridgeReconcileHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptBridgeRegisterHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptBridgeTransferBurnHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptBridgeTransferCompleteHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptBridgeTransferFailedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptBridgeTransferLockHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptBridgeTransferMintHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptBridgeTransferProposeHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptBridgeTransferReleaseHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptBridgeTransferValidateHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptChainBlockAcceptedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptChainBlockFinalizedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptChainBlockProposedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptChainContractDeployedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptChainContractPausedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptChainContractUnpausedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptChainContractUpgradedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptChainFinalityConfirmedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptChainFinalityRejectedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptChainMerkleProofCreatedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptChainProofFailedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptChainProofVerifiedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptChainReorgDetectedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptChainStateRootChangedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptChainTransactionAcceptedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptChainTransactionFinalizedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptChainTransactionRejectedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptChainTransactionSubmittedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptComplianceAmlHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptComplianceBlockHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptComplianceCftHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptComplianceEscalationHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptComplianceKybHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptComplianceKycHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptCompliancePepHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptComplianceReleaseHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptComplianceRiskReviewHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptComplianceSanctionsHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptComplianceTransactionMonitorHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptCorridorCreateHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptCorridorLiquidityCheckHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptCorridorLiveHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptCorridorParticipantAddHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptCorridorParticipantVerifyHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptCorridorPilotCompleteHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptCorridorPilotPauseHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptCorridorPilotStartHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptCorridorReconcileHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptCorridorRouteValidateHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptCorridorSuspendHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptDebtClassifyHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptDebtDischargeHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptDebtDisputeHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptDebtMatchHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptDebtRegisterHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptDebtSettlementApproveHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptDebtSettlementExecuteHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptDebtSettlementProposeHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptDebtSettlementReconcileHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptDebtVerifyHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptEmergencyBankCorridorPauseHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptEmergencyBridgePauseHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptEmergencyGlobalPauseHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptEmergencyMintPauseHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptEmergencyMonetaryPauseHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptEmergencyOraclePauseHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptEmergencyRedemptionPauseHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptEmergencySettlementPauseHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptEmergencySwapPauseHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptFeatureDisabledHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptFeatureEnabledHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptGenesisAuthorizeHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptGenesisCommitHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptGenesisFailHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptGenesisFinalizeHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptGenesisPrepareHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptGenesisReconcileHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptGenesisRollbackHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptGenesisValidateHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptGenesisVerifyHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptGruArbitrageDetectHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptGruArbitrageExecuteHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptGruArbitrageReconcileHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptGruArbitrageReviewHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptGruCreateHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptGruPegActivateHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptGruPegApproveHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptGruPegProposeHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptGruPegRestoreHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptGruPegSuspendHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptGruPegValidateHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptGruReserveReconcileHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptGruReserveValidateHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptGruRevalueHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptGruValueHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptIdentityAuthorizationChangedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptIdentityCreatedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptIdentityCredentialExpiredHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptIdentityCredentialIssuedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptIdentityCredentialRevokedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptIdentityCredentialVerifiedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptIdentityDeviceBoundHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptIdentityDeviceRevokedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptIdentityKybCompletedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptIdentityKybFailedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptIdentityKybStartedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptIdentityKycCompletedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptIdentityKycFailedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptIdentityKycStartedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptIdentityRestoredHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptIdentityRevokedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptIdentityRoleGrantedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptIdentityRoleRevokedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptIdentitySuspendedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptIdentityUpdatedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptIdentityWalletBoundHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptIdentityWalletUnboundHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptKoreUpAccountCreateHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptKoreUpBalanceUpdateHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptKoreUpDisputeHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptKoreUpIdentityBindHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptKoreUpPaymentHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptKoreUpPayoutHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptKoreUpRefundHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptKoreUpRegisterHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptKoreUpRestoreHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptKoreUpSuspendHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptLedgerHydrationCommitHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptLedgerHydrationCompleteHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptLedgerHydrationFailedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptLedgerHydrationImportHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptLedgerHydrationReconcileHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptLedgerHydrationScanHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptLedgerHydrationStartHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptLedgerHydrationValidateHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptLedgerMergeApproveHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptLedgerMergeCommitHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptLedgerMergeCompleteHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptLedgerMergeConflictHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptLedgerMergeProposeHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptLedgerMergeReconcileHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptLedgerMergeResolveHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptLedgerMergeValidateHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptLiquidityPoolCreateHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptLiquidityPoolPauseHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptLiquidityPoolRebalanceHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptLiquidityPoolReconcileHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptLiquidityPoolResumeHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptLiquidityPoolSeedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptLiquidityPoolValidateHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptLiquidityPoolWithdrawHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptMonetaryLegacyBurnRecordHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptMonetaryLegacyConvertHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptMonetaryLegacyExtinguishHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptMonetaryLegacyFinalizeHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptMonetaryLegacyFreezeHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptMonetaryLegacyMapHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptMonetaryLegacyMirrorHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptMonetaryLegacyReconcileHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptMonetaryLegacyRedeemHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptMonetaryLegacyRegisterHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptOracleAuthenticateHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptOracleCompromisedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptOracleDataReceivedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptOracleDataRejectedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptOracleDataValidatedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptOracleDeviationDetectedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptOracleQuorumFailedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptOracleQuorumReachedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptOracleRegisterHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptOracleRestoreHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptOracleStaleHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptOracleSuspendHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptParticipantDueDiligenceHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptParticipantLegalReviewHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptParticipantLiveHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptParticipantOffboardedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptParticipantPilotHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptParticipantProspectHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptParticipantSandboxHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptParticipantSuspendedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptParticipantTechnicalReviewHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptParticipantVerificationHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptPaymentCreatedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptPaymentMirroredHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptPaymentMirrorMismatchHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptPaymentMirrorRequestHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptPaymentPostingConfirmedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptPaymentPostingDetectedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptPaymentPostingDisputedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptPaymentReconciledHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptPaymentSettlementEvidenceHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptSecurityAnomalyHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptSecurityAuthFailureHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptSecurityAuthzFailureHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptSecurityCredentialCompromisedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptSecurityIntrusionHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptSecurityIsolateHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptSecurityKeyRotationHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptSecurityRecoverHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptSecurityReplayDetectedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptSecuritySignatureFailureHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptSecurityTamperDetectedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptSettlementAvailableHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptSettlementDependableHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptSettlementDisputedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptSettlementNotVisibleHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptSettlementReconciledHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptSettlementReversedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptSettlementSettledHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptSettlementSpendableHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptSettlementVisibleHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptSystemEmergencyStopHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptSystemFailsafeHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptTokenBurnAuthorizedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptTokenBurnExecutedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptTokenBurnRequestHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptTokenCreateHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptTokenFreezeHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptTokenMintAuthorizedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptTokenMintExecutedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptTokenMintRejectedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptTokenMintRequestHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptTokenPauseHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptTokenRedeemExecutedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptTokenRedeemRequestHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptTokenSupplyReconciliationHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptTokenUnfreezeHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptTokenUnpauseHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptTreasuryAccountRegisterHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptTreasuryAccountVerifyHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptTreasuryAllocationApproveHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptTreasuryAllocationExecuteHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptTreasuryAllocationProposeHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptTreasuryAllocationReconcileHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptTreasuryBalanceSnapshotHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptTreasuryMintAuthorizeHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptTreasuryMintExecuteHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptTreasuryMintProposeHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptTreasuryMintReconcileHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptTreasuryReserveRegisterHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptTreasuryReserveVerifyHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptVisibilityReportGeneratedHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptVisibilitySovereign12MonthHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptVisibilitySweepFinalHandler>();
        services.AddSingleton<IKrptTriggerHandler, KrptVisibilitySweepRunHandler>();
        return services;
    }

    /// <summary>
    /// The dispatcher is the only supported entry point: it resolves a trigger to a handler or to
    /// an explicit refusal, so a caller cannot reach a handler without the catalog check. Registering
    /// a handler for a trigger absent from the catalog throws here, at startup, by design.
    /// </summary>
    public static IServiceCollection AddKrptDispatcher(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        services.AddSingleton(sp => new KrptDispatcher(
            sp.GetRequiredService<KrptTriggerRegistry>(),
            // A host may wire both the per-family AddKrpt*Triggers and the aggregate above. The same
            // handler type resolved twice is duplicate wiring; two DIFFERENT types claiming one
            // trigger is drift, and the dispatcher still throws on that.
            sp.GetServices<IKrptTriggerHandler>().DistinctBy(handler => handler.GetType()),
            sp.GetService<KrptApprovalPolicy>(),
            sp.GetService<KrptApprovalGate>()));
        return services;
    }
}
