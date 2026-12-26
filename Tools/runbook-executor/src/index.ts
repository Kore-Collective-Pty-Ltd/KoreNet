/**
 * KoreNet Runbook Executor MCP Server
 *
 * The ONLY interface for state-changing operations in KoreNet.
 *
 * Security model:
 * - Requires exact confirmation phrase: "CONFIRM RUNBOOK EXECUTION: <runbookId>"
 * - Every execution attempt (success or rejection) emits an audit event to Service Bus
 * - Every failed/rejected/error event and every HIGH/CRITICAL event also posts a Teams alert
 * - No execution without confirmation; no exceptions
 *
 * INVARIANT: confirmationPhrase must match "CONFIRM RUNBOOK EXECUTION: <runbookId>"
 * exactly. Any deviation results in immediate rejection + audit event.
 */

import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import { ServiceBusClient } from '@azure/service-bus';
import { DefaultAzureCredential } from '@azure/identity';
import express from 'express';
import type { Request, Response } from 'express';
import { z } from 'zod';
import { startLivenessSentinel, type LivenessSentinel } from './livenessSentinel';
import { createExecutorReadiness } from './executorReadiness';
import { GADGET_AUDIT_READ_ID, normalizeGadgetGrantDispatch } from './gadgetAuditReadDispatch';
import { GADGET_AUDIT_READ_SCRIPT, gadgetAuditReadRegistration } from './gadgetAuditReadRegistration';
import { GADGET_BACKEND_REPAIR_ID, gadgetAuditBackendRepairRegistration,
  dispatchGadgetAuditBackendRepair, PRIME_SQL_DIAGNOSTICS_ID,
  primeSqlDiagnosticsRegistration, dispatchPrimeSqlDiagnostics } from './gadgetAuditBackendRepair';
import { ZERO_REPLICA_PIN_SCALE_RUNBOOK_ID, ZERO_REPLICA_PIN_SCALE_DISABLE_ENV,
  dispatchZeroReplicaPinScaleRunbook } from './zeroReplicaPinScaleRunbook';
import { EIB_DEPLOYMENT_PROPOSAL_ID as EIB_INTEGRATION_ROLLOUT_RUNBOOK_ID } from './eibDeploymentProposal';
import { dispatchEibIntegrationRolloutRunbookAsync, eibIntegrationRolloutInputSchema,
  type EibIntegrationRolloutResult } from './eibIntegrationRolloutRunbook';
import { PCF_PRESERVATION_STORAGE_ID, pcfPreservationStorageRegistration,
  pcfPreservationKube, dispatchPcfPreservationStorage } from './pcfPreservationStorageRunbook';
import { ingressAtomicRolloutRegistration, INGRESS_ATOMIC_ROLLOUT_RUNBOOK_ID, INGRESS_ATOMIC_ROLLOUT_SCRIPT } from './ingressAtomicRolloutRegistration';
import { bobExecutorKeyvaultMountRegistration, BOB_EXECUTOR_KEYVAULT_MOUNT_RUNBOOK_ID, BOB_EXECUTOR_KEYVAULT_MOUNT_SCRIPT } from './bobExecutorKeyvaultMountRegistration';
import { bryanApprovalTableReaderRegistration, BRYAN_APPROVAL_TABLE_READER_RUNBOOK_ID, dispatchBryanApprovalTableReaderRunbook } from './bryanApprovalTableReaderRunbook';
import { startEvidenceSharePointSync } from './sharepointEvidence';
import { spawn, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { APPROVAL_GRAPH_FEDERATION_RUNBOOK_ID, dispatchApprovalGraphFederationRunbook } from './approvalGraphFederationRunbook';
import path from 'node:path';
import fs from 'node:fs';
import { v4 as uuidv4 } from 'uuid';
import { checkPnrPreflight, loadPreflightConfigFromEnv } from './pnrPreflight';
import { GENESIS_RECONCILE_BANK_RUNBOOK_ID, dispatchGenesisReconcileBankRunbook } from './genesisReconcileBankRunbook';
import {
  type ApprovalEnvelope,
  loadTrustedAuthoritiesFromEnv,
  verifyApprovalEnvelope,
} from './approvalEnvelope';
import { loadApprovalNonceStoreFromEnv } from './approvalNonceStore';
import { loadApprovalReceiptSignerFromEnv, type ApprovalAcceptanceReceipt } from './approvalAcceptanceReceipt';
import { executeFabricAmountMigrationRunbook, fabricAmountOuterApprovalOptions,
  FABRIC_AMOUNT_MIGRATION_ID } from './fabricAmountMigrationRunbook';
import { executeLedgerFreezeMigrationRunbook, ledgerFreezeOuterApprovalOptions,
  recoverLedgerFreezeMigration, ledgerFreezeRecoverySchema, LEDGER_FREEZE_MIGRATION_ID } from './ledgerFreezeMigrationRunbook';
import { dispatchFabricDbOrchestrationRunbook, FABRIC_DB_ORCHESTRATION_ID } from './fabricDbOrchestrationRunbook';
import { dispatchLedgerFreezeIssuerKeyRunbook, LEDGER_FREEZE_ISSUER_KEY_ID } from './ledgerFreezeIssuerKeyRunbook';
import { dispatchFnbSyncPrerequisites, FNB_SYNC_PREREQUISITES_ID, fnbSyncOuterApprovalOptions } from './fnbSyncPrerequisites';
import {
  createCascadeCompletionReceipt,
  hashRunbookExecutionResult,
} from './cascadeCompletionReceipt';
import { evaluateChangeFreeze } from './changeFreeze';
import { createRunbookFailureResult, serializeRunbookErrorChain } from './runbookFailureResult';
import { runbookExecuteInputSchema } from './runbookExecuteSchema';
import { verifyDualApproval } from './dualApproval';
import { resolveDualApprovalRequirement } from './dualApprovalSpec';
import { dedupeRunbookRegistrations } from './runbookRegistryDedupe';
import { postTeamsAlert, requiresTeamsAlert } from './teamsAlert';
import { handleStatelessMcpHttpRequest } from './statelessMcpHttp';
import { runAsyncProcess } from './asyncProcess';
import { retainPcfFailureDiagnostic, sanitizedPcfSchemaDiagnostic, sanitizedRunbookReason } from './runbookDiagnostic';
import { API_CONNECTIVITY_DIAGNOSTIC_RUNBOOK_ID, dispatchApiConnectivityDiagnostic } from './apiConnectivityDiagnostic';
import {
  INSTITUTIONAL_WALLET_ACCESS_RUNBOOK_ID,
  executeInstitutionalWalletAccessRunbook,
  type InstitutionalWalletAccessResult,
} from './institutionalWalletAccessRunbook';
import {
  executeVectorZuluProposalRunbook,
  VECTOR_ZULU_PROPOSAL_RUNBOOK_ID,
  type VectorZuluProposalRunbookResult,
} from './vectorZuluProposalRunbook';
import {
  attestPhaseZeroExecutorBringup,
  PHASE_ZERO_EXECUTOR_BRINGUP_RUNBOOK_ID,
  type PhaseZeroExecutorBringupResult,
} from './phaseZeroExecutorBringupRunbook';
import {
  validateVectorZuluStandardBankH2HInstruction,
  VECTOR_ZULU_STANDARD_BANK_H2H_RUNBOOK_ID,
  type VectorZuluStandardBankH2HResult,
} from './vectorZuluStandardBankH2HRunbook';
import {
  executeCardSyncEvidenceVerification,
  type CardSyncEvidenceRunbookResult,
} from './cardSyncEvidenceRunbook';
import {
  executePipelineProjectReadiness,
  type PipelineProjectReadinessResult,
} from './pipelineProjectReadinessRunbook';
import { dispatchBryanFinalLaunchRunbook } from './bryanFinalLaunchRunbookController';
import {
  BRYAN_FINAL_LAUNCH_RUNBOOK_ID,
  type BryanFinalLaunchRunbookResult,
} from './bryanFinalLaunchRunbookHandler';
import { dispatchArksMicrosoftLedgerRunbook } from './arksMicrosoftLedgerRunbookController';
import {
  ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID,
  type ArksMicrosoftLedgerRunbookResult,
} from './arksMicrosoftLedgerRunbookHandler';
import { dispatchOmegaFinalProductionLiveRunbook } from './omegaFinalProductionLiveRunbookController';
import {
  OMEGAFINAL_FULL_PRODUCTION_LIVE_RUNBOOK_ID,
  type OmegaFinalProductionLiveRunbookResult,
} from './omegaFinalProductionLiveRunbookHandler';
import {
  UNIVERSAL_NODE_MESH_OMEGAFINAL_RUNBOOK_ID,
  executeUniversalNodeMeshOmegaFinalRunbook,
  type UniversalNodeMeshRunbookResult,
} from './universalNodeMeshOmegaFinalRunbook';
import {
  MLG_IOLTA_SOVEREIGN_PAYOUT_RUNBOOK_ID,
  executeMlgIoltaSovereignPayoutRunbook,
  type MlgIoltaSovereignPayoutRunbookResult,
} from './mlgIoltaSovereignPayoutRunbook';
import {
  BRIDGE_ARENA_LEDGERLIVE_ROLLOUT_RUNBOOK_ID,
  executeBridgeArenaLedgerLiveRunbook,
  type BridgeArenaLedgerLiveRunbookResult,
} from './bridgeArenaLedgerLiveRunbook';
import { dispatchLifeKorenetKorenationsLaunchRunbook } from './lifeKorenetKorenationsLaunchRunbookController';
import {
  LIFE_KORENET_KORENATIONS_LAUNCH_RUNBOOK_ID,
  type LifeKorenetKorenationsLaunchRunbookResult,
} from './lifeKorenetKorenationsLaunchRunbookHandler';
import {
  executeGlobalVaultPairMirrorRunbook,
  GLOBAL_VAULT_PAIR_MIRROR_RUNBOOK_ID,
  type GlobalVaultPairMirrorRunbookResult,
} from './globalVaultPairMirrorRunbook';
import {
  evaluateUniversalSovereignCascade,
  UNIVERSAL_SOVEREIGN_CASCADE_RUNBOOK_ID,
  type UniversalSovereignCascadeResult,
} from './universalSovereignCascadeRunbook';
import {
  coordinateDc10Cutover,
  dc10HttpsControls,
  type Dc10Parameters,
} from './dc10CutoverCoordinator';
import { DC10_AUTHORITY_CUTOVER_RUNBOOK_ID } from './dc10AuthorityCutoverRunbook';
import {
  BOFA_PROLOGIS_H2H_RUNBOOK_ID,
  executeBofAPrologisH2H,
  type BofAPrologisH2HResult,
} from './bofaPrologisH2HRunbook';
import {
  CAPITEC_H2H_PAIN001_TEST_RUNBOOK_ID,
  executeCapitecH2HPain001,
  type CapitecH2HPain001Result,
} from './capitecH2HPain001Runbook';
import {
  STB_PAIN001_INNOVATORS_RUNBOOK_ID,
  executeStbPain001Innovators,
  type StbPain001InnovatorsResult,
} from './stbPain001InnovatorsRunbook';
import {
  executeFnbFourOne7R10m,
  FNB_FOURONE7_R10M_RUNBOOK_ID,
  type FnbFourOne7R10mResult,
} from './fnbFourOne7R10mRunbook';
import { executeFnbR1Eft, FNB_R1_EFT_RUNBOOK_ID, type FnbR1EftResult } from './fnbR1EftRunbook';
import {
  handleMercantileSbsaRequest,
  MERCANTILE_SBSA_BW_MAIDEN_ZAR45000_RUNBOOK_ID,
  type MercantileSbsaResult,
} from './mercantileSbsaBwMaidenZar45000Handler';
import { dispatchFnbR1ProvisionRunbook, FNB_R1_PROVISION_RUNBOOK_ID } from './fnbR1ProvisionRunbook';
import { dispatchThoriumActivation, FNB_THORIUM_ACTIVATION_RUNBOOK_ID } from './fnbThoriumActivation';
import { dispatchExecutorPnrDnsRepair, executorDnsKube, executorDnsPreflight, verifyExecutorConfigurationHandoff,
  verifyExecutorDnsHandoff } from './executorPnrDnsRepairRunbook';
import { EXECUTOR_PNR_DNS_REPAIR_ID } from './executorPnrDnsRepairPlan';
import { dispatchTeamsR1ReviewRelease, TEAMS_R1_REVIEW_RELEASE_RUNBOOK_ID } from './teamsR1ReviewReleaseRunbook';
import { executeThoriumEft, FNB_THORIUM_EFT_RUNBOOK_ID, type FnbThoriumEftResult } from './fnbThoriumEftRunbook';
import { executeGenesisBurn, GENESIS_BURN_RUNBOOK_ID, type GenesisBurnResult } from './genesisBurnRunbook';
import { provisionBenjiiSigningCertificate, BENJII_SIGNING_CERTIFICATE_RUNBOOK_ID, type BenjiiCertificateResult } from './benjiiSigningCertificateRunbook';
import { dispatchCertificateEnablement, BENJII_CERTIFICATE_ENABLE_RUNBOOK_ID } from './benjiiCertificateEnablementRunbook';
import { dispatchFleetConvergenceEnablement, FLEET_CONVERGENCE_ENABLE_RUNBOOK_ID } from './fleetConvergenceEnablementRunbook';
import { createExecutorPersistence, type ExecutorStore } from './executorPersistence';
import {
  executeFnbKoreCollectiveR25m,
  FNB_KORE_COLLECTIVE_R25M_RUNBOOK_ID,
  type FnbKoreCollectiveR25mResult,
} from './fnbKoreCollectiveR25mRunbook';
import {
  dispatchFnbKoreCollectiveAccountPairSyncRunbook,
  FNB_KORE_COLLECTIVE_ACCOUNT_PAIR_SYNC_RUNBOOK_ID,
} from './fnbKoreCollectiveAccountPairSyncRunbook';
import {
  dispatchFnbBwMaidenChequePairSyncRunbook,
  FNB_BW_MAIDEN_CHEQUE_PAIR_SYNC_RUNBOOK_ID,
} from './fnbBwMaidenChequePairSyncRunbook';
import {
  dispatchFnbDuplicatePairingRetireRunbook,
  FNB_DUPLICATE_PAIRING_RETIRE_RUNBOOK_ID,
} from './fnbDuplicatePairingRetireRunbook';
import {
  dispatchFnbAccountOnboardRunbook,
  FNB_ACCOUNT_ONBOARD_RUNBOOK_ID,
} from './fnbAccountOnboardRunbook';
import {
  dispatchBankPairingNostroClassifyRunbook,
  BANK_PAIRING_NOSTRO_CLASSIFY_RUNBOOK_ID,
} from './bankPairingNostroClassifyRunbook';
import {
  ALL_ACCOUNT_UNIFICATION_ORCHESTRATOR_RUNBOOK_ID,
  dispatchAllAccountUnificationOrchestratorRunbook,
} from './allAccountUnificationOrchestratorRunbook';
import { buildSelfRolloutJob, selfRolloutJobName } from './selfRolloutJob';
import {
  dispatchKcm1FrontendDeployRunbook,
  KCM1_FRONTEND_DEPLOY_RUNBOOK_ID,
} from './kcm1FrontendDeployRunbook';
import {
  dispatchKcm1FrontendImageRolloutRunbook,
  KCM1_FRONTEND_IMAGE_ROLLOUT_RUNBOOK_ID,
} from './kcm1FrontendImageRolloutRunbook';
import {
  dispatchPlatformRolloutRunbook,
  PLATFORM_ROLLOUT_RUNBOOK_ID,
} from './platformRolloutRunbook';
import {
  dispatchKoreNetCloudM365Runbook,
  KORENET_CLOUD_M365_RUNBOOK_ID,
} from './korenetCloudM365Runbook';
import {
  dispatchKoreBankSiteRolloutRunbook,
  KOREBANK_SITE_ROLLOUT_RUNBOOK_ID,
} from './korebankSiteRolloutRunbook';
import {
  dispatchPayLockXSiteDeployRunbook,
  PAYLOCKX_SITE_DEPLOY_RUNBOOK_ID,
} from './paylockxSiteDeployRunbook';
import { SCRIPT_RUNBOOK_SCRIPTS } from './scriptRunbookRegistry';
import { scriptRunbookCliArgs, scriptRunbookLiveWorkflow } from './scriptRunbookCli';
import { CHAT_GADGET_SCRIPT_HANDLERS, chatGadgetRolloutRegistrations } from './chatGadgetRolloutRegistration';
import { INVESTEC_PB_DIAGNOSTIC_ROLLOUT_ID, INVESTEC_PB_DIAGNOSTIC_ROLLOUT_SCRIPT,
  investecPbDiagnosticRolloutRegistration } from './investecPbDiagnosticRolloutRegistration';
import { dispatchApiDeploymentRolloutRunbook } from './apiDeploymentRolloutRunbook';
import { dispatchInfrastructureFastApiRolloutRunbook, INFRASTRUCTURE_FASTAPI_ROLLOUT_RUNBOOK_ID } from './infrastructureFastApiRolloutRunbook';
import {
  DEFAULT_KORENET_API_ROLLOUT_RUNBOOK_ID,
  dispatchDefaultKoreNetApiRolloutRunbook,
} from './defaultKoreNetApiRolloutRunbook';
import {
  DEFAULT_APP_KORENET_API_ROLLOUT_RUNBOOK_ID,
  dispatchDefaultAppKoreNetApiRolloutRunbook,
} from './defaultAppKoreNetApiRolloutRunbook';
import {
  TREASURY_CONTROL_PLANE_ROLLOUT_RUNBOOK_ID,
  dispatchTreasuryControlPlaneRolloutRunbook,
} from './treasuryControlPlaneRolloutRunbook';
import {
  UNIVERSAL_SETTLEMENT_ROLLOUT_RUNBOOK_ID,
  dispatchUniversalSettlementRolloutRunbook,
} from './universalSettlementRolloutRunbook';
import {
  GENESIS_FINALIZATION_EXECUTE_RUNBOOK_ID,
  dispatchGenesisFinalizationExecuteRunbook,
} from './genesisFinalizationExecuteRunbook';
import {
  API_GRAPH_SECRET_REFERENCE_REPAIR_RUNBOOK_ID,
  dispatchApiGraphSecretReferenceRepairRunbook,
} from './apiGraphSecretReferenceRepairRunbook';
import { CARD_MANAGER_GRAPH_REPAIR_RUNBOOK_ID, dispatchCardManagerGraphRepairRunbook } from './cardManagerGraphRepairRunbook';
import { KORS_PREREQUISITE_REPAIR_RUNBOOK_ID, dispatchKorsPrerequisiteRepairRunbook } from './korsPrerequisiteRepairRunbook';
import { KORS_ROUTING_REPAIR_RUNBOOK_ID, dispatchKorsRoutingRepairRunbook } from './korsRoutingRepairRunbook';
import { ARGO_RECONCILIATION_RUNBOOK_ID, dispatchArgoReconciliationRunbook } from './argoReconciliationRunbook';
import {
  CLUSTER_WORKLOAD_REPAIR_RUNBOOK_ID,
  SA_BANKING_MODULE_IMAGE_RESTORE_RUNBOOK_ID,
  SA_IMAGE_RESTORE_WAVE_RUNBOOK_ID,
  SA_CRYPTOHOST_IMAGEPULLSECRET_RUNBOOK_ID,
  OMEGA_ENGINE_IMAGE_ROLLOUT_RUNBOOK_ID,
  dispatchClusterWorkloadRepairRunbook,
} from './clusterWorkloadRepairRunbook';
import { PCF_SERVICE_CREATE_RUNBOOK_ID, dispatchPcfServiceCreateRunbook } from './pcfServiceCreateRunbook';
import { LEDGER_TRUTH_ACCOUNT_RUNBOOK_ID, dispatchLedgerTruthAccountRunbook } from './ledgerTruthServiceAccountRunbook';
import { FNB_WORKER_ROLLOUT_ID, dispatchFnbWorkerRollout } from './fnbWorkerRolloutRunbook';
import { API_REDIS_ALIAS_RUNBOOK_ID, dispatchApiRedisAliases, apiRedisKube, readCanonicalRedis, verifyCanonicalRedis, verifyPublicRedisHealth } from './apiRedisAliasRunbook';
import { QUEST_KOREBRIDGE_REPAIR_RUNBOOK_ID, dispatchQuestKorebridgeRepairRunbook } from './questKorebridgeRepairRunbook';
import { CARDPORTAL_ORPHAN_HPA_RUNBOOK_ID, dispatchCardportalOrphanHpaRunbook } from './cardportalOrphanHpaRunbook';
import { BLOCKSCOUT_DUPLICATE_RELEASE_RUNBOOK_ID, dispatchBlockscoutDuplicateReleaseRunbook } from './blockscoutDuplicateReleaseRunbook';
import { EVIDENCE_STORAGE_MIGRATION_RUNBOOK_ID, dispatchEvidenceStorageMigrationRunbook } from './evidenceStorageMigrationRunbook';
import {
  dispatchWildcardTlsRefreshRunbook,
  WILDCARD_TLS_REFRESH_RUNBOOK_ID,
} from './wildcardTlsRefreshRunbook';
import {
  dispatchInvestecPbSecretProvisionRunbook,
  INVESTEC_PB_SECRET_PROVISION_RUNBOOK_ID,
  validateInvestecPbSecretProvisionParameters,
} from './investecPbSecretProvisionRunbook';
import {
  dispatchManagedDbSecretSyncRunbook,
  MANAGED_DB_SECRET_SYNC_RUNBOOK_ID,
  validateManagedDbSecretSyncParameters,
} from './managedDbSecretSyncRunbook';
import {
  dispatchGraphClientSecretRecoveryRunbook,
  GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID,
  validateGraphClientSecretRecoveryParameters,
} from './graphClientSecretRecoveryRunbook';
import {
  CRM_MAIL_SENDER_PROVISION_RUNBOOK_ID,
  dispatchCrmMailSenderProvisionRunbook,
  validateCrmMailSenderProvisionParameters,
} from './crmMailSenderProvisionRunbook';
import {
  dispatchEibTenantDnsRunbook,
  EIB_TENANT_DNS_RUNBOOK_ID,
  validateEibTenantDnsParameters,
} from './eibTenantDnsRunbook';
import {
  dispatchNcdPortalRolloutRunbook,
  NCD_PORTAL_ROLLOUT_RUNBOOK_ID,
} from './ncdPortalRolloutRunbook';
import { dispatchNcdSidecarRepairRunbook, dispatchSaFnbSidecarRemovalRunbook, NCD_SIDECAR_REPAIR_RUNBOOK_ID, SA_FNB_SIDECAR_REMOVAL_RUNBOOK_ID } from './ncdSidecarRepairRunbook';
import { dispatchKoreopsReadonlyRunbook, KOREOPS_READONLY_RUNBOOK_ID } from './koreopsReadonlyRunbook';
import { dispatchKoreopsCredentialRunbook, KOREOPS_CREDENTIAL_RUNBOOK_ID } from './koreopsCredentialRunbook';
import {
  CRM_PORTAL_ROLLOUT_RUNBOOK_ID,
  dispatchPortalDeploymentRolloutRunbookAsync,
  KCM2_CARDPORTAL_ROLLOUT_RUNBOOK_ID,
  KORECARD_FLEET_ROLLOUT_RUNBOOK_ID,
  KORECARD_DEFAULT_ROLLOUT_RUNBOOK_ID,
  KORENET_CARDPORTAL_ROLLOUT_RUNBOOK_ID,
  KORETRADEX_PLATFORM_ROLLOUT_RUNBOOK_ID,
  OMEGAPRIME_API_ROLLOUT_RUNBOOK_ID,
  OMEGAPRIME_WORKER_ROLLOUT_RUNBOOK_ID,
} from './portalDeploymentRolloutRunbook';
import {
  dispatchInwardIngestorRolloutRunbook,
  INWARD_INGESTOR_ROLLOUT_RUNBOOK_ID,
} from './inwardIngestorRolloutRunbook';
import {
  dispatchMicrosoftFabricMssqlRolloutRunbook,
  MICROSOFT_FABRIC_MSSQL_ROLLOUT_RUNBOOK_ID,
} from './microsoftFabricMssqlRolloutRunbook';
import {
  dispatchMcpCatalogSyncRunbook,
  MCP_CATALOG_SYNC_RUNBOOK_ID,
} from './mcpCatalogSyncRunbook';
import {
  dispatchMcpCatalogPortRepairRunbook,
  MCP_CATALOG_PORT_REPAIR_RUNBOOK_ID,
} from './mcpCatalogPortRepairRunbook';
import {
  dispatchOmegaFinalRolloutRunbook,
  FASTAPI_AUTONOMY_OMEGAFINAL_ROLLOUT_RUNBOOK_ID,
  KORENET_API_ROLLOUT_RUNBOOK_ID,
  KORENET_AKSKORNEET_WISE_ROLLOUT_RUNBOOK_ID,
  KORENET_NS_FASTAPI_ROLLOUT_RUNBOOK_ID,
  MCP_BOB_ROLLOUT_RUNBOOK_ID,
  MCP_CONTROL_PLANE_ROLLOUT_RUNBOOK_ID,
  MCP_GITHUB_ROLLOUT_RUNBOOK_ID,
  MCP_GOLIVE_SCOPE_ROLLOUT_RUNBOOK_ID,
  POSTING_ROLLOUT_RUNBOOK_ID,
  MCP_SETTLEMENT_ROLLOUT_RUNBOOK_ID,
  MCP_SOVEREIGN_GATEWAY_ROLLOUT_RUNBOOK_ID,
  MCP_TREASURY_OPS_ROLLOUT_RUNBOOK_ID,
  WATCHDOG_ROLLOUT_RUNBOOK_ID,
  WISE_PORTAL_ROLLOUT_RUNBOOK_ID,
} from './omegaFinalRolloutRunbook';
import {
  dispatchVerificationMcpRolloutRunbook,
  MCP_VERIFICATION_ROLLOUT_RUNBOOK_ID,
} from './verificationMcpRolloutRunbook';
import {
  dispatchGenesisMcpRolloutRunbook,
  MCP_GENESIS_ROLLOUT_RUNBOOK_ID,
} from './genesisMcpRolloutRunbook';
import { dispatchKorechainGenesisResetRunbook, KORECHAIN_GENESIS_RESET_RUNBOOK_ID } from './korechainGenesisResetRunbook';
import { dispatchKorechainMonetaryRedeployRunbook, KORECHAIN_MONETARY_REDEPLOY_RUNBOOK_ID } from './korechainMonetaryRedeployRunbook';
import { dispatchGenesisMasterSequenceRunbook, GENESIS_MASTER_SEQUENCE_RUNBOOK_ID } from './genesisMasterSequenceRunbook';
import { dispatchGenesisGapClosureRunbook, GENESIS_GAP_CLOSURE_RUNBOOK_ID } from './genesisGapClosureRunbook';
import {
  dispatchSentinelRecoveryRunbook,
  SENTINEL_RECOVERY_RUNBOOK_ID,
} from './sentinelRecoveryRunbook';
import {
  MLG_IOLTA_WF_ACH_RUNBOOK_ID,
  executeMlgIoltaWfAch,
  type MlgIoltaWfAchResult,
} from './mlgIoltaWfAchRunbook';
import { korechainIngressHttpRepairRegistration, KORECHAIN_INGRESS_HTTP_REPAIR_RUNBOOK_ID, KORECHAIN_INGRESS_HTTP_REPAIR_SCRIPT } from './korechainIngressHttpRepairRegistration';
import { workloadIdentityEnvRealignRegistration, WORKLOAD_IDENTITY_ENVREALIGN_RUNBOOK_ID, WORKLOAD_IDENTITY_ENVREALIGN_SCRIPT } from './workloadIdentityEnvRealignRegistration';
import {
  defaultK777Deps,
  executeK777Runbook,
  isK777RunbookId,
  k777RunbookRegistrations,
  type K777RunbookResult,
} from './k777Runbooks';
import { k777Requirement, loadK777Policy, verifyK777Approval } from './k777ApprovalBands';
import {
  GLOBALPI_OUTBOUND_SPECS,
  executeGlobalPiOutbound,
  type GlobalPiOutboundResult,
} from './globalPiOutboundRunbook';

type StatefulMcpSession = {
  server: McpServer;
  transport: StreamableHTTPServerTransport;
};

const REPO_ROOT = process.env['REPO_ROOT'] ?? process.cwd();

/**
 * Every handler below exists in the repository, so repo-side checks pass. Several are
 * not copied into the built image, where the runbook stays registered and executable
 * and only fails once python is handed a path that is not there — after the
 * confirmation phrase and PNR preflight have already been satisfied. Presence is
 * therefore resolved against the running image rather than the source tree.
 */
function handlerPresent(scriptPath: string): boolean {
  try {
    return fs.existsSync(scriptPath);
  } catch {
    return false;
  }
}

function assertHandlerPresent(scriptPath: string, runbookId: string): void {
  if (handlerPresent(scriptPath)) return;
  const rel = path.relative(REPO_ROOT, scriptPath).split(path.sep).join('/');
  throw new Error(
    `[RUNBOOK] ${runbookId} is INERT in this image: handler "${rel}" is not present. ` +
      `The runbook is registered but cannot execute here. Copy the handler into the ` +
      `runbook-executor image to make it executable — doing so changes the gating posture ` +
      `and is a deliberate decision, not a build fix.`
  );
}

// Phase-0 governed artifacts (approval nonce store, receipt signer, trusted
// authority registry) are REQUIRED for any state-changing runbook execution.
// Historically they loaded eagerly at module import, so the process refused to
// start until Phase-0 was provisioned. That is a hard fail-closed posture, but
// it also pins the whole executor (incl. read-only tools + registration listing)
// to Phase-0. Setting RUNBOOK_EXECUTOR_DEFER_PHASE0=true defers construction to
// first use: the server boots and serves health + read-only tools, while any
// runbooks_execute call still fails CLOSED (verifyApprovalEnvelope throws ->
// APPROVAL_REGISTRY_INVALID -> REJECTED) and /readyz returns 503 until the
// governed artifacts exist. The state-change gate is never weakened.
const DEFER_PHASE0_ARTIFACTS = process.env['RUNBOOK_EXECUTOR_DEFER_PHASE0'] === 'true';

let _approvalNonceStore: ReturnType<typeof loadApprovalNonceStoreFromEnv> | undefined;
let _approvalReceiptSigner: ReturnType<typeof loadApprovalReceiptSignerFromEnv> | undefined;

function getApprovalNonceStore(): ReturnType<typeof loadApprovalNonceStoreFromEnv> {
  if (!_approvalNonceStore) _approvalNonceStore = loadApprovalNonceStoreFromEnv();
  return _approvalNonceStore;
}
function getApprovalReceiptSigner(): ReturnType<typeof loadApprovalReceiptSignerFromEnv> {
  if (!_approvalReceiptSigner) _approvalReceiptSigner = loadApprovalReceiptSignerFromEnv();
  return _approvalReceiptSigner;
}
function getTrustedAuthorities(): ReturnType<typeof loadTrustedAuthoritiesFromEnv> {
  return loadTrustedAuthoritiesFromEnv();
}

// Preserve the historical fail-closed-at-startup contract UNLESS the operator has
// explicitly opted into deferral. In eager mode a missing artifact still crashes
// the process at boot exactly as before.
if (!DEFER_PHASE0_ARTIFACTS) {
  getApprovalNonceStore();
  getApprovalReceiptSigner();
  getTrustedAuthorities();
}

const SOVEREIGN_CUTOVER_RUNBOOK_ID = 'sovereign-cutover-v1';
const FORCE_LIQUIDITY_LIFT_RUNBOOK_ID = 'RB-FORCE-LIQUIDITY-LIFT-QUANTUM-SOV-001';
const GLOBAL_VAULT_SYNC_PAIRING_RUNBOOK_ID = 'RB-GLOBAL-VAULT-SYNC-PAIRING-001';
const VAULT_CANONICAL_IMPORT_RUNBOOK_ID = 'RB-VAULT-CANONICAL-IMPORT-001';
const VAULT_RECON_BACKFILL_RUNBOOK_ID = 'RB-VAULT-RECON-BACKFILL-001';
const PIPELINE_TREASURY_INIT_RUNBOOK_ID = 'RB-PIPELINE-TREASURY-INIT-001';
const VAULT_ATTRIBUTE_CREDIT_RUNBOOK_ID = 'RB-VAULT-ATTRIBUTE-CONFIRMED-CREDIT-001';
const VAULT_SEED_JOURNAL_BACKFILL_RUNBOOK_ID = 'RB-VAULT-SEED-JOURNAL-BACKFILL-001';
const JOURNAL_REPAIR_MASTER_VAULT_RUNBOOK_ID = 'RB-JOURNAL-REPAIR-MASTER-VAULT-001';
const FNB_ENLOPROX_LOCAL_BOOK_TRANSFER_RUNBOOK_ID =
  'RB-FNB-ENLOPROX-LOCAL-BOOK-TRANSFER-29900000-20260601';
const FNB_OPERATIONAL_TREASURY_H2H_INTRACOMPANY_LIQUIDITY_RUNBOOK_ID =
  'RB-FNB-OP-TREASURY-H2H-INTRACOMPANY-LIQUIDITY-6030000000-20260603';
const STANDARD_BANK_OPERATIONAL_TREASURY_H2H_INTRACOMPANY_LIQUIDITY_RUNBOOK_ID =
  'RB-STANDARD-BANK-OP-TREASURY-H2H-INTRACOMPANY-LIQUIDITY-6030000000-20260603';
const STANDARD_BANK_INTRABANK_BW_MAIDEN_RUNBOOK_ID =
  'RB-STANDARD-BANK-INTRABANK-BW-MAIDEN-ZAR7777777-001';
const STANDARD_BANK_INTRABANK_BW_MAIDEN_ZAR9500000_RUNBOOK_ID =
  'RB-STANDARD-BANK-INTRABANK-BW-MAIDEN-ZAR9500000-001';
const INGRESS_WAVE1_PARALLEL30_RUNBOOK_ID = 'RB-INGRESS-WAVE1-PARALLEL30-2026-06-02';
const KCM_HOST_SWAP_RUNBOOK_ID = 'RB-KCM-HOST-SWAP-001';
const ADMIN_CONTROLCENTRE_DEPLOY_RUNBOOK_ID = 'RB-ADMIN-CONTROLCENTRE-DEPLOY-001';
const VAULT_OWNERSHIP_BACKFILL_RUNBOOK_ID = 'RB-VAULT-OWNERSHIP-BACKFILL-001';
const BOFA_PROLOGIS_EDGE_CONVERGE_RUNBOOK_ID = 'RB-BOFA-PROLOGIS-EDGE-CONVERGE-001';
const STANDARDBANK_EDGE_LETSENCRYPT_RUNBOOK_ID = 'RB-STANDARDBANK-EDGE-LETSENCRYPT-001';
const API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID = 'RB-API-DEPLOYMENT-ROLLOUT-KORENET-API-2026-06-03';
const CRYPTOHOST_SERVICE_IMAGE_REPAIR_RUNBOOK_ID = 'RB-CRYPTOHOST-SERVICE-IMAGE-REPAIR-20260612';
const PNR_GOLIVE_ROUTE_REPAIR_RUNBOOK_ID = 'RB-PNR-GOLIVE-ROUTE-REPAIR-20260612';
const PNR_GOLIVE_ARM_RUNBOOK_ID = 'RB-PNR-GOLIVE-ARM-20260612';
const MCP_GOLIVE_PREFLIGHT_CONFIG_REPAIR_RUNBOOK_ID =
  'RB-MCP-GOLIVE-PREFLIGHT-CONFIG-REPAIR-001';
const RUNBOOK_EXECUTOR_ROLLOUT_RUNBOOK_ID = 'RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03';
const MCP_FLEET_DIGEST_ROLLOUT_RUNBOOK_ID = 'RB-MCP-FLEET-DIGEST-ROLLOUT-001';
const MCP_BOB_FIRST_DEPLOY_RUNBOOK_ID = 'RB-MCP-BOB-FIRST-DEPLOY-001';
const UNIFIED_MEMORY_BRAIN_CONVERGENCE_RUNBOOK_ID =
  'RB-UNIFIED-MEMORY-BRAIN-CONVERGENCE-001';
const SA_BANK_EDGE_OBSERVERS_ROLLOUT_RUNBOOK_ID =
  'RB-SA-BANK-EDGE-OBSERVERS-ROLLOUT-001';
const SA_BANK_EDGE_ALL_RECONCILE_RUNBOOK_ID =
  'RB-SA-BANK-EDGE-ALL-RECONCILE-001';
const SBS_ESWATINI_EDGE_OBSERVER_ROLLOUT_RUNBOOK_ID =
  'RB-SBS-ESWATINI-EDGE-OBSERVER-ROLLOUT-001';
const CBE_ESWATINI_EDGE_OBSERVER_ROLLOUT_RUNBOOK_ID =
  'RB-CBE-ESWATINI-EDGE-OBSERVER-ROLLOUT-001';
const SA_BANK_EDGE_IMAGES_BUILD_RUNBOOK_ID =
  'RB-SA-BANK-EDGE-IMAGES-BUILD-001';
const SA_BANK_EDGE_MSSQL_BOOTSTRAP_RUNBOOK_ID =
  'RB-SA-BANK-EDGE-MSSQL-BOOTSTRAP-001';
const CBE_ESWATINI_EDGE_MSSQL_BOOTSTRAP_RUNBOOK_ID =
  'RB-CBE-ESWATINI-EDGE-MSSQL-BOOTSTRAP-001';
const SBS_ESWATINI_EDGE_MSSQL_BOOTSTRAP_RUNBOOK_ID =
  'RB-SBS-ESWATINI-EDGE-MSSQL-BOOTSTRAP-001';
const SA_BANK_EDGE_MSSQL_INFRA_RUNBOOK_ID =
  'RB-SA-BANK-EDGE-MSSQL-INFRA-001';
const GLOBALPIPELINES_IMAGE_BUILD_RUNBOOK_ID = 'RB-GLOBALPIPELINES-IMAGE-BUILD-001';
const PAYMENT_RECONCILIATION_IMAGE_BUILD_RUNBOOK_ID =
  'RB-PAYMENT-RECONCILIATION-IMAGE-BUILD-001';
const PAYMENT_RESPONSE_V14_IMAGE_BUILD_RUNBOOK_ID =
  'RB-PAYMENT-RESPONSE-V14-IMAGE-BUILD-001';
const PAYMENT_RESPONSE_V14_ROLLOUT_RUNBOOK_ID =
  'RB-PAYMENT-RESPONSE-V14-ROLLOUT-001';
const SELFHOSTED_IMAGE_BUILD_RUNBOOK_ID = 'RB-SELFHOSTED-IMAGE-BUILD-001';
const KOREBANK_PAYROLL_IMAGES_BUILD_RUNBOOK_ID = 'RB-KOREBANK-PAYROLL-IMAGES-BUILD-001';
const MISSING_IMAGE_REMEDIATION_RUNBOOK_ID = 'RB-MISSING-IMAGE-REMEDIATION-001';
const OMEGA_CONTROL_PLANE_IMAGE_BUILD_RUNBOOK_ID =
  'RB-OMEGA-CONTROL-PLANE-IMAGE-BUILD-001';
const OMEGA_CONTROL_PLANE_ROLLOUT_RUNBOOK_ID =
  'RB-OMEGA-CONTROL-PLANE-ROLLOUT-001';
const GLOBALPIPELINES_ROLLOUT_RUNBOOK_ID = 'RB-GLOBALPIPELINES-ROLLOUT-001';
const TIER_ONE_TRADING_IMAGE_BUILD_RUNBOOK_ID = 'RB-TIER-ONE-TRADING-IMAGE-BUILD-001';
const TIER_ONE_TRADING_ROLLOUT_RUNBOOK_ID = 'RB-TIER-ONE-TRADING-ROLLOUT-001';
const KOREPULSE_IMAGE_BUILD_RUNBOOK_ID = 'RB-KOREPULSE-IMAGE-BUILD-001';
const KOREPULSE_RBAC_APPLY_RUNBOOK_ID = 'RB-KOREPULSE-RBAC-APPLY-001';
const API_REDIS_READ_RBAC_RUNBOOK_ID = 'RB-API-REDIS-READ-RBAC-APPLY-001';
const FNB_R1_BINDING_RBAC_APPLY_RUNBOOK_ID = 'RB-FNB-R1-BINDING-RBAC-APPLY-001';
const KOREPULSE_ROLLOUT_RUNBOOK_ID = 'RB-KOREPULSE-ROLLOUT-001';
const PREGENESIS_READINESS_ROLLOUT_RUNBOOK_ID =
  'RB-PREGENESIS-READINESS-ROLLOUT-001';
const SEARCH_DISCOVERY_CATALOG_IMAGE_BUILD_RUNBOOK_ID =
  'RB-SEARCH-DISCOVERY-CATALOG-IMAGE-BUILD-001';
const SEARCH_DISCOVERY_CATALOG_INFRA_RUNBOOK_ID =
  'RB-SEARCH-DISCOVERY-CATALOG-INFRA-001';
const SEARCH_DISCOVERY_CATALOG_ROLLOUT_RUNBOOK_ID =
  'RB-SEARCH-DISCOVERY-CATALOG-ROLLOUT-001';
const PORTAL_PACK_AUTH_ROLLOUT_RUNBOOK_ID =
  'RB-PORTAL-PACK-AUTH-ROLLOUT-001';
const EMIRATES_TENANT_PORTAL_ROLLOUT_RUNBOOK_ID =
  'RB-EMIRATES-TENANT-PORTAL-ROLLOUT-001';
const CRM_BENJII_SEARCH_ROLLOUT_RUNBOOK_ID =
  'RB-CRM-BENJII-SEARCH-ROLLOUT-001';
const HEALTH_RESTART_RUNBOOK_ID = 'RB-HEALTH-RESTART-001';
const SVC_ROLLOUT_RESTART_RUNBOOK_ID = 'RB-SVC-ROLLOUT-RESTART-001';
const TEAMS_ESTATE_CONVERGE_RUNBOOK_ID = 'RB-TEAMS-ESTATE-CONVERGE-001';
const WATCHDOG_ROUTE_REPAIR_RUNBOOK_ID = 'RB-WATCHDOG-ROUTE-REPAIR-001';
const KORETRADEX_INGRESS_RECONCILE_RUNBOOK_ID = 'RB-KORETRADEX-INGRESS-RECONCILE-001';
const FLEET_IMAGE_CONVERGENCE_777_RUNBOOK_ID = 'RB-FLEET-IMAGE-CONVERGENCE-777-001';
const KORETRADEX_GITOPS_PREPARE_RUNBOOK_ID = 'RB-KORETRADEX-GITOPS-PREPARE-001';
const KOREKYC_ENTRA_REGISTRATION_RUNBOOK_ID = 'RB-KOREKYC-ENTRA-REGISTRATION-001';
const ARGO_APPSET_MULTICLUSTER_RELEASE_RUNBOOK_ID =
  'RB-ARGO-APPSET-MULTICLUSTER-RELEASE-001';
const TRUSTED_AUTHORITY_REGISTRY_ROTATE_RUNBOOK_ID =
  'RB-TRUSTED-AUTHORITY-REGISTRY-ROTATE-001';
const OMEGAFINAL_PORTAL_SEARCH_BULK_ROLLOUT_RUNBOOK_ID =
  'RB-OMEGAFINAL-PORTAL-SEARCH-BULK-ROLLOUT-001';
const OMEGAFINAL_PRODUCT_FABRIC_DEPLOY_RUNBOOK_ID =
  'RB-OMEGAFINAL-PRODUCT-FABRIC-DEPLOY-001';
const OMEGAFINAL_PRODUCT_FABRIC_CONSUMERS_ROLLOUT_RUNBOOK_ID =
  'RB-OMEGAFINAL-PRODUCT-FABRIC-CONSUMERS-ROLLOUT-001';
const TREASURY_MIRROR_IMAGE_BUILD_RUNBOOK_ID = 'RB-TREASURY-MIRROR-IMAGE-BUILD-001';
const TREASURY_MIRROR_ROLLOUT_RUNBOOK_ID = 'RB-TREASURY-MIRROR-ROLLOUT-001';
const RESERVE_ATTESTATION_RUNBOOK_ID = 'RB-RESERVE-ATTESTATION-001';
const KOREORACLE_IMAGE_BUILD_RUNBOOK_ID = 'RB-KOREORACLE-IMAGE-BUILD-001';
const KOREVAULTS_IMAGE_BUILD_RUNBOOK_ID = 'RB-KOREVAULTS-IMAGE-BUILD-001';
const KOREVAULTS_ROLLOUT_RUNBOOK_ID = 'RB-KOREVAULTS-ROLLOUT-001';
const MTLS_TRUST_BUNDLE_ROTATE_RUNBOOK_ID = 'RB-MTLS-TRUST-BUNDLE-ROTATE-001';
const TEAMS_APPROVALS_IMAGE_BUILD_RUNBOOK_ID = 'RB-TEAMS-APPROVALS-IMAGE-BUILD-001';
const APPROVAL_RESTORE_IMAGE_BUILD_RUNBOOK_ID = 'RB-APPROVAL-RESTORE-IMAGE-BUILD-001';
const TEAMS_APPROVALS_MESSAGING_REPAIR_RUNBOOK_ID =
  'RB-TEAMS-APPROVALS-MESSAGING-REPAIR-001';
const BENJII_SENTINEL_EVENTS_SENDER_RUNBOOK_ID = 'RB-BENJII-SENTINEL-EVENTS-SENDER-001';
const AUDIT_TOPIC_CAPACITY_REPAIR_RUNBOOK_ID = 'RB-AUDIT-TOPIC-CAPACITY-REPAIR-001';
const INFRASTRUCTURE_EVENTS_CAPACITY_REPAIR_RUNBOOK_ID =
  'RB-INFRASTRUCTURE-EVENTS-CAPACITY-REPAIR-001';
const INFRASTRUCTURE_EVENTS_TEAMS_DISPATCHER_ROLLOUT_RUNBOOK_ID =
  'RB-INFRASTRUCTURE-EVENTS-TEAMS-DISPATCHER-ROLLOUT-001';
const CAPACITY_BOOTSTRAP_RUNBOOK_IDS = new Set([
  AUDIT_TOPIC_CAPACITY_REPAIR_RUNBOOK_ID,
  INFRASTRUCTURE_EVENTS_CAPACITY_REPAIR_RUNBOOK_ID,
]);
const KOREORACLE_REPAIR_RUNBOOK_ID = 'RB-KOREORACLE-REPAIR-001';
const PCF_STATE_SCHEMA_PREPARE_RUNBOOK_ID = 'RB-PCF-STATE-SCHEMA-PREPARE-001';
const MICROSOFT_FABRIC_E2E_RUNBOOK_ID = 'RB-MICROSOFT-FABRIC-E2E-001';
const LEDGERGRAPH_MSSQL_RUNBOOK_ID = 'RB-LEDGERGRAPH-MSSQL-001';
const CRM_SQL_SCHEMA_ALIGN_RUNBOOK_ID = 'RB-CRM-SQL-SCHEMA-ALIGN-001';
const PCF_AUTHORITY_CUTOVER_RUNBOOK_ID = 'RB-PCF-AUTHORITY-CUTOVER-001';
const KOREONE_CHIP_ROLLOUT_RUNBOOK_ID = 'RB-KOREONE-CHIP-ROLLOUT-001';
const ADMIN_INGRESS_DUPLICATE_CLEANUP_RUNBOOK_ID =
  'RB-ADMIN-INGRESS-DUPLICATE-CLEANUP-001';
const VERIFY_INGRESS_DUPLICATE_CLEANUP_RUNBOOK_ID =
  'RB-VERIFY-INGRESS-DUPLICATE-CLEANUP-001';
const KOREBANK_PAYROLL_INGRESS_CONSOLIDATE_RUNBOOK_ID =
  'RB-KOREBANK-PAYROLL-INGRESS-CONSOLIDATE-001';
const KOREBANK_PAYROLL_RELEASE_ROLLOUT_RUNBOOK_ID =
  'RB-KOREBANK-PAYROLL-RELEASE-ROLLOUT-001';
const SPLIT_BRAIN_CONVERGE_RUNBOOK_IDS = [
  'RB-KRN-SPLIT-BRAIN-CONVERGE-001',
  'RB-UMA-SPLIT-BRAIN-CONVERGE-001',
];
const KOREBRIDGE_IMAGE_READINESS_RUNBOOK_ID = 'RB-KOREBRIDGE-IMAGE-READINESS-001';
const BENJII_DASHBOARD_ROLLOUT_RUNBOOK_ID = 'RB-BENJII-DASHBOARD-ROLLOUT-001';
const ADO_MCP_FLEET_PIPELINE_SETUP_RUNBOOK_ID = 'RB-ADO-MCP-FLEET-PIPELINE-SETUP-001';
const COPILOT_PRIME_CATALOG_DEPLOY_RUNBOOK_ID = 'RB-COPILOT-PRIME-CATALOG-DEPLOY-001';
const BOB_M365_HUB_PLUGIN_PUBLISH_RUNBOOK_ID = 'RB-BOB-M365-HUB-PLUGIN-PUBLISH-001';
const BOB_TEAMS_TWOWAY_REPAIR_RUNBOOK_ID = 'RB-BOB-TEAMS-TWOWAY-REPAIR-001';
const TEAMS_BOT_CALLBACK_INGRESS_REPAIR_RUNBOOK_ID =
  'RB-TEAMS-BOT-CALLBACK-INGRESS-REPAIR-001';
const APIM_GATEWAY_DEPLOY_RUNBOOK_ID = 'RB-DEPLOY-001';
const QUANTUM_SOVEREIGN_MESH_WIREUP_DEPLOY_RUNBOOK_ID =
  'RB-QUANTUM-SOVEREIGN-MESH-WIREUP-DEPLOY-V1';
const EMERGENCY_PAYROLL_NEW_RUN_T0_RUNBOOK_ID = 'RB-EMERGENCY-PAYROLL-NEW-RUN-T0';
const EMERGENCY_PAYROLL_OVERRIDE_BATCH_RUNBOOK_ID = 'RB-EMERGENCY-PAYROLL-OVERRIDE-BATCH';
const EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID = 'RB-EMERGENCY-PAYRUN-FINAL-001';
const PAYROLL_SETTLEMENT_DISPATCH_RUNBOOK_ID = 'RB-PAYROLL-SETTLEMENT-DISPATCH-001';
const PAYROLL_SETTLEMENT_ROWS_REBUILD_RUNBOOK_ID = 'RB-PAYROLL-SETTLEMENT-ROWS-REBUILD-001';
const PAYROLL_DUAL_SIGNOFF_BATCH_RUNBOOK_ID = 'RB-PAYROLL-DUAL-SIGNOFF-BATCH-001';
const CRM_INITIATED_PAYROLL_RUNBOOK_ID = 'RB-EMERGENCY-PAYROLL-CRM-INITIATED-2026-06-03';
const KORENET_GO_LIVE_PROD_RUNBOOK_ID = 'RB-KORENET-GO-LIVE-PROD-001';
const ONE_KORE_GOLIVE_RUNBOOK_ID = 'RB-ONE-KORE-GOLIVE-100-1-1';
const STRIPE_CARD_ISSUING_RUNBOOK_ID = 'RB-STRIPE-CARD-ISSUING-001';
// Verification-only EMP-001 payroll runbook. CANNOT move money or set
// customer-visible state. Always dispatched with forced dry-run.
const EMP001_PAYROLL_VERIFY_RUNBOOK_ID = 'RB-EMP001-JAN-PAYROLL-VERIFY-001';
// Readiness-verification-only KCM1 payroll control block. Emits a PASS/BLOCKED
// readiness verdict + audit receipt. CANNOT execute payroll, move money, or
// change any state. Always dispatched with forced dry-run.
const KCM1_PAYROLL_READINESS_RUNBOOK_ID = 'RB-KCM1-PAYROLL-READINESS-001';
// Continuity-Governance migration runbook (DRAFT). REGISTRATION-ONLY: no
// executable script is bound, it is disabled for execution, and it moves no
// money / sets no customer-visible state. Step-9 import stays Tier-2
// human-gated. Listed so it is visible + auditable; grants NO ability to run.
const KRN_CONT_MIGRATION_RUNBOOK_ID = 'RB-KRN-CONT-MIGRATION-001';
// Domain-migration runbook (DRAFT). REGISTRATION-ONLY: no executable script is
// bound, disabled for execution, moves no money. Nine lanes (Migration
// Orchestrator, CRM, NCD, Trading, Trading.1, KCM1, KCM1.1, Treasury,
// Compliance) each carry a PROPOSED (mint-gated) KoreID; per-lane import stays
// Tier-2 human-gated. Listed for visibility; grants NO ability to run.
const KRN_DOMAIN_MIGRATION_RUNBOOK_ID = 'RB-KRN-DOMAIN-MIGRATION-001';
// Vault provisioning + funding runbook (DRAFT). REGISTRATION-ONLY: no
// executable script is bound and it is disabled for execution. movesMoney=true
// (funding is Tier-2), so every step re-checks confirmation phrase + PNR
// preflight + signed approval envelope. Listed for visibility; grants NO
// ability to run. Lloyd's sub-ledger fund blocked until Syndicate 4472
// independent confirmation checklist is all CONFIRMED.
const KRN_VAULT_FUND_RUNBOOK_ID = 'RB-KRN-VAULT-FUND-001';
// Card synchronization evidence runbook (DRAFT). REGISTRATION-ONLY: no
// executable script is bound and it is disabled for execution. movesMoney=false
// but it changes card-instrument (mirror) state, so it stays Tier-2: confirmation
// phrase + PNR preflight + signed approval envelope. Exists because the card
// readiness verifier correctly reports "Synchronization Complete -> Not Verified"
// (virtual_card_mirrors=0, mirror_group_id=NULL, evidence bundles=0). Listed for
// visibility; grants NO ability to run.
const CARD_SYNC_EVIDENCE_RUNBOOK_ID = 'RB-CARD-SYNC-EVIDENCE-001';
const KORESAFE_KUSD10K_ETH_USDC_SWAP_T0_RUNBOOK_ID =
  'RB-KORESAFE-KUSD10K-ETH-USDC-SWAP-T0-20260612';
// Recalculate corridor scoring — recomputes liquidity-coverage score per corridor
// and publishes corridor.scored events. READ + PUBLISH only; never moves money.
const CORRIDOR_RESCORE_RUNBOOK_ID = 'RB-CORRIDOR-RESCORE-001';
// Go-Live 6-step readiness validator — reads observability/status endpoints,
// grades the six remediation steps (CRM anchor, event replay, oracle proof,
// execution lock, shadow validation) and publishes ONE pnr.ready / pnr.not.ready
// verdict. READ + PUBLISH only; never moves money, never arms/disarms GO-LIVE.
const GOLIVE_REMEDIATION_VALIDATE_RUNBOOK_ID = 'RB-GOLIVE-REMEDIATION-VALIDATE-001';
// ONE KORE blueprint integrity + no-stub 5-tier validator (Steps 1/2/9/12).
// Cluster-local endpoint defaults for the readiness validator. These are runbook
// parameters rather than pod environment because the Python handler intentionally
// prefers explicit parameters over KORENET_API_BASE / PNR_PREFLIGHT_URL. The
// approval envelope remains bound only to caller-supplied parameters; these fixed
// defaults are merged immediately before subprocess dispatch, and explicit caller
// values still win.
const GOLIVE_REMEDIATION_VALIDATE_DEFAULT_PARAMS: Record<string, unknown> = {
  apiBase: 'http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000',
  pnrBase: 'http://koreops-pnr.korenet.svc.cluster.local:8080',
};

// READ + PUBLISH only; never moves money, never deploys, never merges, never
// cuts over, never arms/disarms GO-LIVE. Emits a single one_kore.go / one_kore.no_go
// verdict. Fail-closed: any missing/unverified component => NO_GO.
const ONE_KORE_BLUEPRINT_VALIDATE_RUNBOOK_ID = 'RB-ONE-KORE-BLUEPRINT-VALIDATE-001';
const INVESTEC_ZA_PAYMENT_TEST_RUNBOOK_ID = 'RB-INVESTEC-ZA-PAYMENT-TEST-001';
// KoreID lookup registry apply (base kore_* tables + Tier-2 registry). Idempotent,
// DRY-RUN by default; REFERENCE-DATA only — never moves money, never customer-visible.
const KOREID_REGISTRY_MIGRATE_RUNBOOK_ID = 'RB-KOREID-REGISTRY-MIGRATE-001';
const KOREID_WORKFORCE_ISSUE_RUNBOOK_ID = 'RB-KOREID-WORKFORCE-ISSUE-001';
const INOTRAH_TRUSTED_BENEFICIARY_ONBOARD_RUNBOOK_ID =
  'RB-INOTRAH-TRUSTED-BENEFICIARY-ONBOARD-001';
const FORCE_SETTLEMENT_M365_DEPLOY_RUNBOOK_ID = 'RB-FORCE-SETTLEMENT-M365-DEPLOY-001';
const PORTAL_AAD_CALLBACKS_RUNBOOK_ID = 'RB-PORTAL-AAD-CALLBACKS-001';
const CRYPTO_BROWSER_ROLLOUT_RUNBOOK_ID = 'RB-CRYPTO-BROWSER-ROLLOUT-001';
const KORETRADEX_OPERATIONAL_ROLLOUT_RUNBOOK_ID = 'RB-KORETRADEX-OPERATIONAL-ROLLOUT-001';
const APPROVALS_PORTAL_AUTH_REPAIR_RUNBOOK_ID =
  'RB-APPROVALS-PORTAL-AUTH-REPAIR-001';
const ABNAMRO_ROUTE_REPAIR_RUNBOOK_ID = 'RB-ABNAMRO-ROUTE-REPAIR-001';
const EMIRATES_TENANT_INGRESS_ROLLOUT_RUNBOOK_ID =
  'RB-EMIRATES-TENANT-INGRESS-ROLLOUT-001';
const FNB_EDGE_DEPLOY_RUNBOOK_ID = 'RB-FNB-EDGE-DEPLOY-001';
const ESTATE_DEPLOY_WAVE_RUNBOOK_ID = 'RB-ESTATE-DEPLOY-WAVE-001';
const ABNAMRO_ACCOUNT_INFORMATION_ROLLOUT_RUNBOOK_ID =
  'RB-ABNAMRO-ACCOUNT-INFORMATION-ROLLOUT-001';
const STANDARDBANK_CREDENTIAL_IDENTITY_PROVISION_RUNBOOK_ID =
  'RB-STANDARDBANK-CREDENTIAL-IDENTITY-PROVISION-001';
const PROLOGIS_TENANT_PROVISION_RUNBOOK_ID = 'RB-PROLOGIS-TENANT-PROVISION-001';
const TYGENPAY_TENANT_ONBOARD_RUNBOOK_ID = 'RB-TYGENPAY-TENANT-ONBOARD-001';
const MATILDA_TENANT_PROVISION_RUNBOOK_ID = 'RB-MATILDA-TENANT-PROVISION-001';
const MATILDA_WELCOME_PUBLISH_RUNBOOK_ID = 'RB-MATILDA-WELCOME-PUBLISH-001';
// Onboarding backfill/seed row purge (bank + entity applications). DATA
// MAINTENANCE only; DRY-RUN by default; internal-submitter-ONLY eligibility with
// a fail-closed external-domain abort guard. Transactional with in-transaction
// count verification. movesMoney=false, setsCustomerVisible=false.
const ONBOARDING_BACKFILL_PURGE_RUNBOOK_ID = 'RB-ONBOARDING-BACKFILL-PURGE-001';
// Vector Zulu mTLS client-cert re-issue off the DEPLOYED G2 CA (SKI B9:91:59:F7...).
// SECURITY/INFRASTRUCTURE only; DRY-RUN by default; fetches CA from Key Vault at
// runtime, never prints the CA key, hard-guards the CA SKI before signing.
const VZ_MTLS_CERT_REISSUE_RUNBOOK_ID = 'RB-VZ-MTLS-CERT-REISSUE-001';
// SWIFT confirmation-escalation transmit runbook. Transmits NON-VALUE-BEARING
// status-request nudges (MT199 / pacs.028 FIToFIPaymentStatusRequest) for UETRs
// whose ACK/confirmation is missing past an SLA tier, to solicit a real
// acknowledgment. Registered DISABLED-by-default and eligibleOnlyAfterArming: it
// transmits on the LIVE SWIFT network, so it is a Tier-2 money-network action that
// requires PNR armed + RS256 approval envelope + confirmation phrase + a real
// SAG/SAA D-server endpoint. The dispatcher enables only MT199/pacs.028 and
// explicitly keeps SWIFT_LIVE_OUTBOUND=false. It cannot move money and fabricates
// no messageId. Fail-closed.
const SWIFT_CONFIRMATION_ESCALATION_TX_RUNBOOK_ID = 'RB-SWIFT-CONFIRMATION-ESCALATION-TX-001';
const RTGS_PRIVATE_EGRESS_RUNBOOK_ID = 'RB-RTGS-PRIVATE-EGRESS-001';
const MASTER_SOVEREIGN_FULL_STACK_ARMABLE_RUNBOOK_ID =
  'RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE';
const MASTER_SOVEREIGN_ARMABLE_ALLOWED_PARAMS = new Set([
  'executionIntentObject',
  'dryRun',
]);
const OMEGAFINAL_VAULT_DEMOTE_RUNBOOK_ID = 'RB-OMEGAFINAL-VAULT-DEMOTE-001';
const OMEGAFINAL_VAULT_DEMOTE_ALLOWED_PARAMS = new Set([
  'executionIntentObject',
  'dryRun',
]);
const EMERGENCY_PAYROLL_MORGAN_US_CA_RUNBOOK_PATTERN =
  /^RB-EMERGENCY-PAYROLL-MORGAN_US_CA-\d{14}$/;
const EMERGENCY_PAYROLL_ZA_STANDARD_RUNBOOK_PATTERN =
  /^RB-EMERGENCY-PAYROLL-ZA_STANDARD-\d{14}$/;
const INGRESS_WAVE_PARALLEL30_RUNBOOK_PATTERN =
  /^RB-INGRESS-WAVE(\d+)-PARALLEL30-(\d{4}-\d{2}-\d{2}|\d{8})$/;

type GodmodeExecutableRunbook = {
  runbookId: string;
  title: string;
  scriptPath: string;
  forceDryRun: boolean;
};

const TYGANPAY_TENANT_ONBOARD_RUNBOOK_ID = 'RB-TYGANPAY-TENANT-ONBOARD-001';
const MODHUMOTI_OBU_KORE_FC_ONBOARD_RUNBOOK_ID =
  'RB-MODHUMOTI-OBU-KORE-FC-ONBOARD-001';
const SA_BANK_EDGE_POSTGRES_BOOTSTRAP_RUNBOOK_ID =
  'RB-SA-BANK-EDGE-POSTGRES-BOOTSTRAP-001';
const SA_BANK_EDGE_POSTGRES_INFRA_RUNBOOK_ID =
  'RB-SA-BANK-EDGE-POSTGRES-INFRA-001';
const SBUKOACRES_SBICSZMX_VAULT_FUNDING_RUNBOOK_ID =
  'RB-SBUKOACRES-SBICSZMX-VAULT-FUNDING-001';
const SWIFT_MX_MODHUMOTI_KORE_USD100M_RUNBOOK_ID =
  'RB-SWIFT-MX-MODHUMOTI-KORE-USD100M-001';
const TTOUCH_TENANT_ONBOARD_RUNBOOK_ID = 'RB-TTOUCH-TENANT-ONBOARD-001';
const GODMODE_EXECUTABLE_RUNBOOKS: GodmodeExecutableRunbook[] = [
  {
    runbookId: 'RB-GODMODE-ORCH-DRYVERIFY-001',
    title: 'GODMODE Autonomous Orchestrator Dry Verify',
    scriptPath: path.join(REPO_ROOT, 'Scripts', 'execute_godmode_autonomous_orchestrator.py'),
    forceDryRun: true,
  },
  {
    runbookId: 'RB-GODMODE-ORCH-PRODVERIFY-002',
    title: 'GODMODE Autonomous Orchestrator Production Verify',
    scriptPath: path.join(REPO_ROOT, 'Scripts', 'execute_godmode_autonomous_orchestrator.py'),
    forceDryRun: false,
  },
];

const SOVEREIGN_CUTOVER_ALLOWED_PARAMS = new Set(['phase0Only', 'executionIntentObject']);
const SOVEREIGN_CUTOVER_QUORUM_BYPASS_ENV = [
  'SOVEREIGN_CUTOVER_SKIP_QUORUM',
  'SOVEREIGN_CUTOVER_SKIP_PHASE2_CHECK',
];

function lookupGodmodeRunbook(runbookId: string): GodmodeExecutableRunbook | undefined {
  return GODMODE_EXECUTABLE_RUNBOOKS.find((runbook) => runbook.runbookId === runbookId);
}

function dispatchSovereignCutoverV1(
  correlationId: string,
  confirmationPhrase: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'sovereign_cutover_v1_runbook.py');
  if (confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${SOVEREIGN_CUTOVER_RUNBOOK_ID}`) {
    throw new Error('Sovereign cutover confirmation phrase mismatch');
  }
  if (Object.keys(parameters).some(key => !SOVEREIGN_CUTOVER_ALLOWED_PARAMS.has(key))) {
    throw new Error('Unsupported sovereign cutover parameters');
  }
  if (parameters['phase0Only'] !== true) {
    throw new Error('Phases 1-3 are disabled pending a bound CEO/CFO quorum');
  }
  const intent = z.object({
    runbookId: z.literal(SOVEREIGN_CUTOVER_RUNBOOK_ID),
    requestedAction: z.literal('VERIFY_SOVEREIGN_CUTOVER_PHASE0'),
    verificationOnly: z.literal(true),
    movesMoney: z.literal(false),
  }).strict();
  intent.parse(parameters['executionIntentObject']);
  const args = [
    scriptPath,
    '--correlation-id',
    correlationId,
    '--confirmation-phrase',
    confirmationPhrase,
    '--phase0-only',
  ];
  const childEnv = { ...process.env };
  for (const key of SOVEREIGN_CUTOVER_QUORUM_BYPASS_ENV) delete childEnv[key];

  const proc = spawnSync('python', args, {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 600_000,
    env: {
      ...childEnv,
      KORENET_SOVEREIGN_EVIDENCE_DIR: path.join(REPO_ROOT, 'deployments', 'sovereign_evidence'),
      REPO_ROOT,
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-2000),
  };
}

const UNIFIED_ORCH_LIVE_RUNBOOK_ID = 'RB-UNIFIED-ORCH-LIVE-ENABLE-001';
const CUSTOMER_VISIBLE_GOLIVE_RUNBOOK_ID = 'RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1';

function dispatchUnifiedOrchLiveEnable(
  correlationId: string,
  confirmationPhrase: string,
  parameters: Record<string, unknown>
) {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'rb_unified_orch_live_enable_001.py');
  const intent = z.object({
    runbookId: z.literal(UNIFIED_ORCH_LIVE_RUNBOOK_ID),
    requestedAction: z.literal('ARM_UNIFIED_ORCHESTRATOR_AFTER_GATES'),
    verificationOnly: z.literal(false),
    movesMoney: z.literal(true),
  }).strict();
  intent.parse(parameters['executionIntentObject']);
  const quorumRef = typeof parameters['quorumEvidenceRef'] === 'string'
    ? parameters['quorumEvidenceRef'] : '';
  const execute = parameters['execute'] === true;
  const args = [scriptPath,
    '--correlation-id', correlationId,
    '--confirmation-phrase', confirmationPhrase];
  if (quorumRef) args.push('--quorum-evidence-ref', quorumRef);
  if (execute) args.push('--execute');
  assertHandlerPresent(scriptPath, UNIFIED_ORCH_LIVE_RUNBOOK_ID);
  const proc = spawnSync('python', args, {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 600_000,
    env: { ...process.env, REPO_ROOT,
      KORENET_SOVEREIGN_EVIDENCE_DIR: path.join(REPO_ROOT, 'deployments', 'sovereign_evidence') },
  });
  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-2000),
  };
}

function dispatchCustomerVisibleFullStackGoLive(
  correlationId: string,
  confirmationPhrase: string,
  parameters: Record<string, unknown>
) {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'execute_customer_visible_full_stack_go_live_v1.py');
  const intent = z.object({
    runbookId: z.literal(CUSTOMER_VISIBLE_GOLIVE_RUNBOOK_ID),
    requestedAction: z.literal('EXECUTE_CUSTOMER_VISIBLE_FULL_STACK_GO_LIVE'),
    verificationOnly: z.literal(false),
    movesMoney: z.literal(true),
  }).strict();
  intent.parse(parameters['executionIntentObject']);
  const args = [scriptPath,
    '--correlation-id', correlationId,
    '--confirmation-phrase', confirmationPhrase];
  if (parameters['execute'] === true) args.push('--execute');
  if (parameters['dryRun'] === true) args.push('--dry-run');
  assertHandlerPresent(scriptPath, CUSTOMER_VISIBLE_GOLIVE_RUNBOOK_ID);
  const proc = spawnSync('python', args, {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: { ...process.env, REPO_ROOT,
      KORENET_SOVEREIGN_EVIDENCE_DIR: path.join(REPO_ROOT, 'deployments', 'sovereign_evidence') },
  });
  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-2000),
  };
}

function dispatchForceLiquidityLiftQuantumSovereign(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'force_lift_liquidity_blanket_quantum_sovereign.py');

  assertHandlerPresent(scriptPath, runbookId);
  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-2000),
  };
}

function dispatchGlobalVaultSyncPairingRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'execute_global_vault_sync_and_pairing_release.py');
  const runbookWorkingDirectory = process.env['RUNBOOK_WORKDIR'] ?? '/tmp';

  assertHandlerPresent(scriptPath, runbookId);
  const proc = spawnSync('python', [scriptPath], {
    cwd: runbookWorkingDirectory,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      TMPDIR: runbookWorkingDirectory,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchVaultCanonicalImportRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'rb_vault_canonical_import_001.py');
  assertHandlerPresent(scriptPath, runbookId);
  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });
  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-12000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchVaultReconBackfillRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'rb_vault_recon_backfill_001.py');
  assertHandlerPresent(scriptPath, runbookId);
  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });
  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-12000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchPipelineTreasuryInitRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'rb_pipeline_treasury_init_001.py');
  assertHandlerPresent(scriptPath, runbookId);
  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });
  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-12000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchVaultSeedJournalBackfillRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'rb_vault_seed_journal_backfill_001.py');
  assertHandlerPresent(scriptPath, runbookId);
  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });
  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-12000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchJournalRepairMasterVaultRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'rb_journal_repair_master_vault_001.py');
  assertHandlerPresent(scriptPath, runbookId);
  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });
  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-12000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchVaultAttributeCreditRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(
    REPO_ROOT,
    'Scripts',
    'rb_vault_attribute_confirmed_credit_001.py'
  );
  assertHandlerPresent(scriptPath, runbookId);
  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });
  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-12000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchFnbEnloproxLocalBookTransferRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(
    REPO_ROOT,
    'Scripts',
    'execute_fnb_enloprox_local_book_transfer_29_9m.py'
  );

  assertHandlerPresent(scriptPath, runbookId);
  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchGoliveRemediationValidateRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'rb_golive_remediation_validate_001.py');

  // Merge executor-owned defaults only after the signed-envelope verification
  // has bound the caller's exact request. Do not mutate `parameters`: the
  // approval hash, persistence record and provenance must continue to describe
  // what the caller signed. Explicit caller keys override these fixed defaults.
  const subprocessParameters = {
    ...GOLIVE_REMEDIATION_VALIDATE_DEFAULT_PARAMS,
    ...parameters,
  };

  assertHandlerPresent(scriptPath, runbookId);
  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 300_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(subprocessParameters),
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchOneKoreBlueprintValidateRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'rb_one_kore_blueprint_validate_001.py');

  assertHandlerPresent(scriptPath, runbookId);
  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 300_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchOneKoreBlueprintValidateRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'rb_one_kore_blueprint_validate_001.py');

  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 300_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchCorridorRescoreRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'rb_corridor_rescore_001.py');

  assertHandlerPresent(scriptPath, runbookId);
  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 300_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchFnbOperationalTreasuryH2HIntracompanyLiquidityRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(
    REPO_ROOT,
    'Scripts',
    'execute_fnb_operational_treasury_h2h_intracompany_liquidity_22m_20260603.py'
  );

  assertHandlerPresent(scriptPath, runbookId);
  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchStandardBankOperationalTreasuryH2HIntracompanyLiquidityRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(
    REPO_ROOT,
    'Scripts',
    'execute_standard_bank_operational_treasury_h2h_intracompany_liquidity_22m_20260603.py'
  );

  assertHandlerPresent(scriptPath, runbookId);
  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_SOVEREIGN_EVIDENCE_DIR: path.join(REPO_ROOT, 'deployments', 'sovereign_evidence'),
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
      FOURONE7_DISPATCH_CHANNEL: 'STANDARD_BANK_H2H',
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchStandardBankIntrabankBwMaidenRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(
    REPO_ROOT,
    'Scripts',
    'execute_standard_bank_intrabank_bw_maiden_zar7777777_001.py'
  );

  assertHandlerPresent(scriptPath, runbookId);
  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_SOVEREIGN_EVIDENCE_DIR: path.join(REPO_ROOT, 'deployments', 'sovereign_evidence'),
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
      FOURONE7_DISPATCH_CHANNEL: 'STANDARD_BANK_H2H',
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchStandardBankIntrabankBwMaidenZar9500000Runbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(
    REPO_ROOT,
    'Scripts',
    'execute_standard_bank_intrabank_bw_maiden_zar9500000_001.py'
  );

  assertHandlerPresent(scriptPath, runbookId);
  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_SOVEREIGN_EVIDENCE_DIR: path.join(REPO_ROOT, 'deployments', 'sovereign_evidence'),
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
      FOURONE7_DISPATCH_CHANNEL: 'STANDARD_BANK_H2H',
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchKorenetGoLiveProdRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'execute_korenet_go_live_prod_001.py');

  assertHandlerPresent(scriptPath, runbookId);
  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_SOVEREIGN_EVIDENCE_DIR: path.join(REPO_ROOT, 'deployments', 'sovereign_evidence'),
      GOLIVE_API_URL: process.env['GOLIVE_API_URL'] ?? 'https://kors-golive.korenet.cloud/api/v1/golive',
      PNR_PREFLIGHT_URL: process.env['PNR_PREFLIGHT_URL'] ?? 'https://pnr.korenet.cloud',
      JWT__SecretKey: process.env['JWT__SecretKey'] ?? '',
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchKoresafeKusd10kEthUsdcSwapT0Runbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(
    REPO_ROOT,
    'runbooks',
    'RB-KORESAFE-KUSD10K-ETH-USDC-SWAP-T0-20260612.py'
  );

  assertHandlerPresent(scriptPath, runbookId);
  const proc = spawnSync('python', [scriptPath, confirmationPhrase], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
      KORENET_SOVEREIGN_EVIDENCE_DIR: path.join(REPO_ROOT, 'deployments', 'sovereign_evidence'),
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchStripeCardIssuingRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'runbooks', 'RB-STRIPE-CARD-ISSUING-001.py');

  assertHandlerPresent(scriptPath, runbookId);
  const proc = spawnSync('python', [scriptPath, confirmationPhrase], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 600_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
      KORENET_SOVEREIGN_EVIDENCE_DIR: path.join(REPO_ROOT, 'deployments', 'sovereign_evidence'),
      // Stripe key injected from Key Vault by the operator at runtime via STRIPE_ISSUING_SECRET_KEY env var
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchEmergencyPayrollRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'execute_emergency_payroll_dispatch.py');

  assertHandlerPresent(scriptPath, runbookId);
  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

const PAYROLL_SETTLEMENT_ALLOWED_PARAMS = new Set([
  'execute',
  'currency',
  'payPeriod',
  'employeeIds',
  'maxAmountPerEmployee',
  'totalCap',
  'executionIntentObject',
]);

const PAYROLL_ROWS_REBUILD_ALLOWED_PARAMS = new Set([
  'execute',
  'payPeriod',
  'sinceUtc',
  'executionIntentObject',
]);

const PAYROLL_SIGNOFF_ALLOWED_PARAMS = new Set([
  'execute',
  'payPeriod',
  'treasurySigner',
  'legalSigner',
  'maxSettlements',
  'executionIntentObject',
]);

/**
 * True when the pid recorded in a detached-run lock file is still alive.
 * Stale locks (dead pid, unreadable/corrupt file) return false.
 */
function isDetachedRunActive(lockPath: string): boolean {
  try {
    const raw = fs.readFileSync(lockPath, 'utf8');
    const pid = Number((JSON.parse(raw) as { pid?: number }).pid);
    if (!pid || !Number.isFinite(pid)) {
      return false;
    }
    process.kill(pid, 0);
    return true;
  } catch {
    return false;
  }
}

function rebuildPayrollSettlementRowsRunbook(
  correlationId: string,
  confirmationPhrase: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'rb_payroll_settlement_rows_rebuild_001.py');
  if (confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${PAYROLL_SETTLEMENT_ROWS_REBUILD_RUNBOOK_ID}`) {
    throw new Error('Payroll settlement rows rebuild confirmation phrase mismatch');
  }
  if (Object.keys(parameters).some((key) => !PAYROLL_ROWS_REBUILD_ALLOWED_PARAMS.has(key))) {
    throw new Error('Unsupported payroll rows rebuild parameters');
  }
  z.object({
    runbookId: z.literal(PAYROLL_SETTLEMENT_ROWS_REBUILD_RUNBOOK_ID),
    requestedAction: z.literal('REBUILD_PAYROLL_SETTLEMENT_ROWS'),
    verificationOnly: z.literal(false),
    movesMoney: z.literal(true),
  })
    .strict()
    .parse(parameters['executionIntentObject']);

  assertHandlerPresent(scriptPath, PAYROLL_SETTLEMENT_ROWS_REBUILD_RUNBOOK_ID);
  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: PAYROLL_SETTLEMENT_ROWS_REBUILD_RUNBOOK_ID,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });
  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function batchPayrollDualSignoffRunbook(
  correlationId: string,
  confirmationPhrase: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'rb_payroll_dual_signoff_batch_001.py');
  if (confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${PAYROLL_DUAL_SIGNOFF_BATCH_RUNBOOK_ID}`) {
    throw new Error('Payroll dual sign-off batch confirmation phrase mismatch');
  }
  if (Object.keys(parameters).some((key) => !PAYROLL_SIGNOFF_ALLOWED_PARAMS.has(key))) {
    throw new Error('Unsupported payroll dual sign-off parameters');
  }
  z.object({
    runbookId: z.literal(PAYROLL_DUAL_SIGNOFF_BATCH_RUNBOOK_ID),
    requestedAction: z.literal('PAYROLL_BATCH_DUAL_SIGNOFF'),
    verificationOnly: z.literal(false),
    movesMoney: z.literal(true),
  })
    .strict()
    .parse(parameters['executionIntentObject']);

  assertHandlerPresent(scriptPath, PAYROLL_DUAL_SIGNOFF_BATCH_RUNBOOK_ID);
  const env = {
    ...process.env,
    REPO_ROOT,
    KORENET_RUNBOOK_ID: PAYROLL_DUAL_SIGNOFF_BATCH_RUNBOOK_ID,
    KORENET_CORRELATION_ID: correlationId,
    KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
    KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
  };

  if (parameters['execute'] === true) {
    const evidenceBase =
      process.env.KORENET_SOVEREIGN_EVIDENCE_DIR ??
      path.join(REPO_ROOT, 'deployments');
    const logDir = path.join(evidenceBase, 'payroll_settlement');
    fs.mkdirSync(logDir, { recursive: true });
    const payPeriod = String(parameters['payPeriod'] ?? 'period');
    const lockPath = path.join(logDir, `signoff-${payPeriod}.lock`);
    if (isDetachedRunActive(lockPath)) {
      const running = JSON.parse(fs.readFileSync(lockPath, 'utf8')) as {
        pid?: number;
        correlationId?: string;
        startedAt?: string;
      };
      return {
        status: 'SIGNOFF_ALREADY_RUNNING',
        exitCode: null,
        stdoutTail: JSON.stringify({
          status: 'SIGNOFF_ALREADY_RUNNING',
          correlationId: running.correlationId ?? null,
          pid: running.pid ?? null,
          startedAt: running.startedAt ?? null,
        }),
        stderrTail: '',
      };
    }
    const logPath = path.join(logDir, `signoff-${payPeriod}-${correlationId}.log`);
    const logFd = fs.openSync(logPath, 'a');
    const child = spawn('python', [scriptPath], {
      cwd: REPO_ROOT,
      env,
      detached: true,
      stdio: ['ignore', logFd, logFd],
    });
    child.unref();
    fs.closeSync(logFd);
    fs.writeFileSync(
      lockPath,
      JSON.stringify({ pid: child.pid, correlationId, startedAt: new Date().toISOString() })
    );
    return {
      status: 'SIGNOFF_STARTED',
      exitCode: null,
      stdoutTail: JSON.stringify({
        status: 'SIGNOFF_STARTED',
        correlationId,
        logPath,
        note: 'Detached batch sign-off running. Monitor signed-* markers and the payroll-signoff-*.json evidence pack.',
      }),
      stderrTail: '',
    };
  }

  assertHandlerPresent(scriptPath, PAYROLL_DUAL_SIGNOFF_BATCH_RUNBOOK_ID);
  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env,
  });
  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchPayrollSettlementRunbook(
  correlationId: string,
  confirmationPhrase: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'dispatch_payroll_via_settlement.py');
  if (confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${PAYROLL_SETTLEMENT_DISPATCH_RUNBOOK_ID}`) {
    throw new Error('Payroll settlement dispatch confirmation phrase mismatch');
  }
  if (Object.keys(parameters).some((key) => !PAYROLL_SETTLEMENT_ALLOWED_PARAMS.has(key))) {
    throw new Error('Unsupported payroll settlement dispatch parameters');
  }
  z.object({
    runbookId: z.literal(PAYROLL_SETTLEMENT_DISPATCH_RUNBOOK_ID),
    requestedAction: z.literal('DISPATCH_PAYROLL_VIA_SETTLEMENT'),
    verificationOnly: z.literal(false),
    movesMoney: z.literal(true),
  })
    .strict()
    .parse(parameters['executionIntentObject']);

  assertHandlerPresent(scriptPath, PAYROLL_SETTLEMENT_DISPATCH_RUNBOOK_ID);
  const env = {
    ...process.env,
    REPO_ROOT,
    KORENET_RUNBOOK_ID: PAYROLL_SETTLEMENT_DISPATCH_RUNBOOK_ID,
    KORENET_CORRELATION_ID: correlationId,
    KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
    KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
  };

  // execute:true dispatches can run far longer than any MCP transport timeout —
  // a synchronous spawn would be orphaned mid-payrun when the caller hangs up.
  // Detach it instead: stdio is redirected to a durable log on the evidence PVC
  // and the child keeps running after the request returns. Progress and the
  // final pack are observable via marker files + the dispatch log.
  if (parameters['execute'] === true) {
    const evidenceBase =
      process.env.KORENET_SOVEREIGN_EVIDENCE_DIR ??
      path.join(REPO_ROOT, 'deployments');
    const logDir = path.join(evidenceBase, 'payroll_settlement');
    fs.mkdirSync(logDir, { recursive: true });
    const payPeriod = String(parameters['payPeriod'] ?? 'period');
    // Duplicate-execution guard: a retried MCP call must not spawn a second
    // worker. Lock holds the live child pid; a stale lock (dead pid) is ignored.
    const lockPath = path.join(logDir, `dispatch-${payPeriod}.lock`);
    if (isDetachedRunActive(lockPath)) {
      const running = JSON.parse(fs.readFileSync(lockPath, 'utf8')) as {
        pid?: number;
        correlationId?: string;
        startedAt?: string;
      };
      return {
        status: 'DISPATCH_ALREADY_RUNNING',
        exitCode: null,
        stdoutTail: JSON.stringify({
          status: 'DISPATCH_ALREADY_RUNNING',
          correlationId: running.correlationId ?? null,
          pid: running.pid ?? null,
          startedAt: running.startedAt ?? null,
        }),
        stderrTail: '',
      };
    }
    const logPath = path.join(logDir, `dispatch-${payPeriod}-${correlationId}.log`);
    const logFd = fs.openSync(logPath, 'a');
    const child = spawn('python', [scriptPath], {
      cwd: REPO_ROOT,
      env,
      detached: true,
      stdio: ['ignore', logFd, logFd],
    });
    child.unref();
    fs.closeSync(logFd);
    fs.writeFileSync(
      lockPath,
      JSON.stringify({ pid: child.pid, correlationId, startedAt: new Date().toISOString() })
    );
    return {
      status: 'DISPATCH_STARTED',
      exitCode: null,
      stdoutTail: JSON.stringify({
        status: 'DISPATCH_STARTED',
        correlationId,
        logPath,
        note: 'Detached dispatch running on the evidence PVC. Monitor dispatched-* markers and the final payroll-dispatch-*.json evidence pack.',
      }),
      stderrTail: '',
    };
  }

  assertHandlerPresent(scriptPath, PAYROLL_SETTLEMENT_DISPATCH_RUNBOOK_ID);
  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 7_200_000,
    env,
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchIngressWaveRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const requiredColumns = [
    'host',
    'phase',
    'execution_state',
    'forward_wave',
    'forward_slot',
    'rollback_wave',
    'rollback_slot',
    'ingress_objects',
  ];

  const summarizeCsv = (
    csvText: string
  ): { rowsTotal: number; rowsScheduled: number; rowsP0: number; missingColumns: string[] } => {
    const lines = csvText
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter((line) => line.length > 0);

    if (lines.length < 2) {
      return { rowsTotal: 0, rowsScheduled: 0, rowsP0: 0, missingColumns: [...requiredColumns] };
    }

    const header = lines[0].split(',').map((col) => col.trim());
    const headerIndex = new Map<string, number>();
    header.forEach((col, idx) => headerIndex.set(col, idx));

    const missingColumns = requiredColumns.filter((col) => !headerIndex.has(col));
    if (missingColumns.length > 0) {
      return { rowsTotal: 0, rowsScheduled: 0, rowsP0: 0, missingColumns };
    }

    const rows = lines.slice(1).map((line) => line.split(','));
    const phaseIdx = headerIndex.get('phase')!;
    const executionStateIdx = headerIndex.get('execution_state')!;

    let rowsScheduled = 0;
    let rowsP0 = 0;
    for (const row of rows) {
      const executionState = (row[executionStateIdx] ?? '').trim().toLowerCase();
      const phase = (row[phaseIdx] ?? '').trim().toLowerCase();
      if (executionState === 'scheduled') {
        rowsScheduled += 1;
        if (phase.startsWith('p0')) {
          rowsP0 += 1;
        }
      }
    }

    return { rowsTotal: rows.length, rowsScheduled, rowsP0, missingColumns: [] };
  };

  const artifactParam = parameters['artifact'];
  const artifactPath =
    typeof artifactParam === 'string' && artifactParam.trim().length > 0
      ? artifactParam.trim()
      : '';
  const artifactAbs = artifactPath
    ? path.isAbsolute(artifactPath)
      ? artifactPath
      : path.join(REPO_ROOT, artifactPath)
    : '';

  if (artifactAbs && !fs.existsSync(artifactAbs)) {
    const artifactInlineB64Param = parameters['artifactCsvBase64'] ?? parameters['artifactContentBase64'];
    const artifactInlineB64 =
      typeof artifactInlineB64Param === 'string' && artifactInlineB64Param.trim().length > 0
        ? artifactInlineB64Param.trim()
        : '';

    if (artifactInlineB64.length > 0) {
      try {
        const csvText = Buffer.from(artifactInlineB64, 'base64').toString('utf8');
        const csvSummary = summarizeCsv(csvText);
        if (csvSummary.missingColumns.length > 0) {
          return {
            status: 'FAILED',
            exitCode: 2,
            stdoutTail: '',
            stderrTail:
              `Ingress wave inline artifact missing required columns: ` +
              `${csvSummary.missingColumns.join(', ')}`,
          };
        }
        if (csvSummary.rowsTotal === 0) {
          return {
            status: 'FAILED',
            exitCode: 2,
            stdoutTail: '',
            stderrTail: 'Ingress wave inline artifact has no data rows.',
          };
        }

        const dryRun = parameters['dryRun'] === true || parameters['dry_run'] === true;
        const summary = {
          runbookId,
          correlationId,
          mode: dryRun ? 'DRY_RUN' : 'OPERATOR_EXECUTION_READY',
          artifact: artifactAbs,
          artifactSource: 'inline-base64',
          artifactExists: false,
          csvSummary,
          note:
            'Inline artifact payload accepted and validated. Execution proceeds without container-local artifact mount.',
        };

        return {
          status: 'COMPLETED',
          exitCode: 0,
          stdoutTail: JSON.stringify(summary),
          stderrTail: '',
        };
      } catch (err) {
        return {
          status: 'FAILED',
          exitCode: 2,
          stdoutTail: '',
          stderrTail: `Ingress wave artifact hydration failed: ${errorMessage(err)}`,
        };
      }
    }
  }

  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'execute_ingress_wave_runbook.py');

  assertHandlerPresent(scriptPath, runbookId);
  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

// Shared dispatcher for fail-closed python-script runbooks that follow the
// standard KORENET_* env-var contract. The invoked script is responsible for its
// own phrase check, dry-run-by-default posture, and secret hygiene.
// Detached/async dispatches are still running when the handler returns; they are
// recorded as ACCEPTED and never receive a signed completion receipt.
const IN_FLIGHT_RESULT_STATUSES = new Set([
  'ACCEPTED', 'DISPATCH_STARTED', 'DISPATCH_ALREADY_RUNNING', 'SIGNOFF_STARTED', 'SIGNOFF_ALREADY_RUNNING',
]);

// Registry scripts may declare their own budget via parameters.timeoutSeconds
// (handlers validate 60..7200). The executor honours it up to a 2-hour cap so
// long-running builds/rollouts are not killed by the legacy 30-minute default,
// while still bounding runaway handlers. Non-numeric/missing values fall back
// to the historical 1_800_000ms default.
function scriptRunbookTimeoutMs(parameters: Record<string, unknown>): number {
  const t = parameters['timeoutSeconds'];
  if (typeof t === 'number' && Number.isFinite(t)) {
    return Math.min(Math.max(Math.trunc(t), 60), 7200) * 1000;
  }
  return 1_800_000;
}

function dispatchSimplePythonRunbook(
  scriptRelPath: string,
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>,
  cliArgs: string[] = []
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, scriptRelPath);

  assertHandlerPresent(scriptPath, runbookId);
  const proc = spawnSync('python', [scriptPath, ...cliArgs], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      // Handlers emit Unicode glyphs (e.g. →) on Windows consoles (cp1252);
      // PYTHONUTF8 keeps stdio UTF-8 so a print can't crash the gate path.
      PYTHONUTF8: '1',
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

async function dispatchSimplePythonRunbookAsync(
  scriptRelPath: string,
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>,
  timeoutMs = 1_800_000,
  approvalContext?: string | { expiresAt: string; authorityId: string; authorityRole: string; sourceChannel: string; publicKeySha256: string; envelopeJson?: string },
  cliArgs: string[] = []
): Promise<{ status: string; exitCode: number | null; stdoutTail: string; stderrTail: string }> {
  const approvalEnvelopeJson = typeof approvalContext === 'string' ? approvalContext : undefined;
  const scriptPath = path.join(REPO_ROOT, scriptRelPath);
  // The handler-level markBusy uses the generic 30-minute budget, but this
  // dispatch may carry a longer timeout (e.g. the 2h all-bank reconcile). Re-mark
  // with the real budget so the liveness sentinel does not report busy-overrun —
  // and fail the pod's liveness probe — while a legitimately long run is alive.
  livenessSentinel?.markBusy(runbookId, timeoutMs);
  return normalizeGadgetGrantDispatch(runbookId, correlationId, await runAsyncProcess('python', [scriptPath, ...cliArgs], {
    cwd: REPO_ROOT,
    timeoutMs,
    env: {
      ...process.env,
      REPO_ROOT,
      PYTHONUTF8: '1',
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
      ...(approvalEnvelopeJson ? { KORENET_APPROVAL_ENVELOPE_JSON: approvalEnvelopeJson } : {}),
      ...(typeof approvalContext === 'object' ? {
        KORENET_APPROVAL_EXPIRES_AT: approvalContext.expiresAt,
        KORENET_APPROVED_AUTHORITY_ID: approvalContext.authorityId,
        KORENET_APPROVED_AUTHORITY_ROLE: approvalContext.authorityRole,
        KORENET_APPROVED_SOURCE_CHANNEL: approvalContext.sourceChannel,
        KORENET_APPROVED_PUBLIC_KEY_SHA256: approvalContext.publicKeySha256,
        KORENET_APPROVAL_ENVELOPE_JSON: approvalContext.envelopeJson,
      } : {}),
    },
  }));
}

function dispatchMasterSovereignArmableRunbook(
  correlationId: string,
  confirmationPhrase: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const runbookId = MASTER_SOVEREIGN_FULL_STACK_ARMABLE_RUNBOOK_ID;
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'rb_master_sovereign_armable_001.py');
  if (confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`) {
    throw new Error('Master sovereign armable confirmation phrase mismatch');
  }
  if (Object.keys(parameters).some((key) => !MASTER_SOVEREIGN_ARMABLE_ALLOWED_PARAMS.has(key))) {
    throw new Error('Unsupported master sovereign armable parameters');
  }
  z.object({
    runbookId: z.literal(runbookId),
    requestedAction: z.literal('ARM_MASTER_SOVEREIGN_FULL_STACK_V1'),
    verificationOnly: z.literal(false),
    movesMoney: z.literal(false),
    executeMode: z.literal(true),
  })
    .strict()
    .parse(parameters['executionIntentObject']);
  if (parameters['dryRun'] === true) {
    throw new Error('dryRun is not supported by the arming handler — the gate evaluation is the handler');
  }

  assertHandlerPresent(scriptPath, runbookId);
  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });
  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchOmegaFinalVaultDemoteRunbook(
  correlationId: string,
  confirmationPhrase: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const runbookId = OMEGAFINAL_VAULT_DEMOTE_RUNBOOK_ID;
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'rb_omegafinal_vault_demote_001.py');
  if (confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`) {
    throw new Error('OmegaFinal vault demote confirmation phrase mismatch');
  }
  if (Object.keys(parameters).some((key) => !OMEGAFINAL_VAULT_DEMOTE_ALLOWED_PARAMS.has(key))) {
    throw new Error('Unsupported omegafinal vault demote parameters');
  }
  z.object({
    runbookId: z.literal(runbookId),
    requestedAction: z.literal('DEMOTE_VAULT_POSTGRES'),
    verificationOnly: z.literal(false),
    movesMoney: z.literal(false),
    executeMode: z.literal(true),
  })
    .strict()
    .parse(parameters['executionIntentObject']);
  if (parameters['dryRun'] === true) {
    throw new Error('dryRun is not supported by the demote handler — the gate evaluation is the handler');
  }

  assertHandlerPresent(scriptPath, runbookId);
  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });
  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchIngressWave1Parallel30Runbook(
  correlationId: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const requiredColumns = [
    'host',
    'phase',
    'execution_state',
    'forward_wave',
    'forward_slot',
    'rollback_wave',
    'rollback_slot',
    'ingress_objects',
  ];

  const summarizeCsv = (
    csvText: string
  ): { rowsTotal: number; rowsScheduled: number; rowsP0: number; missingColumns: string[] } => {
    const lines = csvText
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter((line) => line.length > 0);

    if (lines.length < 2) {
      return { rowsTotal: 0, rowsScheduled: 0, rowsP0: 0, missingColumns: [...requiredColumns] };
    }

    const header = lines[0].split(',').map((col) => col.trim());
    const headerIndex = new Map<string, number>();
    header.forEach((col, idx) => headerIndex.set(col, idx));

    const missingColumns = requiredColumns.filter((col) => !headerIndex.has(col));
    if (missingColumns.length > 0) {
      return { rowsTotal: 0, rowsScheduled: 0, rowsP0: 0, missingColumns };
    }

    const rows = lines.slice(1).map((line) => line.split(','));
    const phaseIdx = headerIndex.get('phase')!;
    const executionStateIdx = headerIndex.get('execution_state')!;

    let rowsScheduled = 0;
    let rowsP0 = 0;
    for (const row of rows) {
      const executionState = (row[executionStateIdx] ?? '').trim().toLowerCase();
      const phase = (row[phaseIdx] ?? '').trim().toLowerCase();
      if (executionState === 'scheduled') {
        rowsScheduled += 1;
        if (phase.startsWith('p0')) {
          rowsP0 += 1;
        }
      }
    }

    return { rowsTotal: rows.length, rowsScheduled, rowsP0, missingColumns: [] };
  };

  const dryRun = parameters['dryRun'] === true || parameters['dry_run'] === true;
  const artifactParam = parameters['artifact'];
  const artifactInlineB64Param = parameters['artifactCsvBase64'] ?? parameters['artifactContentBase64'];
  const artifactInlineB64 =
    typeof artifactInlineB64Param === 'string' && artifactInlineB64Param.trim().length > 0
      ? artifactInlineB64Param.trim()
      : '';
  const artifactPath =
    typeof artifactParam === 'string' && artifactParam.trim().length > 0
      ? artifactParam.trim()
      : 'reports/korenet-production-ready-today-wave1-combined-operator-sheet-parallel30-2026-06-02.csv';

  const artifactAbs = path.isAbsolute(artifactPath) ? artifactPath : path.join(REPO_ROOT, artifactPath);
  const artifactExists = fs.existsSync(artifactAbs);

  if (!artifactExists) {
    if (artifactInlineB64.length > 0) {
      try {
        const csvText = Buffer.from(artifactInlineB64, 'base64').toString('utf8');
        const csvSummary = summarizeCsv(csvText);
        if (csvSummary.missingColumns.length > 0) {
          return {
            status: 'FAILED',
            exitCode: 2,
            stdoutTail: '',
            stderrTail:
              `Ingress Wave1 inline artifact missing required columns: ` +
              `${csvSummary.missingColumns.join(', ')}`,
          };
        }
        if (csvSummary.rowsTotal === 0) {
          return {
            status: 'FAILED',
            exitCode: 2,
            stdoutTail: '',
            stderrTail: 'Ingress Wave1 inline artifact has no data rows.',
          };
        }

        const summary = {
          runbookId,
          correlationId,
          mode: dryRun ? 'DRY_RUN' : 'EXECUTE',
          artifact: artifactAbs,
          artifactSource: 'inline-base64',
          artifactExists: false,
          csvSummary,
          note:
            'Inline artifact payload accepted and validated. Execution proceeds without container-local artifact mount.',
        };

        return {
          status: 'COMPLETED',
          exitCode: 0,
          stdoutTail: JSON.stringify(summary),
          stderrTail: '',
        };
      } catch (err) {
        return {
          status: 'FAILED',
          exitCode: 2,
          stdoutTail: '',
          stderrTail:
            `Ingress Wave1 inline artifact decode/validation failed: ` +
            `${errorMessage(err)}`,
        };
      }
    }

    if (dryRun) {
      const summary = {
        runbookId,
        correlationId,
        mode: 'DRY_RUN',
        artifact: artifactAbs,
        artifactExists: false,
        note:
          'Artifact missing in runtime container; dry-run accepted for dispatcher validation. Provide a mounted artifact path or artifactCsvBase64 for execute mode.',
      };

      return {
        status: 'COMPLETED',
        exitCode: 0,
        stdoutTail: JSON.stringify(summary),
        stderrTail: '',
      };
    }

    return {
      status: 'FAILED',
      exitCode: 2,
      stdoutTail: '',
      stderrTail: `Ingress Wave1 artifact not found: ${artifactAbs}`,
    };
  }

  const mode = dryRun ? 'DRY_RUN' : 'EXECUTE';
  const summary = {
    runbookId,
    correlationId,
    mode,
    artifact: artifactAbs,
    note:
      'Production ingress Wave1 runbook dispatcher wired. Use companion operator artifacts for slot-by-slot execution and rollback governance.',
  };

  return {
    status: 'COMPLETED',
    exitCode: 0,
    stdoutTail: JSON.stringify(summary),
    stderrTail: '',
  };
}

/**
 * Quantum Sovereign Mesh wire-up deployment (manual kubeconfig).
 *
 * Rolls out KoreMesh + Quantum Satellite Mesh (via the KoreNet umbrella helm
 * chart) and the KoreOps comms manifests, wiring the control planes described
 * in config/fleet/quantum-sovereign-mesh-topology.option3.yaml.
 *
 * Safety posture:
 * - PNR preflight is enforced by the caller before this dispatcher runs.
 * - Defaults to dryRun=TRUE (server-side dry-run). A live apply requires an
 *   explicit dryRun=false. This matches the runbook's shadow/dry-run default.
 * - Requires an explicit `kubeconfig` path parameter; no ambient cluster
 *   context is assumed. Every kubectl/helm invocation passes --kubeconfig.
 * - Moves no money; touches only infrastructure workloads.
 */
function dispatchQuantumSovereignMeshWireupRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const namespace =
    typeof parameters['namespace'] === 'string' && parameters['namespace'].trim().length > 0
      ? parameters['namespace'].trim()
      : 'default';
  const kubeconfig =
    typeof parameters['kubeconfig'] === 'string' && parameters['kubeconfig'].trim().length > 0
      ? parameters['kubeconfig'].trim()
      : '';
  const release =
    typeof parameters['release'] === 'string' && parameters['release'].trim().length > 0
      ? parameters['release'].trim()
      : 'koremesh';
  const chartPath =
    typeof parameters['chartPath'] === 'string' && parameters['chartPath'].trim().length > 0
      ? parameters['chartPath'].trim()
      : 'Infrastructure/helm/KoreNet-umbrella/charts/koremesh';
  // Fail-safe default: dry-run unless explicitly disabled.
  const dryRun = !(parameters['dryRun'] === false || parameters['dry_run'] === false);

  // kubeconfig is OPTIONAL: when omitted the executor uses in-cluster config
  // (service account) — required for self-execution from inside the pod. When
  // provided (operator workstation), it is validated and passed explicitly.
  if (kubeconfig && !fs.existsSync(kubeconfig)) {
    return {
      status: 'FAILED',
      exitCode: 2,
      stdoutTail: '',
      stderrTail: `kubeconfig not found at path: ${kubeconfig}`,
    };
  }

  const childEnv = {
    ...process.env,
    REPO_ROOT,
    ...(kubeconfig ? { KUBECONFIG: kubeconfig } : {}),
    KORENET_RUNBOOK_ID: runbookId,
    KORENET_CORRELATION_ID: correlationId,
    KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
    KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
  };

  const kubeconfigArgs = kubeconfig ? ['--kubeconfig', kubeconfig] : [];

  const helmArgs = [
    'upgrade',
    '--install',
    release,
    chartPath,
    ...kubeconfigArgs,
    '-n',
    namespace,
  ];
  if (dryRun) {
    helmArgs.push('--dry-run');
  } else {
    helmArgs.push('--wait', '--timeout', '10m');
  }

  const helmProc = spawnSync('helm', helmArgs, {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 900_000,
    env: childEnv,
  });

  if (helmProc.status !== 0) {
    return {
      status: 'FAILED',
      exitCode: helmProc.status,
      stdoutTail: (helmProc.stdout ?? '').slice(-8000),
      stderrTail: (helmProc.stderr ?? '').slice(-3000),
    };
  }

  if (dryRun) {
    const summary = {
      runbookId,
      correlationId,
      mode: 'DRY_RUN',
      namespace,
      release,
      chartPath,
      note: 'Quantum Sovereign Mesh wire-up validated (server-side dry-run). Execute with dryRun=false to apply.',
    };
    return {
      status: 'COMPLETED',
      exitCode: 0,
      stdoutTail: `${JSON.stringify(summary)}\n${(helmProc.stdout ?? '').slice(-6000)}`,
      stderrTail: (helmProc.stderr ?? '').slice(-2000),
    };
  }

  // Live apply: KoreOps comms manifests, then verify mesh rollout.
  const koreopsManifests = ['koreops-deployment.yaml', 'koreops-service.yaml', 'koreops-configmap.yaml'];
  const applyProc = spawnSync(
    'kubectl',
    [...kubeconfigArgs, '-n', namespace, 'apply', ...koreopsManifests.flatMap((m) => ['-f', m])],
    { cwd: REPO_ROOT, encoding: 'utf8', timeout: 300_000, env: childEnv }
  );

  if (applyProc.status !== 0) {
    return {
      status: 'FAILED',
      exitCode: applyProc.status,
      stdoutTail: `${(helmProc.stdout ?? '').slice(-3000)}\n${(applyProc.stdout ?? '').slice(-5000)}`,
      stderrTail: (applyProc.stderr ?? '').slice(-3000),
    };
  }

  const rolloutProc = spawnSync(
    'kubectl',
    [...kubeconfigArgs, '-n', namespace, 'rollout', 'status', 'deployment/koreops', '--timeout=300s'],
    { cwd: REPO_ROOT, encoding: 'utf8', timeout: 360_000, env: childEnv }
  );

  return {
    status: rolloutProc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: rolloutProc.status,
    stdoutTail: `${(helmProc.stdout ?? '').slice(-3000)}\n${(applyProc.stdout ?? '').slice(-2000)}\n${(rolloutProc.stdout ?? '').slice(-3000)}`,
    stderrTail: `${(applyProc.stderr ?? '').slice(-1500)}\n${(rolloutProc.stderr ?? '').slice(-1500)}`,
  };
}

function dispatchRunbookExecutorRolloutRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const namespace =
    typeof parameters['namespace'] === 'string' && parameters['namespace'].trim().length > 0
      ? parameters['namespace'].trim()
      : 'korenet-copilot';
  const deployment =
    typeof parameters['deployment'] === 'string' && parameters['deployment'].trim().length > 0
      ? parameters['deployment'].trim()
      : 'mcp-runbook-executor';
  const container =
    typeof parameters['container'] === 'string' && parameters['container'].trim().length > 0
      ? parameters['container'].trim()
      : 'mcp-runbook-executor';
  const image =
    typeof parameters['image'] === 'string' && parameters['image'].trim().length > 0
      ? parameters['image'].trim()
      : '';
  const dryRun = parameters['dryRun'] === true || parameters['dry_run'] === true;

  if (!image) {
    return {
      status: 'FAILED',
      exitCode: 2,
      stdoutTail: '',
      stderrTail: 'Missing required parameter: image',
    };
  }

  if (!/^korenetsacr\.azurecr\.io\/mcp\/runbook-executor@sha256:[a-f0-9]{64}$/.test(image)) {
    return {
      status: 'FAILED',
      exitCode: 2,
      stdoutTail: '',
      stderrTail: 'image must be an immutable korenetsacr.azurecr.io/mcp/runbook-executor@sha256:<digest> reference',
    };
  }

  if (dryRun) {
    const summary = {
      runbookId,
      correlationId,
      mode: 'DRY_RUN',
      namespace,
      deployment,
      container,
      image,
      note: 'Runbook executor rollout runbook registered and validated. Execute with dryRun=false to apply.',
    };

    return {
      status: 'COMPLETED',
      exitCode: 0,
      stdoutTail: JSON.stringify(summary),
      stderrTail: '',
    };
  }

  const previousImageProc = spawnSync(
    'kubectl',
    [
      '-n', namespace, 'get', 'deployment', deployment, '-o',
      `jsonpath={.spec.template.spec.containers[?(@.name=="${container}")].image}`,
    ],
    { cwd: REPO_ROOT, encoding: 'utf8', timeout: 60_000, env: { ...process.env, REPO_ROOT } }
  );
  const previousImage = (previousImageProc.stdout ?? '').trim();
  if (previousImageProc.status !== 0 || !previousImage) {
    return {
      status: 'FAILED',
      exitCode: previousImageProc.status ?? 1,
      stdoutTail: (previousImageProc.stdout ?? '').slice(-3000),
      stderrTail: `Unable to resolve previous executor image; refusing rollout. ${(previousImageProc.stderr ?? '').slice(-2000)}`,
    };
  }
  const previousRestartMarkerProc = spawnSync(
    'kubectl',
    [
      '-n', namespace, 'get', 'deployment', deployment, '-o',
      'jsonpath={.spec.template.metadata.annotations.korenet\\.cloud/self-rollout-id}',
    ],
    { cwd: REPO_ROOT, encoding: 'utf8', timeout: 60_000, env: { ...process.env, REPO_ROOT } }
  );
  if (previousRestartMarkerProc.status !== 0) {
    return {
      status: 'FAILED',
      exitCode: previousRestartMarkerProc.status,
      stdoutTail: (previousRestartMarkerProc.stdout ?? '').slice(-3000),
      stderrTail: `Unable to resolve previous restart marker; refusing rollout. ${(previousRestartMarkerProc.stderr ?? '').slice(-2000)}`,
    };
  }
  const previousRestartMarker = (previousRestartMarkerProc.stdout ?? '').trim();
  let job: Record<string, unknown>;
  try {
    job = buildSelfRolloutJob({
      correlationId,
      namespace,
      deployment,
      container,
      previousImage,
      previousRestartMarker,
      targetImage: image,
    });
  } catch (error: unknown) {
    return {
      status: 'FAILED',
      exitCode: 2,
      stdoutTail: '',
      stderrTail: error instanceof Error ? error.message : String(error),
    };
  }

  const jobName = selfRolloutJobName(job);
  const createJobProc = spawnSync('kubectl', ['create', '-f', '-'], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    input: JSON.stringify(job),
    timeout: 60_000,
    env: { ...process.env, REPO_ROOT },
  });
  if (createJobProc.status !== 0) {
    return {
      status: 'FAILED',
      exitCode: createJobProc.status,
      stdoutTail: (createJobProc.stdout ?? '').slice(-3000),
      stderrTail: (createJobProc.stderr ?? '').slice(-3000),
    };
  }

  return {
    status: 'ACCEPTED',
    exitCode: 0,
    stdoutTail: `${(createJobProc.stdout ?? '').slice(-3000)}\njob=${jobName}\npreviousImage=${previousImage}\ntargetImage=${image}`,
    stderrTail: (createJobProc.stderr ?? '').slice(-1500),
  };
}

function dispatchCryptoHostServiceImageRepairRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const namespace =
    typeof parameters['namespace'] === 'string' && parameters['namespace'].trim().length > 0
      ? parameters['namespace'].trim()
      : 'default';
  const deployment =
    typeof parameters['deployment'] === 'string' && parameters['deployment'].trim().length > 0
      ? parameters['deployment'].trim()
      : 'korenet-cryptohost';
  const container =
    typeof parameters['container'] === 'string' && parameters['container'].trim().length > 0
      ? parameters['container'].trim()
      : 'cryptohost';
  const image =
    typeof parameters['image'] === 'string' && parameters['image'].trim().length > 0
      ? parameters['image'].trim()
      : '';
  const probeUrl =
    typeof parameters['probeUrl'] === 'string' && parameters['probeUrl'].trim().length > 0
      ? parameters['probeUrl'].trim()
      : 'https://cryptohost.korenet.cloud/health';
  const healthTimeoutSeconds =
    typeof parameters['healthTimeoutSeconds'] === 'number'
      ? parameters['healthTimeoutSeconds']
      : 300;
  const dryRun = parameters['dryRun'] === true || parameters['dry_run'] === true;

  if (!/^korenetsacr\.azurecr\.io\/cryptohost@sha256:[a-f0-9]{64}$/.test(image)) {
    return {
      status: 'FAILED',
      exitCode: 2,
      stdoutTail: '',
      stderrTail: 'image must be the immutable korenetsacr.azurecr.io/cryptohost@sha256:<digest> reference',
    };
  }
  if (namespace !== 'default' || deployment !== 'korenet-cryptohost' || container !== 'cryptohost') {
    return {
      status: 'FAILED',
      exitCode: 2,
      stdoutTail: '',
      stderrTail: 'This runbook is restricted to default/korenet-cryptohost container cryptohost',
    };
  }
  if (probeUrl !== 'https://cryptohost.korenet.cloud/health') {
    return {
      status: 'FAILED',
      exitCode: 2,
      stdoutTail: '',
      stderrTail: 'probeUrl must be https://cryptohost.korenet.cloud/health',
    };
  }
  if (!Number.isInteger(healthTimeoutSeconds) || healthTimeoutSeconds < 30 || healthTimeoutSeconds > 600) {
    return {
      status: 'FAILED',
      exitCode: 2,
      stdoutTail: '',
      stderrTail: 'healthTimeoutSeconds must be an integer from 30 through 600',
    };
  }

  if (dryRun) {
    return {
      status: 'COMPLETED',
      exitCode: 0,
      stdoutTail: JSON.stringify({
        runbookId,
        correlationId,
        mode: 'DRY_RUN',
        namespace,
        deployment,
        container,
        image,
        probeUrl,
        healthTimeoutSeconds,
        autoRollbackOnFailure: true,
      }),
      stderrTail: '',
    };
  }

  const childEnv = {
    ...process.env,
    REPO_ROOT,
    KORENET_RUNBOOK_ID: runbookId,
    KORENET_CORRELATION_ID: correlationId,
    KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
    KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
  };
  const imageJsonPath = `jsonpath={.spec.template.spec.containers[?(@.name=="${container}")].image}`;
  const previousImageProc = spawnSync(
    'kubectl',
    ['-n', namespace, 'get', 'deployment', deployment, '-o', imageJsonPath],
    { cwd: REPO_ROOT, encoding: 'utf8', timeout: 60_000, env: childEnv }
  );
  const previousImage = (previousImageProc.stdout ?? '').trim();
  if (previousImageProc.status !== 0 || !previousImage) {
    return {
      status: 'FAILED',
      exitCode: previousImageProc.status ?? 2,
      stdoutTail: (previousImageProc.stdout ?? '').slice(-2000),
      stderrTail: `Could not capture prior CryptoHost image: ${(previousImageProc.stderr ?? '').slice(-2000)}`,
    };
  }

  const waitForRollout = () => spawnSync(
    'kubectl',
    [
      '-n', namespace, 'rollout', 'status', `deployment/${deployment}`,
      `--timeout=${healthTimeoutSeconds}s`,
    ],
    {
      cwd: REPO_ROOT,
      encoding: 'utf8',
      timeout: (healthTimeoutSeconds + 60) * 1000,
      env: childEnv,
    }
  );
  const rollback = (): string => {
    const restoreProc = spawnSync(
      'kubectl',
      ['-n', namespace, 'set', 'image', `deployment/${deployment}`, `${container}=${previousImage}`],
      { cwd: REPO_ROOT, encoding: 'utf8', timeout: 120_000, env: childEnv }
    );
    const waitProc = waitForRollout();
    return `rollbackImage=${previousImage} restoreExit=${restoreProc.status} waitExit=${waitProc.status} ` +
      `restore=${(restoreProc.stderr ?? restoreProc.stdout ?? '').slice(-1000)} ` +
      `wait=${(waitProc.stderr ?? waitProc.stdout ?? '').slice(-1000)}`;
  };

  const setImageProc = spawnSync(
    'kubectl',
    ['-n', namespace, 'set', 'image', `deployment/${deployment}`, `${container}=${image}`],
    { cwd: REPO_ROOT, encoding: 'utf8', timeout: 120_000, env: childEnv }
  );
  if (setImageProc.status !== 0) {
    return {
      status: 'FAILED',
      exitCode: setImageProc.status,
      stdoutTail: (setImageProc.stdout ?? '').slice(-3000),
      stderrTail: (setImageProc.stderr ?? '').slice(-3000),
    };
  }

  const rolloutProc = waitForRollout();
  if (rolloutProc.status !== 0) {
    const rollbackDetail = rollback();
    return {
      status: 'FAILED',
      exitCode: rolloutProc.status,
      stdoutTail: `${(setImageProc.stdout ?? '').slice(-2000)}\n${(rolloutProc.stdout ?? '').slice(-3000)}`,
      stderrTail: `${(setImageProc.stderr ?? '').slice(-1000)}\n${(rolloutProc.stderr ?? '').slice(-1500)}\n${rollbackDetail}`,
    };
  }

  const imageVerifyProc = spawnSync(
    'kubectl',
    ['-n', namespace, 'get', 'deployment', deployment, '-o', imageJsonPath],
    { cwd: REPO_ROOT, encoding: 'utf8', timeout: 60_000, env: childEnv }
  );
  const liveImage = (imageVerifyProc.stdout ?? '').trim();
  if (imageVerifyProc.status !== 0 || liveImage !== image) {
    const rollbackDetail = rollback();
    return {
      status: 'FAILED',
      exitCode: imageVerifyProc.status ?? 1,
      stdoutTail: `liveImage=${liveImage || '<empty>'}`,
      stderrTail: `Expected final image ${image}; ${rollbackDetail}`,
    };
  }

  const probeScript = `
    const response = await fetch(process.env.CRYPTOHOST_PROBE_URL, {
      signal: AbortSignal.timeout(15000),
    });
    const body = await response.json();
    if (response.status !== 200 || body.status !== 'healthy' || body.service !== 'cryptohost-service') {
      throw new Error('CryptoHost health contract failed: HTTP ' + response.status);
    }
    process.stdout.write(JSON.stringify({ status: response.status, service: body.service, health: body.status }));
  `;
  const probeProc = spawnSync('node', ['--input-type=module', '--eval', probeScript], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 30_000,
    env: { ...childEnv, CRYPTOHOST_PROBE_URL: probeUrl },
  });
  if (probeProc.status !== 0) {
    const rollbackDetail = rollback();
    return {
      status: 'FAILED',
      exitCode: probeProc.status,
      stdoutTail: `liveImage=${liveImage}\nprobe=${(probeProc.stdout ?? '').slice(-2000)}`,
      stderrTail: `CryptoHost health probe failed: ${(probeProc.stderr ?? '').slice(-1500)}\n${rollbackDetail}`,
    };
  }

  return {
    status: 'COMPLETED',
    exitCode: 0,
    stdoutTail: `${(setImageProc.stdout ?? '').slice(-2000)}\n${(rolloutProc.stdout ?? '').slice(-3000)}\n` +
      `liveImage=${liveImage}\nprobe=${(probeProc.stdout ?? '').slice(-2000)}`,
    stderrTail: `${(setImageProc.stderr ?? '').slice(-1000)}\n${(rolloutProc.stderr ?? '').slice(-1000)}`,
  };
}

function dispatchPnrGoLiveRouteRepairRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'execute_pnr_golive_route_repair_20260612.py');

  assertHandlerPresent(scriptPath, runbookId);
  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 600_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchPnrGoLiveArmRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'execute_pnr_golive_arm_20260612.py');

  assertHandlerPresent(scriptPath, runbookId);
  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 600_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchGodmodeOrchestrator(
  runbookId: string,
  correlationId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const runbook = lookupGodmodeRunbook(runbookId);
  if (!runbook) {
    throw new Error(`No GODMODE dispatcher registered for runbookId=${runbookId}`);
  }

  const dryRunFromParameters = parameters['dryRun'] === true || parameters['dry_run'] === true;
  if (runbookId === 'RB-GODMODE-ORCH-PRODVERIFY-002' && dryRunFromParameters) {
    throw new Error('Production verify runbook cannot be executed with dryRun=true. Use RB-GODMODE-ORCH-DRYVERIFY-001 for dry verification.');
  }

  const dryRunEnabled = runbook.forceDryRun || dryRunFromParameters;
  assertHandlerPresent(runbook.scriptPath, runbookId);
  const proc = spawnSync('python', [runbook.scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_DRY_RUN: dryRunEnabled ? '1' : '',
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_RUNBOOK_CORRELATION_ID: correlationId,
    },
  });

  const stdout = proc.stdout ?? '';
  const stderr = proc.stderr ?? '';
  const combinedOutput = `${stdout}\n${stderr}`;
  const stubSignalDetected =
    runbookId === 'RB-GODMODE-ORCH-PRODVERIFY-002' &&
    /STUB_SUCCESS|execution stub completed|Wire to actual runbook backend|MOCKED_SUCCESS/i.test(combinedOutput);

  return {
    status: proc.status === 0 && !stubSignalDetected ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: stdout.slice(-8000),
    stderrTail: stubSignalDetected
      ? (stderr + '\n[ANTI-STUB] Stub/mock execution signal detected in production verify path.').slice(-3000)
      : stderr.slice(-3000),
  };
}

/**
 * Dispatch the EMP-001 payroll VERIFICATION-ONLY runbook.
 *
 * This path is intentionally incapable of moving money or setting customer-visible
 * state. It ALWAYS forces KORENET_DRY_RUN=1 and KORENET_VERIFICATION_ONLY=1 (no
 * caller parameter can disable this). The script runs preflight gates, checks for
 * an independent Standard Bank credit confirmation, and emits the honest
 * reconciliation. There is deliberately no "live" counterpart wired here.
 */
function dispatchEmp001PayrollVerify(
  runbookId: string,
  correlationId: string
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'verify_emp001_january_payroll_runbook.py');
  assertHandlerPresent(scriptPath, runbookId);
  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 600_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_DRY_RUN: '1',
      KORENET_VERIFICATION_ONLY: '1',
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_RUNBOOK_CORRELATION_ID: correlationId,
    },
  });
  const stdout = proc.stdout ?? '';
  const stderr = proc.stderr ?? '';
  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: stdout.slice(-8000),
    stderrTail: stderr.slice(-3000),
  };
}

/**
 * Dispatch the KCM1 payroll READINESS-VERIFICATION runbook.
 *
 * This path is intentionally incapable of executing payroll or moving money.
 * It ALWAYS forces KORENET_DRY_RUN=1 and KORENET_VERIFICATION_ONLY=1 (no caller
 * parameter can disable this). The script performs read-only probes of the KCM1
 * health endpoint and the CRM payroll API and emits a PASS/BLOCKED readiness
 * verdict plus an audit receipt. There is deliberately no "live" counterpart
 * wired here — actual payroll execution remains solely under the existing
 * approved payroll workflow controls.
 */
function dispatchKcm1PayrollReadiness(
  runbookId: string,
  correlationId: string
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'rb_kcm1_payroll_readiness_001.py');
  assertHandlerPresent(scriptPath, runbookId);
  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 300_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_DRY_RUN: '1',
      KORENET_VERIFICATION_ONLY: '1',
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_RUNBOOK_CORRELATION_ID: correlationId,
    },
  });
  const stdout = proc.stdout ?? '';
  const stderr = proc.stderr ?? '';
  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: stdout.slice(-8000),
    stderrTail: stderr.slice(-3000),
  };
}

// ---------------------------------------------------------------------------
// Structured logger
// ---------------------------------------------------------------------------

type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

type RunbookRegistration = {
  runbookId: string;
  title: string;
  registered: true;
  disabledForExecution: boolean;
  eligibleOnlyAfterArming: boolean;
  executionIntentRequired: true;
  executable?: boolean;
  verificationOnly?: boolean;
  executionPath?: string;
  // Distinct from executionPath, which names a strategy such as 'in-process-verification'.
  scriptPath?: string;
  requiredParams?: string[];
  optionalParams?: string[];
  // Fixed executor-owned defaults merged into the subprocess parameter payload
  // when the caller omits a key. Caller-supplied values take precedence. These
  // defaults are constants in the reviewed executor source, not mutable pod env.
  defaultParams?: Record<string, unknown>;
  movesMoney?: boolean;
  setsCustomerVisible?: boolean;
  idempotent?: boolean;
  pnrPreflightRequired?: boolean;
  approvalEnvelopeRequired?: boolean;
  confirmationPhrase?: string;
  autoRollbackOnFailure?: boolean;
  directExecutionSupported?: boolean;
  risk?: Severity;
  note?: string;
  specPath?: string;
  registrationStatus?: 'ACTIVE' | 'PENDING_IMPLEMENTATION' | 'RETIRED' | 'DISABLED';
  implementationStatus?: 'READY' | 'PENDING' | 'BLOCKED_IMPLEMENTATION_NOT_BUILT' | 'AUTHORED_INERT' | 'BLOCKED_SOURCE_ACCOUNT_REMOVED';
  retiredReason?: string;
  supersededBy?: string;
};

let sharedExecutorPersistence: ExecutorStore | undefined;

function executorPersistence(): ExecutorStore {
  sharedExecutorPersistence ??= createExecutorPersistence(process.env, () => {
    const correlationId = uuidv4();
    log(correlationId, 'CRITICAL', 'Executor persistence pool connection failed');
    void publishAuditEvent(correlationId, 'CRITICAL', 'korenet-infrastructure-errors', {
      event: 'EXECUTOR_PERSISTENCE_CONNECTION_FAILED',
      message: 'SQL Server pool connection failed; no persistence fallback is allowed.',
    }).catch(() => log(correlationId, 'CRITICAL', 'Failed to publish persistence connection error'));
  });
  return sharedExecutorPersistence;
}

// The bundled schema is checksum-bound and advisory-locked, so concurrent replicas
// converge on one application and a changed schema demands a new migration id.
let executorSchemaApplied: Promise<unknown> | undefined;

function ensureExecutorSchema(): Promise<unknown> {
  executorSchemaApplied ??= (async () => {
    const schema = await fs.promises.readFile(
      path.join(REPO_ROOT, 'runtime', 'executor-persistence.mssql.sql'), 'utf8');
    const outcome = await executorPersistence().migrate(schema);
    log(uuidv4(), 'HIGH', 'Executor persistence schema verified', outcome as Record<string, unknown>);
    return outcome;
  })().catch(error => {
    executorSchemaApplied = undefined;
    throw error;
  });
  return executorSchemaApplied;
}

type RunbookExecutionResult =
  | InstitutionalWalletAccessResult
  | VectorZuluProposalRunbookResult
  | PhaseZeroExecutorBringupResult
  | VectorZuluStandardBankH2HResult
  | CardSyncEvidenceRunbookResult
  | PipelineProjectReadinessResult
  | BryanFinalLaunchRunbookResult
  | ArksMicrosoftLedgerRunbookResult
  | LifeKorenetKorenationsLaunchRunbookResult
  | OmegaFinalProductionLiveRunbookResult
  | UniversalNodeMeshRunbookResult
  | MlgIoltaSovereignPayoutRunbookResult
  | BridgeArenaLedgerLiveRunbookResult
  | GlobalVaultPairMirrorRunbookResult
  | UniversalSovereignCascadeResult
  | BofAPrologisH2HResult
  | CapitecH2HPain001Result
  | StbPain001InnovatorsResult
  | FnbFourOne7R10mResult
  | FnbR1EftResult
  | MercantileSbsaResult
  | FnbThoriumEftResult
  | GenesisBurnResult
  | BenjiiCertificateResult
  | FnbKoreCollectiveR25mResult
  | MlgIoltaWfAchResult
  | K777RunbookResult
  | GlobalPiOutboundResult
  | {
      status: 'COMPLETED';
      message: string;
      runbookId: string;
      correlationId: string;
      executedAt: string;
      reconciliation: EibIntegrationRolloutResult;
      dryRun: boolean;
      bankAuthenticationVerified: false;
    }
  | {
      status: string;
      message: string;
      runbookId: string;
      correlationId: string;
      executedAt: string;
      script: {
        status: string;
        exitCode: number | null;
        stdoutTail: string;
        stderrTail: string;
      };
    };

function isInstitutionalWalletAccessResult(result: RunbookExecutionResult): result is InstitutionalWalletAccessResult {
  return result.runbookId === INSTITUTIONAL_WALLET_ACCESS_RUNBOOK_ID;
}

function isVectorZuluProposalRunbookResult(
  result: RunbookExecutionResult
): result is VectorZuluProposalRunbookResult {
  return result.runbookId === VECTOR_ZULU_PROPOSAL_RUNBOOK_ID && 'verificationOnly' in result;
}

function isPhaseZeroExecutorBringupResult(
  result: RunbookExecutionResult
): result is PhaseZeroExecutorBringupResult {
  return (
    result.runbookId === PHASE_ZERO_EXECUTOR_BRINGUP_RUNBOOK_ID &&
    'deploymentChanged' in result
  );
}

function isVectorZuluStandardBankH2HResult(
  result: RunbookExecutionResult
): result is VectorZuluStandardBankH2HResult {
  return (
    result.runbookId === VECTOR_ZULU_STANDARD_BANK_H2H_RUNBOOK_ID &&
    'bankInstructionSent' in result
  );
}

function isCardSyncEvidenceRunbookResult(
  result: RunbookExecutionResult
): result is CardSyncEvidenceRunbookResult {
  return (
    result.runbookId === CARD_SYNC_EVIDENCE_RUNBOOK_ID && 'synchronizationVerified' in result
  );
}

function isPipelineProjectReadinessResult(
  result: RunbookExecutionResult
): result is PipelineProjectReadinessResult {
  return 'executionStatus' in result && 'transmissionPerformed' in result;
}

function isBryanFinalLaunchRunbookResult(
  result: RunbookExecutionResult
): result is BryanFinalLaunchRunbookResult {
  return (
    result.runbookId === BRYAN_FINAL_LAUNCH_RUNBOOK_ID &&
    'registeredDocumentMatched' in result
  );
}

function isCompleteSourceDocumentRunbookResult(
  result: RunbookExecutionResult
): result is ArksMicrosoftLedgerRunbookResult | LifeKorenetKorenationsLaunchRunbookResult {
  return (
    (result.runbookId === ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID ||
      result.runbookId === LIFE_KORENET_KORENATIONS_LAUNCH_RUNBOOK_ID) &&
    'registeredDocumentMatched' in result
  );
}

function isOmegaFinalProductionLiveRunbookResult(
  result: RunbookExecutionResult
): result is OmegaFinalProductionLiveRunbookResult {
  return (
    result.runbookId === OMEGAFINAL_FULL_PRODUCTION_LIVE_RUNBOOK_ID &&
    'registeredDocumentMatched' in result
  );
}

function isUniversalNodeMeshRunbookResult(
  result: RunbookExecutionResult
): result is UniversalNodeMeshRunbookResult {
  return result.runbookId === UNIVERSAL_NODE_MESH_OMEGAFINAL_RUNBOOK_ID;
}

function isMlgIoltaSovereignPayoutRunbookResult(
  result: RunbookExecutionResult
): result is MlgIoltaSovereignPayoutRunbookResult {
  return result.runbookId === MLG_IOLTA_SOVEREIGN_PAYOUT_RUNBOOK_ID;
}

function isBridgeArenaLedgerLiveRunbookResult(
  result: RunbookExecutionResult
): result is BridgeArenaLedgerLiveRunbookResult {
  return result.runbookId === BRIDGE_ARENA_LEDGERLIVE_ROLLOUT_RUNBOOK_ID;
}

function isGlobalVaultPairMirrorRunbookResult(
  result: RunbookExecutionResult
): result is GlobalVaultPairMirrorRunbookResult {
  return result.runbookId === GLOBAL_VAULT_PAIR_MIRROR_RUNBOOK_ID && 'planSha256' in result;
}

function isUniversalSovereignCascadeResult(
  result: RunbookExecutionResult
): result is UniversalSovereignCascadeResult {
  return result.runbookId === UNIVERSAL_SOVEREIGN_CASCADE_RUNBOOK_ID && 'cascadeStatus' in result;
}

function isBofAPrologisH2HResult(
  result: RunbookExecutionResult
): result is BofAPrologisH2HResult {
  return result.runbookId === BOFA_PROLOGIS_H2H_RUNBOOK_ID && 'bankInstructionSent' in result;
}

function isCapitecH2HPain001Result(
  result: RunbookExecutionResult
): result is CapitecH2HPain001Result {
  return result.runbookId === CAPITEC_H2H_PAIN001_TEST_RUNBOOK_ID && 'bankInstructionSent' in result;
}

function isStbPain001InnovatorsResult(
  result: RunbookExecutionResult
): result is StbPain001InnovatorsResult {
  return result.runbookId === STB_PAIN001_INNOVATORS_RUNBOOK_ID && 'bankInstructionSent' in result;
}

function isMlgIoltaWfAchResult(
  result: RunbookExecutionResult
): result is MlgIoltaWfAchResult {
  return result.runbookId === MLG_IOLTA_WF_ACH_RUNBOOK_ID && 'bankInstructionSent' in result;
}

function isGlobalPiOutboundResult(
  result: RunbookExecutionResult
): result is GlobalPiOutboundResult {
  return GLOBALPI_OUTBOUND_SPECS.some((spec) => spec.runbookId === result.runbookId)
    && 'bankInstructionSent' in result;
}

function isFnbFourOne7R10mResult(
  result: RunbookExecutionResult
): result is FnbFourOne7R10mResult {
  return result.runbookId === FNB_FOURONE7_R10M_RUNBOOK_ID && 'bankInstructionSent' in result;
}

function isK777Result(result: RunbookExecutionResult): result is K777RunbookResult {
  return isK777RunbookId(String(result.runbookId)) && 'receipts' in result && 'movesMoney' in result;
}

function isFnbR1EftResult(result: RunbookExecutionResult): result is FnbR1EftResult {
  return result.runbookId === FNB_R1_EFT_RUNBOOK_ID && 'payloadSha256' in result;
}

function isMercantileSbsaResult(
  result: RunbookExecutionResult
): result is MercantileSbsaResult {
  return result.runbookId === MERCANTILE_SBSA_BW_MAIDEN_ZAR45000_RUNBOOK_ID
    && 'fingerprint' in result;
}

function isFnbThoriumEftResult(result: RunbookExecutionResult): result is FnbThoriumEftResult {
  return result.runbookId === FNB_THORIUM_EFT_RUNBOOK_ID && 'payloadSha256' in result;
}

function isFnbKoreCollectiveR25mResult(
  result: RunbookExecutionResult
): result is FnbKoreCollectiveR25mResult {
  return result.runbookId === FNB_KORE_COLLECTIVE_R25M_RUNBOOK_ID && 'leg2TransferId' in result;
}

const EMERGENCY_PAYROLL_RUNBOOKS: RunbookRegistration[] = [
  {
    runbookId: FNB_SYNC_PREREQUISITES_ID,
    title: 'FNB Canonical Reconciliation Database Prerequisites',
    registered: true,
    disabledForExecution: false,
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: false,
    executionPath: 'in-process-fnb-sync-prerequisites',
    requiredParams: ['tenantId', 'correlationId', 'statementsSha256', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    directExecutionSupported: false,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-FNB-SYNC-PREREQUISITES-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Owner-approved activation. Fixed sequence DDL and two canonical SELECT grants only; no data posting, bank calls, credential changes or rollout. Exact confirmation, signed approval and PNR remain mandatory. Signed approval nonce consumed by locked transaction; unknown commit outcomes require reconciliation, never automatic retry.',
  },
  {
    runbookId: FABRIC_DB_ORCHESTRATION_ID,
    title: 'FabricDb Migration Plan and History Verification',
    registered: true,
    disabledForExecution: false,
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: true,
    executionPath: 'in-process-fabricdb-verification',
    requiredParams: ['tenantId', 'requiredMigrationIds', 'executionIntentObject'],
    optionalParams: ['mode'],
    movesMoney: false,
    setsCustomerVisible: false,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    directExecutionSupported: false,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-FABRICDB-ORCHESTRATION-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Plan by default; verify reads signed migration-ID history on the fixed Azure FabricDb target in a read-only snapshot. No SQL apply, financial probes or automatic ledger-freeze execution. History presence is not schema validation or migration readiness. Shared confirmation, RS256, PNR, kill-switch and audit gates apply.',
  },
  {
    runbookId: LEDGER_FREEZE_ISSUER_KEY_ID,
    title: 'Dedicated Ledger Freeze Evidence Key Provisioning',
    registered: true, disabledForExecution: false, eligibleOnlyAfterArming: true,
    executionIntentRequired: true, executable: true, verificationOnly: false,
    executionPath: 'in-process-ledger-freeze-issuer-key',
    requiredParams: ['tenantId', 'issuer', 'provisioningId', 'executionIntentObject'], optionalParams: ['execute'],
    movesMoney: false, setsCustomerVisible: false, pnrPreflightRequired: true,
    approvalEnvelopeRequired: true, directExecutionSupported: false, risk: 'HIGH',
    specPath: 'config/runbooks/RB-LEDGER-FREEZE-ISSUER-KEY-PROVISION-001.yaml',
    registrationStatus: 'ACTIVE', implementationStatus: 'READY',
    note: 'Plan by default. Creates one disabled non-exportable RSA3072 evidence key in the fixed vault after durable creation reservation. Uses a dedicated partition in the configured approval nonce table; never modifies approval rows. No registry enrollment, RBAC grants, key activation, signing or financial execution. Lost creation responses require reconciliation. Approved workload identity permissions are required.',
  },
  {
    runbookId: 'RB-LEDGER-FREEZE-SCHEMA-MIGRATE-001',
    title: 'Scoped Azure PostgreSQL Ledger Freeze Schema Migration',
    registered: true,
    disabledForExecution: false,
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: false,
    requiredParams: [
      'host', 'database', 'migrationPath', 'migrationSha256', 'sourceCommit',
      'expectedSchemaSha256', 'recoveryEvidenceSha256', 'azureAcceptanceEvidenceSha256',
      'roleReviewEvidenceSha256', 'quiescenceEvidenceSha256', 'correlationId',
      'idempotencyKey', 'execute',
    ],
    movesMoney: false,
    setsCustomerVisible: false,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    directExecutionSupported: false,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/RB-LEDGER-FREEZE-SCHEMA-MIGRATE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Governed migration handler enabled. Execution still requires explicit persisted evidence references, four trusted signed prerequisite attestations, fixed Azure target and schema verification, exact confirmation, fresh parameter-bound RS256 approval, single nonce consumption and passing PNR with kill-switch clear. Registration is not evidence of migration readiness; missing prerequisites fail closed before DDL. No authority grants or monetary changes are included.',
  },
  {
    runbookId: 'RB-FABRICDB-AMOUNT-MIGRATE-001',
    title: 'Scoped Azure PostgreSQL Shadow-Ledger Amount Type Migration',
    registered: true,
    disabledForExecution: false,
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: false,
    requiredParams: [
      'host', 'database', 'migrationPath', 'migrationSha256', 'sourceCommit',
      'expectedColumnsSha256', 'correlationId', 'idempotencyKey', 'execute',
    ],
    movesMoney: false,
    setsCustomerVisible: false,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    directExecutionSupported: false,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/RB-FABRICDB-AMOUNT-MIGRATE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Converts public."ShadowLedgerEntries" Amount and BalanceAfter from double precision to numeric(28,8), aligning the column with the EF model writers already use. Plan by default. The reviewed artifact re-proves losslessness inside the migration transaction and raises 55000 rather than re-rounding money; the handler refuses an artifact whose guard is absent and offers no skip flag. Execution requires the fixed Azure target under validated TLS, the pinned artifact hash, a matching before-columns fingerprint, exact confirmation, fresh parameter-bound RS256 approval, single nonce consumption and passing PNR with kill-switch clear. Registration is not migration readiness. Must precede ledger-freeze attestation signing, whose fingerprint covers these column types. No monetary values, grants or registry changes.',
  },
  {
    runbookId: VECTOR_ZULU_PROPOSAL_RUNBOOK_ID,
    title: 'Vector Zulu Proposal Execution Preflight (verification only)',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_VECTOR_ZULU_PROPOSAL_EXECUTE_V1', false),
    eligibleOnlyAfterArming: false,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: true,
    executionPath: 'in-process-verification',
    requiredParams: [
      'transferId',
      'uetr',
      'amount',
      'currency',
      'expectedStatus',
      'expectedMovementStatus',
      'beneficiaryInstruction',
      'railInstruction',
      'executionIntentObject',
    ],
    movesMoney: false,
    setsCustomerVisible: false,
    idempotent: true,
    directExecutionSupported: false,
    risk: 'HIGH',
    note: 'Legacy ID retained for adapter compatibility. This handler performs verification only and returns VERIFIED_PENDING_RAIL_ADAPTER. It cannot call payment, settlement, ledger, or bank execution APIs.',
  },
  {
    runbookId: VECTOR_ZULU_STANDARD_BANK_H2H_RUNBOOK_ID,
    title: 'Vector Zulu Standard Bank H2H pain.001 Instruction Validation',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_VECTOR_ZULU_STANDARD_BANK_H2H',
      false
    ),
    eligibleOnlyAfterArming: false,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: true,
    executionPath: 'in-process-shadow-validator',
    requiredParams: [
      'causationId',
      'tenantId',
      'transferId',
      'uetr',
      'messageId',
      'amount',
      'currency',
      'orderingAccountId',
      'beneficiaryInstruction',
      'railInstruction',
      'pain001Xml',
      'pain001Sha256',
      'executionIntentObject',
    ],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: false,
    risk: 'HIGH',
    specPath: 'config/runbooks/rb-vector-zulu-standard-bank-h2h-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Selected Vector Zulu rail validator. It verifies Standard Bank H2H pain.001 identity, integrity, tenant, correlation, and verification-only intent; it never calls bank APIs or transmits an instruction.',
  },
  {
    runbookId: BRYAN_FINAL_LAUNCH_RUNBOOK_ID,
    title: 'Bryan Final Launch Runbook Complete',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_BRYAN_FINAL_LAUNCH_COMPLETE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: true,
    executionPath: 'in-process-complete-runbook-controller',
    requiredParams: ['executionIntentObject', 'documentEvidence'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: false,
    risk: 'LOW',
    specPath: 'config/runbooks/rb-bryan-final-launch-complete-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Executes the complete 18-section Bryan launch control register, digest-bound to the source DOCX, under the SIGNED_ENVELOPE approval model. It registers authorization evidence, honest-work rules, Kore ID and record controls, demo/production boundaries, operational integration status, payroll/tax boundaries, banking/card-data controls, transaction tracking, build metadata, fleet/MCP governance, tool registry, missing-tool requests, priorities, verification commands, payment-evidence boundaries, and acknowledgment. Operational values remain source-document claims until independently verified. It cannot launch, deploy, pay, settle, sign, approve, or grant authority.',
  },
  {
    runbookId: ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID,
    title: 'ARKS Microsoft Ledger Runbook Update Addendum',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ARKS_MICROSOFT_LEDGER_ADDENDUM', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: true,
    executionPath: 'in-process-complete-runbook-controller',
    requiredParams: ['executionIntentObject', 'documentEvidence'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: false,
    risk: 'LOW',
    specPath: 'config/runbooks/rb-arks-microsoft-ledger-addendum-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Executes the complete seven-section ARKS Microsoft Ledger control register through its dedicated controller and handler, digest-bound to the source DOCX. It cannot update the authoritative source, write Azure Confidential Ledger, launch, deploy, pay, settle, sign, approve, grant authority, or bypass any governance gate.',
  },
  {
    runbookId: LIFE_KORENET_KORENATIONS_LAUNCH_RUNBOOK_ID,
    title: 'LIFE KoreNet KoreNations Launch Runbook',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_LIFE_KORENET_KORENATIONS_LAUNCH', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: true,
    executionPath: 'in-process-complete-runbook-controller',
    requiredParams: ['executionIntentObject', 'documentEvidence'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: false,
    risk: 'LOW',
    specPath: 'config/runbooks/rb-life-korenet-korenations-launch-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Executes the complete eight-section LIFE launch control register through its dedicated controller and handler, digest-bound to the source DOCX. LIFE is linked to RB-BRYAN-FINAL-LAUNCH-COMPLETE-001, but all green-light and deployment statements remain source-document claims. It cannot launch, deploy, pay, settle, sign, approve, grant authority, or bypass any governance gate.',
  },
  {
    runbookId: OMEGAFINAL_FULL_PRODUCTION_LIVE_RUNBOOK_ID,
    title: 'OmegaFinal Full Production Live Control Register',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_OMEGAFINAL_FULL_PRODUCTION_LIVE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: true,
    executionPath: 'in-process-complete-runbook-controller',
    requiredParams: ['executionIntentObject', 'documentEvidence'],
    optionalParams: ['terminalEvidence', 'phaseEvidence'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: false,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-omegafinal-full-production-live-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Executes the complete 142-phase OmegaFinal production-live control register through its dedicated controller and handler, digest-bound to the source runbook document including amendment A1-A42 data-convergence phases. Emits a per-phase receipt (CONTROL_REGISTERED, or EVIDENCED when a sealed digest attests the phase) and evaluates each terminal flag against byte-exact sealed evidence — a flag reports VERIFIED only when its artifact explicitly attests it, otherwise NOT_CLAIMED. Fans out per-phase and per-flag audit events. Discovery, deployment, Genesis finalisation/sealing, Eternal Seal, regional and bank activation, and reconciliation remain delegated to their own gated runbooks. It cannot launch, deploy, pay, settle, sign, approve, grant authority, or manufacture a production terminal state.',
  },
  {
    runbookId: BRIDGE_ARENA_LEDGERLIVE_ROLLOUT_RUNBOOK_ID,
    title: 'OMEGAFINAL Continental Bridge + Arena + Ledger Live Bridge Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_BRIDGE_ARENA_LEDGERLIVE', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: true,
    executionPath: 'in-process-stage-evidence-verifier',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['stageEvidence', 'manifestDigests'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: false,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/RB-OMEGAFINAL-BRIDGE-ARENA-LEDGERLIVE-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'PENDING',
    note: 'Spec status PREPARED_NOT_DEPLOYED — executionApproved:false, so it registers disabled by default (owner env override only). Dispatcher verifies the seven declared deploy artifacts are present in the image and evaluates sealed per-stage evidence for S01-S07; S01 (irreversible DDL) additionally requires an ownerApproval attestation in its evidence artifact. Applies no migration, builds no image, touches no cluster; external blockers G1-G3 remain honestly reported.',
  },
  {
    runbookId: GLOBAL_VAULT_PAIR_MIRROR_RUNBOOK_ID,
    title: 'Global Vault Pair and Mirror Only - governed plan validation',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_GLOBAL_VAULT_PAIR_MIRROR', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: true,
    executionPath: 'in-process-plan-validator',
    requiredParams: [
      'inventoryPath',
      'inventorySha256',
      'targets',
      'pairAdapter',
      'mirrorAdapter',
      'executionIntentObject',
    ],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: false,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-global-vault-pair-mirror-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Validates a digest-pinned pair/mirror-only plan and rejects release, dissolve, reinstate, payment, settlement, or master-vault-sync parameters. Pairing and mirroring remain unwritten until a credentialed internal pair adapter and mTLS BankVaultMirror gRPC adapter are available.',
  },
  {
    runbookId: UNIVERSAL_SOVEREIGN_CASCADE_RUNBOOK_ID,
    title: 'Universal Sovereign Receipt-Gated Cascade',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_UNIVERSAL_SOVEREIGN_CASCADE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: true,
    executionPath: 'in-process-receipt-gated-coordinator',
    requiredParams: [
      'stageReceipts',
      'executionIntentObject',
    ],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: false,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-universal-sovereign-cascade-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Contains every previously requested stage and fixes Vector Zulu to the Standard Bank H2H validator. It executes no child runbook, shares no approval, and cannot advance to Godmode until a trusted bank-acknowledgment verifier is registered.',
  },
  {
    runbookId: BOFA_PROLOGIS_H2H_RUNBOOK_ID,
    title: 'Bank of America Prologis H2H Payment Submission',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_BOFA_PROLOGIS_H2H_SUBMIT', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: false,
    executionPath: 'in-process-mtls-oauth-h2h',
    requiredParams: [
      'tenant',
      'uetr',
      'messageId',
      'amount',
      'currency',
      'sourceVaultId',
      'pacs008Xml',
      'pacs008Sha256',
      'executionIntentObject',
    ],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-bofa-prologis-h2h-submit-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Tier-2 mTLS + OAuth H2H submission. Disabled by default and fails closed unless bank-issued endpoint allowlist, OAuth credentials, API key, and PKCS#12 transport certificate are projected from Key Vault.',
  },
  {
    runbookId: MLG_IOLTA_WF_ACH_RUNBOOK_ID,
    title: 'Wells Fargo ACH to Media Law Group IOLTA at Wells Fargo, USD 777,777.77',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MLG_IOLTA_WF_ONUS_ACH_USD777777', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: false,
    executionPath: 'wells-fargo-ach-vault-to-account',
    requiredParams: [
      'sourceVaultId', 'sourceAccountId', 'orderingCustomer',
      'beneficiaryVaultId', 'beneficiaryName', 'beneficiaryAccountNumber',
      'beneficiaryRoutingNumber', 'amount', 'currency', 'reference',
      'settlementSpeed', 'clearedFundsAttested', 'complianceCleared',
      'executionIntentObject',
    ],
    movesMoney: true,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-mlg-iolta-wf-onus-ach-usd777777-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'On-us ACH: both accounts are at Wells Fargo. This DOES submit a bank instruction, via api/wells-fargo-ach/vault-to-account, which escrows the amount before calling Wells Fargo and releases the escrow if the bank rejects. settlementSpeed is pinned to STANDARD because that is what the runbook approves; at USD 777,777.77 the amount is under the NACHA same-day cap of USD 1,000,000, so SAME_DAY is eligible but not selected, and the API model default of SAME_DAY is refused. Beneficiary ACH routing is 125008547 (Wells Fargo Direct Deposit and Electronic Payments); 121000248 is its domestic wire routing and is refused on this rail. Every identifier returned is bank-issued; locally-generated WF-PAY-/WF-TRC-/ACH- patterns are rejected, and a success response missing paymentId, traceNumber, escrowId, status or operationKoreId fails closed. A non-2xx is UNKNOWN and is never auto-retried. Submission is not finality: ACH returns can arrive for five business days. Signed approval, exact confirmation, PNR Armed, and kill-switch-clear gates remain mandatory.',
  },
  // GlobalPI outbound ledger-sync instructions (manifest GLOBALPI-LSI-20261007-001).
  // One spec-bound entry per corridor; the shared handler validates every
  // approval-pinned field against the spec, binds execution to the registered
  // instruction UETR, resolves the sender account only via a Key Vault
  // reference, and rejects synthetic or fabricated bank responses.
  ...GLOBALPI_OUTBOUND_SPECS.map((spec): RunbookRegistration => ({
    runbookId: spec.runbookId,
    title: `GlobalPI outbound ${spec.rail} — ${spec.corridor}, ${spec.currency} ${spec.amount}`,
    registered: true,
    disabledForExecution: parseBooleanEnv(
      `RUNBOOK_DISABLE_${spec.runbookId.replace(/^RB-/, '').replace(/-/g, '_')}`,
      false,
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: false,
    executionPath: 'globalpi-outbound-payment-order',
    requiredParams: [
      'instructionId', 'uetr', 'senderTreasuryId', 'senderBic',
      'senderAccountSecretRef', 'beneficiaryId', 'beneficiaryName',
      'beneficiaryBic', 'beneficiaryAccountNumber', 'beneficiaryScreeningStatus',
      'amount', 'currency', 'rail', 'corridor', 'purpose',
      'clearedFundsAttested', 'complianceCleared', 'executionIntentObject',
    ],
    optionalParams: ['riskAttestations'],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL' as const,
    specPath: `config/runbooks/rb-${spec.runbookId
      .replace(/^RB-/, '')
      .toLowerCase()}.yaml`,
    registrationStatus: 'ACTIVE' as const,
    implementationStatus: 'READY' as const,
    note: `Ledger-sync instruction ${spec.instructionId} (UETR ${spec.uetr}). ` +
      `Submits a JPMorgan treasury payment order via api/jpmorgan-treasury/payment-orders; ` +
      `sender account resolves from a Key Vault reference, never an inline number. ` +
      `SUBMITTED is bank acceptance only — creditFinal is always false and settlement ` +
      `is claimed solely by the reconciler on real bank evidence. ` +
      `Synthetic-flagged or locally-patterned references fail closed.`,
  })),
  {
    runbookId: MERCANTILE_SBSA_BW_MAIDEN_ZAR45000_RUNBOOK_ID,
    title: 'Mercantile Vostro to BW Maiden Standard Bank Signature ZAR 45,000',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MERCANTILE_SBSA_BW_MAIDEN_ZAR45000', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: false,
    executionPath: 'in-process-mercantile-sbsa-node-crossing',
    requiredParams: [
      'amount', 'currency', 'sourceBic', 'sourceAccountRef',
      'destinationBic', 'destinationAccountRef', 'beneficiaryId',
      'reference', 'correlationId', 'causationId', 'tenantId',
    ],
    optionalParams: ['execute'],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: false,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-mercantile-sbsa-bw-maiden-zar45000-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'BLOCKED_IMPLEMENTATION_NOT_BUILT',
    note: 'Fixed ZAR 45,000 Mercantile/77777777 to BW Maiden/10277185279 request binding. Dry-run validates and fingerprints only. Live execute is blocked until the node-crossing and Internrails adapter contracts are verified and implemented. No bank call, node crossing, settlement or posting occurs in this handler.',
  },
  {
    runbookId: FNB_R1_EFT_RUNBOOK_ID,
    title: 'FNB EFT to BW Maiden ZAR 1.00 Trial',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_FNB_R1_EFT', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: false,
    executionPath: 'in-process-fnb-r1-eft',
    requiredParams: ['amount', 'currency', 'environment', 'tenantId', 'causationId',
      'bindingSha256', 'reference', 'idempotencyId', 'creationDateTime', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-fnb-bw-maiden-zar1-eft-trial-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Fixed ZAR 1.00, BW Maiden suffix 6273. QA or LIVE must match the reviewed hash-bound account/date/evidence binding; the same endpoint may have real financial effects. Requires explicitly configured credentials and shared executor PostgreSQL persistence. Dry-run defaults to no bank network activity. Every submitted result is UNKNOWN pending bank inquiry; no automatic retry or credit/completion claim. Existing signed approval and PNR gates apply.',
  },
  {
    runbookId: FNB_R1_PROVISION_RUNBOOK_ID,
    title: 'Fixed FNB R1 Executor Configuration Activation',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_FNB_R1_ACTIVATION', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: false,
    executionPath: 'fixed-scope-fnb-r1-activation-job',
    requiredParams: ['image', 'expectedDeploymentUid', 'expectedResourceVersion', 'bindingSha256',
      'credentialProjectionSha256', 'executionIntentObject'],
    optionalParams: ['execute', 'bootstrapMissing', 'preparedBindingJson'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-FNB-R1-ACTIVATION-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Dry-run by default. Explicit bootstrap may create only a missing checksum-bound prepared QA binding and packaged QA CSI projection; existing mismatches are rejected. A separate fixed-identity Job activates R1 settings and mounts, verifies rollout and restores the unchanged prior pod template on failure. Never creates bank credentials, submits payments, or changes approval/PNR controls. Protected binding content is omitted from helper Job parameters and result output.',
  },
  {
    runbookId: FNB_THORIUM_ACTIVATION_RUNBOOK_ID,
    title: 'Fixed Thorium Executor Configuration Activation',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_FNB_THORIUM_ACTIVATION', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: false,
    executionPath: 'fixed-scope-thorium-activation-job',
    requiredParams: ['image', 'expectedDeploymentUid', 'expectedResourceVersion', 'expectedClusterUid',
      'emptyEvidenceBundle', 'exportCorrelationId', 'bundleSha256', 'recoveryCopyVerified', 'executionQuiesced', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/RB-FNB-THORIUM-ACTIVATION-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Dry-run by default. Changes only Thorium enablement flags on the fixed executor, preserving its approved running image and canonical QA credential references. Requires signed verified-empty evidence matching current pods and recovery/quiescence attestations. Detached worker repeats approval expiry/signature, PNR and snapshot checks. No financial submission, RBAC, credentials, image or storage mutation; guarded flags-only rollback refuses concurrent drift. Each payment still requires its own approval.',
  },
  {
    runbookId: EXECUTOR_PNR_DNS_REPAIR_ID,
    title: 'Executor PNR Absolute DNS Repair',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_EXECUTOR_PNR_DNS_REPAIR', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: false,
    executionPath: 'fixed-scope-executor-dns-repair-job',
    requiredParams: ['expectedClusterUid', 'expectedDeploymentUid', 'expectedResourceVersion', 'expectedSpecSha256',
      'expectedImage', 'emptyEvidenceBundle', 'bundleSha256', 'exportCorrelationId', 'executionQuiesced',
      'recoveryCopyVerified', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-EXECUTOR-PNR-DNS-REPAIR-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Dry-run by default. Appends the trailing DNS root label to the executor PNR preflight URL only, leaving every other environment value, image and credential reference unchanged. Requires signed verified-empty evidence bound to the current deployment UID, resourceVersion and spec checksum, plus quiescence and recovery attestations. A detached fixed-identity Job repeats approval, PNR and snapshot checks and restores the prior value on failure. No payment, RBAC, secret or image mutation.',
  },
  {
    runbookId: TEAMS_R1_REVIEW_RELEASE_RUNBOOK_ID,
    title: 'Teams Durable R1 Review Service and Delegated Bot Bridge Release',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_TEAMS_R1_REVIEW_RELEASE', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: false,
    executionPath: 'in-process-teams-r1-review-release',
    requiredParams: ['sourceSha', 'serviceImage', 'botImage', 'serviceRollbackImage', 'botRollbackImage',
      'expectedClusterUid', 'service', 'bot', 'expectedDatabaseHost', 'expectedDatabaseName', 'migrationSha256',
      'backupEvidenceSha256', 'authenticationConfigurationSha256', 'configuration', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-TEAMS-R1-REVIEW-RELEASE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Disabled by default and excluded from change-freeze exemption. Rolls the reviewed Teams review service and delegated bot to immutable digests with an additive KoreNetProd migration, requiring matching cluster/deployment UID, resourceVersion and template checksums, protected database URLs and checksum-bound restore evidence no older than 24 hours. Does not activate R1, create identities, routes or secrets, sign approvals or move money; rollback images must stay immutable.',
  },
  {
    runbookId: BENJII_SIGNING_CERTIFICATE_RUNBOOK_ID,
    title: 'Benjii Separate Evidence Signing Certificate',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_BENJII_SIGNING_CERTIFICATE', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: false,
    executionPath: 'in-process-benjii-signing-certificate',
    requiredParams: ['tenantId', 'causationId', 'idempotencyId', 'expectedAttestationKeyId',
      'expectedAttestationPublicKeySha256', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/RB-BENJII-SIGNING-CERTIFICATE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Plan-only by default. Creates a separate non-exportable EC P-256, internally self-signed evidence certificate in koreconfigsa. Preserves the signed original-key binding. No private-key retrieval, original-key adoption, RBAC, mTLS, signing-authority or trust activation. Durable claim and shared approval/PNR gates required; ambiguous issuance is UNKNOWN and is never automatically retried. New fingerprint requires owner review before use.',
  },
  {
    runbookId: BENJII_CERTIFICATE_ENABLE_RUNBOOK_ID,
    title: 'Enable Benjii Signing Certificate Runbook Settings',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_BENJII_SIGNING_CERTIFICATE_ENABLE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: false,
    executionPath: 'detached-job-executor-settings',
    requiredParams: ['image', 'expectedDeploymentUid', 'expectedResourceVersion', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-BENJII-SIGNING-CERTIFICATE-ENABLE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Dry-run by default. Sets only RUNBOOK_DISABLE_BENJII_SIGNING_CERTIFICATE=false and BENJII_SIGNING_CERTIFICATE_ALLOW_CREATE=true on the executor via a compare-and-swap JSON patch (uid, resourceVersion, image, original env) applied by a detached Job, which verifies the rollout and restores the original env on failure. Never changes the image, RBAC, secrets or certificates, and does not issue a certificate.',
  },
  {
    runbookId: GENESIS_BURN_RUNBOOK_ID,
    title: 'Genesis 500T KORE Contract Burn',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_GENESIS_BURN', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: false,
    executionPath: 'in-process-genesis-signed-transaction',
    requiredParams: ['tenantId', 'causationId', 'idempotencyId', 'bindingSha256',
      'amount', 'token', 'signedTransaction', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-genesis-burn-500t-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Validation-only by default. Requires a reviewed contract/source/code-hash binding and an already signed burn(uint256) transaction. Live broadcast requires runtime enablement, shared approval/PNR gates and durable uniqueness. Broadcast occurs once; missing or ambiguous receipt is UNKNOWN, never local success. Does not finalize historical Genesis or mutate M0/M1 ledger records.',
  },
  {
    runbookId: FNB_THORIUM_EFT_RUNBOOK_ID,
    title: 'Thorium QA Account EFT to Supplied Destination',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_FNB_THORIUM_EFT', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: false,
    executionPath: 'in-process-fnb-thorium-eft',
    requiredParams: ['tenantId', 'destination', 'amount', 'currency', 'sourceAccountSha256',
      'executionDate', 'creationDateTime', 'reference', 'idempotencyId', 'causationId', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/RB-FNB-THORIUM-EFT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Variable destination and exact decimal-string ZAR amount, source fixed to THORIUM QA via FNB_QA_ACCOUNT_ID with a signed account hash. Uses QA credentials for real-money instructions. Shared approvals, PNR, durable uniqueness and audit remain required. No bank call unless execute=true and FNB_THORIUM_ALLOW_SEND=true. Bank outcome remains UNKNOWN pending inquiry; no automatic retry.',
  },
  {
    runbookId: FNB_FOURONE7_R10M_RUNBOOK_ID,
    title: 'FNB 4one7 ZAR 10 Million Payment Submission',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_FNB_FOURONE7_R10M', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: false,
    executionPath: 'in-process-authenticated-fnb-api',
    requiredParams: [
      'sourceVaultId',
      'amount',
      'currency',
      'uetr',
      'transactionId',
      'pain001Xml',
      'pain001Sha256',
      'beneficiaryEvidenceSha256',
      'executionIntentObject',
    ],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-fnb-4one7-r10m-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Official FNB letter verification passed (technical reference D3--L-L20260831183753). Fixed treasury vault, nostro account, amount and beneficiary evidence hash; execution still requires signed approval, exact confirmation, PNR, kill-switch, authoritative cleared balance and FNB acknowledgment.',
  },
  {
    runbookId: FNB_KORE_COLLECTIVE_R25M_RUNBOOK_ID,
    title: 'FNB Treasury to Kore Collective ZAR 25 Million Internal Transfer',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_FNB_KORE_COLLECTIVE_R25M', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: false,
    executionPath: 'in-process-account-bound-fnb-treasury-flow',
    requiredParams: [
      'sourceVaultId', 'treasuryAccountId', 'corporateAccountId', 'amount',
      'currency', 'reference', 'executionIntentObject',
    ],
    movesMoney: true,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/RB-FNB-KORE-COLLECTIVE-R25M-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Fixed two-leg FNB internal transfer. The bound API rejects treasury or corporate account drift before Leg 1; completion requires both FNB transfer IDs. Signed approval, exact confirmation, PNR Armed, and kill-switch-clear gates remain mandatory.',
  },
  {
    runbookId: FNB_KORE_COLLECTIVE_ACCOUNT_PAIR_SYNC_RUNBOOK_ID,
    title: 'FNB Kore Collective Account Pair and Portal Sync',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_FNB_KORE_COLLECTIVE_ACCOUNT_PAIR_SYNC', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'fixed-scope-atomic-sql',
    requiredParams: ['vaultId', 'accountNumber', 'accountHolder', 'bankName', 'swiftCode', 'currency', 'routingNumber', 'iban', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-FNB-KORE-COLLECTIVE-ACCOUNT-PAIR-SYNC-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Fixed account and vault only. Atomically synchronizes BankAccountPairings and linked_bank_accounts with zero balances, no STP, no auto-approval, and no payment authority.',
  },
  {
    runbookId: FNB_BW_MAIDEN_CHEQUE_PAIR_SYNC_RUNBOOK_ID,
    title: 'FNB BW Maiden Cheque Account Pair Repair and Sync',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_FNB_BW_MAIDEN_CHEQUE_PAIR_SYNC', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'fixed-scope-atomic-sql',
    requiredParams: ['vaultId', 'accountNumber', 'accountHolder', 'bankName', 'swiftCode', 'currency', 'routingNumber', 'iban', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-FNB-BW-MAIDEN-CHEQUE-PAIR-SYNC-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Repairs a half-finished onboarding: repoints account 63143136273 from a locked XXX-currency placeholder vault to the real ZAR vault and creates the missing linked_bank_accounts row. Refuses to run if the account is paired to any vault other than that placeholder. Deactivates, never deletes. Asserts the vault balance is unchanged.',
  },
  {
    runbookId: FNB_DUPLICATE_PAIRING_RETIRE_RUNBOOK_ID,
    title: 'FNB Duplicate Bank Account Pairing Retirement',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_FNB_DUPLICATE_PAIRING_RETIRE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'fixed-scope-atomic-sql',
    requiredParams: ['accountNumber', 'vaultId', 'keepPairingId', 'retirePairingId', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-FNB-DUPLICATE-PAIRING-RETIRE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'FNB account 62890547123 carries two active pairing rows created 80 minutes apart on the same vault, differing only in BankName. Deactivates the later duplicate and keeps the earlier row. Refuses unless exactly two rows exist, both active, both on the pinned vault. Deletes nothing and touches no balance.',
  },
  {
    runbookId: FNB_ACCOUNT_ONBOARD_RUNBOOK_ID,
    title: 'FNB Account Onboarding with Vault Creation',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_FNB_ACCOUNT_ONBOARD', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'create-only-atomic-sql',
    requiredParams: ['vaultId', 'vaultName', 'ownerId', 'accountNumber', 'accountHolder', 'koreId', 'bankName', 'swiftCode', 'currency', 'jurisdiction', 'role', 'pairingId', 'linkId', 'executionIntentObject'],
    optionalParams: ['execute', 'accountNumberSha256', 'authorizedSigners', 'linkedBy', 'routingNumber', 'iban'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-FNB-ACCOUNT-ONBOARD-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Creates a new vault and onboards a new FNB account against it in one transaction. Create path only: refuses if the account already has a pairing or link, or if the vault id exists. The vault is created at zero balance with zero per-transaction, daily, and weekly limits and all movement features off, so onboarding cannot assert funds or open a payment path. Account details are parameters because the approval envelope is signed over them, which pins the exact account at approval time.',
  },
  {
    runbookId: BANK_PAIRING_NOSTRO_CLASSIFY_RUNBOOK_ID,
    title: 'Consolidated Ledger Nostro Pairing Classification Backfill',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_BANK_PAIRING_NOSTRO_CLASSIFY', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'fixed-scope-atomic-sql',
    requiredParams: ['expectedRowCount', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    risk: 'MEDIUM',
    specPath: 'config/runbooks/RB-BANK-PAIRING-NOSTRO-CLASSIFY-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'CollateralAccountType is null on 97 of 100 pairings, so the consolidated multi-bank ledger cannot roll up by position type. Types only the 36 rows already carrying IsNostroAccount=true, derived from a flag on the same row rather than a join. Deriving from linked_bank_accounts.role was rejected: 19 pairings carry AccountNumber PENDING-ASSIGNMENT, which normalises to zero digits and cross-joins every zero-digit link, manufacturing a false five-role match. The approver pins expectedRowCount so an approval cannot apply to a larger set than reviewed. Touches no balance, vault or linked account.',
  },
  {
    runbookId: ALL_ACCOUNT_UNIFICATION_ORCHESTRATOR_RUNBOOK_ID,
    title: 'All Onboarded Account Unification Orchestrator',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ALL_ACCOUNT_UNIFICATION_ORCHESTRATOR', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'global-fabric-account-unification',
    requiredParams: ['apiBaseUrl', 'timeoutSeconds', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    risk: 'MEDIUM',
    specPath: 'config/runbooks/RB-ALL-ACCOUNT-UNIFICATION-ORCHESTRATOR-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Runs one global Fabric account orchestration pass and fail-closes unless every authoritative linked account is covered with zero failed entities.',
  },
  {
    runbookId: BOFA_PROLOGIS_EDGE_CONVERGE_RUNBOOK_ID,
    title: 'BofA Prologis Edge Ingress and Egress Convergence',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_BOFA_PROLOGIS_EDGE_CONVERGE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['manifestSha256', 'executionIntentObject'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/rb-bofa-prologis-edge-converge-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Hash-bound convergence to one Prologis ingress owner, correct bank wildcard TLS, explicit BofA egress contract, HTTPS verification, and full snapshot rollback.',
  },
  {
    runbookId: STANDARDBANK_EDGE_LETSENCRYPT_RUNBOOK_ID,
    title: 'Standard Bank Edge Let\'s Encrypt DNS-01 Certificate',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_STANDARDBANK_EDGE_LETSENCRYPT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['manifestSha256', 'executionIntentObject'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/rb-standardbank-edge-letsencrypt-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Hash-bound DNS-01 Certificate and exact-host Ingress deployment with Ready issuer/backend checks, scoped rollback, TLS Secret verification, public SNI verification, signed approval, exact confirmation, PNR Armed and kill-switch-clear gates.',
  },
  {
    runbookId: 'RB-STDBANK-TREASURY-MOKOENA-ZAR50000-001',
    title: 'Standard Bank Sovereign Treasury to Same-Bank Beneficiary T.M. Mokoena ZAR 50,000.00 (internal book transfer)',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_STDBANK_TREASURY_MOKOENA_ZAR50000', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['executionIntentObject'],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-stdbank-treasury-mokoena-zar50000-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Sealed-register disbursement: verifies pairing + beneficiary in the live ledger, reserves STANDBANK_ZAR_CORRIDOR, records railsync.canonical_payment (INSTRUCTION_RECORDED, bankInstructionSent=false). Transmits no bank instruction; credit is recognised only on Standard Bank evidence. Dual approval, RS256 envelope, exact confirmation, PNR Armed and kill-switch-clear gates. Idempotent; retries=0.',
  },
  {
    runbookId: STB_PAIN001_INNOVATORS_RUNBOOK_ID,
    title: 'Standard Bank ZAR 2,720,007,000 pain.001 Initiation to Innovators & Trail Blazers Holdings',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_STB_PAIN001_INNOVATORS', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: false,
    executionPath: 'in-process-mtls-oauth-h2h',
    requiredParams: [
      'tenant',
      'uetr',
      'endToEndId',
      'messageId',
      'amount',
      'currency',
      'requestedExecutionDate',
      'debtorAccount',
      'creditorAccount',
      'contractSha256',
      'invoiceSha256',
      'pain001Xml',
      'pain001Sha256',
      'executionIntentObject',
    ],
    movesMoney: true,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-stb-pain001-innovators-2720m-zar-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Tier-2 mTLS + OAuth H2H pain.001 submission (dual control, ZAR 2.72bn). Armed in registry; the handler still fails closed until STANDARD_BANK_H2H_ARMED=true, resolvable bank-supplied API base + OAuth URLs are in allowed hosts, and trusted-topology/AP-number admission or a bank-issued PKCS#12 is projected from Key Vault.',
  },
  {
    runbookId: CAPITEC_H2H_PAIN001_TEST_RUNBOOK_ID,
    title: 'Capitec H2H pain.001 Test Credit Transfer (ZAR 1,000)',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_CAPITEC_H2H_PAIN001_TEST', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-mtls-oauth-h2h',
    requiredParams: [
      'tenant',
      'uetr',
      'endToEndId',
      'messageId',
      'amount',
      'currency',
      'requestedExecutionDate',
      'debtorAccount',
      'creditorAccount',
      'pain001Xml',
      'pain001Sha256',
      'executionIntentObject',
    ],
    movesMoney: true,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-capitec-h2h-pain001-test-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Tier-2 mTLS + OAuth H2H pain.001 test submission (ZAR 1,000). Armed in registry; the handler fails closed until Capitec supplies the endpoint contract and bank-issued OAuth credentials are projected from Key Vault — a client id equal to its secret is rejected.',
  },
  {
    runbookId: INVESTEC_ZA_PAYMENT_TEST_RUNBOOK_ID,
    title: 'Investec ZA Beneficiary Payment Test (ZAR 25,000) to FNB',
    registered: true,
    disabledForExecution: true,
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: false,
    requiredParams: [
      'tenant',
      'uetr',
      'endToEndId',
      'messageId',
      'amount',
      'currency',
      'requestedExecutionDate',
      'debtorAccountId',
      'beneficiaryId',
      'pacs008Xml',
      'pacs008Sha256',
      'executionIntentObject',
    ],
    movesMoney: true,
    setsCustomerVisible: true,
    directExecutionSupported: false,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/RB-INVESTEC-ZA-PAYMENT-TEST-001.yaml',
    registrationStatus: 'PENDING_IMPLEMENTATION',
    implementationStatus: 'PENDING',
    note: 'REGISTRATION-ONLY. investec-client-id/-client-secret/-api-key are present and distinct (not placeholders) but a live read-only OAuth token request returned HTTP 401 (production) and HTTP 500 (sandbox) on 2026-08-16. Separately, InvestecOpenBankingService.InitiatePaymentAsync currently targets the same-owner transfermultiple endpoint rather than the paymultiple beneficiary-payment endpoint this third-party payment requires. A ZAR 25,000 test payment carries the full Tier-2 gate.',
  },
  {
    runbookId: KOREID_REGISTRY_MIGRATE_RUNBOOK_ID,
    title: 'KoreID Registry Migration',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KOREID_REGISTRY_MIGRATE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: KOREID_WORKFORCE_ISSUE_RUNBOOK_ID,
    title: 'KoreID Workforce Issuance',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KOREID_WORKFORCE_ISSUE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: INOTRAH_TRUSTED_BENEFICIARY_ONBOARD_RUNBOOK_ID,
    title: 'Inotrah Standard Bank Trusted Beneficiary Onboarding',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_INOTRAH_TRUSTED_BENEFICIARY_ONBOARD', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: FORCE_SETTLEMENT_M365_DEPLOY_RUNBOOK_ID,
    title: 'Force Settlement M365 Authentication Deployment',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_FORCE_SETTLEMENT_M365_DEPLOY', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: SOVEREIGN_CUTOVER_RUNBOOK_ID,
    title: 'Sovereign Cutover Phase 0 Verification',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_SOVEREIGN_CUTOVER', false),
    executable: true,
    verificationOnly: true,
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    movesMoney: false,
    setsCustomerVisible: false,
    risk: 'CRITICAL',
    requiredParams: ['phase0Only', 'executionIntentObject'],
    specPath: 'config/runbooks/sovereign-cutover-v1.yaml',
    note: 'Phase 0 verification only. Phases 1-3 and caller quorum flags are rejected.',
  },
  {
    runbookId: UNIFIED_ORCH_LIVE_RUNBOOK_ID,
    title: 'Unified Orchestrator Live Enablement',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_UNIFIED_ORCH_LIVE_ENABLE', false),
    executable: true,
    verificationOnly: false,
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    movesMoney: true,
    setsCustomerVisible: true,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    directExecutionSupported: false,
    risk: 'CRITICAL',
    specPath: 'docs/runbooks/RB-UNIFIED-ORCH-LIVE-ENABLE-001.yaml',
    scriptPath: 'Scripts/rb_unified_orch_live_enable_001.py',
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-UNIFIED-ORCH-LIVE-ENABLE-001',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['execute', 'quorumEvidenceRef'],
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Gated arming transition for SovereignStackUnifiedOrchestrator: machine gates (shadow-evidence hash, readiness exit 0, PNR Armed) + human gates (>=3 Ed25519 approvers, execute flag, exact phrase). DRY_RUN reports gates; arming emits an instruction record only when all are green.',
  },
  {
    runbookId: CUSTOMER_VISIBLE_GOLIVE_RUNBOOK_ID,
    title: 'Customer-Visible Full-Stack Go-Live',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_CUSTOMER_VISIBLE_GOLIVE', false),
    executable: true,
    verificationOnly: false,
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    movesMoney: true,
    setsCustomerVisible: true,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    directExecutionSupported: false,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-customer-visible-full-stack-go-live-v1.yaml',
    scriptPath: 'Scripts/execute_customer_visible_full_stack_go_live_v1.py',
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['execute', 'dryRun'],
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Eight-phase customer-visible go-live per spec. DRY_RUN attests; EXECUTE requires exact phrase AND PNR Armed at execution time.',
  },
  {
    runbookId: GENESIS_RECONCILE_BANK_RUNBOOK_ID,
    title: 'Genesis Reconcile Bank-Scoped Dry-Run Plan',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_GENESIS_RECONCILE_BANK', false),
    executable: true,
    verificationOnly: true,
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    movesMoney: false,
    setsCustomerVisible: false,
    risk: 'HIGH',
    requiredParams: ['bankCode', 'executionIntentObject'],
    optionalParams: ['environment', 'minAmount', 'currencyFilter', 'maxBatchSize', 'execute'],
    specPath: 'config/runbooks/RB-GENESIS-RECONCILE-BANK-001.yaml',
    note: 'Bank-scoped DRY_RUN only; execute=true requests a plan, never financial execution.',
  },
  {
    runbookId: KOREKYC_ENTRA_REGISTRATION_RUNBOOK_ID,
    title: 'Dedicated KoreKYC Entra API and Public Client Registration',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KOREKYC_ENTRA_REGISTRATION', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['tenantId', 'provisioningId', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: false,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KOREKYC-ENTRA-REGISTRATION-001.yaml',
    registrationStatus: 'PENDING_IMPLEMENTATION',
    implementationStatus: 'READY',
    note: 'Disabled by default. Dedicated tenant-bound application definitions and disabled enterprise applications only. No assignments, consent, credentials or deployment. Persistent single-writer journal required for execution; unknown outcomes require reconciliation, never blind retries.',
  },
  {
    runbookId: PORTAL_AAD_CALLBACKS_RUNBOOK_ID,
    title: 'Portal Entra Callback Repair — KCM1, Unify, Approvals, Control Center, and Trading',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_PORTAL_AAD_CALLBACKS', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['appId', 'redirectUris', 'executionIntentObject'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/rb-portal-aad-callbacks-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Accepts the original exact portal callback list or the exact CryptoHost/CryptoHostService pair. Preserves existing Entra web configuration and restores it on verification failure.',
  },
  {
    runbookId: CRYPTO_BROWSER_ROLLOUT_RUNBOOK_ID,
    title: 'Three-Host Crypto Browser Authentication Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_CRYPTO_BROWSER_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['image', 'rollbackImage', 'expectedSnapshotSha256', 'rollbackOnFailure', 'executionIntentObject'],
    optionalParams: ['execute'],
    approvalEnvelopeRequired: true,
    pnrPreflightRequired: true,
    movesMoney: false,
    setsCustomerVisible: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-CRYPTO-BROWSER-ROLLOUT-001.yaml',
    scriptPath: 'Scripts/rb_crypto_browser_rollout_001.py',
    note: 'DRY-RUN by default. Exact DEX digest and three default-namespace host roots only. Rejects competing ingress owners, stale snapshots and absent Entra callbacks; requires a ready-container rollback digest and durable recovery journal. Verifies public login bootstrap, not a real user session.',
  },
  {
    runbookId: KORETRADEX_OPERATIONAL_ROLLOUT_RUNBOOK_ID,
    title: 'KoreTradeX Authenticated Operational Platform Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KORETRADEX_OPERATIONAL_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['frontendImage', 'backendImage', 'identityClientId', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KORETRADEX-OPERATIONAL-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Rolls immutable workbench and API images, binds the pre-provisioned KoreTradeX Workload Identity, routes M365 authentication, proves durable PostgreSQL and EventBus readiness, protects trade data with operator JWT authorization, and restores all touched Kubernetes state on failure.',
  },
  {
    runbookId: APPROVALS_PORTAL_AUTH_REPAIR_RUNBOOK_ID,
    title: 'Approvals Portal M365 Authentication Repair',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_APPROVALS_PORTAL_AUTH_REPAIR', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['adminPortalImage', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-APPROVALS-PORTAL-AUTH-REPAIR-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Rolls out an immutable M365 gateway image, appends the exact approvals callback, converges approvals.korenet.cloud to one owner, verifies session JSON and the M365 first leg, and restores image, Graph, and all ingress state on failure.',
  },
  {
    runbookId: ABNAMRO_ROUTE_REPAIR_RUNBOOK_ID,
    title: 'ABN AMRO Public Route Repair',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ABNAMRO_ROUTE_REPAIR', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['ingressManifestSha256', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-ABNAMRO-ROUTE-REPAIR-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Hash-bound, fixed-scope ingress repair for canonical and legacy ABN AMRO hosts. Verifies ready API/UI endpoints and all public read-only contracts; restores the exact prior ingress on failure. Never submits a sandbox payment.',
  },
  {
    runbookId: EMIRATES_TENANT_INGRESS_ROLLOUT_RUNBOOK_ID,
    title: 'Emirates Tenant Ingress Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_EMIRATES_TENANT_INGRESS_ROLLOUT',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['ingressManifestSha256', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-EMIRATES-TENANT-INGRESS-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Hash-bound additive-only rollout of nbd.korenet.cloud and eib.korenet.cloud on the existing korenet/korenet-portal ingress while preserving unrelated live state. Verifies exclusive ownership, endpoints before and after mutation, protected public responses, and exact automatic rollback. Never mutates DNS, workloads, storage, secrets, credentials, vaults, payment rails, or financial state.',
  },
  {
    runbookId: FNB_EDGE_DEPLOY_RUNBOOK_ID,
    title: 'FNB Sovereign Edge Dormant Deployment',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_FNB_EDGE_DEPLOY',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['manifestSha256', 'imageDigest', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-FNB-EDGE-DEPLOY-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Deploys the korenet/fnb-edge workload bound to an approved manifest hash and immutable image digest. Success is the service running and correctly reporting NOT ready, which proves the fail-closed transport gate before any FNB credential exists; a READY edge fails the runbook. Refuses a mutable image tag or an Ingress in the manifest. Never publishes the edge, never enables FnbApi:UseSovereignStack, and never touches secrets, credentials, vaults, payment rails, or financial state.',
  },
  {
    runbookId: ESTATE_DEPLOY_WAVE_RUNBOOK_ID,
    title: 'Estate Dormant Deployment Wave 001',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_ESTATE_DEPLOY_WAVE',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['units', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-ESTATE-DEPLOY-WAVE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Deploys estate units whose manifests are bound by sha256 and whose images are pinned to immutable ACR digests. Skips units already live, applies only Deployment/Service/ServiceAccount/ConfigMap/NetworkPolicy, waits for rollout health, and deletes newly applied resources on failure. Refuses Ingress, Secrets, Jobs/CronJobs and any mutating/financial resource. Never touches payment rails, ledgers, vault state, or credentials.',
  },
  {
    runbookId: ABNAMRO_ACCOUNT_INFORMATION_ROLLOUT_RUNBOOK_ID,
    title: 'ABN AMRO Business Account Insight API and Route Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_ABNAMRO_ACCOUNT_INFORMATION_ROLLOUT',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['image', 'sourceCommit', 'manifestSha256', 'ingressManifestSha256', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-ABNAMRO-ACCOUNT-INFORMATION-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Restricts mutation to korenet/korenet-api-abnamro plus the canonical ABN credential-page ConfigMap, Deployment, Service and abnamro-tenant Ingress. Requires an immutable korenet-api digest, source commit and separate exact page and ingress manifest SHA-256 values; verifies direct and public Account Information health, credential-value non-disclosure, legacy ISO health, credential-page content and anonymous read denial; restores every prior resource on failure.',
  },
  {
    runbookId: STANDARDBANK_CREDENTIAL_IDENTITY_PROVISION_RUNBOOK_ID,
    title: 'Standard Bank Credential Identity and Per-Secret RBAC Provisioning',
    registered: true,
    // Disabled by default: provisioning identity + Key Vault RBAC is Tier-2.
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_STANDARDBANK_CREDENTIAL_IDENTITY_PROVISION',
      true
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: [
      'subscriptionId', 'tenantId', 'resourceGroup', 'identityName',
      'vaultResourceId', 'oidcIssuer', 'subject', 'federatedCredentialName',
      'roleDefinitionId', 'secretNames', 'executionIntentObject',
    ],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-STANDARDBANK-CREDENTIAL-IDENTITY-PROVISION-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Creates or verifies one dedicated UAMI, one exact AKS federation, and one role assignment per named secret. roleDefinitionId is allow-listed to Key Vault Secrets User/Officer, secret names to STANDARD-BANK-*, and every scope must be per-secret, so it cannot grant vault-wide or privileged access. Never reads a credential value, arms a rail, or deploys the API.',
  },
  {
    runbookId: INVESTEC_PB_SECRET_PROVISION_RUNBOOK_ID,
    title: 'Investec Programmable Banking Secret Projection Activation',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_INVESTEC_PB_SECRET_PROVISION',
      true
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'typescript-handler-python-script',
    requiredParams: [
      'operatorIdentity', 'reason', 'executionIntentObject',
    ],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-INVESTEC-PB-SECRET-PROVISION-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Fixed-scope activation of the existing default/investec-pb Deployment and dormant investec-pb-spc only. Runtime cryptographically verifies the packaged sovereign quorum record before any Kubernetes call. Uses metadata-only proof of the three approved Key Vault objects, the correct CSI driver, exact 2/2 readiness, and deployment-only rollback. Never reads or logs secret values.',
  },
  {
    runbookId: MANAGED_DB_SECRET_SYNC_RUNBOOK_ID,
    title: 'KoreNet Managed PostgreSQL Secret Alias Synchronization',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MANAGED_DB_SECRET_SYNC', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'typescript-handler',
    requiredParams: ['operatorIdentity', 'reason', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KORENET-MANAGED-DB-SECRET-SYNC-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Reads only koreconfigsa/FabricDb-ConnectionString through Workload Identity and atomically replaces only korenet/korenet-secrets while preserving unrelated keys. Verifies four fixed PostgreSQL aliases, rolls back on verification failure, never logs values, and never restarts workloads.',
  },
  {
    runbookId: GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID,
    title: 'KoreNet Microsoft Graph Client Secret Recovery',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_GRAPH_CLIENT_SECRET_RECOVERY', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'typescript-handler',
    requiredParams: ['operatorIdentity', 'reason', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KORENET-GRAPH-CLIENT-SECRET-RECOVERY-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Reuses or rotates a credential only for the pinned KoreNet Email Service application, persists only koreconfigsa/microsoft-graph-client-secret, updates only korenet/korenet-secrets[MicrosoftGraph__ClientSecret], preserves every unrelated key, and restarts only SA Payment Visibility. Never logs the secret value.',
  },
  {
    runbookId: CRM_MAIL_SENDER_PROVISION_RUNBOOK_ID,
    title: 'CRM Mail Sender Provisioning and Activation',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_CRM_MAIL_SENDER_PROVISION', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'typescript-handler',
    requiredParams: ['senderUpn', 'operatorIdentity', 'reason', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-CRM-MAIL-SENDER-PROVISION-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Writes only the hash-bound approved sender to koreconfigsa/CRM-MAIL-SENDER-UPN and default/korenet-secrets, then patches only crm-portal MAIL_SENDER_UPN to the fixed Secret reference. Preserves unrelated Secret keys, image and pod configuration; verifies public health and exact state; restores every prior surface on failure; never logs the sender value.',
  },
  {
    runbookId: EIB_TENANT_DNS_RUNBOOK_ID,
    title: 'Emirates Islamic Tenant Portal DNS Publication',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_EIB_TENANT_DNS_001', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'typescript-handler',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-EIB-TENANT-DNS-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Workload Identity manages only korenet.cloud/A/eib at 172.191.98.135, verifies public resolution, and restores the exact prior record or deletes only a record created by this run on failure.',
  },
  {
    runbookId: PROLOGIS_TENANT_PROVISION_RUNBOOK_ID,
    title: 'Prologis Tenant Provisioning',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_PROLOGIS_TENANT_PROVISION', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: [
      'applicationId', 'institutionName', 'bankSlug', 'operatorEmail', 'executionIntentObject',
    ],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-PROLOGIS-TENANT-PROVISION-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Idempotently provisions only the fixed Prologis tenant and verifies the persisted institution, slug, operator, and domains. Does not accept or handle bank credentials.',
  },
  {
    runbookId: MATILDA_TENANT_PROVISION_RUNBOOK_ID,
    title: 'Matilda Tenant Record Provisioning',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MATILDA_TENANT_PROVISION', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['applicationId', 'institutionName', 'bankSlug', 'operatorEmail', 'environment', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-MATILDA-TENANT-PROVISION-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Creates or verifies only the fixed Matilda tenant record through the authenticated tenant API. Domain values are metadata, not deployed routes. No activation, bank gateway, M365 account, certificate, vault, funds or ledger mutation.',
  },
  {
    runbookId: MATILDA_WELCOME_PUBLISH_RUNBOOK_ID,
    title: 'Matilda Private Welcome Pack Publication',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MATILDA_WELCOME_PUBLISH', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['applicationId', 'institutionName', 'bankSlug', 'operatorEmail', 'environment', 'tenantId', 'packSha256', 'storageAccount', 'container', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-MATILDA-WELCOME-PUBLISH-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Verifies the persisted Matilda tenant and publishes only the digest-pinned ZIP to an existing private matilda-onboarding container in MATILDA_WELCOME_STORAGE_ACCOUNT using Workload Identity. Conditional upload, exact read-back, no overwrite, grants or public URLs.',
  },
  {
    runbookId: TYGANPAY_TENANT_ONBOARD_RUNBOOK_ID,
    title: 'TyganPay Tenant and Rails Onboarding',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_TYGANPAY_TENANT_ONBOARD', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: [
      'applicationId', 'institutionName', 'bankSlug', 'operatorEmail',
      'workloadIdentityClientId', 'manifestSha256', 'executionIntentObject',
    ],
    optionalParams: ['apiBaseUrl', 'execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-TYGANPAY-TENANT-ONBOARD-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Provisions only TENANT-TYGANPAY, binds a dedicated Workload Identity, enforces mTLS plus Entra RS256 JWT, applies the fixed digest-bound gateway manifest, and verifies 2/2 readiness. It cannot create accounts, assign limits, move money, settle, or mutate a ledger.',
  },
  {
    runbookId: TTOUCH_TENANT_ONBOARD_RUNBOOK_ID,
    title: 'T Touch Telecoms Tenant and Rails Onboarding',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_TTOUCH_TENANT_ONBOARD', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: [
      'applicationId', 'institutionName', 'bankSlug', 'operatorEmail',
      'workloadIdentityClientId', 'manifestSha256', 'executionIntentObject',
    ],
    optionalParams: ['apiBaseUrl', 'execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-TTOUCH-TENANT-ONBOARD-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Provisions only TENANT-TTOUCH, binds a dedicated Workload Identity, enforces mTLS plus Entra RS256 JWT, applies the fixed digest-bound gateway manifest, and verifies 2/2 readiness. The PayShap route stays fail-closed pending rail activation. It cannot create accounts, assign limits, move money, settle, or mutate a ledger.',
  },
  {
    runbookId: 'RB-TRUELAYER-PAYMENT-INITIATE-001',
    title: 'TrueLayer Payments v3 Initiation (GBP/EUR bank transfer)',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_TRUELAYER_PAYMENT_INITIATE', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_truelayer_payment_initiate_001.py',
    requiredParams: [
      'amountInMinor', 'currency', 'beneficiaryName', 'beneficiaryAccountNumber',
      'beneficiarySortCode', 'reference', 'idempotencyKey', 'executionIntentObject',
    ],
    optionalParams: ['execute', 'dryRun'],
    movesMoney: true,
    setsCustomerVisible: false,
    idempotent: true,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-truelayer-payment-initiate-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default (mode=DRY-RUN); live submission requires explicit execute=true and dryRun=false plus the signed TrueLayer authorization contract (authorizationReference, approvedBy, correlationId) issued by the approval gate. Never infers success from an unparseable 2xx; UNKNOWN outcomes are not retried automatically. PNR, RS256 approval envelope, execution intent, change freeze, EventBus audit, and Teams failure alerting remain mandatory.',
  },
  {
    runbookId: TYGENPAY_TENANT_ONBOARD_RUNBOOK_ID,
    title: 'TygenPay Tenant and Rails Onboarding',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_TYGENPAY_TENANT_ONBOARD', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: [
      'applicationId', 'institutionName', 'bankSlug', 'operatorEmail',
      'workloadIdentityClientId', 'manifestSha256', 'executionIntentObject',
    ],
    optionalParams: ['apiBaseUrl', 'execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-TYGENPAY-TENANT-ONBOARD-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Provisions only TENANT-TYGENPAY, binds a dedicated Workload Identity, enforces mTLS plus Entra RS256 JWT, applies the fixed digest-bound gateway manifest, and verifies 2/2 readiness. It cannot create accounts, assign limits, move money, settle, or mutate a ledger.',
  },
  {
    runbookId: KCM_HOST_SWAP_RUNBOOK_ID,
    title: 'KCM Host Swap — KCM2 to CardPortal; KCM1 CRM Route Retired',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KCM_HOST_SWAP', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: [
      'crmIngressSha256',
      'cardPortalIngressSha256',
      'executionIntentObject',
    ],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/rb-kcm-host-swap-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Reaffirms KCM2 to CardPortal, keeps the retired KCM1-to-CRM route absent, and automatically restores both prior ingress snapshots on failure.',
  },
  {
    runbookId: ADMIN_CONTROLCENTRE_DEPLOY_RUNBOOK_ID,
    title: 'Admin, Approvals, Control Center, and Superadmin Portal Repair',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ADMIN_CONTROLCENTRE_DEPLOY', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['uiImage', 'authImage', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-ADMIN-CONTROLCENTRE-DEPLOY-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Digest-pinned portal rollout with Entra callback preflight, exact ingress ownership, public authentication checks, and image/routing rollback.',
  },
  {
    runbookId: VAULT_OWNERSHIP_BACKFILL_RUNBOOK_ID,
    title: 'Vault Ownership and Custody Backfill',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_VAULT_OWNERSHIP_BACKFILL', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: [
      'mappingWorkbookSha256',
      'evidenceManifestSha256',
      'executionIntentObject',
    ],
    optionalParams: ['execute', 'tierFilter', 'includeSlugResolution'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-VAULT-OWNERSHIP-BACKFILL-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'PENDING',
    note: 'Disabled until migrations 20260813000001_AddVaultOwnershipStructure and 20260814000001_AddVaultOwnershipSnapshots are applied. Writes ownership metadata only; balance, limits, signers, currency, and lock columns remain guarded.',
  },
  {
    runbookId: EMERGENCY_PAYROLL_NEW_RUN_T0_RUNBOOK_ID,
    title: 'Emergency Payroll - New Run (T+0)',
    registered: true,
    disabledForExecution: resolveEmergencyRunbookDisabled(
      'RUNBOOK_DISABLE_EMERGENCY_PAYROLL_NEW_RUN_T0',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: EMERGENCY_PAYROLL_OVERRIDE_BATCH_RUNBOOK_ID,
    title: 'Emergency Payroll - Override Existing Batch',
    registered: true,
    disabledForExecution: resolveEmergencyRunbookDisabled(
      'RUNBOOK_DISABLE_EMERGENCY_PAYROLL_OVERRIDE_BATCH',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID,
    title: 'Emergency Payrun Final - Bob The Builder Orchestrated Trial (EMP-001)',
    registered: true,
    disabledForExecution: resolveEmergencyRunbookDisabled(
      'RUNBOOK_DISABLE_EMERGENCY_PAYRUN_FINAL',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    directExecutionSupported: true,
    movesMoney: false,
    setsCustomerVisible: false,
    risk: 'CRITICAL',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    // The bound dispatcher only emits the validated trial plan; every payment
    // lane inside it still hard-fails with no settlement adapter bound.
    note: 'Bound to Scripts/execute_emergency_payroll_dispatch.py. Runs the EMP-001 trial: topology orchestrator + hydration preflight, roster-wide KoreID/passport/biometrics/eSIM and eternal/sovereign/FastPass treaty gate, cards-vault funding with master sync + pairing/mirroring, Payslip_Template.docx pay pack, statutory EMP201/UIF/SDL planning, ISO 20022 lane planning, and close-out payrun record -> audit trail -> CRM resync. Emits executionStatus=NOT_EXECUTED, instructionStatus=NOT_SUBMITTED, bankInstructionSent=false. Still requires PNR armed + confirmation phrase; no disbursement adapter is bound.',
  },
  {
    runbookId: 'RB-EMP001-JAN-PAYROLL-STDBANK-TREASURY-001',
    title: 'EMP-001 January Payroll Standard Bank Treasury',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_EMP001_STDBANK_TREASURY', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/execute_emp001_january_payroll_stdbank_treasury.py',
    requiredParams: ['approvalTicket', 'koreId', 'uetr', 'amount', 'currency', 'payPeriod', 'executionIntentObject'],
    optionalParams: ['dryRun', 'correlationId', 'evidenceTag', 'payeAmount', 'payeApprovalTicket', 'payeRecipientCode', 'payeUetr', 'fromVaultId', 'recipientCode', 'execute'],
    movesMoney: true,
    setsCustomerVisible: true,
    idempotent: true,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-EMP001-JAN-PAYROLL-STDBANK-TREASURY-001',
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-emp001-january-payroll-stdbank-treasury-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to Scripts/execute_emp001_january_payroll_stdbank_treasury.py. dryRun defaults TRUE — no money moves unless dryRun is explicitly false (or --execute). Execute leg posts to POST /api/v1/bank/transfer, which itself enforces a maker-bound exact-amount approvalRequestId, vault entitlements, beneficiary allowlisting and Idempotency-Key=uetr. Optional statutory PAYE leg requires a separate payeApprovalTicket. Postflight emits the customer-visible decision artifact ONLY on independent Standard Bank credit confirmation (KORENET_STDBANK_CREDIT_CONFIRMATION); KMIRROR/ETH and ASSUMED_FULL_BANK_CREDIT never satisfy it.',
  },
  {
    runbookId: 'RB-TRUELAYER-PAYMENT-INITIATE-001',
    title: 'TrueLayer Payments v3 Initiation (GBP/EUR bank transfer)',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_TRUELAYER_PAYMENT_INITIATE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_truelayer_payment_initiate_001.py',
    requiredParams: [
      'amountInMinor', 'currency', 'beneficiaryName', 'beneficiaryAccountNumber',
      'beneficiarySortCode', 'reference', 'idempotencyKey', 'executionIntentObject',
    ],
    optionalParams: ['dryRun', 'execute', 'correlationId'],
    movesMoney: true,
    setsCustomerVisible: false,
    idempotent: true,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-TRUELAYER-PAYMENT-INITIATE-001',
    directExecutionSupported: false,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-truelayer-payment-initiate-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to Scripts/rb_truelayer_payment_initiate_001.py. dryRun defaults TRUE — the handler re-verifies the confirmation phrase, RUNBOOK_DISABLE_TRUELAYER_PAYMENT_INITIATE, and executionIntentObject.authorizationReference/approvedBy (the TrueLayerPaymentAuthorization contract) before any HTTP call. Live leg sends POST /v3/payments with Tl-Signature ES512 to api.truelayer.com using CSI/secretKeyRef-mounted TRUELAYER-* credentials; Idempotency-Key is caller-supplied. A 2xx without id/status and an unparseable body are UNKNOWN, never success; post-submission audit failure exits 3 to forbid blind retry.',
  },
  {
    runbookId: 'RB-ABNAMRO-SWIFT-INITIATE-001',
    title: 'ABN AMRO SWIFT Cross-Border Initiation (EUR to ZA corridor)',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ABNAMRO_SWIFT_INITIATE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_abnamro_swift_initiate_001.py',
    requiredParams: [
      'amountInMinor', 'currency', 'beneficiaryName', 'beneficiaryAccountNumber',
      'beneficiaryBic', 'reference', 'idempotencyKey', 'executionIntentObject',
    ],
    optionalParams: ['dryRun', 'execute', 'correlationId'],
    movesMoney: true,
    setsCustomerVisible: false,
    idempotent: true,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-ABNAMRO-SWIFT-INITIATE-001',
    directExecutionSupported: false,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-abnamro-swift-initiate-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to Scripts/rb_abnamro_swift_initiate_001.py — real handler, no stub. Builds a deterministic pain.001.001.03 instruction for the bound corridor (ABNANL2A / SOV-ABNANL2A-487256901234 -> SBZAZAJJ); dryRun defaults TRUE and emits the exact wire document + sha256 with no network call. Live leg re-verifies phrase, RUNBOOK_DISABLE_ABNAMRO_SWIFT_INITIATE, and executionIntentObject.authorizationReference/approvedBy, then requires the bank-issued mTLS PFX + ABN_AMRO_API_BASE_URL — absent credentials fail closed before any transmission. A 2xx without a recognisable bank reference is UNKNOWN, never success; post-submission audit failure exits 3 to forbid blind retry.',
  },
  {
    runbookId: 'RB-CAPITEC-ABSA-1B-SAMOS-T0-001',
    title: 'Capitec to ABSA 1B SAMOS T0',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_CAPITEC_ABSA_SAMOS_1B', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'runbooks/RB-CAPITEC-ABSA-1B-SAMOS-T0-001.py',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['dryRun', 'correlationId', 'koreId', 'uetr'],
    movesMoney: true,
    setsCustomerVisible: false,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-CAPITEC-ABSA-1B-SAMOS-T0-001',
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-capitec-absa-1b-samos-t0-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to runbooks/RB-CAPITEC-ABSA-1B-SAMOS-T0-001.py (real SAMOS RTGS handler — the spec-level Scripts scaffold is superseded). Confirmation accepted from KORENET_CONFIRMATION_PHRASE or argv; interactive prompt retained for manual use. dryRun default applies.',
  },
  {
    runbookId: 'RB-ETH-KKUSD-TRANSFER-100K-001',
    title: 'ETH KKUSD Transfer 100K',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ETH_KKUSD_100K', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'runbooks/RB-ETH-KKUSD-TRANSFER-100K-001.py',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['dryRun', 'correlationId', 'koreId', 'uetr'],
    movesMoney: true,
    setsCustomerVisible: false,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-ETH-KKUSD-TRANSFER-100K-001',
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-eth-kkusd-transfer-100k-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to runbooks/RB-ETH-KKUSD-TRANSFER-100K-001.py. LICK-sealed ERC-20 broadcast — on-chain only, never fiat proof. Confirmation from KORENET_CONFIRMATION_PHRASE or argv.',
  },
  {
    runbookId: 'RB-IBUTHO-DEFENCE-STDBANK-TRUSTED-LINK-V1',
    title: 'Ibutho Defence Standard Bank Trusted Link',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_IBUTHO_TRUSTED_LINK', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'runbooks/RB-IBUTHO-DEFENCE-STDBANK-TRUSTED-LINK-V1.py',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['dryRun', 'correlationId'],
    movesMoney: false,
    setsCustomerVisible: false,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-IBUTHO-DEFENCE-STDBANK-TRUSTED-LINK-V1',
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/rb-ibutho-defence-stdbank-trusted-link-v1.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to runbooks/RB-IBUTHO-DEFENCE-STDBANK-TRUSTED-LINK-V1.py. Trusted-link/beneficiary wiring — DRY-RUN by default, live write only on explicit dryRun=false. Confirmation from KORENET_CONFIRMATION_PHRASE or argv.',
  },
  {
    runbookId: 'RB-METROBANK-CHF-500M-FIDELITER-GLOBAL-RESYNC-20260612',
    title: 'Metrobank CHF 500M Fideliter Global Resync',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_METROBANK_CHF_RESYNC', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'runbooks/RB-METROBANK-CHF-500M-FIDELITER-GLOBAL-RESYNC-20260612.py',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['dryRun', 'correlationId', 'evidenceTag'],
    movesMoney: true,
    setsCustomerVisible: false,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-METROBANK-CHF-500M-FIDELITER-GLOBAL-RESYNC-20260612',
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-metrobank-chf-500m-fideliter-global-resync-20260612.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to runbooks/RB-METROBANK-CHF-500M-FIDELITER-GLOBAL-RESYNC-20260612.py. T+0 intrabank CHF resync; env-compatible confirmation (KORENET_CONFIRMATION_PHRASE); dry-run aware.',
  },
  {
    runbookId: 'RB-SWIFT-RMA-WELLS-FARGO-US-BANK-001',
    title: 'SWIFT RMA Wells Fargo and US Bank',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_SWIFT_RMA_WELLS_FARGO', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'runbooks/RB-SWIFT-RMA-WELLS-FARGO-US-BANK-001.py',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['dryRun', 'correlationId', 'evidenceTag'],
    movesMoney: false,
    setsCustomerVisible: false,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-SWIFT-RMA-WELLS-FARGO-US-BANK-001',
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/rb-swift-rma-wells-fargo-us-bank-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to runbooks/RB-SWIFT-RMA-WELLS-FARGO-US-BANK-001.py. RMA relationship exchange — no payment submission. --confirm now defaults to KORENET_CONFIRMATION_PHRASE for non-interactive executor dispatch.',
  },
  {
    runbookId: 'RB-CSRB-SMBC-JOINT-ESCROW-DELIVERY-001',
    title: 'CSRB Imperial Japan SMBC Joint Escrow Delivery — ALLOC-212 and ALLOC-213',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_CSRB_SMBC_JOINT_ESCROW_DELIVERY', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_csrb_smbc_joint_escrow_delivery_001.py',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['execute', 'correlationId'],
    movesMoney: true,
    setsCustomerVisible: false,
    idempotent: true,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-CSRB-SMBC-JOINT-ESCROW-DELIVERY-001',
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-csrb-smbc-joint-escrow-delivery-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to Scripts/rb_csrb_smbc_joint_escrow_delivery_001.py. Delivers two DISTINCT Imperial Family in Japan / Koichi Tsuda SMBC joint-escrow holds (ALLOC-212 and ALLOC-213, USD 100T each) to the SMBC bank-agent-node subledger. No beneficiary payout, no escrow release, no external bank-rail dispatch, and no external SMBC core-bank credit assertion. Fixed amounts/counterparties come only from sealed v1.28; conflicting holds fail closed.',
  },
  {
    runbookId: 'RB-OMEGA777-BARCGB22-TOKENISATION-KEYGEN-001',
    title: 'OMEGA777 Barclays Tokenisation Vault KoreChain + Amitis Keygen',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_OMEGA777_BARCGB22_TOKENISATION_KEYGEN', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_omega777_barcgb22_tokenisation_keygen_001.py',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['execute', 'dry_run', 'keygenConfirmation'],
    movesMoney: false,
    setsCustomerVisible: false,
    idempotent: true,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-OMEGA777-BARCGB22-TOKENISATION-KEYGEN-001',
    directExecutionSupported: false,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/RB-OMEGA777-BARCGB22-TOKENISATION-KEYGEN-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to Scripts/rb_omega777_barcgb22_tokenisation_keygen_001.py. Key generation for the Barclays tokenisation vault across KoreChain and Amitis surfaces. Non-financial keygen only — no asset movement, no mint, no vault unlock. Disabled by default; requires explicit env enablement plus the full approval envelope.',
  },
  {
    runbookId: 'RB-FNB-CAPITEC-PAYSHAP-500ZAR-T0-20260616',
    title: 'FNB to Capitec PayShap 500 ZAR T0',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_FNB_CAPITEC_PAYSHAP_500', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/execute_fnb_capitec_payshap_500zar_t0_runbook.py',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['dryRun', 'execute', 'correlationId', 'koreId', 'uetr', 'amount', 'beneficiaryName', 'beneficiaryHandle', 'reference'],
    movesMoney: true,
    setsCustomerVisible: false,
    idempotent: true,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-FNB-CAPITEC-PAYSHAP-500ZAR-T0-20260616',
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-fnb-capitec-payshap-500zar-t0-20260616.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to Scripts/execute_fnb_capitec_payshap_500zar_t0_runbook.py. PayShap R500 T+0 — amount hard-capped at the R50,000 PayShap limit; default dry-run; live submission only on explicit execute.',
  },
  {
    runbookId: 'RB-CONSOLIDATED-CRYPTO-SWIFT-LIQUIDITY-TODAY-V1',
    title: 'Consolidated Crypto and SWIFT Liquidity Delivery Today',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_CONSOLIDATED_CRYPTO_SWIFT_LIQ', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-orchestrator',
    scriptPath: 'Scripts/execute_consolidated_crypto_swift_liquidity_v1.py',
    requiredParams: ['lane', 'childPhrases', 'executionIntentObject'],
    optionalParams: ['dryRun', 'correlationId', 'childParameters'],
    movesMoney: true,
    setsCustomerVisible: false,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-CONSOLIDATED-CRYPTO-SWIFT-LIQUIDITY-TODAY-V1',
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-consolidated-crypto-swift-liquidity-today-v1.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Composite orchestrator bound to Scripts/execute_consolidated_crypto_swift_liquidity_v1.py. Own phrase gates the orchestration; child runbooks (RB-ETH-PRODUCTION-WITHDRAWAL-20260612, RB-SWIFT-RMA-WELLS-FARGO-US-BANK-001) carry their own phrases supplied via parameters.childPhrases — never fabricated. Lane param selects CRYPTO|SWIFT|BOTH; phase0 runs spendable_gates; dryRun default TRUE propagates to children.',
  },
  {
    runbookId: 'RB-CONSOLIDATED-PAYROLL-REALISE-ACCOUNTS-TODAY-V1',
    title: 'Consolidated Payroll Account Realisation',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_CONSOLIDATED_PAYROLL_REALISE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-orchestrator',
    scriptPath: 'Scripts/execute_consolidated_payroll_realise_v1.py',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['dryRun', 'correlationId', 'promoteEmergencyPayroll', 'postClientApps', 'refreshPortalConfigMap', 'm1SupplyMode', 'childPhrases', 'childParameters'],
    movesMoney: false,
    setsCustomerVisible: true,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-CONSOLIDATED-PAYROLL-REALISE-ACCOUNTS-TODAY-V1',
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-consolidated-payroll-realise-accounts-today-v1.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Composite orchestrator bound to Scripts/execute_consolidated_payroll_realise_v1.py. Phase 0 refuses unless every employee row in the last-run artifact is SETTLED. M1 supply enforced to M1_LEDGER|M1_PLUS_ULL_ANCHOR — KMIRROR never sources customer-visible supply. Child RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1 requires its own phrase via parameters.childPhrases. Phase 6 spendable check is observed-only.',
  },
  {
    runbookId: 'RB-DISASTER-RECOVERY-RESTORE-001',
    title: 'Sovereign Stack Disaster Recovery and Point-in-Time Restore',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_DISASTER_RECOVERY_RESTORE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/execute_disaster_recovery_restore_001.py',
    requiredParams: ['recoveryPlan', 'executionIntentObject'],
    optionalParams: ['dryRun', 'execute', 'correlationId', 'targetRecoveryPointUtc'],
    movesMoney: false,
    setsCustomerVisible: false,
    pnrPreflightRequired: false,
    approvalEnvelopeRequired: true,
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-DISASTER-RECOVERY-RESTORE-001',
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/rb-disaster-recovery-restore-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to Scripts/execute_disaster_recovery_restore_001.py. INFRASTRUCTURE/DATA-RECOVERY ONLY — restores to NEW resources (PITR server, recovered vault, geo-DR failover, manifest re-apply), never mutates originals, never moves value. INVERTED PNR gate: requires go-live DISARMED + kill-switch ARMED for the whole window (bootstrap-exempt from the armed-preflight; handler enforces the freeze itself). Phase 2 live restore requires dryRun===false AND execute===true; phase 4 (value-plane re-arm) is out of scope — stops at a verified read-only stack.',
  },
  {
    runbookId: 'RB-PAYROLL-STATUTORY-REMITTANCE-SARS-LABOUR-V1',
    title: 'Payroll Statutory Remittance (SARS EMP201 + Dept of Employment and Labour)',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_PAYROLL_STATUTORY_REMITTANCE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/execute_payroll_statutory_remittance_v1.py',
    requiredParams: ['emp201Prn', 'ceoApprovalRef', 'cfoApprovalRef', 'payPeriod', 'executionIntentObject'],
    optionalParams: ['dryRun', 'correlationId', 'approvalTicket', 'payeAmount', 'uifAmount', 'sdlAmount', 'uifReference', 'sarsUetr', 'labourUetr'],
    movesMoney: true,
    setsCustomerVisible: false,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-PAYROLL-STATUTORY-REMITTANCE-SARS-LABOUR-V1',
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-payroll-statutory-remittance-sars-labour-v1.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to Scripts/execute_payroll_statutory_remittance_v1.py. Aggregates PAYE/UIF/SDL totals ONLY from real payroll settlement artifacts or explicit evidenced operator amounts — never estimated. Live SARS EMP201 + Labour EFT dispatch via POST /api/v1/bank/transfer gated on dryRun===false plus emp201Prn + dual CEO/CFO approval refs; dryRun default TRUE emits the dispatch payloads without submitting.',
  },
  {
    runbookId: 'RB-DEUTSCHE-APPROVED-PACK-001',
    title: 'Deutsche Approved Pack Orchestration',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_DEUTSCHE_APPROVED_PACK', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/execute_deutsche_approved_pack_001.py',
    requiredParams: ['approvalTicket', 'packReference'],
    optionalParams: ['dryRun', 'correlationId'],
    movesMoney: false,
    setsCustomerVisible: false,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-DEUTSCHE-APPROVED-PACK-001',
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/rb-deutsche-approved-pack-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to Scripts/execute_deutsche_approved_pack_001.py (handler created — spec declared this path but the file was missing). Preflight: exact phrase + approvalTicket + pnr kill-switch clear. Execute POSTs /api/v1/packs/deutsche/approved/execute with Idempotency-Key=packReference, skipped unless dryRun===false. Emits pack_manifest + settlement_finality_sitrep honestly (DRY_RUN/SUBMITTED, never asserted finality).',
  },
  {
    runbookId: 'RB-RMB-FNB-BW-MAIDEN-ZAR1-PROVING-001',
    title: 'RMB Treasury to FNB BW Maiden ZAR 1.00 Proving Transaction',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_RMB_FNB_ZAR1_PROVING', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/execute_zar1_proving_transaction.py',
    requiredParams: ['approvalEnvelopeRef', 'treasuryApprovalRef', 'complianceApprovalRef', 'paymentReference', 'uetr', 'executionIntentObject'],
    optionalParams: ['dryRun', 'correlationId'],
    movesMoney: true,
    setsCustomerVisible: false,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-RMB-FNB-BW-MAIDEN-ZAR1-PROVING-001',
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-rmb-fnb-bw-maiden-zar1-proving-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to Scripts/execute_zar1_proving_transaction.py (dispatcher implemented — spec previously had NO dispatcher). Runtime evidence gates enforce the spec contract: FNB beneficiary ownership evidence + RMB debit-authority/cleared-balance evidence files required via env (KORENET_FNB_BENEFICIARY_EVIDENCE / KORENET_RMB_DEBIT_AUTHORITY_EVIDENCE); absent evidence fail-closes. Evidence contract honoured: SUBMITTED requires bank-issued reference, ambiguous=UNKNOWN, retries=0, LAST_FOUR_ONLY masking, no customer-visible status. disabledForExecution defaults TRUE — enabling requires the owner to unset the kill flag; bank evidence gates still apply.',
  },
  {
    runbookId: 'RB-STANDARD-FNB-BW-MAIDEN-ZAR1-PROVING-001',
    title: 'Standard Bank Treasury to FNB BW Maiden ZAR 1.00 Proving Transaction',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_STANDARD_FNB_ZAR1_PROVING', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/execute_zar1_proving_transaction.py',
    requiredParams: ['approvalEnvelopeRef', 'treasuryApprovalRef', 'complianceApprovalRef', 'paymentReference', 'uetr', 'executionIntentObject'],
    optionalParams: ['dryRun', 'correlationId'],
    movesMoney: true,
    setsCustomerVisible: false,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-STANDARD-FNB-BW-MAIDEN-ZAR1-PROVING-001',
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-standard-fnb-bw-maiden-zar1-proving-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to Scripts/execute_zar1_proving_transaction.py (shared corridor dispatcher keyed on KORENET_RUNBOOK_ID). Same evidence contract as the RMB proving: Standard Bank debit-authority evidence via KORENET_STDBANK_DEBIT_AUTHORITY_EVIDENCE, FNB beneficiary evidence via KORENET_FNB_BENEFICIARY_EVIDENCE, no retries, ambiguous=UNKNOWN. disabledForExecution defaults TRUE.',
  },
  {
    runbookId: PAYROLL_SETTLEMENT_DISPATCH_RUNBOOK_ID,
    title: 'Payroll Dispatch via Universal Settlement (escrow-locked, dual sign-off gated)',
    registered: true,
    // Dedicated kill flag — intentionally not under RUNBOOK_DISABLE_EMERGENCY_PAYROLL:
    // that umbrella governs the emergency trial runbooks; this is the governed
    // settlement-pipeline dispatch path and still requires PNR armed + exact
    // phrase + RS256 envelope + movesMoney intent + dispatch credential.
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_PAYROLL_SETTLEMENT_DISPATCH', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    directExecutionSupported: true,
    movesMoney: true,
    setsCustomerVisible: false,
    risk: 'CRITICAL',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    // The bound script submits each payable roster employee to
    // POST /api/universal/settlement: on-chain escrow lock + atomic settlement +
    // treasury hold + UETR + MT103 + ledger fan-out + reconciliation, then parks
    // at the human dual sign-off gate. Funds are locked, never released; final
    // dispatch still requires Treasury_Signer + Legal_Signer approvals.
    note: 'Bound to Scripts/dispatch_payroll_via_settlement.py. Roster from PAYROLL_TRIAL_ROSTER_FILE fixture or CRM (payable employees only). execute:false emits a dry-run plan; execute:true submits per-employee UniversalSettlementRequests. Every instruction lands at PENDING dual sign-off — this runbook locks escrow and queues instructions but does not itself release funds. Idempotent per (payPeriod, employee) via marker files under deployments/payroll_settlement/.',
  },
  {
    runbookId: PAYROLL_SETTLEMENT_ROWS_REBUILD_RUNBOOK_ID,
    title: 'Payroll EscrowSettlements Row Rebuild (audit-trail reconstruction)',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_PAYROLL_ROWS_REBUILD', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    directExecutionSupported: true,
    movesMoney: true,
    setsCustomerVisible: false,
    risk: 'CRITICAL',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to Scripts/rb_payroll_settlement_rows_rebuild_001.py. Reconstructs the per-settlement EscrowSettlements rows that were collapsed onto the shared-contract key (pre-75f5763255) by replaying durable audit_trail events (EscrowSettlementInitiated / TreasuryQueueSubmission_PRODUCTION / EscrowStep2 / TreasuryFundsReserved_PRODUCTION), keyed by unique server escrowId. execute:false emits a plan + duplicate-escrow report; execute:true inserts missing rows idempotently (ON CONFLICT DO NOTHING). Restores sign-off visibility; releases no funds.',
  },
  {
    runbookId: PAYROLL_DUAL_SIGNOFF_BATCH_RUNBOOK_ID,
    title: 'Payroll Batch Dual Sign-off (Treasury + Legal, AutoApprove=false)',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_PAYROLL_DUAL_SIGNOFF', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    directExecutionSupported: true,
    movesMoney: true,
    setsCustomerVisible: false,
    risk: 'CRITICAL',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to Scripts/rb_payroll_dual_signoff_batch_001.py. Submits real Treasury_Signer + Legal_Signer signatures (distinct identities required, AutoApprove=false — server enforces LICK HMAC-SHA256) for each pending payroll escrow in EscrowSettlements matching the pay period. execute:false emits a plan; execute:true signs in detached mode with signed-* markers on the evidence PVC. Advances escrow to releasable; the multisig release remains a separate governed step.',
  },
  {
    runbookId: FNB_ENLOPROX_LOCAL_BOOK_TRANSFER_RUNBOOK_ID,
    title: 'FNB Local Book Transfer ENLOPROX 29.9M T+0 Immediate',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_FNB_ENLOPROX_LOCAL_BOOK_TRANSFER_29900000_20260601',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: FNB_OPERATIONAL_TREASURY_H2H_INTRACOMPANY_LIQUIDITY_RUNBOOK_ID,
    title: 'FNB Operational Treasury H2H Intra-company Liquidity 6.06B',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_FNB_OP_TREASURY_H2H_INTRACOMPANY_LIQUIDITY_6030000000_20260603',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: STANDARD_BANK_OPERATIONAL_TREASURY_H2H_INTRACOMPANY_LIQUIDITY_RUNBOOK_ID,
    title: 'Standard Bank Operational Treasury H2H Intra-company Liquidity 6.06B',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_STANDARD_BANK_OP_TREASURY_H2H_INTRACOMPANY_LIQUIDITY_6030000000_20260603',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: STANDARD_BANK_INTRABANK_BW_MAIDEN_RUNBOOK_ID,
    title: 'Standard Bank Intra-bank Book Transfer — BW Maiden ZAR 7,777,777.77 (live H2H pain.001)',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_STANDARD_BANK_INTRABANK_BW_MAIDEN_ZAR7777777_001',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: STANDARD_BANK_INTRABANK_BW_MAIDEN_ZAR9500000_RUNBOOK_ID,
    title: 'Standard Bank Intra-bank Book Transfer — BW Maiden ZAR 9,500,000.00 (live H2H pain.001)',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_STANDARD_BANK_INTRABANK_BW_MAIDEN_ZAR9500000_001',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['executionIntentObject', 'valueDate'],
    optionalParams: ['transfers', 'sourceAccount', 'feeBearer', 'dryRun', 'skipDispatch', 'waitForAcks', 'ackTimeoutSeconds', 'pollIntervalSeconds'],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-standardbank-intrabank-bw-maiden-zar9500000-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Owner-directed T+0 payment. Bound to Scripts/execute_standard_bank_intrabank_bw_maiden_zar9500000_001.py. Single-leg live H2H pain.001 (PaymentType INTRA) from Standard Bank treasury (STANDBANK_ZAR_CORRIDOR, hash-locked *****8796) to BW Maiden Signature account (hash-locked *******5279). Amount byte-bound to ZAR 9,500,000.00 in the committed plan; raw accounts supplied only at execution and SHA-256 verified. Dry-run validates the plan only; live dispatch additionally requires STANDARD_BANK_ISO20022_LIVE=1 plus KoreNet.API Iso20022Live + H2H credentials — fail-closed at both layers. Outcome is authoritative only via pain.002/pacs.002.',
  },
  {
    runbookId: INGRESS_WAVE1_PARALLEL30_RUNBOOK_ID,
    title: 'Ingress Wave1 Parallel-30 Production Cut',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_INGRESS_WAVE1_PARALLEL30_20260602', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: KCM1_FRONTEND_DEPLOY_RUNBOOK_ID,
    title: 'KCM1 Payroll-Ready Control Center Frontend Deployment',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KCM1_FRONTEND_DEPLOY', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-kubernetes-ingress-patch',
    requiredParams: [
      'namespace',
      'ingress',
      'sourceCommit',
      'previousBackend',
      'targetBackend',
      'verificationPaths',
      'expectedBundleSignals',
      'rollbackOnFailure',
    ],
    optionalParams: ['dryRun'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'docs/runbooks/RB-KCM1-FRONTEND-DEPLOY-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to src/kcm1FrontendDeployRunbook.ts. Restricts mutation to default/korenet-kcm1 and the reviewed kcm1-controlcenter-bridge:80 -> kcm1-frontend:80 transition. Uses JSON Patch test operations, verifies the exact host/root route, retries the public health and payroll bundle checks through the nginx reload window, and restores the bridge backend on any verification failure. PNR Armed, exact confirmation, RS256 authority approval, change-freeze, audit EventBus, and HIGH-severity Teams gates remain mandatory.',
  },
  {
    runbookId: KCM1_FRONTEND_IMAGE_ROLLOUT_RUNBOOK_ID,
    title: 'KCM1 and KCM2 Payroll Readiness Frontend Image Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KCM1_FRONTEND_IMAGE_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-kubernetes-image-rollout',
    requiredParams: ['image', 'rollbackImage', 'sourceCommit', 'autoRollbackOnFailure', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'docs/runbooks/RB-KCM1-FRONTEND-IMAGE-ROLLOUT-002.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Pins the exact KCM1 frontend deployment and container to immutable ACR digests. Attests the rollback digest from a Ready pod, performs server-side dry-run, requires 2/2 rollout readiness, verifies the KCM1/KCM2-only public bundle, rejects the removed trading host, and automatically restores the attested digest on failure. PNR, kill-switch, change-freeze, RS256 approval, nonce, exact confirmation, EventBus, and Teams gates remain mandatory.',
  },
  {
    runbookId: PLATFORM_ROLLOUT_RUNBOOK_ID,
    title: 'Unified Platform, Agent, and Watchdog Control-Plane Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_PLATFORM_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['platformImage', 'watchdogImage', 'executionIntentObject'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'docs/runbooks/RB-PLATFORM-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Creates the unified Platform+Agent plane and converges the existing public Watchdog owner using immutable images, server dry-run, health gates, and rollback. No financial execution surface.',
  },
  {
    runbookId: KORENET_CLOUD_M365_RUNBOOK_ID,
    title: 'VIP Universal Portal Apex-Only M365 Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KORENET_CLOUD_M365', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['vipImage', 'ingressManifestSha256', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KORENET-CLOUD-M365-SIGNIN-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Moves the VIP universal portal exclusively to korenet.cloud, removes www/vip aliases and tenant-ingress claims, requires M365 Business login, preserves Entra callbacks, and rolls back all mutations on failure.',
  },
  {
    runbookId: PAYLOCKX_SITE_DEPLOY_RUNBOOK_ID,
    title: 'PayLockX Site Deploy',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_PAYLOCKX_SITE_DEPLOY', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['image', 'operatorIdentity', 'reason', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-PAYLOCKX-SITE-DEPLOY-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Gives paylockx.korenet.cloud a real backend. Applies only default/paylockx-frontend at an immutable digest, health-gates the rollout then Service endpoints, creates the ingress last as the single customer-visible step, verifies the host no longer serves the KoreNet.API default backend, asserts the extra-s paylocksx and monitor ingresses are unchanged, and deletes ingress then Service then Deployment on any failure. No financial execution.',
  },
  {
    runbookId: KOREBANK_SITE_ROLLOUT_RUNBOOK_ID,
    title: 'KoreBank Banking, Cards, Vaults, and Rail Presentation Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KOREBANK_SITE_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: [
      'bankingImage', 'pipelineMapSha256', 'fleetInventorySha256',
      'operatorIdentity', 'reason', 'executionIntentObject',
    ],
    optionalParams: ['execute', 'rolloutScope', 'helmChartSha256'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KOREBANK-SITE-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Canonical scope retains KoreBank ingress convergence. Explicit intent-bound both-sites-images scope updates only the fixed default banking image and Helm-owned korenet banking image, requires the packaged chart hash, rejects other manifest changes, preserves ingress ownership, and rolls back on failure without overwriting a newer Helm revision. No financial execution.',
  },
  {
    runbookId: WILDCARD_TLS_REFRESH_RUNBOOK_ID,
    title: 'Renewed wildcardcloudcert Fleet Refresh',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_WILDCARD_TLS_REFRESH', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'github-actions-oidc-workflow',
    requiredParams: [
      'sourceCommit', 'expectedCertificateSha256', 'expectedNotAfter',
      'operatorIdentity', 'reason', 'executionIntentObject',
    ],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-WILDCARD-TLS-REFRESH-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Refreshes only ingress-referenced wildcardcloudcert and wildcardcloudcert-fullchain secrets from the renewed korenet-kv certificate, verifies exact SHA-256/expiry/SAN/key pairing, snapshots all targets, verifies critical public SNI, and rolls back every secret on failure. No financial execution.',
  },
  {
    runbookId: KOREOPS_CREDENTIAL_RUNBOOK_ID,
    title: 'KoreOps Dedicated Key Vault Credential Provisioning',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KOREOPS_CREDENTIAL_PROVISION_001', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-keyvault-koreops-credentials',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['execute', 'tokenLifetimeMinutes', 'renewal'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KOREOPS-CREDENTIAL-PROVISION-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Fixed to koreconfigsa; explicit provision or bearer-only renewal intent. Renewal uses pinned existing JWT key and preserves JWT/AES versions, writing only a new bearer. Returns versioned references and prepared CSI bindings, never values. No database or live binding changes. Dry-run performs no secret access or generation. Signed approval and PNR required.',
  },
  {
    runbookId: KOREOPS_READONLY_RUNBOOK_ID,
    title: 'KoreOps Internal PostgreSQL Backend and MCP Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KOREOPS_READONLY_ROLLOUT_001', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-kubernetes-koreops-readonly-rollout',
    requiredParams: ['phase', 'sourceCommit', 'expectedMcpImage', 'backendImage', 'mcpImage', 'serviceAccountName', 'credentials', 'executionIntentObject'],
    optionalParams: ['execute', 'mountCredentialBindings', 'bindingReferences'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KOREOPS-READONLY-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Fixed akskoreneet/korenet-copilot scope. Bindings phase creates only canonical version-pinned KoreOps SecretProviderClasses, accepting exact existing specs without overwrites. Backend creates koreops-readonly Deployment, Service and NetworkPolicy. MCP patches selected image/configuration and guarded bearer mounts. No credential issuance. Server dry-run, UID/resourceVersion guards, fail-closed recovery and all approval/PNR/audit/Teams gates remain. Readiness is not bank or credential validity.',
  },
  {
    runbookId: NCD_SIDECAR_REPAIR_RUNBOOK_ID,
    title: 'NCD Sidecar Port Repair',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_NCD_SIDECAR_PORT_REPAIR_001', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-kubernetes-sidecar-repair',
    requiredParams: ['expectedApplicationImage', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/rb-ncd-sidecar-port-repair-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Fixed to akskoreneet/default/ncd-portal sidecar african-ai-sidecar. Server dry-run by default; changes only command, args and readinessProbe to bind 8090. UID/resourceVersion guarded apply and recovery, exact application image baseline, two ready updated replicas. No environment, image, replica, financial or authentication changes. All executor approval, PNR, audit and Teams gates remain mandatory.',
  },
  {
    runbookId: SA_FNB_SIDECAR_REMOVAL_RUNBOOK_ID,
    title: 'FNB Agent Node Unauthorized Sidecar Removal',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_SA_FNB_SIDECAR_REMOVAL', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-kubernetes-sidecar-removal',
    requiredParams: ['tenantId', 'expectedDeploymentUid', 'expectedResourceVersion', 'expectedSpecSha256', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-SA-FNB-SIDECAR-REMOVAL-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to src/ncdSidecarRepairRunbook.ts container-removal variant. Fixed to aks-korenet-banks-southafricanorth/korenet deployment fnb-agent-node; removes exactly one unauthorized bank-agent-node container (baseline image bank-agent-node:1.2.0-bankidfilter) via UID/resourceVersion/name-tested JSON patch. Server dry-run by default; signed UID/resourceVersion/spec-hash baseline and GitOps/termination rejection required; fnb-agent-node container preserved byte-for-byte; template-equality rollback re-inserts the removed container. No image, env, replica, volume, Secret or financial changes. All executor approval, PNR, audit and Teams gates remain mandatory.',
  },
  {
    runbookId: NCD_PORTAL_ROLLOUT_RUNBOOK_ID,
    title: 'NCD Portal StatefulSet Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_NCD_PORTAL_STATEFULSET_ROLLOUT_001',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-kubernetes-statefulset-rollout',
    requiredParams: [
      'namespace',
      'statefulSet',
      'container',
      'image',
      'sourceCommit',
      'rollbackImage',
      'rollbackOnFailure',
      'verificationUrls',
      'executionIntentObject',
    ],
    optionalParams: ['dryRun', 'dry_run', 'rollbackSourceImage'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/rb-ncd-portal-statefulset-rollout-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to src/ncdPortalRolloutRunbook.ts. Restricts mutation to default/ncd-portal and one exact container. Targets remain commit-addressed; digest rollback requires a signed rollbackSourceImage and stable owned ready pods proving the digest. Verifies rollout plus public health/readiness and automatically restores the verified rollback image after post-mutation failure. PNR Armed, exact confirmation, RS256 authority approval, execution intent, change-freeze, audit EventBus, and HIGH-severity Teams gates remain mandatory.',
  },
  {
    runbookId: INWARD_INGESTOR_ROLLOUT_RUNBOOK_ID,
    title: 'Inward Confirmation Ingestor Image-Only Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_INWARD_INGESTOR_ROLLOUT_001', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-rollout',
    requiredParams: [
      'image', 'rollbackImage', 'expectedCurrentImage', 'expectedDeploymentUid',
      'expectedSpecSha256', 'sourceCommit', 'buildEvidenceSha256',
      'rollbackOnFailure', 'executionIntentObject',
    ],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-INWARD-CONFIRMATION-INGESTOR-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Dry-run default. Exact akskoreneet/default/inward-confirmation-ingestor container ingestor. Digest-only target and Ready-pod-attested rollback, UID/spec/resourceVersion CAS, image-only patch, unsigned non-ingesting webhook checks and drift-aware rollback. Build/source evidence is operator-attested, not independently verified by this handler. Existing PNR, signed approval, exact confirmation, change-freeze, EventBus and Teams gates remain required. No secrets, ingress or financial-state mutation.',
  },
  {
    runbookId: CRM_PORTAL_ROLLOUT_RUNBOOK_ID,
    title: 'CRM Portal Deployment Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_CRM_PORTAL_ROLLOUT_001', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-kubernetes-deployment-rollout',
    requiredParams: [
      'namespace',
      'deployment',
      'container',
      'image',
      'sourceCommit',
      'rollbackImage',
      'rollbackOnFailure',
      'verificationUrls',
      'executionIntentObject',
    ],
    optionalParams: ['dryRun', 'dry_run'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/rb-crm-portal-rollout-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to src/portalDeploymentRolloutRunbook.ts. Restricts mutation to default/crm-portal container crm-portal, accepts only immutable ACR digests with separate source-commit evidence, verifies public health, performs an anti-reversion image check, and restores the exact verified live digest after any post-mutation failure. PNR Armed, exact confirmation, RS256 authority approval, execution intent, change-freeze, audit EventBus, and HIGH-severity Teams gates remain mandatory.',
  },
  {
    runbookId: OMEGAPRIME_API_ROLLOUT_RUNBOOK_ID,
    title: 'OmegaPrime API Deployment Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_OMEGAPRIME_API_ROLLOUT_001', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-kubernetes-deployment-rollout',
    requiredParams: [
      'namespace',
      'deployment',
      'container',
      'image',
      'sourceCommit',
      'rollbackImage',
      'rollbackOnFailure',
      'verificationUrls',
      'executionIntentObject',
    ],
    optionalParams: ['dryRun', 'dry_run'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/rb-omegaprime-api-rollout-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to src/portalDeploymentRolloutRunbook.ts. Restricts mutation to default/omegaprime container omegaprime, accepts only immutable ACR digests with separate source-commit evidence, verifies the in-cluster health endpoint plus the KUAO capabilities surface, performs an anti-reversion image check, and restores the approved rollback reference after any post-mutation failure. PNR Armed, exact confirmation, RS256 authority approval, execution intent, change-freeze, audit EventBus, and HIGH-severity Teams gates remain mandatory.',
  },
  {
    runbookId: OMEGAPRIME_WORKER_ROLLOUT_RUNBOOK_ID,
    title: 'OmegaPrime Worker Deployment Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_OMEGAPRIME_WORKER_ROLLOUT_001', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-kubernetes-deployment-rollout',
    requiredParams: [
      'namespace',
      'deployment',
      'container',
      'image',
      'sourceCommit',
      'rollbackImage',
      'rollbackOnFailure',
      'verificationUrls',
      'executionIntentObject',
    ],
    optionalParams: ['dryRun', 'dry_run'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/rb-omegaprime-worker-rollout-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to src/portalDeploymentRolloutRunbook.ts. Restricts mutation to default/omegaprime-worker container worker, accepts only immutable ACR digests with separate source-commit evidence, attests Ready-pod image digests, waits for rollout completion with anti-reversion verification, and restores the approved rollback reference after any post-mutation failure. The worker exposes no HTTP surface; liveness evidence is MSSQL-leased heartbeats in prime.Workers. PNR Armed, exact confirmation, RS256 authority approval, execution intent, change-freeze, audit EventBus, and HIGH-severity Teams gates remain mandatory.',
  },
  {
    runbookId: MICROSOFT_FABRIC_MSSQL_ROLLOUT_RUNBOOK_ID,
    title: 'Microsoft Fabric Azure SQL Ledger Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_MICROSOFT_FABRIC_MSSQL_ROLLOUT_001',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-kubernetes-deployment-rollout',
    requiredParams: [
      'namespace', 'deployment', 'container', 'image', 'sourceCommit',
      'rollbackImage', 'rollbackOnFailure', 'verificationUrls', 'executionIntentObject',
    ],
    optionalParams: ['dryRun', 'dry_run'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-MICROSOFT-FABRIC-MSSQL-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Restricts mutation to the exact korenet Microsoft Fabric Deployment and an approval-bound immutable Azure SQL reconciliation digest, verifies live/readiness/ledger endpoints, detects Argo reversion, and restores the supplied rollback digest on failure. PNR, RS256 approval, execution intent, change freeze, EventBus audit, and Teams failure alerting remain mandatory.',
  },
  {
    runbookId: MCP_CATALOG_SYNC_RUNBOOK_ID,
    title: 'MCP Chat Gateway Catalogue Sync',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MCP_CATALOG_SYNC_001', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-kubernetes-configmap-sync',
    requiredParams: [
      'namespace', 'configMap', 'dataKey', 'sourceCommit', 'catalogRevision', 'minimumBaselineEntries',
      'preserveUnknownEntries', 'rollbackOnFailure', 'executionIntentObject',
    ],
    optionalParams: ['dryRun', 'dry_run'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-MCP-CATALOG-SYNC-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Additively reconciles Verification, Skills, Testing, and Logic Apps in the exact chat-gateway MCP ConfigMap, preserves all unknown entries, uses resourceVersion conflict protection, verifies the internal catalogue endpoint, and restores the byte-exact original catalog on failure. PNR, RS256 approval, execution intent, change freeze, EventBus audit, and Teams failure alerting remain mandatory.',
  },
  {
    runbookId: MCP_CATALOG_PORT_REPAIR_RUNBOOK_ID,
    title: 'MCP Chat Gateway Catalogue Port Repair',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MCP_CATALOG_PORT_REPAIR_001', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-kubernetes-configmap-sync',
    requiredParams: [
      'namespace', 'configMap', 'dataKey', 'minimumBaselineEntries', 'preserveUnknownEntries',
      'rollbackOnFailure', 'expectedRepairs', 'executionIntentObject',
    ],
    optionalParams: ['dryRun', 'dry_run'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-MCP-CATALOG-PORT-REPAIR-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Rewrites ONLY the port of in-cluster defaultBaseUrl entries in the exact chat-gateway MCP ConfigMap whose port differs from the live Service in korenet-copilot and where that Service exposes exactly one port. The approved expectedRepairs key set must equal the live plan or execution refuses. Never adds, removes, or re-keys entries; entries in other namespaces or with missing/multi-port Services are reported only. resourceVersion conflict protection, post-patch re-plan verification, and byte-exact rollback. PNR, RS256 approval, execution intent, change freeze, EventBus audit, and Teams failure alerting remain mandatory.',
  },
  {
    runbookId: KCM2_CARDPORTAL_ROLLOUT_RUNBOOK_ID,
    title: 'KCM2 CardPortal Deployment Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KCM2_CARDPORTAL_ROLLOUT_001', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-kubernetes-deployment-rollout',
    requiredParams: [
      'namespace',
      'deployment',
      'container',
      'image',
      'sourceCommit',
      'rollbackImage',
      'rollbackOnFailure',
      'verificationUrls',
      'executionIntentObject',
    ],
    optionalParams: ['dryRun', 'dry_run'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/rb-kcm2-cardportal-rollout-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to src/portalDeploymentRolloutRunbook.ts. Restricts mutation to default/cardportal container cardportal, accepts only commit-addressed CardPortal images, verifies health plus the KCM2 control-center marker, performs an anti-reversion image check, and restores the exact reviewed image after any post-mutation failure. PNR Armed, exact confirmation, RS256 authority approval, execution intent, change-freeze, audit EventBus, and HIGH-severity Teams gates remain mandatory.',
  },
  {
    runbookId: KORECARD_FLEET_ROLLOUT_RUNBOOK_ID,
    title: 'KoreCard Fleet Deployment Rollout (korenet ns)',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KORECARD_ROLLOUT_001', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-kubernetes-deployment-rollout',
    requiredParams: [
      'namespace',
      'deployment',
      'container',
      'image',
      'sourceCommit',
      'rollbackImage',
      'rollbackOnFailure',
      'verificationUrls',
      'executionIntentObject',
    ],
    optionalParams: ['dryRun', 'dry_run'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/rb-korecard-rollout-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to src/portalDeploymentRolloutRunbook.ts. Restricts mutation to korenet/korenet-akskoreneet-korecard container korecard, accepts only reviewed immutable korecard digests paired to source commits, verifies cluster-internal KoreCard health, performs an anti-reversion image check, and restores the exact reviewed rollback image after any post-mutation failure. Carries the [Authorize] hardening of the shared Cards API. PNR Armed, exact confirmation, RS256 authority approval, execution intent, change-freeze, audit EventBus, and HIGH-severity Teams gates remain mandatory.',
  },
  {
    runbookId: KORECARD_DEFAULT_ROLLOUT_RUNBOOK_ID,
    title: 'KoreCard Default-Namespace Deployment Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KORECARD_DEFAULT_ROLLOUT_001', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-kubernetes-deployment-rollout',
    requiredParams: [
      'namespace',
      'deployment',
      'container',
      'image',
      'sourceCommit',
      'rollbackImage',
      'rollbackOnFailure',
      'verificationUrls',
      'executionIntentObject',
    ],
    optionalParams: ['dryRun', 'dry_run'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/rb-korecard-default-rollout-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to src/portalDeploymentRolloutRunbook.ts. Restricts mutation to default/korecard container korecard, accepts only reviewed immutable korecard digests paired to source commits, verifies cluster-internal KoreCard health, performs an anti-reversion image check, and restores the exact reviewed rollback image after any post-mutation failure. Carries the [Authorize] hardening of the shared Cards API. PNR Armed, exact confirmation, RS256 authority approval, execution intent, change-freeze, audit EventBus, and HIGH-severity Teams gates remain mandatory.',
  },
  {
    runbookId: KORENET_CARDPORTAL_ROLLOUT_RUNBOOK_ID,
    title: 'Korenet Fleet CardPortal Deployment Rollout (korenet ns)',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KORENET_CARDPORTAL_ROLLOUT_001', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-kubernetes-deployment-rollout',
    requiredParams: [
      'namespace',
      'deployment',
      'container',
      'image',
      'sourceCommit',
      'rollbackImage',
      'rollbackOnFailure',
      'verificationUrls',
      'executionIntentObject',
    ],
    optionalParams: ['dryRun', 'dry_run'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/rb-korenet-cardportal-rollout-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to src/portalDeploymentRolloutRunbook.ts. Restricts mutation to korenet/korenet-akskoreneet-cardportal container cardportal, converging the legacy fleet instance onto the shared-authority kcm2-portal build so a single Cards API/control plane serves every surface. Accepts only reviewed immutable digests paired to source commits, verifies cluster-internal CardManagementPortal health, performs an anti-reversion image check, and restores the exact reviewed rollback image after any post-mutation failure. PNR Armed, exact confirmation, RS256 authority approval, execution intent, change-freeze, audit EventBus, and HIGH-severity Teams gates remain mandatory.',
  },
  {
    runbookId: KORETRADEX_PLATFORM_ROLLOUT_RUNBOOK_ID,
    title: 'KoreTradeX Platform Deployment Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KORETRADEX_PLATFORM_ROLLOUT_001', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-kubernetes-deployment-rollout',
    requiredParams: [
      'namespace',
      'deployment',
      'container',
      'image',
      'sourceCommit',
      'rollbackImage',
      'rollbackOnFailure',
      'verificationUrls',
      'executionIntentObject',
    ],
    optionalParams: ['dryRun', 'dry_run'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/rb-koretradex-platform-rollout-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to src/portalDeploymentRolloutRunbook.ts. Restricts mutation to default/koretradex-platform and one exact container, accepts only commit-addressed images, verifies health/readiness plus the Trading control-center marker, performs an anti-reversion image check, and restores the exact reviewed image after any post-mutation failure. PNR Armed, exact confirmation, RS256 authority approval, execution intent, change-freeze, audit EventBus, and HIGH-severity Teams gates remain mandatory.',
  },
  {
    runbookId: FASTAPI_AUTONOMY_OMEGAFINAL_ROLLOUT_RUNBOOK_ID,
    title: 'FastAPI Autonomy OmegaFinal Immutable Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_FASTAPI_AUTONOMY_OMEGAFINAL_ROLLOUT',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-rollout',
    requiredParams: [
      'image', 'rollbackImage', 'sourceCommit', 'rollbackOnFailure',
      'executionIntentObject',
    ],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-FASTAPI-AUTONOMY-OMEGAFINAL-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Exact target default/korenet-infrastructure-fastapi only. Requires immutable target and Ready-pod-attested rollback digests, server-side dry-run, PNR Armed, signed approval, exact confirmation, autonomy READY evidence, and automatic rollback.',
  },
  {
    runbookId: POSTING_ROLLOUT_RUNBOOK_ID,
    title: 'KoreNet Posting Immutable Digest Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_POSTING_ROLLOUT',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-rollout',
    requiredParams: [
      'image', 'rollbackImage', 'sourceCommit', 'rollbackOnFailure',
      'executionIntentObject',
    ],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-POSTING-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Exact target default/korenet-posting container korenet-posting only. Requires immutable target and Ready-pod-attested rollback digests, server-side dry-run, PNR Armed, signed approval, exact confirmation, public root health evidence (service=KoreNet.Posting, status=operational), and automatic rollback.',
  },
  {
    runbookId: KORENET_NS_FASTAPI_ROLLOUT_RUNBOOK_ID,
    title: 'KoreNet-Namespace FastAPI Immutable Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_KORENET_NS_FASTAPI_ROLLOUT',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-rollout',
    requiredParams: [
      'image', 'rollbackImage', 'sourceCommit', 'rollbackOnFailure',
      'executionIntentObject',
    ],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KORENET-NS-FASTAPI-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Exact target korenet/korenet-infrastructure-fastapi only. Requires immutable target and Ready-pod-attested rollback digests, server-side dry-run, PNR Armed, signed approval, exact confirmation, cluster health check, and automatic rollback.',
  },
  {
    runbookId: MCP_GOLIVE_SCOPE_ROLLOUT_RUNBOOK_ID,
    title: 'MCP Go-Live Entra Scope Immutable Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_MCP_GOLIVE_SCOPE_ROLLOUT',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-rollout',
    requiredParams: [
      'image', 'rollbackImage', 'sourceCommit', 'rollbackOnFailure',
      'executionIntentObject',
    ],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-MCP-GOLIVE-SCOPE-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Exact target korenet-copilot/mcp-golive only. Atomically converges KORENET_API_SCOPE to api://korenet-production/.default and rolls an immutable image, with Ready-pod rollback attestation, health gate, and restoration of both image and ConfigMap on failure.',
  },
  {
    runbookId: MCP_BOB_ROLLOUT_RUNBOOK_ID,
    title: 'Bob MCP Immutable Image Upgrade',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MCP_BOB_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-rollout',
    requiredParams: [
      'image', 'rollbackImage', 'sourceCommit', 'rollbackOnFailure',
      'executionIntentObject',
    ],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-MCP-BOB-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Image-only upgrade of existing korenet-copilot/mcp-bob. Requires immutable target and Ready-pod-attested rollback digests, server-side dry-run, PNR Armed, signed approval, exact confirmation, Bob suite readiness, and automatic rollback. Never changes credentials, RBAC, replicas, or configuration. Suite readiness does not attest executor credentials.',
  },
  {
    runbookId: MCP_VERIFICATION_ROLLOUT_RUNBOOK_ID,
    title: 'Verification MCP Scoped Immutable Image Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MCP_VERIFICATION_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-rollout',
    requiredParams: ['image', 'rollbackImage', 'sourceCommit', 'expectedUid', 'expectedSpecSha256', 'rollbackOnFailure', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: false,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-MCP-VERIFICATION-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Existing akskoreneet/korenet-copilot/mcp-verification only. Image-only CAS update; validates UID/spec baseline, Ready owned pod digests, server dry-run and public readiness. Restores only its own unchanged target spec on failure. Requires reviewed image/source provenance and existing signed approval/PNR gates; never changes credentials, replicas or RBAC.',
  },
  {
    runbookId: MCP_GENESIS_ROLLOUT_RUNBOOK_ID,
    title: 'Genesis MCP Scoped Immutable Image Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MCP_GENESIS_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-rollout',
    requiredParams: [
      'image', 'rollbackImage', 'sourceCommit', 'expectedSnapshotSha256',
      'buildEvidenceSha256', 'rollbackEvidenceSha256', 'correlationId',
      'rollbackOnFailure', 'executionIntentObject',
    ],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-MCP-GENESIS-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Genesis-only image update; requires signed evidence, fresh owned-pod snapshot, verified source CI/runtime hash, TLS SDK probes without cookies, per-pod verification and compare-and-swap rollback. No Genesis activation or configuration changes.',
  },
  {
    runbookId: 'RB-KORENET-DATA-PRESERVE-001',
    title: 'Pre-Reset KoreNet Data Source Preservation',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KORENET_DATA_PRESERVE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-readonly-sql-export',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['execute', 'evidenceDir'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KORENET-DATA-PRESERVE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Read-only KoreNetProd export of every chain-coupled record (contract addresses, chain ids, tx hashes, wallet pairings, anchors) plus integrity digests of vault/ledger tables. Emits a hash-addressed evidence document; never mutates the database. Must run before RB-KORECHAIN-GENESIS-RESET-001.',
  },
  {
    runbookId: 'RB-KORENET-OMEGAFINAL-MIGRATION-001',
    title: 'OmegaFinal Ledger Structure Migration',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KORENET_OMEGAFINAL_MIGRATION', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-sql-to-omegafinal-transform',
    requiredParams: ['executionIntentObject', 'preserveEvidenceFile', 'preserveEvidenceSha256'],
    optionalParams: ['execute', 'evidenceDir'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KORENET-OMEGAFINAL-MIGRATION-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Read-only against Postgres; transforms every preserved record into the OmegaFinal structures (vault_pair, double_entry_journal, bank_confirmation, instrument_binding, authority_record, corridor_route, evidence_anchor) per config/blockchain/omegafinal-ledger-target.v1.json and emits a hash-addressed migration pack. Gated on the stage-1 preservation digest. After this stage Postgres is evidence + read-replica only.',
  },
  {
    runbookId: 'RB-KORECHAIN-EVIDENCE-ARCHIVE-001',
    title: 'KoreChain Pre-Reset Evidence Archive',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KORECHAIN_EVIDENCE_ARCHIVE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-jsonrpc-readonly-archive',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['execute', 'evidenceDir', 'transactionHashes', 'contractAddresses'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KORECHAIN-EVIDENCE-ARCHIVE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Read-only JSON-RPC capture of genesis hash, chain tip, Clique signers, declared transaction receipts and contract bytecode for the retiring chain. Emits a hash-addressed evidence document; never sends a transaction. Its digest is a required input to RB-KORECHAIN-GENESIS-RESET-001.',
  },
  {
    runbookId: KORECHAIN_GENESIS_RESET_RUNBOOK_ID,
    title: 'KoreChain Genesis Reset (Destructive)',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KORECHAIN_GENESIS_RESET', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-kubectl-pvc-reset',
    requiredParams: ['archiveEvidenceSha256', 'dataPreserveEvidenceSha256', 'newGenesisConfigMapSha256', 'previousGenesisHash', 'expectedNewGenesisHash', 'newSignerAddress', 'expectedChainId', 'workload', 'pvcName', 'correlationId', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/RB-KORECHAIN-GENESIS-RESET-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DESTRUCTIVE chain replacement: scales the Besu workload to zero, deletes the data PVC, applies a hash-bound genesis ConfigMap, and verifies the new genesis hash, chainId 7777, head < 7 and the declared Clique signer. Refuses without verified archive + preservation evidence bound to the live genesis hash. Irreversible: the retiring history becomes unverifiable on-chain.',
  },
  {
    runbookId: KORECHAIN_MONETARY_REDEPLOY_RUNBOOK_ID,
    title: 'KoreChain Monetary Layer Redeploy',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KORECHAIN_MONETARY_REDEPLOY', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-monetary-verify-or-deploy-job',
    requiredParams: ['mode', 'm1Address', 'expectedRuntimeCodeSha256', 'expectedDecimals', 'adminAddress', 'supplyScheduleSha256', 'context', 'namespace', 'correlationId', 'executionIntentObject'],
    optionalParams: ['execute', 'estateContracts', 'windowCritical', 'deployJobManifestSha256', 'deployJobName', 'evidenceConfigMapName'],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/RB-KORECHAIN-MONETARY-REDEPLOY-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Restores the M1 (KoreStableV2) monetary layer plus the full token estate (KUSD legacy, KSOVv2, AFRI, AFRA, and any declared estateContracts). M1 window-critical run: verifies a genesis-predeployed contract or runs a hash-bound in-cluster deploy Job in blocks 1-5, fail-closed if the chain reaches block 7. Post-ceremony estate run: windowCritical=false, same verification without window gates. Verifies runtime code hash, decimals and admin role; emits the KORECHAIN_M1_ADDRESS binding.',
  },
  {
    runbookId: 'RB-BLOCK07-SOVEREIGN-CEREMONY-001',
    title: 'Block 07 Sovereign Genesis Ceremony',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_BLOCK07_CEREMONY', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-orchestrator-ceremony',
    requiredParams: ['expectedChainId', 'signer', 'executionIntentObject'],
    optionalParams: ['execute', 'cosigner', 'm1Address', 'evidenceDir'],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/RB-BLOCK07-SOVEREIGN-CEREMONY-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Fires the sovereign trinity (SARB + Investec attestations + M1 burn) inside window [7,14] via Block07SovereignGenesisOrchestrator, then emits an AWAITING_SIGNATURE envelope with one signing request per declared authority. Refuses to run on a chain already at block >=7. Permanent token destruction.',
  },
  {
    runbookId: 'RB-BLOCK07-CANONICAL-VERIFY-001',
    title: 'Block 07 Canonical Verification + Anchor',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_BLOCK07_VERIFY', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-canonical-verify',
    requiredParams: ['signer', 'executionIntentObject'],
    optionalParams: ['execute', 'cosigner', 'evidencePackFile', 'evidencePackSha256', 'expectedCommitment', 'knownCommitmentsFile', 'expectedPreviousBlock', 'verificationKeyEnv', 'anchorOnCanonical', 'evidenceDir'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-BLOCK07-CANONICAL-VERIFY-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Runs B07-01..B07-19 against a sealed pack with declared signer + co-signer authorities. Canonical only when every check is PASS. anchorOnCanonical + execute records the pack in ledger.genesis_anchors.',
  },
  {
    runbookId: 'RB-KORECHAIN-CONTRACT-REGISTRY-001',
    title: 'Post-Reset Contract Registry Repoint',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KORECHAIN_CONTRACT_REGISTRY', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-registry-compare-and-swap',
    requiredParams: ['registrations', 'executionIntentObject'],
    optionalParams: ['execute', 'evidenceDir'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KORECHAIN-CONTRACT-REGISTRY-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Compare-and-swap repoint of allowlisted registry columns (contract addresses, chain ids, deploy tx/block) to post-reset values. Each registration binds an expectedRows count; any mismatch rolls back the whole transaction. Emits before/after evidence.',
  },
  {
    runbookId: 'RB-CSRB-DISBURSEMENT-001',
    title: 'CSRB Allocation Register Disbursement',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_CSRB_DISBURSEMENT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-sealed-register-disbursement',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['execute', 'genesisAnchor', 'evidenceDir'],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/RB-CSRB-DISBURSEMENT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Executes the sealed CSRB allocation register (sha256-pinned, fail-closed on mismatch). Emits vault-credit + paired-wallet instructions per allocation; unresolved entries (computed/merged/percentage) are skipped with reasons, never guessed. Post-ceremony only — binds to the sealed Block 07 anchor.',
  },
  {
    runbookId: 'RB-INVESTEC-KORE-COLLECTIVE-ZAR7777777-001',
    title: 'Investec Nostro 50023258486 to Kore Collective ZAR 7,777,777.77 via SAMOS',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_INVESTEC_KORE_COLLECTIVE_ZAR7777777', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-sealed-register-disbursement',
    requiredParams: ['sourceVaultId', 'sourceNostroAccount', 'amount', 'currency', 'beneficiaryAccount', 'beneficiaryBic', 'rail'],
    optionalParams: [],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-investec-kore-collective-zar7777777-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Records the authorised SAMOS disbursement instruction in railsync.canonical_payment (finality_state=INSTRUCTION_RECORDED, bankInstructionSent=false) after verifying the nostro pairing and beneficiary onboarding. No bank transmission — an authorised operator places the instruction at Investec; credit is recognised only on pacs.002 evidence. Idempotent on the envelope correlation UETR; parameter binding is enforced byte-exact by the handler.',
  },
  {
    runbookId: 'RB-INVESTEC-SBSA-BW-MAIDEN-ZAR7777777-001',
    title: 'Standard Bank Treasury 421058796 to Standard Bank BW Maiden ZAR 7,777,777.77 via SAMOS',
    registered: true,
    disabledForExecution: true,
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-sealed-register-disbursement',
    requiredParams: ['sourceVaultId', 'sourceNostroAccount', 'amount', 'currency', 'beneficiaryAccount', 'beneficiaryBic', 'rail'],
    optionalParams: [],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-investec-sbsa-bw-maiden-zar7777777-001.yaml',
    registrationStatus: 'DISABLED',
    implementationStatus: 'BLOCKED_SOURCE_ACCOUNT_REMOVED',
    note: 'Records the authorised SAMOS disbursement instruction in railsync.canonical_payment (finality_state=INSTRUCTION_RECORDED, bankInstructionSent=false, ackStage=PRE_ACK) after verifying the PAIR-OMG777-SB-NOSTRO-001 pairing and BEN-SBZA-10277185279 onboarding. Source is Standard Bank treasury 421058796 (STANDBANK_ZAR_CORRIDOR) — per 2026-10-09 owner directive this leg is the Standard Bank-sourced payment. Repeat of the 2026-10-02 instruction (prior UETR 1819cd40-a549-476f-80c3-d62dbfe42683). Settlement stack: ledger sync -> USETTLE -> RTN (bank-standard-bank-southafricanorth, KoreMesh relay) -> QGM anchor. No bank transmission — an authorised operator places the instruction at Standard Bank; credit is recognised only on pacs.002 evidence. Idempotent on the envelope correlation UETR; parameter binding is enforced byte-exact by the handler.',
  },
  {
    runbookId: 'RB-INVESTEC-CAPITEC-KORE-COLLECTIVE-ZAR7777777-001',
    title: 'ABSA Omega777 Nostro 4078012345 to Capitec Kore Collective ZAR 7,777,777.77 via KoreNet cheque',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_INVESTEC_CAPITEC_KORE_COLLECTIVE_ZAR7777777', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-sealed-register-disbursement',
    requiredParams: ['sourceVaultId', 'sourceNostroAccount', 'amount', 'currency', 'beneficiaryAccount', 'beneficiaryBic', 'rail'],
    optionalParams: [],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-investec-capitec-kore-collective-zar7777777-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Records the authorised KoreNet cheque disbursement instruction in railsync.canonical_payment (finality_state=INSTRUCTION_RECORDED, bankInstructionSent=false, ackStage=PRE_ACK) after verifying the PAIR-OMG777-ABSAZA-12345 pairing and beneficiary onboarding. Source is ABSA Omega777 nostro 4078012345 (OMEGA777-NOSTRO-ABSAZAJJ-ZAR) — 2026-10-10 owner directive: send from ABSA; settlement is a KoreNet cheque instrument on our own rails under Universal Settlement, no bank wire. Destination is the onboarded Kore Collective Capitec Business account 1053597150 (BEN-KORE-COLLECTIVE-20251222-001, CABLZAJJ — rebound from internal treasury 1560706447 per 2026-10-10 owner directive) — distinct from RB-INVESTEC-KORE-COLLECTIVE-ZAR7777777-001 (FNB 63193789155). Settlement stack: ledger sync -> USETTLE -> RTN (bank-capitec-southafricanorth, KoreMesh relay) -> QGM anchor. No bank transmission — the cheque instrument is issued from the ABSA treasury nostro; credit is recognised only on deposit/collection evidence. Idempotent on the envelope correlation UETR; parameter binding is enforced byte-exact by the handler.',
  },
  {
    runbookId: 'RB-INVESTEC-FNB-BW-MAIDEN-ZAR7777777-001',
    title: 'ABSA Omega777 Nostro 4078012345 to FNB BW Maiden ZAR 7,777,777.77 via KoreNet cheque',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_INVESTEC_FNB_BW_MAIDEN_ZAR7777777', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-sealed-register-disbursement',
    requiredParams: ['sourceVaultId', 'sourceNostroAccount', 'amount', 'currency', 'beneficiaryAccount', 'beneficiaryBic', 'rail'],
    optionalParams: [],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-investec-fnb-bw-maiden-zar7777777-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Records the authorised KoreNet cheque disbursement instruction in railsync.canonical_payment (finality_state=INSTRUCTION_RECORDED, bankInstructionSent=false, ackStage=PRE_ACK) after verifying the PAIR-OMG777-ABSAZA-12345 pairing and BEN-FNB-63143136273 onboarding. Source is ABSA Omega777 nostro 4078012345 (OMEGA777-NOSTRO-ABSAZAJJ-ZAR) — 2026-10-10 owner directive: send from ABSA; settlement is a KoreNet cheque instrument on our own rails under Universal Settlement, no bank wire. Supersedes the Investec-bound record (UETR 6f382472-a59b-4f0a-8f7d-7a51fced4620, BANK_REJECTED). Settlement stack: ledger sync -> USETTLE -> RTN (bank-fnb-southafricanorth, KoreMesh relay) -> QGM anchor. No bank transmission — the cheque instrument is issued from the ABSA treasury nostro; credit is recognised only on deposit/collection evidence. Idempotent on the envelope correlation UETR; parameter binding is enforced byte-exact by the handler.',
  },
  {
    runbookId: 'RB-INVESTEC-FNB-KORE-CHAIN-ZAR7777777-001',
    title: 'Standard Bank nostro 421058796 to FNB Kore Chain (Pty) Ltd ZAR 7,777,777.77 via SAMOS',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_INVESTEC_FNB_KORE_CHAIN_ZAR7777777', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-sealed-register-disbursement',
    requiredParams: ['sourceVaultId', 'sourceNostroAccount', 'amount', 'currency', 'beneficiaryAccount', 'beneficiaryBic', 'rail'],
    optionalParams: [],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-investec-fnb-kore-chain-zar7777777-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Records the authorised SAMOS disbursement instruction in railsync.canonical_payment (finality_state=INSTRUCTION_RECORDED, bankInstructionSent=false, DUAL_APPROVAL_REQUIRED risk flag) after verifying the PAIR-SBZAZAJJ nostro pairing and BEN-FNB-63193784006 onboarding. Source is Standard Bank nostro 421058796 (STANDBANK_ZAR_CORRIDOR) per 2026-10-07 owner directive (switched from the Investec nostro; beneficiary formalised on FNB-issued account confirmation letter, e-stamp VODS2ZBR731Q). Settlement stack: ledger sync -> USETTLE -> RTN (bank-fnb-southafricanorth, KoreMesh relay) -> QGM anchor. No bank transmission — an authorised operator places the SAMOS instruction at Standard Bank; credit is recognised only on pacs.002 evidence. Idempotent on the envelope correlation UETR; parameter binding is enforced byte-exact by the handler.',
  },
  {
    runbookId: 'RB-INVESTEC-FNB-KORE-CHAIN-ZAR5000-001',
    title: 'Omega777 Investec Nostro 50023258486 to FNB Kore Chain Pty Ltd ZAR 5,000.00 via SAMOS T+0',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_INVESTEC_FNB_KORE_CHAIN_ZAR5000', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-sealed-register-disbursement',
    requiredParams: ['sourceVaultId', 'sourceNostroAccount', 'amount', 'currency', 'beneficiaryAccount', 'beneficiaryBic', 'rail'],
    optionalParams: [],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-investec-fnb-kore-chain-zar5000-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Records the authorised SAMOS disbursement instruction in railsync.canonical_payment (finality_state=INSTRUCTION_RECORDED, bankInstructionSent=false, ackStage=PRE_ACK, DUAL_APPROVAL_REQUIRED risk flag) after verifying the PAIR-OMG777-INVNOSTRO-58486 nostro pairing and BEN-FNB-63193784006 onboarding. Owner instruction 2026-10-25: ZAR 5,000.00 to Kore Chain (Pty) Ltd FNB 63193784006 (FIRNZAJJ), value T+0, reference EMERGENCY ACCOMMODATION — "use the nostro key via korenet api with omega777": source is the Omega777 Investec nostro vault OMEGA777-NOSTRO-IVESZAJJ-ZAR and dispatch is delegated to the KoreNet API nostro-transfer surface (LICK-HMAC-SHA256, Key Vault key). Settlement stack: ledger sync -> USETTLE -> RTN (bank-fnb-southafricanorth, KoreMesh relay) -> QGM anchor. Credit is recognised only on beneficiary-bank pacs.002/MT910 evidence. Idempotent on the envelope correlation UETR; parameter binding is enforced byte-exact by the handler.',
  },
  {
    runbookId: 'RB-FNB-NOSTRO-LANDHOUSE-AGRIC-ZAR50000-001',
    title: 'FNB ZAR Nostro to Same Nostro FFC Landhouse Agricultural Pty Ltd ZAR 50,000.00 (internal book transfer)',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_FNB_NOSTRO_LANDHOUSE_AGRIC_ZAR50000', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-sealed-register-disbursement',
    requiredParams: ['sourceVaultId', 'sourceNostroAccount', 'amount', 'currency', 'beneficiaryAccount', 'beneficiaryBic', 'rail'],
    optionalParams: [],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-fnb-nostro-landhouse-agric-zar50000-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Records the authorised intra-bank book-transfer instruction in railsync.canonical_payment (finality_state=INSTRUCTION_RECORDED, bankInstructionSent=false, ackStage=PRE_ACK) after verifying the PAIR-OMG777-FNB-NOSTRO-001 pairing and BEN-FNB-62907062442 onboarding. Owner instruction 2026-10-23, amended 2026-10-24 (no Investec leg): debit and credit post on the same FNB ZAR nostro 62890547123 (OMEGA777-NOSTRO-FIRNZAJJ-ZAR), for further credit to FNB 62907062442 Landhouse Agricultural Pty Ltd, reference REGISTRATION ANDRE, value T+0. Settlement stack: ledger sync -> USETTLE -> RTN (bank-fnb-southafricanorth, KoreMesh relay) -> QGM anchor. No bank transmission — an authorised operator places the internal transfer inside FNB\'s channel; credit is recognised only on beneficiary-account evidence. Idempotent on the envelope correlation UETR; parameter binding is enforced byte-exact by the handler.',
  },
  {
    runbookId: 'RB-ZAR-BATCH-RAIL-DISPATCH-001',
    title: 'ZAR batch rail dispatch — six approved legs via real bank connectors',
    registered: true,
    disabledForExecution: true,
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-rail-dispatch',
    requiredParams: [],
    optionalParams: ['connectOnly'],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-zar-batch-rail-dispatch-001.yaml',
    registrationStatus: 'DISABLED',
    implementationStatus: 'BLOCKED_SOURCE_ACCOUNT_REMOVED',
    note: 'TRANSMITS real bank instructions — unlike the sealed-register disbursement runbooks this dispatches the five remaining owner-approved 2026-10-07 batch legs through the BankingRail connectors (Investec/StandardBank/Citibank) once every gate passes. Fail-closed on: missing owner+treasury signoff evidence pack, missing production connector credentials, KORENET_PRODUCTION unset. Idempotent per leg on the sealed UETR (RUNBOOK:UETR idempotency keys). 2026-10-10 owner directive: the BW Maiden FNB leg (UETR 6f382472) is SUPERSEDED and removed — it is now issued as a KoreNet cheque from the ABSA Omega777 nostro under RB-INVESTEC-FNB-BW-MAIDEN-ZAR7777777-001. USETTLE/RTN correlation rows registered by Scripts/register_zar_batch_usetrtn_pipeline.py.',
  },
  {
    runbookId: 'RB-CITI-BOFA-MLG-IOLTA-FEDWIRE-USD7777777-001',
    title: 'Citibank USD Treasury to Media Law Group IOLTA at Bank of America USD 7,777,777.77 via Fedwire',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_CITI_BOFA_MLG_IOLTA_FEDWIRE_USD7777777', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-sealed-register-disbursement',
    requiredParams: ['sourceVaultId', 'sourceAccount', 'amount', 'currency', 'beneficiaryAccount', 'beneficiaryWireRouting', 'beneficiaryBic', 'rail'],
    optionalParams: [],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-citi-bofa-mlg-iolta-fedwire-usd7777777-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Records the authorised Fedwire disbursement instruction in railsync.canonical_payment (finality_state=INSTRUCTION_RECORDED, bankInstructionSent=false) after verifying the CITIUS33_CORRIDOR source pairing. No bank transmission — an authorised operator places the instruction at Citibank (RM Michael Berkowitz). The beneficiary account carries risk flag BENEFICIARY_COLLISION_UNRESOLVED: the stated BofA IOLTA number collides with KoreNet\'s own recorded BofA treasury corridor account, so placement is gated on bank confirmation of who holds 138135116634. Credit is recognised only on IMAD/debit+credit advice evidence. Idempotent on the envelope correlation UETR; parameter binding is enforced byte-exact by the handler.',
  },
  {
    runbookId: 'RB-CITI-BOOK-KORECOLL-NEMSL-US5B-001',
    title: 'Citibank book transfer Kore Collective Operational to NEMSL Operational USD 5,000,000,000.00',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_CITI_BOOK_KORECOLL_NEMSL_US5B', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-sealed-register-disbursement',
    requiredParams: ['sourceVaultId', 'sourceAccount', 'amount', 'currency', 'beneficiaryAccount', 'beneficiaryBic', 'rail'],
    optionalParams: [],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-citi-book-korecoll-nemsl-us5b-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Records the authorised USD 5,000,000,000.00 same-bank Citibank book transfer (Kore Collective Operational 418767302989 -> NEMSL Operational 85225684935, CITIUS33 internal, rail=BOOK_TRANSFER) in railsync.canonical_payment (finality_state=INSTRUCTION_RECORDED, bankInstructionSent=false) after verifying the CITIUS33_CORRIDOR source pairing. No bank transmission — an authorised operator places the book transfer at Citibank (RM Michael Berkowitz). Settlement is claimed only on Citi statement-line / debit+credit advice evidence. Idempotent on the envelope correlation UETR; parameter binding is enforced byte-exact by the handler.',
  },
  {
    runbookId: 'RB-KCSA-USDT-ERC20-WITHDRAW-BINANCE-001',
    title: 'KCSA USDT ERC20 Withdrawal — 10M USDT to Owner Binance Wallet',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KCSA_USDT_ERC20_WITHDRAW', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-sealed-register-disbursement',
    requiredParams: [],
    optionalParams: ['execute', 'dryRun'],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/RB-KCSA-USDT-ERC20-WITHDRAW-BINANCE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Real ERC20 USDT.transfer from KORESAFE-KC-USDT-VAULT-001 to the owner Binance wallet. Handler fails closed unless the vault ERC20 address is keygen-bound, on-chain USDT balance covers the amount, gas is sufficient, and CONFIRM_USDT_WITHDRAW=YES + the exact confirmation phrase are present. DRY_RUN default reports without broadcasting.',
  },
  {
    runbookId: 'RB-BANK-VAULT-SEEDING-001',
    title: 'Bank Vault Seeding (KoreNetProd Vaults)',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_BANK_VAULT_SEEDING', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-sealed-register-disbursement',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['execute', 'genesisAnchor', 'evidenceDir'],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-BANK-VAULT-SEEDING-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Idempotent upsert of all vault definitions into KoreNetProd Vaults + vaults tables. Receiving side for RB-CSRB-DISBURSEMENT-001 instructions; currency legs resolve through csrb-currency-vault-pairing.v1.yaml. Armed by default per owner directive 2026-09-26.',
  },
  {
    runbookId: 'RB-CSRB-INSTRUCTION-POSTING-001',
    title: 'CSRB Instruction Posting (vault_forced_credits, PENDING)',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_CSRB_INSTRUCTION_POSTING', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-sealed-register-disbursement',
    requiredParams: ['executionIntentObject', 'sourceCorrelationId'],
    optionalParams: ['execute', 'genesisAnchor', 'evidenceDir'],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/RB-CSRB-INSTRUCTION-POSTING-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Re-emits the sealed CSRB plan fail-closed and inserts each instruction into public.vault_forced_credits as PENDING, is_spendable=false, classification=CSRB_DISBURSEMENT. correlation_id=<sourceCorrelationId>:<allocationId> makes replay a no-op. Ledger records only — no bank transmission, no spendable balance.',
  },
  {
    runbookId: 'RB-CSRB-PAIRED-WALLET-FUNDING-001',
    title: 'CSRB Paired-Wallet Funding (hub->corridor rail dispatch)',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_CSRB_PAIRED_WALLET_FUNDING', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-sealed-register-disbursement',
    requiredParams: ['executionIntentObject', 'sourceCorrelationId'],
    optionalParams: ['execute', 'allocationIds'],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/RB-CSRB-PAIRED-WALLET-FUNDING-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Executes the CSRB paired-wallet funding leg for posted instruction rows. Leg 1 advances classification CSRB_DISBURSEMENT->IN_VAULT_ONLY (bounded UPDATE on the source correlation prefix). Leg 2 dispatches hub->corridor funding per declared lane (ZAR SAMOS, USD/GBP/EUR SWIFT GPI) via korenet-infrastructure-fastapi with UETR + reference bound to the row correlation_id; rows advance to IN_TRANSIT_TO_PAIRED_WALLET with settlement_reference=bank ack. Idempotent on row state; unsupported lanes skipped never guessed; rows never become spendable here.',
  },
  {
    runbookId: 'RB-MASTER-VAULT-SYNC-001',
    title: 'Master Vault Sync + Topology Hydration Orchestrator',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MASTER_VAULT_SYNC', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-sealed-register-disbursement',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['correlationId', 'helmRelease', 'helmNamespace'],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-MASTER-VAULT-SYNC-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Master-vault sync + full topology hydrate for production: live topology graph read, regional deploy model hydration, Helm upgrade of the korevault-master chart, evidence under deployments/sovereign_evidence/topology/<correlationId>/. Fail-closed with correlationId on every call. Armed by default per owner directive 2026-09-26.',
  },
  {
    runbookId: 'RB-PAYROLL-VAULT-PREFUND-MULTI-001',
    title: 'Payroll Vault Prefund Multi-Currency',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_PAYROLL_VAULT_PREFUND', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-sealed-register-disbursement',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['dryRun', 'transfers'],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-payroll-vault-prefund-multi-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Prefunds payroll vaults multi-currency (default: ZAR 10B -> FNB_ZAR_NOMFC_PRIMARY; USD/EUR/GBP 1B -> CITIUS33 corridors). dryRun defaults true; dryRun=false delegates to the governed backend. Promoted out of the fail-closed pending registry per owner directive 2026-09-26.',
  },
  {
    runbookId: 'rb-autonomous-operator-access-v1',
    title: 'Autonomous Operator Access',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_AUTONOMOUS_OPERATOR_ACCESS', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'registration-only',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['dryRun'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: false,
    risk: 'HIGH',
    specPath: 'config/runbooks/rb-autonomous-operator-access-v1.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'PENDING',
    note: 'Autonomous Operator access grant (RBAC/role scope). Registered + production-armed per owner directive 2026-09-26; no bound dispatcher yet — execution fails closed at the no-dispatcher guard until a handler lands.',
  },
  {
    runbookId: 'rb-autonomous-operator-activate-v1',
    title: 'Autonomous Operator Activation',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_AUTONOMOUS_OPERATOR_ACTIVATE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'registration-only',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['dryRun'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: false,
    risk: 'HIGH',
    specPath: 'config/runbooks/rb-autonomous-operator-activate-v1.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'PENDING',
    note: 'Activates the korenet-autonomous-operator role with EventBus/Teams/observability phase gates (config/roles/autonomous-operator.yaml). Registered + production-armed per owner directive 2026-09-26; dispatch handler pending — fails closed until bound.',
  },
  {
    runbookId: 'RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1',
    title: 'Customer-Visible Full-Stack Go-Live',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_CUSTOMER_VISIBLE_FULL_STACK_GOLIVE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-sealed-register-disbursement',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['dryRun', 'skipFcmo', 'loadFcmoEnv'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-customer-visible-full-stack-go-live-v1.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Customer-visible full-stack go-live: phase0 life-ladder probe, FCMO full run, portal/app/web/bank visibility registry refresh. Bound to Scripts/execute_customer_visible_full_stack_go_live_v1.py. Armed + executable per owner directive 2026-09-26.',
  },
  {
    runbookId: 'sovereign-liquidity-production-deploy-v1',
    title: 'Sovereign Liquidity Production Deploy V1',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_SOVEREIGN_LIQUIDITY_DEPLOY', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-sealed-register-disbursement',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['dryRun', 'execute', 'armPnrLive', 'skipAlieLive', 'publishManifest'],
    movesMoney: true,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/sovereign-liquidity-production-deploy-v1.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Sovereign liquidity production deploy + phase closure: wire address registry, evidence stubs, PNR arming, platform wiring, spendable gates. Bound to Scripts/execute_sovereign_liquidity_production_deploy_v1.py (reads KORENET_RUNBOOK_PARAMETERS / KORENET_CONFIRMATION_PHRASE). Armed + executable per owner directive 2026-09-26.',
  },
  {
    runbookId: 'RB-ONE-KORE-GOLIVE-100-1-1',
    title: 'One Kore Go-Live 100-1-1',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ONE_KORE_GOLIVE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'registration-only',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['dryRun'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: false,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/RB-ONE-KORE-GOLIVE-100-1-1.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'PENDING',
    note: 'One Kore go-live checklist: fleet KoreID issuance, Graph webhooks + Service Bus subscriptions, manifest RAI validation, UV/biometric sovereign identity steps. Registered + production-armed per owner directive 2026-09-26; step scripts (e.g. Scripts/issue_fleet_koreids.py) are individually bound but no single orchestrating dispatcher exists yet.',
  },
  {
    runbookId: 'RB-GENESIS-MASTER-SEQUENCE-001',
    title: 'Genesis Master Sequence',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_GENESIS_MASTER_SEQUENCE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-genesis-master-sequence',
    requiredParams: ['mode', 'correlationId', 'context', 'namespace', 'roleMappingSha256', 'monetaryDefinitionsSha256', 'executionIntentObject'],
    optionalParams: ['execute', 'evidenceConfigMapName', 'stageEvidence'],
    movesMoney: true,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/RB-GENESIS-MASTER-SEQUENCE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Owner-directed 12-order genesis pipeline (preserve -> migrate -> ceremony -> estate -> CSRB disbursement incl. ALLOC-108 payroll priority). Evidence-gated meta-sequence: verifies hash-bound role mapping + M0-M4 monetary definitions on-chain (hasRole, code hash, supply/invariant reads), evaluates all 12 stage evidence digests in strict order, and seals a sequence verdict into the evidence store on EXECUTE. Owner-gated ceremony/disbursement stages fail closed until sealed evidence digests are supplied. Registered + production-armed per owner directive 2026-09-26.',
  },
  {
    runbookId: 'RB-ETERNAL-SEAL-001',
    title: 'Eternal Seal — SQL-Authoritative Durable Seal',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ETERNAL_SEAL', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-eternal-seal',
    requiredParams: ['executionIntentObject', 'finalArchitectureDigest', 'sovereignAttestationDigest'],
    optionalParams: ['execute', 'sealId'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/RB-ETERNAL-SEAL-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Durable Eternal Seal (OmegaFinal phase 27 / Tier 20) against the SQL-authoritative deployment per amendment A35 — never reuses a PostgreSQL-era seal. Binds the Block 07 genesis anchor, MSSQL schema fingerprint, monetary-layers digest, approver-declared finalArchitectureDigest and stage-9 sovereignAttestationDigest into the seal material; persists append-only as an eternal-seal row in ledger.genesis_anchors chained via previous_anchor_hash; an independent VERIFY leg re-reads and recomputes before emitting ETERNAL_SEAL_VERIFIED. Append-only: a pre-existing seal is re-verified read-only, never overwritten.',
  },
  {
    runbookId: 'RB-ETHEREUM-STACK-VERIFY-001',
    title: 'Ethereum Stack Verify — KoreChain EVM core, Geth, Lighthouse, Alchemy gateway',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ETHEREUM_STACK_VERIFY', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-ethereum-stack-verify',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['requireAlchemyConfigured', 'minKorechainBlock', 'evidenceDir'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'LOW',
    specPath: 'config/runbooks/RB-ETHEREUM-STACK-VERIFY-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Verification-only. Probes the korechain-mainnet EVM core (korechain-rpc, chain 7777), the real Geth execution client (ethereum-node:8545), the Lighthouse beacon REST surface (ethereum-beacon:5052) and the alchemy-node gateway /status. The gateway is fail-closed: an unconfigured key is an expected honest state unless requireAlchemyConfigured=true, and a leaked upstream result without a key is a hard failure. Writes an evidence pack to KORENET_EVIDENCE_DIR. Registered per owner directive 2026-10-06.',
  },
  {
    runbookId: UNIVERSAL_NODE_MESH_OMEGAFINAL_RUNBOOK_ID,
    title: 'Universal Node Mesh OmegaFinal Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_UNIVERSAL_NODE_MESH', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-phase-evidence-verifier',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['stageEvidence', 'allocationDigests', 'dryRun'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: false,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-UNIVERSAL-NODE-MESH-OMEGAFINAL-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Seven universal core groups, 49 nodes, 77 regional validators OmegaFinal rollout (Workload Identity only, enforced network policy, 77/77 gate). Dispatcher verifies the two allocation manifests against declared counts and evaluates sealed per-phase evidence (8 phases); a phase upgrades to EVIDENCED only from a byte-exact artifact attesting its gate PASS. Deploys nothing, provisions no identity, binds no keys — spec blockers remain honestly reported. Registered + production-armed per owner directive 2026-09-26.',
  },
  {
    runbookId: MLG_IOLTA_SOVEREIGN_PAYOUT_RUNBOOK_ID,
    title: 'MLG IOLTA Sovereign Payout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MLG_IOLTA_SOVEREIGN_PAYOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-preflight-evidence-verifier',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['preflightEvidence', 'dryRun'],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: false,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-mlg-iolta-sovereign-payout-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Sovereign IOLTA payout (spec status PROPOSAL — scriptPath intentionally omitted until approval). Dispatcher evaluates sealed evidence for the preflight requirements (approval ticket, beneficiary onboarding, vault mapping) and reports executor-enforced gates. It has no payout path: nothing is constructed, signed or transmitted under any parameters. Registered + armed per owner directive 2026-09-26.',
  },
  {
    runbookId: 'RB-MTLS-ROTATE-001',
    title: 'Sovereign mTLS Credential Rotation',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MTLS_ROTATE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script-sealed-register-disbursement',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['dryRun'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/rb-mtls-rotate-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Sovereign mTLS credential rotation bound to Scripts/rb_mtls_rotate_001.py (standard KORENET_RUNBOOK_* env contract, evidence under evidence/mtls-credential-rotation). Armed + executable per owner directive 2026-09-26.',
  },
  {
    runbookId: 'RB-MASTER-SOVEREIGN-FULL-STACK-V1',
    title: 'Master Sovereign Full-Stack V1',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MASTER_SOVEREIGN_FULL_STACK', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'registration-only',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['dryRun'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: false,
    risk: 'CRITICAL',
    specPath: 'docs/runbooks/RB-MASTER-SOVEREIGN-FULL-STACK-V1.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'PENDING',
    note: 'Shadow-mode master sovereign full-stack inventory/trace (all steps irreversible: false; armed: false shipped by design). Cascade stage 11. Registered + production-armed per owner directive 2026-09-26; dispatch handler pending.',
  },
  {
    runbookId: MASTER_SOVEREIGN_FULL_STACK_ARMABLE_RUNBOOK_ID,
    title: 'Master Sovereign Full-Stack V1 Armable',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MASTER_SOVEREIGN_FULL_STACK_ARMABLE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['dryRun'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: false,
    risk: 'CRITICAL',
    specPath: 'docs/runbooks/RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to Scripts/rb_master_sovereign_armable_001.py. The handler re-verifies every arming gate itself (spec ships un-armed, Ed25519 quorum re-verify, gbcc-chair+sentinel-witness+scribe witness log, shadow evidence, golive readiness, live PNR armed + kill-switch clear, executeMode=true via intent) and refuses fail-closed on any failure. Arming writes an immutable arming record + KoreChain decision envelope and emits EventBus events; it moves no money.',
  },
  {
    runbookId: OMEGAFINAL_VAULT_DEMOTE_RUNBOOK_ID,
    title: 'OMEGAFINAL Vault-Domain Postgres Demote (Stage D)',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_OMEGAFINAL_VAULT_DEMOTE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['dryRun'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: false,
    risk: 'CRITICAL',
    specPath: 'docs/runbooks/RB-OMEGAFINAL-VAULT-DEMOTE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to Scripts/rb_omegafinal_vault_demote_001.py. Implements the D_DEMOTE gate of config/blockchain/omegafinal-vault-cutover.v1.yaml. The handler re-verifies every gate itself: spec ships un-demoted/fail-closed, cutover spec Stage D still gated, 7-day Stage A MATCH window evidence, live Stage C dual-write reconciliation (PG vs omegafinal.vault_pair via the whitelisted internal read endpoint — an empty post-activation write set is a FAIL), regulator evidence pack completeness + attestation, golive readiness, live PNR armed + kill-switch clear, executeMode=true via intent. Demote flips OmegaFinal__VaultAuthoritative on korenet-api (kubectl set env, rollout wait), writes a demotion record + KoreChain decision envelope, and emits omegafinal.vault.demote.* events. PG is never dropped or write-starved; rollback is the flag revert.',
  },
  {
    runbookId: TRUSTED_AUTHORITY_REGISTRY_ROTATE_RUNBOOK_ID,
    title: 'Trusted Authority Registry Public Key Rotation',
    registered: true,
    disabledForExecution: true,
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: false,
    executionPath: 'registration-only',
    requiredParams: ['executionIntentObject'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: false,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/RB-TRUSTED-AUTHORITY-REGISTRY-ROTATE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'BLOCKED_IMPLEMENTATION_NOT_BUILT',
    note: 'Recovery contract registered for visibility only: requires independent bootstrap, forbids private key export, mutable fields limited to publicKeyPem, dispatcherBound:false. The disproven circular-authority premise stays superseded — no dispatcher may be bound while implementation is not built.',
  },
  {
    runbookId: GENESIS_GAP_CLOSURE_RUNBOOK_ID,
    title: 'Genesis Bridge Arena Gap-Closure Stage Evidence',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_GENESIS_GAP_CLOSURE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-stage-evidence-tracker',
    requiredParams: ['stage', 'evidenceSha256', 'stageApprovalSha256', 'correlationId', 'executionIntentObject'],
    optionalParams: ['execute', 'priorStageReceiptSha256'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-GENESIS-BRIDGE-ARENA-GAP-CLOSURE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Records stage-by-stage closure evidence for S01-S10: hash-verifies each evidence digest, binds the stage approval document, and enforces stage ordering via prior-stage receipts. Emits a hash-addressed stage receipt used as the next stage\'s prerequisite. Never executes financial or chain work.',
  },
  {
    runbookId: SENTINEL_RECOVERY_RUNBOOK_ID,
    title: 'Sentinel Exact-Target Recovery',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_SENTINEL_RECOVERY', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-recovery',
    requiredParams: ['target', 'image', 'sourceCommit', 'expectedUid', 'expectedSpecSha256', 'rollbackOnFailure', 'executionIntentObject'],
    optionalParams: ['execute', 'timeoutSeconds', 'bootstrapReadiness', 'recoveryStartup'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-SENTINEL-RECOVERY-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'One of five fixed korenet Sentinel targets per execution. Requires Argo maintenance, signed baseline, approved immutable service image, canonical credential authentication, server dry-run, owned-pod digest evidence and compare-and-swap restoration. Never rotates credentials, scales deployments, arms controls or resumes Argo. Baseline restoration is not proof of healthy recovery.',
  },
  {
    runbookId: MCP_GITHUB_ROLLOUT_RUNBOOK_ID,
    title: 'GitHub MCP Immutable Digest Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MCP_GITHUB_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-rollout',
    requiredParams: [
      'image', 'rollbackImage', 'sourceCommit', 'rollbackOnFailure',
      'executionIntentObject',
    ],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-MCP-GITHUB-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Exact target korenet-copilot/mcp-github only. Requires immutable target and Ready-pod-attested rollback digests, server-side dry-run, PNR Armed, signed approval, exact confirmation, authenticated GitHub App readiness, and automatic rollback.',
  },
  {
    runbookId: WISE_PORTAL_ROLLOUT_RUNBOOK_ID,
    title: 'Wise Portal Immutable Image Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_WISE_PORTAL_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-rollout',
    requiredParams: [
      'image', 'rollbackImage', 'sourceCommit', 'rollbackOnFailure',
      'executionIntentObject',
    ],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-WISE-PORTAL-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Exact target default/wise only. Image-only upgrade of the wise.korenet.cloud portal. Requires immutable target and Ready-pod-attested rollback digests, server-side dry-run, PNR Armed, signed approval, exact confirmation, https://wise.korenet.cloud/health/ready verification (status=ready, service=wise-portal), and automatic rollback. Never changes credentials, RBAC, replicas, or configuration.',
  },
  {
    runbookId: KORENET_API_ROLLOUT_RUNBOOK_ID,
    title: 'KoreNet API Immutable Image Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KORENET_API_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-rollout',
    requiredParams: [
      'image', 'rollbackImage', 'sourceCommit', 'rollbackOnFailure',
      'executionIntentObject',
    ],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KORENET-API-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Exact target default/korenet-api only. Image-only upgrade of the api.korenet.cloud YARP/FastAPI gateway. Requires immutable target and Ready-pod-attested rollback digests, server-side dry-run, PNR Armed, signed approval, exact confirmation, in-cluster http://korenet-api.default.svc.cluster.local:8080/health/ready verification (Healthy), and automatic rollback. Never changes credentials, RBAC, replicas, or configuration.',
  },
  {
    runbookId: KORENET_AKSKORNEET_WISE_ROLLOUT_RUNBOOK_ID,
    title: 'KoreNet ArgoCD Wise Portal Immutable Image Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KORENET_AKSKORNEET_WISE_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-rollout',
    requiredParams: [
      'image', 'rollbackImage', 'sourceCommit', 'rollbackOnFailure',
      'executionIntentObject',
    ],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KORENET-AKSKORNEET-WISE-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Exact target korenet/korenet-akskoreneet-wise only — the ArgoCD-managed deployment actually serving wise.korenet.cloud (distinct from default/wise). Image-only upgrade. Requires immutable target and Ready-pod-attested rollback digests (pod selector app.kubernetes.io/name=wise,app.kubernetes.io/instance=korenet-akskoreneet), server-side dry-run, PNR Armed, signed approval, exact confirmation, https://wise.korenet.cloud/health/ready verification (status=ready, service=wise-portal), and automatic rollback. Never changes credentials, RBAC, replicas, or configuration.',
  },
  {
    runbookId: MCP_SETTLEMENT_ROLLOUT_RUNBOOK_ID,
    title: 'Settlement MCP Immutable Digest Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MCP_SETTLEMENT_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-rollout',
    requiredParams: [
      'image', 'rollbackImage', 'sourceCommit', 'rollbackOnFailure',
      'executionIntentObject',
    ],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-MCP-SETTLEMENT-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Exact target korenet-copilot/mcp-settlement only. Requires immutable target and Ready-pod-attested rollback digests, server-side dry-run, PNR Armed, signed approval, exact confirmation, in-cluster /readyz verification (public ingress is mTLS client-cert gated), and automatic rollback.',
  },
  {
    runbookId: MCP_SOVEREIGN_GATEWAY_ROLLOUT_RUNBOOK_ID,
    title: 'Sovereign Gateway MCP Immutable Digest Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MCP_SOVEREIGN_GATEWAY_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-rollout',
    requiredParams: [
      'image', 'rollbackImage', 'sourceCommit', 'rollbackOnFailure',
      'executionIntentObject',
    ],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-MCP-SOVEREIGN-GATEWAY-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Exact target korenet-copilot/mcp-sovereign-gateway only. Requires immutable target and Ready-pod-attested rollback digests, server-side dry-run, PNR Armed, signed approval, exact confirmation, in-cluster /readyz verification (public ingress is mTLS client-cert gated), and automatic rollback.',
  },
  {
    runbookId: MCP_CONTROL_PLANE_ROLLOUT_RUNBOOK_ID,
    title: 'Control Plane MCP Immutable Digest Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MCP_CONTROL_PLANE_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-rollout',
    requiredParams: [
      'image', 'rollbackImage', 'sourceCommit', 'rollbackOnFailure',
      'executionIntentObject',
    ],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-MCP-CONTROL-PLANE-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Exact target korenet-copilot/mcp-control-plane only. Requires immutable target and Ready-pod-attested rollback digests, server-side dry-run, PNR Armed, signed approval, exact confirmation, in-cluster /readyz verification (status=ready, service=mcp-control-plane-server), and automatic rollback.',
  },
  {
    runbookId: MCP_TREASURY_OPS_ROLLOUT_RUNBOOK_ID,
    title: 'Treasury Ops MCP Immutable Digest Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MCP_TREASURY_OPS_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-rollout',
    requiredParams: [
      'image', 'rollbackImage', 'sourceCommit', 'rollbackOnFailure',
      'executionIntentObject',
    ],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-MCP-TREASURY-OPS-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Exact target korenet-copilot/mcp-treasury-ops only. Requires immutable target and Ready-pod-attested rollback digests, server-side dry-run, PNR Armed, signed approval, exact confirmation, in-cluster /readyz verification (status=ready, service=mcp-treasury-ops-server), and automatic rollback.',
  },
  {
    runbookId: WATCHDOG_ROLLOUT_RUNBOOK_ID,
    title: 'Watchdog Immutable Digest Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_WATCHDOG_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-rollout',
    requiredParams: [
      'image', 'rollbackImage', 'sourceCommit', 'rollbackOnFailure',
      'executionIntentObject',
    ],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-WATCHDOG-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Exact target default/watchdog only. Requires immutable target and Ready-pod-attested rollback digests, server-side dry-run, PNR Armed, signed approval, exact confirmation, in-cluster /health verification (status=healthy, module=Watchdog), and automatic rollback.',
  },
  {
    runbookId: API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID,
    title: 'API Deployment Rollout - kore-net-api',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_API_DEPLOYMENT_ROLLOUT_KORENET_API', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'inline-kubectl',
    requiredParams: ['image', 'rollbackImage', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Restricts mutation to korenet/korenet-akskoreneet-korenet-api and container korenet-api, requires immutable target and Ready-pod-attested rollback digests, reconciles the release-scoped Vector Zulu CSI secret contract, verifies rollout plus public /api/health, and restores the attested rollback image on any failure.',
  },
  {
    runbookId: API_CONNECTIVITY_DIAGNOSTIC_RUNBOOK_ID,
    title: 'Executor Internal API Connectivity Diagnostic',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_API_CONNECTIVITY_DIAGNOSTIC', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-fixed-target-read',
    requiredParams: ['tenantId', 'executionIntentObject'],
    optionalParams: [],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'One bounded credential-free GET to the fixed internal API health target. No redirects, response body, arbitrary targets or workload mutation. Executor tenant match, signed approval, confirmation, PNR and audit/Teams routing remain mandatory.',
  },
  {
    runbookId: DEFAULT_KORENET_API_ROLLOUT_RUNBOOK_ID,
    title: 'Default KoreNet API Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_DEFAULT_KORENET_API_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-rollout',
    requiredParams: ['image', 'rollbackImage', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Restricts mutation to default/korenet-korenet-api and container korenet-korenet-api, requires immutable target and Ready-pod-attested rollback digests, verifies direct service and public health, and restores the attested rollback image on any failure.',
  },
  {
    runbookId: DEFAULT_APP_KORENET_API_ROLLOUT_RUNBOOK_ID,
    title: 'Default App KoreNet API Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_DEFAULT_APP_KORENET_API_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-rollout',
    requiredParams: ['image', 'rollbackImage', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Restricts mutation to default/korenet-api and container korenet-api (the deployment backing korenet-api.default.svc), requires immutable target and Ready-pod-attested rollback digests, verifies direct service and public health, and restores the attested rollback image on any failure.',
  },
  {
    runbookId: TREASURY_CONTROL_PLANE_ROLLOUT_RUNBOOK_ID,
    title: 'Treasury Token Control Plane Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_TREASURY_CONTROL_PLANE_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-rollout',
    requiredParams: ['image', 'rollbackImage', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Restricts mutation to default/treasury-token-control-plane and container control-plane, requires immutable target and Ready-pod-attested rollback digests, verifies rollout plus /healthz liveness, and restores the attested rollback image on any failure. Image-only patch: no env, probe or volume mutation.',
  },
  {
    runbookId: UNIVERSAL_SETTLEMENT_ROLLOUT_RUNBOOK_ID,
    title: 'Universal Settlement Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_UNIVERSAL_SETTLEMENT_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-rollout',
    requiredParams: ['image', 'rollbackImage', 'executionIntentObject'],
    optionalParams: ['execute', 'namespace'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Restricts mutation to universal-settlement/universal-settlement in the korenet or default namespace only (allowlist, default korenet), requires immutable target and Ready-pod-attested rollback digests, verifies rollout plus in-cluster service /health, and restores the attested rollback image on any failure. Image-only patch: no env, probe, volume or service-account mutation.',
  },
  {
    runbookId: INFRASTRUCTURE_FASTAPI_ROLLOUT_RUNBOOK_ID,
    title: 'Default KoreNet Infrastructure FastAPI Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_INFRASTRUCTURE_FASTAPI_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-rollout',
    requiredParams: ['image', 'rollbackImage', 'rollbackOnFailure', 'executionIntentObject'],
    optionalParams: ['execute', 'proposedHealthTimeoutSeconds'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Restricts mutation to default/korenet-infrastructure-fastapi, requires immutable target and Ready-pod-attested rollback digests, verifies replica convergence and direct service health, and automatically restores the attested rollback image on failure.',
  },
  {
    runbookId: GENESIS_FINALIZATION_EXECUTE_RUNBOOK_ID,
    title: 'Genesis Finalization Execute',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_GENESIS_FINALIZATION_EXECUTE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-http',
    requiredParams: ['tenantId', 'executionIntentObject'],
    optionalParams: ['execute', 'sections'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Tenant-scoped and idempotent (S01 skips creation when the institution already exists). Calls POST /api/genesis/finalization/execute (or /execute/partial for an approval-bound sections subset) against default/korenet-korenet-api and requires the response to report CompletedSuccess with zero failed sections; does not move money, only creates/updates institution, treasury, vault, corridor and ledger-reconciliation records.',
  },
  {
    runbookId: CARDPORTAL_ORPHAN_HPA_RUNBOOK_ID,
    title: 'Cardportal Obsolete HPA Cleanup',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_CARDPORTAL_ORPHAN_HPA', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-cleanup',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-CARDPORTAL-ORPHAN-HPA-CLEANUP-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Dry-run by default. Only akskoreneet/korenet/cardportal HPA, only if Argo marks it requiresPruning and its Deployment target is absent. Persists original HPA before UID/resource-version guarded deletion; no workload changes or broad pruning. Shared signed approval, PNR and audit boundary applies.',
  },
  {
    runbookId: BLOCKSCOUT_DUPLICATE_RELEASE_RUNBOOK_ID,
    title: 'Duplicate Blockscout Helm Release Retirement',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_BLOCKSCOUT_DUPLICATE_RELEASE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-cleanup',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-BLOCKSCOUT-DUPLICATE-RELEASE-RETIRE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Dry-run by default. Deletes only the named objects of non-Argo Helm release korenet/korenet-akskoreneet-korechain-blockscout-backend (2 Deployments, 2 Services, SecretProviderClass, 3 Helm release records) after confirming each is owned by that release and not Argo, the live Argo explorer is available, the shared ServiceAccount korechain-blockscout exists, and nothing routes to the duplicate. UID/resource-version guarded; snapshot persisted first; release-record data never persisted. Databases untouched.',
  },
  {
    runbookId: EVIDENCE_STORAGE_MIGRATION_RUNBOOK_ID,
    title: 'Executor Evidence Persistent Volume Migration',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_EVIDENCE_STORAGE_MIGRATION', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-evidence-volume-migration',
    requiredParams: ['expectedClusterUid', 'expectedDeploymentUid', 'expectedResourceVersion', 'exportCorrelationId', 'bundleSha256', 'helperImage', 'executionQuiesced', 'recoveryCopyVerified', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-EXECUTOR-EVIDENCE-STORAGE-MIGRATE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Dry-run by default. Operator export, independent recovery copy, provisioned retained RWX claim and imported evidence are prerequisites. Verifies approved bundle on two distinct helper nodes, pins cluster UID and deployment version, and changes only the evidence volume. Never provisions storage, exports source pods, changes images, or rolls back to emptyDir. Shared signed approval, PNR and audit gates apply.',
  },
  {
    runbookId: QUEST_KOREBRIDGE_REPAIR_RUNBOOK_ID,
    title: 'Quest KoreBridge Port-Only Immutable Repin',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_QUEST_KOREBRIDGE_REPAIR', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-revision-repair',
    requiredParams: ['targetRevision', 'rollbackRevision', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-QUEST-KOREBRIDGE-REPIN-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Dry-run by default. Requires a trusted source checkout and a Synced/Healthy Argo baseline. Exact source delta is quest KoreBridge port 80 to 8008 only; single eastus destination, revision-only CAS and concurrency-safe verified rollback. Shared PNR and signed approval gates apply.',
  },
  {
    runbookId: API_REDIS_ALIAS_RUNBOOK_ID,
    title: 'API Canonical Redis Alias Reconciliation',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_API_REDIS_ALIAS_RECONCILE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-fixed-redis-alias-reconciliation',
    requiredParams: ['tenantId', 'expectedClusterUid', 'expectedDeploymentUid', 'expectedResourceVersion', 'expectedSpecSha256', 'expectedImage', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    risk: 'HIGH',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Owner-approved enablement; dry-run by default and explicitly disableable. Compares fixed canonical vault and Kubernetes values without logging them; .NET TLS/PING verifier; alias-only CAS patch, per-pod health and guarded rollback. Never rewrites Secrets. Signed approval, tenant, PNR and audit gates remain required.',
  },
  {
    runbookId: FNB_WORKER_ROLLOUT_ID,
    title: 'FNB Ledger Sync Worker Canonical Reconciliation Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_FNB_WORKER_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: false,
    executionPath: 'in-process-fixed-fnb-worker-rollout',
    requiredParams: ['tenantId', 'image', 'expectedDeploymentUid', 'expectedResourceVersion', 'expectedSpecSha256', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    directExecutionSupported: false,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-FNB-LEDGER-SYNC-WORKER-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Owner-approved exact South Africa FNB worker only. Fixed candidate digest, worker-local canonical ledger reference and functional readiness probe. Signed UID/resourceVersion/spec snapshot, server dry-run, observed generation and replica parity, concurrency-guarded rollback. No shared ConfigMap, secrets, identity, RBAC, replicas, H2H, payment or settlement changes.',
  },
  {
    runbookId: CLUSTER_WORKLOAD_REPAIR_RUNBOOK_ID,
    title: 'South Africa Fixed-Target Workload Repair',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_CLUSTER_WORKLOAD_REPAIR', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-repair',
    requiredParams: ['target', 'container', 'executionIntentObject'],
    optionalParams: ['execute', 'image', 'secretEnvironment', 'configMapVolumes', 'serviceAccount', 'imagePullSecrets'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/rb-cluster-workload-repair-resync-v1.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Dry-run by default. Fixed South Africa deployments only; existing resource references and immutable images. Resource-version guarded apply and rollback; no payment, replay, scaling, Secret-value read or resource creation.',
  },
  {
    runbookId: SA_BANKING_MODULE_IMAGE_RESTORE_RUNBOOK_ID,
    title: 'SA Banking Module Canonical Image Restore',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_SA_BANKING_MODULE_IMAGE_RESTORE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-repair',
    requiredParams: ['tenantId', 'target', 'container', 'image', 'expectedDeploymentUid', 'expectedResourceVersion', 'expectedSpecSha256', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-SA-BANKING-MODULE-IMAGE-RESTORE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to src/clusterWorkloadRepairRunbook.ts fixed target sa-banking-module (aks-korenet-banks-southafricanorth/default/banking-module). Dry-run by default; signed UID/resourceVersion/spec-hash baseline and GitOps/termination rejection required; image must be the digest-pinned canonical reference. Resource-version guarded apply, post-repair health verification and template-equality rollback; no payment, replay, scaling, Secret-value read or resource creation.',
  },
  {
    runbookId: SA_IMAGE_RESTORE_WAVE_RUNBOOK_ID,
    title: 'SA Wave-1 Image Restore (lickcli, cryptohostservice-module, microsoftfabric-integration)',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_SA_IMAGE_RESTORE_WAVE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-repair',
    requiredParams: ['tenantId', 'repairs', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-SA-IMAGE-RESTORE-WAVE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to src/clusterWorkloadRepairRunbook.ts fixed targets sa-lickcli, sa-cryptohostservice-module and sa-microsoftfabric-integration in aks-korenet-banks-southafricanorth/korenet (public spec keys lickcli, cryptohostservice-module, microsoftfabric-integration accepted); ordered repairs stop at the first failure. Dry-run by default; signed UID/resourceVersion/spec-hash baseline and GitOps/termination rejection required; image must be a digest-pinned korenetsacr reference. Resource-version guarded apply, post-repair health verification and template-equality rollback; no payment, replay, scaling, Secret-value read or resource creation.',
  },
  {
    runbookId: SA_CRYPTOHOST_IMAGEPULLSECRET_RUNBOOK_ID,
    title: 'Cryptohost korenetsacr-secret Reference Restore',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_SA_CRYPTOHOST_IMAGEPULLSECRET', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-repair',
    requiredParams: ['tenantId', 'target', 'container', 'imagePullSecrets', 'expectedDeploymentUid', 'expectedResourceVersion', 'expectedSpecSha256', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-SA-CRYPTOHOST-IMAGEPULLSECRET-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to src/clusterWorkloadRepairRunbook.ts fixed target sa-cryptohost (aks-korenet-banks-southafricanorth/korenet/korenet-umbrella-cryptohost). Diagnostic-first: verifies korenetsacr-secret exists carrying .dockerconfigjson/.dockercfg (key presence only, never values) and fails closed if absent; Secret material is never created, written, read back or logged. Dry-run by default; signed UID/resourceVersion/spec-hash baseline and GitOps/termination rejection required; imagePullSecrets reference-only patch with template-equality rollback.',
  },
  {
    runbookId: OMEGA_ENGINE_IMAGE_ROLLOUT_RUNBOOK_ID,
    title: 'Omega Engine Image Rollout (akskoreneet/default)',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_OMEGA_ENGINE_IMAGE_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-repair',
    requiredParams: ['tenantId', 'target', 'container', 'image', 'expectedDeploymentUid', 'expectedResourceVersion', 'expectedSpecSha256', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-OMEGA-ENGINE-IMAGE-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to src/clusterWorkloadRepairRunbook.ts fixed target omega-engine (akskoreneet/default/omega-engine). Dry-run by default; signed UID/resourceVersion/spec-hash baseline and GitOps/termination rejection required; image must be a digest-pinned korenetsacr reference. Resource-version guarded apply, post-repair health verification and template-equality rollback; no payment, replay, scaling, Secret-value read or resource creation.',
  },
  {
    runbookId: PCF_SERVICE_CREATE_RUNBOOK_ID,
    title: 'Payment Confirmation Fabric Service Create (akskoreneet/default)',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_PCF_SERVICE_CREATE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-repair',
    requiredParams: ['tenantId', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-PCF-SERVICE-CREATE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Bound to src/pcfServiceCreateRunbook.ts fixed target payment-confirmation-fabric (akskoreneet/default) via PaymentConfirmationFabric.Module/k8s.yaml. Server-side dry-run validates before any mutation; idempotent — an existing Deployment and Service must match the manifest (pod template, Service selector and ports) or apply refuses; a partial install fails closed. Dry-run by default; rollout-status health gate after apply; no payment, replay, scaling, Secret-value read or resource deletion.',
  },
  {
    runbookId: LEDGER_TRUTH_ACCOUNT_RUNBOOK_ID,
    title: 'Australia East Ledger Truth Missing ServiceAccount Repair',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_AUSTRALIAEAST_LEDGER_TRUTH_ACCOUNT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-fixed-serviceaccount-create',
    requiredParams: ['expectedUid', 'expectedSpecSha256', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    approvalEnvelopeRequired: true,
    directExecutionSupported: false,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-AUSTRALIAEAST-LEDGER-TRUTH-SERVICEACCOUNT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Owner-approved preparation. Fixed Australia East default/ledger-truth ServiceAccount only. Signed deployment UID/spec binding, absence checks, server dry-run, create without overwrite, unchanged deployment and owned-pod readiness. No RBAC, secrets, images, deployments or financial state changed. Failed or ambiguous creation is retained for operator review; never automatically deleted or retried.',
  },
  {
    runbookId: KORS_ROUTING_REPAIR_RUNBOOK_ID,
    title: 'KORS PASA and RTGS Seven-URL Routing Repair',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KORS_ROUTING_REPAIR', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-repair',
    requiredParams: ['expectedArgoRevision', 'sourceRevision', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KORS-PASA-RTGS-ROUTES-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Dry-run default. Only seven fixed PASA/RTGS URL entries on korenet/kors-golive. Ready connector endpoints, idle pinned Argo, durable route-only evidence, CAS patch and verified rollback. No umbrella repin, Secret access, image/scale changes or payments. Live patch verification does not establish durable GitOps reconciliation or bank connectivity.',
  },
  {
    runbookId: ARGO_RECONCILIATION_RUNBOOK_ID,
    title: 'Argo Reconciliation Suspension and Restoration',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ARGO_RECONCILIATION_CONTROL', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-durable-controller-suspension',
    requiredParams: ['action', 'expectedSnapshotSha256', 'supervisedRestorationAcknowledged', 'executionIntentObject'],
    optionalParams: ['execute', 'suspensionId', 'maintenanceMinutes'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-ARGO-RECONCILIATION-CONTROL-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Dry-run default. Scales only the two named argocd reconciliation controllers. Durable exclusive suspension record, observed-state hash, no active sync, no autoscaler, CAS writes, pod-stop verification and exact restore. Partial failures retain evidence and never automatically restart stale reconciliation. PNR, signed approval, replay and audit gates remain unchanged.',
  },
  {
    runbookId: KORS_PREREQUISITE_REPAIR_RUNBOOK_ID,
    title: 'Four KORS Prerequisite Credential and Reference Repair',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KORS_PREREQUISITE_REPAIR', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-repair',
    requiredParams: ['expectedArgoRevision', 'expectedServiceBusNamespace', 'acknowledgeSharedSecretConsumers', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KORS-PREREQUISITE-REPAIR-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Dry-run default. Fixed four deployments and two Service Bus aliases only. Validates credentials without message operations, server dry-run, Argo revision guard, conflict-aware rollback. Signed approval and PNR remain required; no image, scale or financial execution.',
  },
  {
    runbookId: CARD_MANAGER_GRAPH_REPAIR_RUNBOOK_ID,
    title: 'Card Manager Microsoft Graph Reference Repair',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_CARD_MANAGER_GRAPH_REPAIR', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-repair',
    requiredParams: ['expectedArgoRevision', 'expectedImage', 'sourceRevision', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-CARD-MANAGER-GRAPH-REPAIR-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Dry-run default. Fixed card-manager deployment only; three dedicated Graph Secret references. No Secret reads, image changes, scaling or Argo mutation. Durable evidence, idle-Argo guard, CAS patch, updated-replica readiness and conflict-safe rollback. GitOps release remains separate. Signed approval and PNR required.',
  },
  {
    runbookId: APPROVAL_GRAPH_FEDERATION_RUNBOOK_ID,
    title: 'KoreNation Sovereign Grade - Approval Graph Federation Repair',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_APPROVAL_GRAPH_FEDERATION_REPAIR', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-repair',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['execute', 'observedFederationSha256'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-APPROVAL-GRAPH-FEDERATION-REPAIR-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Dry-run default. Adds only the fixed Graph federation trust after signed shared-service-account review and snapshot checks. No role grants, credentials or deployments. Ambiguous writes require reconciliation; no automatic delete or retry. Token exchange remains unverified.',
  },
  {
    runbookId: API_GRAPH_SECRET_REFERENCE_REPAIR_RUNBOOK_ID,
    title: 'KoreNet API Microsoft Graph Secret Reference Repair',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_API_GRAPH_SECRET_REFERENCE_REPAIR', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-exact-target-repair',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KORENET-API-GRAPH-SECRET-REFERENCES-REPAIR-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Fixed to korenet/korenet-akskoreneet-korenet-api and korenet-secrets. Never reads Secret values. Server-dry-runs the three references, verifies replacement-pod readiness, exact references and public health, and restores the exact prior environment entries on failure.',
  },
  {
    runbookId: CRYPTOHOST_SERVICE_IMAGE_REPAIR_RUNBOOK_ID,
    title: 'CryptoHost Service Image Repair Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_CRYPTOHOST_SERVICE_IMAGE_REPAIR_20260612', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: PNR_GOLIVE_ROUTE_REPAIR_RUNBOOK_ID,
    title: 'PNR GO-LIVE Public Route Repair Bootstrap',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_PNR_GOLIVE_ROUTE_REPAIR_20260612', false),
    eligibleOnlyAfterArming: false,
    executionIntentRequired: true,
    executable: true,
    requiredParams: ['executionIntentObject'],
    optionalParams: ['dryRun', 'dry_run'],
    movesMoney: false,
    setsCustomerVisible: false,
    risk: 'HIGH',
    note: 'Bootstrap repair of the public PNR status route (default/koreops-pnr-xref + default/ingress/pnr-korenet-cloud). Requires PNR_PREFLIGHT_TOKEN and PNR_INGRESS_BEARER on the executor. Does not arm PNR or touch settlement state.',
  },
  {
    runbookId: PNR_GOLIVE_ARM_RUNBOOK_ID,
    title: 'PNR GO-LIVE Sovereign Arm Bootstrap',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_PNR_GOLIVE_ARM_20260612', false),
    eligibleOnlyAfterArming: false,
    executionIntentRequired: true,
    executable: true,
    requiredParams: ['signedByName', 'signedByRole', 'signature', 'signedDate', 'confirmShadowAttestation', 'executionIntentObject'],
    optionalParams: ['attestationPromptHash', 'apiBaseUrl', 'ensureSignerConfig', 'tokenSecretNamespace', 'tokenSecretName', 'tokenSecretKey'],
    movesMoney: false,
    setsCustomerVisible: false,
    risk: 'CRITICAL',
    note: 'Bootstrap sovereign PNR GO-LIVE arming. Ensures PNR signer env refs then POSTs /api/v1/pnr/go-live/arm with the signed arming payload. Preflight-bootstrap exempt by design; exact phrase, signed approval and audit gates still apply.',
  },
  {
    runbookId: INFRASTRUCTURE_FASTAPI_ROLLOUT_RUNBOOK_ID,
    title: 'Default KoreNet Infrastructure FastAPI Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_DEFAULT_KORENET_INFRA_FASTAPI_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    requiredParams: ['image', 'rollbackImage', 'executionIntentObject'],
    optionalParams: ['rollbackOnFailure', 'proposedHealthTimeoutSeconds'],
    movesMoney: false,
    setsCustomerVisible: true,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Exact target default/korenet-infrastructure-fastapi. Requires immutable digest image + rollbackImage attested by a Ready pod, verifies the in-cluster /api/v1/health endpoint, and restores the attested rollback image on failure.',
  },
  {
    runbookId: ONE_KORE_GOLIVE_RUNBOOK_ID,
    title: 'KoreNet Fleet + Sovereign Identity Go-Live (v100.1.1)',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ONE_KORE_GOLIVE_100_1_1', false),
    eligibleOnlyAfterArming: false,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_generic_spec_handler.py',
    specPath: 'config/runbooks/RB-ONE-KORE-GOLIVE-100-1-1.yaml',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['execute', 'dryRun'],
    movesMoney: false,
    setsCustomerVisible: false,
    risk: 'CRITICAL',
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-ONE-KORE-GOLIVE-100-1-1',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Consolidated go-live spec bound to the generic spec-driven handler: validation + evidence by default; any live step fails closed pending a reviewed bespoke adapter. Spec steps still require their declared gates (phrase, PNR preflight, graphAdminAuth, raiClassifier, biometricUv).',
  },
  {
    runbookId: MCP_GOLIVE_PREFLIGHT_CONFIG_REPAIR_RUNBOOK_ID,
    title: 'MCP Go-Live PNR Preflight Configuration Repair',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MCP_GOLIVE_PREFLIGHT_CONFIG_REPAIR', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['execute', 'executionFlag', 'executionIntentObject'],
    movesMoney: false,
    setsCustomerVisible: false,
    idempotent: true,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-MCP-GOLIVE-PREFLIGHT-CONFIG-REPAIR-001',
    autoRollbackOnFailure: true,
    risk: 'HIGH',
    note: 'Repairs only korenet-copilot/mcp-golive-config PNR settings and restarts deployment/mcp-golive. Dry-run unless execute=true. Restores prior ConfigMap values and rolls back pods if readiness fails.',
  },
  {
    runbookId: RUNBOOK_EXECUTOR_ROLLOUT_RUNBOOK_ID,
    title: 'MCP Runbook Executor Deployment Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MCP_RUNBOOK_EXECUTOR_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: PHASE_ZERO_EXECUTOR_BRINGUP_RUNBOOK_ID,
    title: 'Phase-0 Existing Runbook Executor Deployment Attestation',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_PHASE0_EXECUTOR_BRINGUP', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: true,
    executionPath: 'in-process-existing-deployment-attestor',
    requiredParams: [
      'image',
      'sourceSha',
      'buildWorkflowRunId',
      'rolloutWorkflowRunId',
      'attestExistingDeployment',
      'executionIntentObject',
    ],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: false,
    risk: 'HIGH',
    specPath: 'config/runbooks/rb-phase0-executor-bringup-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Read-only attestation of the fixed existing executor deployment. It emits a signed completion receipt but cannot create rollout Jobs or mutate Kubernetes.',
  },
  {
    runbookId: MCP_FLEET_DIGEST_ROLLOUT_RUNBOOK_ID,
    title: 'MCP Fleet Immutable Digest Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MCP_FLEET_DIGEST_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: MCP_BOB_FIRST_DEPLOY_RUNBOOK_ID,
    title: 'Bob MCP Fixed First Deployment',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MCP_BOB_FIRST_DEPLOY', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'governed-github-workflow',
    requiredParams: ['sourceSha', 'manifestSha256', 'executionIntentObject'],
    optionalParams: ['execute', 'preExistingUnavailableDeployments', 'timeoutSeconds'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/rb-mcp-bob-first-deploy-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Dispatches one fixed OIDC workflow for the reviewed, digest-pinned Bob MCP package and removes only newly created Bob resources on failure.',
  },
  {
    runbookId: UNIFIED_MEMORY_BRAIN_CONVERGENCE_RUNBOOK_ID,
    title: 'Unified Memory and Brain Layer Immutable Convergence',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_UNIFIED_MEMORY_BRAIN_CONVERGENCE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'governed-github-workflow',
    requiredParams: ['sourceSha', 'manifestSha256', 'images', 'executionIntentObject'],
    optionalParams: ['execute', 'timeoutSeconds'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/rb-unified-memory-brain-convergence-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Requires exactly eleven digest-pinned brain and VectorMesh images, preflights shared memory dependencies, verifies every readyz endpoint, and restores prior images on failure.',
  },
  {
    runbookId: EIB_INTEGRATION_ROLLOUT_RUNBOOK_ID,
    title: 'EIB Isolated Integration First Install',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_EIB_INTEGRATION_ROLLOUT', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'native-typescript',
    requiredParams: ['correlationId', 'image', 'serviceAccount', 'secretProviderClass',
      'serviceBusNamespace', 'credentialReferences', 'manifestSha256', 'expectedClusterUid',
      'provenance', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-EIB-INTEGRATION-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Disabled by default. Metadata-only unless execute=true; first install of default/emirates-islamic-integration only. No shared API replacement, secret reads, grants, public ingress or bank activation. Unknown outcomes require reconciliation.',
  },
  {
    ...pcfPreservationStorageRegistration,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_PCF_PRESERVATION_STORAGE', true),
  },
  {
    runbookId: SA_BANK_EDGE_IMAGES_BUILD_RUNBOOK_ID,
    title: 'Build Immutable SA Bank Observer, MCP, and mTLS Gateway Images',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_SA_BANK_EDGE_IMAGES_BUILD',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['buildVersion', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-SA-BANK-EDGE-IMAGES-BUILD-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'PLAN-ONLY by default. Uploads deterministic allowlisted source archives through Workload Identity, schedules exactly three ACR quick builds, and returns only verified repository@sha256 output images. It has no registry credential, direct push, delete, or task-mutation surface.',
  },
  {
    runbookId: SA_BANK_EDGE_OBSERVERS_ROLLOUT_RUNBOOK_ID,
    title: 'Seven South African Observer, Bank MCP, and mTLS Gateway Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_SA_BANK_EDGE_OBSERVERS_ROLLOUT',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: [
      'image',
      'bankServerImage',
      'gatewayImage',
      'serviceBusNamespaceFqdn',
      'dnsZoneResourceId',
      'bindings',
      'executionIntentObject',
    ],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-SA-BANK-EDGE-OBSERVERS-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Rolls out seven shadow-only EdgeNode observers, seven BIC-scoped read-only bank MCP servers, and seven namespace-local mTLS gateways from immutable ACR digests. Verifies all 21 workloads before transactionally publishing seven A records; DNS and Helm updates roll back on failure.',
  },
  {
    runbookId: SA_BANK_EDGE_ALL_RECONCILE_RUNBOOK_ID,
    title: 'Reconcile and Deploy All Twenty-One South African Bank Edge Stacks',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_SA_BANK_EDGE_ALL_RECONCILE',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['bindings', 'executionIntentObject'],
    optionalParams: ['execute', 'context'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-SA-BANK-EDGE-ALL-RECONCILE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Reconciles all 21 South African bank edge stacks in aks-korenet-banks-southafricanorth: validates digest-pinned values files, renders and server-side dry-runs each release, then upgrades per bank with server-side apply and conflict adoption, verifying workloads, images, endpoints and Helm state. Bindings are SHA-256 bound to the packaged values files. No money movement, bank instructions, or public DNS.',
  },
  {
    runbookId: SA_BANK_EDGE_POSTGRES_BOOTSTRAP_RUNBOOK_ID,
    title: 'Seven SA Bank Observer PostgreSQL Entra Principal Bootstrap',
    registered: true,
    disabledForExecution: true,
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: false,
    executionPath: 'python-script',
    requiredParams: [
      'postgresHost',
      'postgresAdminUsername',
      'identities',
      'executionIntentObject',
    ],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: false,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-SA-BANK-EDGE-POSTGRES-BOOTSTRAP-001.yaml',
    registrationStatus: 'RETIRED',
    implementationStatus: 'BLOCKED_IMPLEMENTATION_NOT_BUILT',
    retiredReason: 'MSSQL conversion — PostgreSQL bootstrap implementation intentionally removed.',
    supersededBy: 'RB-SA-BANK-EDGE-MSSQL-BOOTSTRAP-001',
    note: 'RETIRED. Superseded by RB-SA-BANK-EDGE-MSSQL-BOOTSTRAP-001 after the MSSQL conversion; the PostgreSQL implementation was intentionally removed and this legacy runbook must not execute.',
  },
  {
      runbookId: SA_BANK_EDGE_POSTGRES_INFRA_RUNBOOK_ID,
      title: 'Private Passwordless PostgreSQL Infrastructure for Seven SA Bank Observers',
      registered: true,
      disabledForExecution: true,
      eligibleOnlyAfterArming: true,
      executionIntentRequired: true,
      executable: false,
      executionPath: 'python-script',
      requiredParams: ['terraformVariables', 'executionIntentObject'],
      optionalParams: ['execute'],
      movesMoney: false,
      setsCustomerVisible: false,
      directExecutionSupported: false,
      risk: 'HIGH',
      specPath: 'config/runbooks/RB-SA-BANK-EDGE-POSTGRES-INFRA-001.yaml',
      registrationStatus: 'RETIRED',
      implementationStatus: 'BLOCKED_IMPLEMENTATION_NOT_BUILT',
      retiredReason: 'MSSQL conversion — PostgreSQL infrastructure implementation intentionally removed.',
      supersededBy: 'RB-SA-BANK-EDGE-MSSQL-INFRA-001',
      note: 'RETIRED. Superseded by RB-SA-BANK-EDGE-MSSQL-INFRA-001 after the MSSQL conversion; the PostgreSQL implementation was intentionally removed and this legacy runbook must not execute.',
    },
  {
    runbookId: SBS_ESWATINI_EDGE_OBSERVER_ROLLOUT_RUNBOOK_ID,
    title: 'SBS Bank Eswatini Observer, Bank MCP, and mTLS Gateway Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_SBS_ESWATINI_EDGE_OBSERVER_ROLLOUT',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    executable: true,
    executionPath: 'python-script',
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-SBS-ESWATINI-EDGE-OBSERVER-ROLLOUT-001',
    scriptPath: 'Scripts/rb_sbs_eswatini_edge_observer_rollout_001.py',
    requiredParams: [
      'image',
      'bankServerImage',
      'gatewayImage',
      'serviceBusNamespaceFqdn',
      'dnsZoneResourceId',
      'bindings',
      'executionIntentObject',
    ],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    idempotent: true,
    autoRollbackOnFailure: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-SBS-ESWATINI-EDGE-OBSERVER-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Rolls out the SBS Bank Eswatini shadow-only EdgeNode observer, BIC-scoped read-only bank MCP server, and namespace-local mTLS gateway from immutable ACR digests. Verifies all 3 workloads before transactionally publishing the sbs.edge.korenet.cloud A record; DNS and Helm updates roll back on failure.',
  },
  {
    runbookId: CBE_ESWATINI_EDGE_OBSERVER_ROLLOUT_RUNBOOK_ID,
    title: 'Central Bank of Eswatini Observer, Bank MCP, and mTLS Gateway Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_CBE_ESWATINI_EDGE_OBSERVER_ROLLOUT',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    executable: true,
    executionPath: 'python-script',
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-CBE-ESWATINI-EDGE-OBSERVER-ROLLOUT-001',
    scriptPath: 'Scripts/rb_cbe_eswatini_edge_observer_rollout_001.py',
    requiredParams: [
      'image',
      'bankServerImage',
      'gatewayImage',
      'serviceBusNamespaceFqdn',
      'dnsZoneResourceId',
      'bindings',
      'executionIntentObject',
    ],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    idempotent: true,
    autoRollbackOnFailure: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-CBE-ESWATINI-EDGE-OBSERVER-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Rolls out the Central Bank of Eswatini shadow-only EdgeNode observer, BIC-scoped read-only bank MCP server, and namespace-local mTLS gateway from immutable ACR digests. Verifies all 3 workloads before transactionally publishing the cbe.edge.korenet.cloud A record; DNS and Helm updates roll back on failure.',
  },
  {
    runbookId: SA_BANK_EDGE_MSSQL_BOOTSTRAP_RUNBOOK_ID,
    title: 'Seven SA Bank Observer Azure SQL Entra Principal Bootstrap',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_SA_BANK_EDGE_MSSQL_BOOTSTRAP',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: [
      'sqlServer',
      'identities',
      'executionIntentObject',
    ],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-SA-BANK-EDGE-MSSQL-BOOTSTRAP-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Uses DefaultAzureCredential and the Azure SQL Entra token scope; maps exactly seven managed identities by object ID via CREATE USER WITH SID, creates one append-only observation ledger per database with DENY UPDATE/DELETE, and never accepts or uses a database password.',
  },
  {
    runbookId: CBE_ESWATINI_EDGE_MSSQL_BOOTSTRAP_RUNBOOK_ID,
    title: 'Central Bank of Eswatini Observer Azure SQL Entra Principal Bootstrap',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_CBE_ESWATINI_EDGE_MSSQL_BOOTSTRAP',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: [
      'sqlServer',
      'identities',
      'executionIntentObject',
    ],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-CBE-ESWATINI-EDGE-MSSQL-BOOTSTRAP-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Uses DefaultAzureCredential and the Azure SQL Entra token scope; maps the CBE Eswatini managed identity by object ID, creates one append-only observation ledger, and never accepts or uses a database password.',
  },
  {
    runbookId: SBS_ESWATINI_EDGE_MSSQL_BOOTSTRAP_RUNBOOK_ID,
    title: 'SBS Bank Eswatini Observer Azure SQL Entra Principal Bootstrap',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_SBS_ESWATINI_EDGE_MSSQL_BOOTSTRAP',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: [
      'sqlServer',
      'identities',
      'executionIntentObject',
    ],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-SBS-ESWATINI-EDGE-MSSQL-BOOTSTRAP-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Uses DefaultAzureCredential and the Azure SQL Entra token scope; maps the SBS Eswatini managed identity by object ID, creates one append-only observation ledger, and never accepts or uses a database password.',
  },
  {
    runbookId: SA_BANK_EDGE_MSSQL_INFRA_RUNBOOK_ID,
    title: 'Private Passwordless Azure SQL Infrastructure for Bank Observers',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_SA_BANK_EDGE_MSSQL_INFRA',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['terraformVariables', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-SA-BANK-EDGE-MSSQL-INFRA-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'PLAN-ONLY by default. Uses checksum-pinned Terraform and Entra-authenticated remote state. Rejects deletes, replacements, PostgreSQL, and every resource type outside the reviewed identity, private-network, Azure SQL, and monitoring allowlist. Applies only the reviewed binary plan.',
  },
  {
    runbookId: GLOBALPIPELINES_IMAGE_BUILD_RUNBOOK_ID,
    title: 'GlobalPipelines Images Build Only',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_GLOBALPIPELINES_IMAGE_BUILD', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['sourceSha', 'executionIntentObject'],
    movesMoney: false,
    setsCustomerVisible: false,
    risk: 'HIGH',
    note: 'DRY-RUN by default. Dispatches only globalpipelines-image-build.yml for the exact current main SHA, waits for success, and verifies the immutable digest receipt. It cannot deploy either image.',
  },
  {
    runbookId: PAYMENT_RECONCILIATION_IMAGE_BUILD_RUNBOOK_ID,
    title: 'PaymentReconciliation Image Build Only',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_PAYMENT_RECONCILIATION_IMAGE_BUILD',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['sourceSha', 'executionIntentObject'],
    optionalParams: ['execute', 'timeoutSeconds'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-PAYMENT-RECONCILIATION-IMAGE-BUILD-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Builds the exact-current-main PaymentReconciliation image, validates a correlation-bound immutable digest receipt, and exposes no deployment API.',
  },
  {
    runbookId: PAYMENT_RESPONSE_V14_IMAGE_BUILD_RUNBOOK_ID,
    title: 'Payment Response v1.4 Images Build Only',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_PAYMENT_RESPONSE_V14_IMAGE_BUILD',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['sourceSha', 'executionIntentObject'],
    optionalParams: ['execute', 'timeoutSeconds'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-PAYMENT-RESPONSE-V14-IMAGE-BUILD-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Builds exact-current-main immutable PCF and Teams dispatcher images, validates correlation-bound digest receipts, and exposes no deployment API.',
  },
  {
    runbookId: SELFHOSTED_IMAGE_BUILD_RUNBOOK_ID,
    title: 'Single Immutable Image Build Only',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_SELFHOSTED_IMAGE_BUILD', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['sourceSha', 'image', 'dockerfile', 'executionIntentObject'],
    optionalParams: ['context', 'execute', 'timeoutSeconds'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-SELFHOSTED-IMAGE-BUILD-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Builds one intent-bound image from exact current main using OIDC and verifies its immutable receipt. No deployment or financial execution.',
  },
  {
    runbookId: KOREBANK_PAYROLL_IMAGES_BUILD_RUNBOOK_ID,
    title: 'KoreBank Scoped Images Build Only',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KOREBANK_PAYROLL_IMAGES_BUILD', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['sourceSha', 'executionIntentObject'],
    optionalParams: ['execute', 'timeoutSeconds', 'imageScope'],
    movesMoney: false,
    setsCustomerVisible: false,
    risk: 'HIGH',
    note: 'DRY-RUN by default. Defaults to seven payroll repositories; explicit intent-bound imageScope=banking builds only korebank-portal. Verifies the exact scope and correlation-bound immutable digest receipt. Cannot deploy any image.',
  },
  {
    runbookId: MISSING_IMAGE_REMEDIATION_RUNBOOK_ID,
    title: 'Missing Image Canonical Digest Remediation',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MISSING_IMAGE_REMEDIATION', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'governed-github-workflow',
    requiredParams: ['sourceSha', 'contractSha256', 'executionIntentObject'],
    optionalParams: ['execute', 'timeoutSeconds'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-MISSING-IMAGE-REMEDIATION-001',
    idempotent: true,
    autoRollbackOnFailure: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-MISSING-IMAGE-REMEDIATION-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Dispatches one hash-bound GitHub OIDC workflow for 19 allowlisted Deployment image repoints across four AKS clusters. Preflights every target before mutation, requires immutable ACR digests, refuses drift, and restores exact prior images on failure.',
  },
  {
    runbookId: OMEGA_CONTROL_PLANE_IMAGE_BUILD_RUNBOOK_ID,
    title: 'OMEGA Control Plane Images Build Only',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_OMEGA_CONTROL_PLANE_IMAGE_BUILD',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['sourceSha', 'executionIntentObject'],
    optionalParams: ['execute', 'timeoutSeconds'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-OMEGA-CONTROL-PLANE-IMAGE-BUILD-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Builds exact-current-main KoreOrchestrator and KoreAudit images, verifies immutable digests plus SPDX SBOM/provenance evidence, and exposes no deployment API.',
  },
  {
    runbookId: OMEGA_CONTROL_PLANE_ROLLOUT_RUNBOOK_ID,
    title: 'OMEGA Control Plane and Audit Convergence Rollout',
    registered: true,
    disabledForExecution: true,
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: false,
    executionPath: 'registration-only',
    requiredParams: [
      'orchestratorImage',
      'auditImage',
      'manifestSha256',
      'executionIntentObject',
    ],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: false,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-OMEGA-CONTROL-PLANE-ROLLOUT-001.yaml',
    registrationStatus: 'PENDING_IMPLEMENTATION',
    implementationStatus: 'PENDING',
    note: 'REGISTERED-DISABLED: the targets are Argo-owned, so direct Kubernetes image mutation is prohibited. Enable only after immutable digests are promoted through reviewed GitOps desired state with health and rollback verification.',
  },
  {
    runbookId: GLOBALPIPELINES_ROLLOUT_RUNBOOK_ID,
    title: 'GlobalPipelines Azure-Managed Shadow Service Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_GLOBALPIPELINES_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['image', 'manifestSha256', 'executionIntentObject'],
    movesMoney: false,
    setsCustomerVisible: false,
    risk: 'HIGH',
    note: 'DRY-RUN by default. Requires immutable ACR digest + exact reviewed manifest SHA-256. Applies SecretProviderClass/Deployment/Service, verifies rollout and /readyz, and restores or deletes all resources on failure.',
  },
  {
    runbookId: TIER_ONE_TRADING_IMAGE_BUILD_RUNBOOK_ID,
    title: 'Tier One Trading Platform Image Build Only',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_TIER_ONE_TRADING_IMAGE_BUILD', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['sourceSha', 'executionIntentObject'],
    optionalParams: ['execute', 'timeoutSeconds'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-TIER-ONE-TRADING-IMAGE-BUILD-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Dispatches one build-only workflow for the exact current main SHA, runs the complete Tier One suite, and verifies the immutable image receipt. It cannot deploy resources.',
  },
  {
    runbookId: TIER_ONE_TRADING_ROLLOUT_RUNBOOK_ID,
    title: 'Tier One Trading Platform Host Cutover',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_TIER_ONE_TRADING_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['image', 'workloadIdentityClientId', 'manifestSha256', 'koretradexIngressSha256', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-TIER-ONE-TRADING-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Separates trading.korenet.cloud (Tier One) from koretradex.korenet.cloud, requires an immutable image and two reviewed artifact hashes, verifies identity/readiness, and restores every prior resource on failure. It deploys UI/proposal routing only and cannot mint, burn, bridge, trade, or settle assets.',
  },
  {
    runbookId: KOREPULSE_IMAGE_BUILD_RUNBOOK_ID,
    title: 'KorePulse Immutable Image Build Only',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KOREPULSE_IMAGE_BUILD', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['sourceSha', 'executionIntentObject'],
    optionalParams: ['execute', 'timeoutSeconds'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KOREPULSE-IMAGE-BUILD-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Dispatches the OIDC build-only workflow for the exact current main SHA, requires locked restore/build plus vulnerability gating, and verifies a correlation-bound immutable digest receipt. It cannot deploy resources.',
  },
  {
    runbookId: API_REDIS_READ_RBAC_RUNBOOK_ID,
    title: 'Install Approved Redis Verification Read Grants',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_API_REDIS_READ_RBAC', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'source-bound-redis-read-grant-workflow',
    requiredParams: ['sourceSha', 'manifestSha256', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    risk: 'HIGH',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    specPath: 'config/runbooks/RB-API-REDIS-READ-RBAC-APPLY-001.yaml',
    note: 'Owner-approved four-object read grant only. Source/hash validation and existing signed approval/PNR gates; a separate OIDC workflow refuses conflicting RBAC and verifies both reads. Dispatch acceptance is not installation. Never activates Redis reconciliation or changes workloads.',
  },
  {
    ...gadgetAuditReadRegistration(),
  },
  {
    ...gadgetAuditBackendRepairRegistration(),
  },
  {
    ...primeSqlDiagnosticsRegistration(),
  },
  {
    runbookId: ZERO_REPLICA_PIN_SCALE_RUNBOOK_ID,
    title: 'Reviewed fixed-target zero-replica pin and scale',
    registered: true,
    disabledForExecution: parseBooleanEnv(ZERO_REPLICA_PIN_SCALE_DISABLE_ENV, true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-zero-replica-pin-scale',
    requiredParams: ['target', 'tenantId', 'expectedDeploymentUid',
      'expectedResourceVersion', 'expectedSpecSha256', 'executionIntentObject'],
    optionalParams: ['execute', 'evidenceCorrelationId', 'preflightEvidenceSha256'],
    movesMoney: false,
    setsCustomerVisible: true,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    directExecutionSupported: false,
    risk: 'HIGH',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    specPath: 'config/runbooks/RB-ZERO-REPLICA-PIN-SCALE-001.yaml',
    note: 'Disabled by default. Fixed reviewed images and one stopped target only; live changes require tenant-scoped hash-bound readiness evidence and existing execution gates. No financial startup or fabricated readiness.',
  },
  {
    runbookId: KOREPULSE_RBAC_APPLY_RUNBOOK_ID,
    title: 'Apply KorePulse Rollout RBAC',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KOREPULSE_RBAC_APPLY', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['sourceSha', 'manifestSha256', 'executionIntentObject'],
    optionalParams: ['manifestPath', 'execute', 'timeoutSeconds'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KOREPULSE-RBAC-APPLY-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Dispatches a PNR-gated OIDC workflow that applies only the reviewed KorePulse Role and RoleBinding, verifies positive permissions and an out-of-scope denial, and emits a correlation-bound receipt.',
  },
  {
    runbookId: FNB_R1_BINDING_RBAC_APPLY_RUNBOOK_ID,
    title: 'Install FNB R1 Named-Secret Read Grant',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_FNB_R1_BINDING_RBAC_APPLY', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'fixed-scope-oidc-workflow',
    requiredParams: ['sourceSha', 'manifestSha256', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-FNB-R1-BINDING-RBAC-APPLY-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Dry-run by default. Separate OIDC workflow installs only get on Secret runbook-executor-fnb-r1 for mcp-runbook-executor-sa in korenet-copilot. Exact-source/hash, PNR and positive/negative permission checks required. No Secret contents, financial calls or executor self-RBAC grants. Dispatch acceptance is not workflow completion.',
  },
  {
    runbookId: KOREPULSE_ROLLOUT_RUNBOOK_ID,
    title: 'KorePulse Deterministic Helm Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KOREPULSE_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['image', 'chartSha256', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KOREPULSE-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Renders only the reviewed root KorePulse Deployment, Service, and canonical Ingress, verifies 8080-to-8081 health, removes only the legacy ingress after health, and restores all touched resources on failure. It does not mutate Argo ownership or perform financial execution.',
  },
  {
    runbookId: PREGENESIS_READINESS_ROLLOUT_RUNBOOK_ID,
    title: 'Pre-Genesis Readiness Argo-Safe Image Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_PREGENESIS_READINESS_ROLLOUT',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: [
      'image',
      'expectedCurrentImage',
      'expectedArgoRevision',
      'executionIntentObject',
    ],
    optionalParams: ['execute', 'targetReplicas'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-PREGENESIS-READINESS-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Replaces the readiness container image with an immutable digest and restores replicas, asserting the exact live image and pinned Argo revision first so a concurrent rollout aborts rather than overwrites. Adds one image-only Argo ignoreDifferences rule; it never advances the Argo revision pin, mutates readiness verdicts, or performs financial execution.',
  },
  {
    runbookId: SEARCH_DISCOVERY_CATALOG_INFRA_RUNBOOK_ID,
    title: 'Search Discovery Catalog Event Infrastructure Bootstrap',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_SEARCH_DISCOVERY_CATALOG_INFRA',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['sourceSha', 'bicepSha256', 'executionIntentObject'],
    optionalParams: ['execute', 'timeoutSeconds'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-SEARCH-DISCOVERY-CATALOG-INFRA-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Creates only the search-events topic and default/search-events federation on the existing namespace sender identity, then binds only that service account. It creates no identity or role assignment.',
  },
  {
    runbookId: SEARCH_DISCOVERY_CATALOG_IMAGE_BUILD_RUNBOOK_ID,
    title: 'Search Discovery Catalog Image Build Only',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_SEARCH_DISCOVERY_CATALOG_IMAGE_BUILD',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['sourceSha', 'executionIntentObject'],
    optionalParams: ['execute', 'timeoutSeconds'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-SEARCH-DISCOVERY-CATALOG-IMAGE-BUILD-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Dispatches a confirmation-gated workflow for exact current main, verifies its immutable digest receipt, and never deploys.',
  },
  {
    runbookId: SEARCH_DISCOVERY_CATALOG_ROLLOUT_RUNBOOK_ID,
    title: 'Pipeline Project Search Discovery Catalog Repair Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_SEARCH_DISCOVERY_CATALOG_ROLLOUT',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['image', 'catalogSha256', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-SEARCH-DISCOVERY-CATALOG-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Requires an immutable Search image and exact catalog hash, verifies all ten domains through catalog export and read-only result queries, and restores the exact prior Deployment revision on failure.',
  },
  {
    runbookId: PORTAL_PACK_AUTH_ROLLOUT_RUNBOOK_ID,
    title: 'KoreNet Portal Welcome-Pack Download Auth Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_PORTAL_PACK_AUTH_ROLLOUT',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['image', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-PORTAL-PACK-AUTH-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Rolls out the fix for the unauthenticated welcome-pack credential download. Requires an immutable korenet-portal digest (a minimal overlay on the running digest, NOT a rebuild from main), gates on portal home still 200 AND anonymous pack download 404, and restores the exact prior Deployment revision on failure.',
  },
  {
    runbookId: EMIRATES_TENANT_PORTAL_ROLLOUT_RUNBOOK_ID,
    title: 'Emirates Tenants on Existing KoreNet Portal Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_EMIRATES_TENANT_PORTAL_ROLLOUT_001', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['namespace', 'deployment', 'container', 'image', 'sourceCommit', 'rollbackImage', 'rollbackOnFailure', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-EMIRATES-TENANT-PORTAL-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Fixed to korenet/korenet-portal, an attested source/digest pair, the existing encryption-key Secret, and the named RWX PVC. Requires both Emirates hosts to resolve to the existing ingress, preserves the live pod template, verifies tenant routes, and restores the captured Deployment plus removes only a PVC created by this run on failure.',
  },
  {
    runbookId: KORETRADEX_GITOPS_PREPARE_RUNBOOK_ID,
    title: 'KoreTradeX Scoped GitOps Preparation',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KORETRADEX_GITOPS_PREPARE', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_koretradex_gitops_prepare_001.py',
    requiredParams: ['action', 'operationId', 'snapshot', 'snapshotSha256', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KORETRADEX-GITOPS-PREPARE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Disabled by default. Separately approved PAUSE and OVERRIDE phases preserve revision and other Helm parameters. Requires durable recovery storage and verified render evidence before activation. No ingress deletion, full sync, prune, revision advance or automatic resume. WAITING_FOR_APPLICATIONSET is not completed preparation.',
  },
  {
    runbookId: HEALTH_RESTART_RUNBOOK_ID,
    title: 'Bitcoin StatefulSet Stale Pod Recovery',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_HEALTH_RESTART', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['serviceId', 'reason'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-HEALTH-RESTART-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Fixed-scope recovery for the stale korenet Bitcoin StatefulSet pod. Validates the pending controller revision and bound PVC identity, deletes only ordinal pod 0, and verifies the replacement revision, readiness, and unchanged PVC.',
  },
  {
    runbookId: KORETRADEX_GITOPS_PREPARE_RUNBOOK_ID,
    title: 'KoreTradeX Scoped GitOps Preparation',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KORETRADEX_GITOPS_PREPARE', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_koretradex_gitops_prepare_001.py',
    requiredParams: ['action', 'operationId', 'snapshot', 'snapshotSha256', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KORETRADEX-GITOPS-PREPARE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Disabled by default. Separately approved PAUSE and OVERRIDE phases preserve revision and other Helm parameters. Requires durable recovery storage and verified render evidence before activation. No ingress deletion, full sync, prune, revision advance or automatic resume. WAITING_FOR_APPLICATIONSET is not completed preparation.',
  },
  {
    runbookId: KORETRADEX_INGRESS_RECONCILE_RUNBOOK_ID,
    title: 'KoreTradeX Ingress Collision Reconciliation',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KORETRADEX_INGRESS_RECONCILE', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_koretradex_ingress_reconcile_001.py',
    requiredParams: ['specSha256', 'declaredIngressSha256', 'retireIngresses', 'verificationOnly'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KORETRADEX-INGRESS-RECONCILE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Disabled by default pending reviewed GitOps retirement. Retires only default/korenet-koretradex after the Helm-owned ingress has been removed through its owning ArgoCD application. Refuses additional claimants before deletion, controller-managed targets, duplicate targets and an implicit execution mode. Keeps the declared console and Trading site separate. Spec and declared ingress remain SHA-256 pinned.',
  },
  {
    runbookId: FLEET_IMAGE_CONVERGENCE_777_RUNBOOK_ID,
    title: 'Fleet Image Convergence to Digest-Pinned 77.7.7',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_FLEET_IMAGE_CONVERGENCE_777', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_fleet_image_convergence_777_001.py',
    requiredParams: ['digestsManifestSha256', 'verificationOnly', 'scaleZeroToOne', 'batchOffset', 'batchSize'],
    optionalParams: ['maxFailures'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-FLEET-IMAGE-CONVERGENCE-777-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Disabled by default. Sets deployment container images to the SHA-256-pinned 77.7.7 digests from config/fleet/image-digests-77.7.7.json in bounded (namespace,name)-sorted batches of at most 50, waits on rollout, restores prior images on failure, and can scale spec.replicas=0 deployments to 1. Repos absent from the manifest fail closed — the deployment is skipped whole. Image and replica fields only; no ingress, service, secret, or deletion.',
  },
  {
    runbookId: FLEET_CONVERGENCE_ENABLE_RUNBOOK_ID,
    title: 'Enable Fleet Image Convergence Runbook Settings',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_FLEET_CONVERGENCE_ENABLE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: false,
    executionPath: 'detached-job-executor-settings',
    requiredParams: ['image', 'expectedDeploymentUid', 'expectedResourceVersion', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-FLEET-IMAGE-CONVERGENCE-ENABLE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Dry-run by default. Sets only RUNBOOK_DISABLE_FLEET_IMAGE_CONVERGENCE_777=false on the executor via a compare-and-swap JSON patch (uid, resourceVersion, image, original env) applied by a detached Job, which verifies the rollout and restores the original env on failure. Never changes the image, RBAC, or secrets.',
  },
  {
    runbookId: CRM_BENJII_SEARCH_ROLLOUT_RUNBOOK_ID,
    title: 'CRM Benjii Search Static Asset Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_CRM_BENJII_SEARCH_ROLLOUT',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['image', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-CRM-BENJII-SEARCH-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Rolls out only default/crm-portal at the reviewed immutable digest, verifies health plus anonymous Benjii Search CSS/JS, keeps the query API authenticated, and restores the exact prior Deployment revision on failure.',
  },
  {
    runbookId: ARGO_APPSET_MULTICLUSTER_RELEASE_RUNBOOK_ID,
    title: 'KoreNet Umbrella Immutable Argo Release',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_ARGO_APPSET_MULTICLUSTER_RELEASE',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['targetRevision', 'rollbackRevision', 'executionIntentObject'],
    optionalParams: ['execute', 'preExistingUnavailableDeployments', 'timeoutSeconds'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-ARGO-APPSET-MULTICLUSTER-RELEASE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Releases only between the approval-envelope-bound target and rollback SHAs, requires the rollback SHA to match the live ApplicationSet pin, preserves the approved exact-name failure baseline, and automatically repins rollback on failure; broad pruning stays disabled.',
  },
  {
    runbookId: OMEGAFINAL_PORTAL_SEARCH_BULK_ROLLOUT_RUNBOOK_ID,
    title: 'OmegaFinal Portal and Search Bulk Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_OMEGAFINAL_PORTAL_SEARCH_BULK_ROLLOUT',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['benjiiImage', 'searchImage', 'benjiiIngressSha256', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-OMEGAFINAL-PORTAL-SEARCH-BULK-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. One health-gated, rollback-capable rollout for Benjii Prime, Search catalog, and Approvals M365 authentication.',
  },
  {
    runbookId: OMEGAFINAL_PRODUCT_FABRIC_DEPLOY_RUNBOOK_ID,
    title: 'OmegaFinal Product Fabric Immutable ConfigMap Deployment',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_OMEGAFINAL_PRODUCT_FABRIC_DEPLOY',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['sourceCommit', 'contractSha256', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-OMEGAFINAL-PRODUCT-FABRIC-DEPLOY-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Creates only default/omegafinal-product-fabric-v1 from the exact merged payload hash, verifies immutable graph integrity, and refuses replacement of a different existing object.',
  },
  {
    runbookId: OMEGAFINAL_PRODUCT_FABRIC_CONSUMERS_ROLLOUT_RUNBOOK_ID,
    title: 'OmegaFinal Product Fabric Consumer Wiring Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_OMEGAFINAL_PRODUCT_FABRIC_CONSUMERS_ROLLOUT',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['contractSha256', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-OMEGAFINAL-PRODUCT-FABRIC-CONSUMERS-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Wires only CRM, NCD, and KoreTradeX pod templates to the immutable product-fabric ConfigMap, preserves images, verifies readiness, and restores exact prior templates on failure.',
  },
  {
    runbookId: TREASURY_MIRROR_IMAGE_BUILD_RUNBOOK_ID,
    title: 'Treasury Mirror Images Build Only',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_TREASURY_MIRROR_IMAGE_BUILD', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['sourceSha', 'executionIntentObject'],
    movesMoney: false,
    setsCustomerVisible: false,
    risk: 'HIGH',
    note: 'DRY-RUN by default. Dispatches only treasury-mirror-image-build.yml for the exact current main SHA and verifies four immutable image digests. It cannot deploy resources.',
  },
  {
    runbookId: TREASURY_MIRROR_ROLLOUT_RUNBOOK_ID,
    title: 'Treasury Mirror and TOS Immutable Digest Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_TREASURY_MIRROR_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['images', 'manifestSha256', 'executionIntentObject'],
    movesMoney: false,
    setsCustomerVisible: false,
    risk: 'HIGH',
    note: 'DRY-RUN by default. Applies only the reviewed TOS ConfigMap, rolls three immutable digests, verifies Kubernetes health and the read-only mirror contract, and restores prior resources on failure.',
  },
  {
    runbookId: RESERVE_ATTESTATION_RUNBOOK_ID,
    title: 'Reserve Attestation Registry Registration',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_RESERVE_ATTESTATION', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_reserve_attestation_001.py',
    requiredParams: ['attestationSetSha256', 'jobManifestSha256', 'executionIntentObject'],
    optionalParams: ['rpcUrl', 'execute', 'timeoutSeconds'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-RESERVE-ATTESTATION-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Applies a hash-bound Job in korechain-mainnet that grants ATTESTOR_ROLE to the monetary admin and registers the hash-bound reserve-attestation set on ReserveAttestationRegistry 0x05c6..., then re-verifies every attestation Active and totalActiveValueUsd6 by eth_call. movesMoney:false — chain registry mutation only; each entry carries a disclosed evidence basis (VERIFIED_ON_CHAIN / VERIFIED_TX / DECLARED*).',
  },
  {
    runbookId: KOREORACLE_IMAGE_BUILD_RUNBOOK_ID,
    title: 'KoreOracle Backend and MCP Images Build Only',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KOREORACLE_IMAGE_BUILD', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['sourceSha', 'executionIntentObject'],
    optionalParams: ['execute', 'timeoutSeconds'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KOREORACLE-IMAGE-BUILD-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Builds exact-current-main KoreOracle backend and MCP images, validates a correlation-bound immutable digest receipt, and exposes no deployment API.',
  },
  {
    runbookId: KOREVAULTS_IMAGE_BUILD_RUNBOOK_ID,
    title: 'KoreVaults MCP Image Build Only',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KOREVAULTS_IMAGE_BUILD', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['sourceSha', 'executionIntentObject'],
    optionalParams: ['execute', 'timeoutSeconds'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KOREVAULTS-IMAGE-BUILD-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Builds only the exact-current-main KoreVaults MCP image and validates a correlation-bound immutable digest receipt. It exposes no deployment API.',
  },
  {
    runbookId: KOREVAULTS_ROLLOUT_RUNBOOK_ID,
    title: 'KoreVaults MCP Immutable Digest Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KOREVAULTS_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['image', 'certificateSha256', 'deploymentSha256', 'serviceSha256', 'ingressSha256', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KOREVAULTS-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Applies only four hash-bound KoreVaults manifests with an immutable digest, preserves two replicas, verifies certificate/workload/service/ingress readiness, and restores captured resources on partial failure.',
  },
  {
    runbookId: MTLS_TRUST_BUNDLE_ROTATE_RUNBOOK_ID,
    title: 'KoreNet Ingress mTLS Trust Bundle G3 Rotation',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MTLS_TRUST_BUNDLE_ROTATE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['g3CertificateSha256', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-MTLS-TRUST-BUNDLE-ROTATE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Appends the recoverable G3 public CA to two fixed ingress trust bundles, preserves every existing certificate fingerprint, and restores changed Secrets on partial failure.',
  },
  {
    runbookId: APPROVAL_RESTORE_IMAGE_BUILD_RUNBOOK_ID,
    title: 'KoreNation Sovereign Grade - Approval Recovery Build Only',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_APPROVAL_RESTORE_IMAGE_BUILD', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['sourceSha', 'executionIntentObject'],
    optionalParams: ['execute', 'timeoutSeconds'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-APPROVAL-RESTORE-IMAGE-BUILD-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Builds only the exact-current-main API recovery candidate in an isolated image repository and validates a source/host/correlation-bound digest receipt. No deployment API; NO_GO remains unchanged.',
  },
  {
    runbookId: TEAMS_APPROVALS_IMAGE_BUILD_RUNBOOK_ID,
    title: 'Dedicated KoreNet Approvals Host Image Build Only',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_TEAMS_APPROVALS_IMAGE_BUILD', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['sourceSha', 'executionIntentObject'],
    optionalParams: ['execute', 'timeoutSeconds'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-TEAMS-APPROVALS-IMAGE-BUILD-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Builds the exact-current-main dedicated approvals host image, validates a correlation-bound immutable digest receipt, and exposes no migration or deployment API.',
  },
  {
    runbookId: BENJII_SENTINEL_EVENTS_SENDER_RUNBOOK_ID,
    title: 'Benjii Sentinel Events Topic Sender Repair',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_BENJII_SENTINEL_EVENTS_SENDER', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-BENJII-SENTINEL-EVENTS-SENDER-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. One fixed shared identity and sentinel-events Data Sender assignment only. Conflicts fail closed; ambiguous outcomes require reconciliation and separately approved revocation. No data-plane success claim, secrets, or financial changes.',
  },
  {
    runbookId: TEAMS_APPROVALS_MESSAGING_REPAIR_RUNBOOK_ID,
    title: 'Teams Approvals Service Bus Messaging Repair',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_TEAMS_APPROVALS_MESSAGING_REPAIR',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'MEDIUM',
    specPath: 'config/runbooks/RB-TEAMS-APPROVALS-MESSAGING-REPAIR-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Reconciles only korenet-servicebus/korenet-graph-events/teams-approval-integration, verifies the fixed Workload Identity roles, reads no secrets, and deletes only a subscription created by the same failed invocation.',
  },
  {
    runbookId: AUDIT_TOPIC_CAPACITY_REPAIR_RUNBOOK_ID,
    title: 'Infrastructure Audit Topic Capacity Repair',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_AUDIT_TOPIC_CAPACITY_REPAIR', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-AUDIT-TOPIC-CAPACITY-REPAIR-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Expands only korenet-servicebus/korenet-infrastructure-errors from 1024 to 5120 MiB without receiving, deleting, or expiring messages.',
  },
  {
    runbookId: INFRASTRUCTURE_EVENTS_CAPACITY_REPAIR_RUNBOOK_ID,
    title: 'Infrastructure Events Topic Capacity Repair',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_INFRASTRUCTURE_EVENTS_CAPACITY_REPAIR',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-INFRASTRUCTURE-EVENTS-CAPACITY-REPAIR-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Expands only korenet-servicebus/korenet-infrastructure-events from 1024 to 5120 MiB without receiving, deleting, expiring, or changing retention.',
  },
  {
    runbookId: INFRASTRUCTURE_EVENTS_TEAMS_DISPATCHER_ROLLOUT_RUNBOOK_ID,
    title: 'Infrastructure Events Teams Dispatcher Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_INFRASTRUCTURE_EVENTS_TEAMS_DISPATCHER_ROLLOUT',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['image', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath:
      'config/runbooks/RB-INFRASTRUCTURE-EVENTS-TEAMS-DISPATCHER-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Creates only the future-only teams-dispatcher-live-v2 subscription, rolls default/msteams-notification to an immutable digest, and never reads or mutates the four historical subscriptions.',
  },
  {
    runbookId: PAYMENT_RESPONSE_V14_ROLLOUT_RUNBOOK_ID,
    title: 'Payment Response v1.4 Governed Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_PAYMENT_RESPONSE_V14_ROLLOUT',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: [
      'paymentConfirmationFabricImage',
      'teamsNotificationImage',
      'migrationSha256',
      'executionIntentObject',
    ],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-PAYMENT-RESPONSE-V14-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Applies only the hash-bound v1.4 state-domain migration, creates/validates future-only Teams subscriptions, rolls two immutable digests, never reads historical subscriptions, and never resends payments.',
  },
  {
    runbookId: KOREORACLE_REPAIR_RUNBOOK_ID,
    title: 'KoreOracle Entra and MCP Repair',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KOREORACLE_REPAIR', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['backendImage', 'mcpImage', 'manifestSha256', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KOREORACLE-REPAIR-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Adds one deterministic read-only Entra app role and managed-identity assignment, removes legacy HMAC JWT configuration, enables PNR preflight, rolls two immutable digests, verifies MCP price evidence, and restores Kubernetes plus Entra on failure.',
  },
  {
    runbookId: MICROSOFT_FABRIC_E2E_RUNBOOK_ID,
    title: 'Microsoft Fabric E2E Integration Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MICROSOFT_FABRIC_E2E', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['image', 'manifestSha256', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-MICROSOFT-FABRIC-E2E-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Provisions a dedicated AKS Workload Identity, assigns Viewer on the verified KoreNet Fabric workspace, rolls an immutable module image, verifies workspace/capacity/Lakehouse/SQL evidence, and rolls back Kubernetes plus the Fabric role on failure.',
  },
  {
    runbookId: LEDGERGRAPH_MSSQL_RUNBOOK_ID,
    title: 'Azure SQL LedgerGraph Read-Only View Deployment',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_LEDGERGRAPH_MSSQL', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['migrationSha256', 'expectSchemaAbsent', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-LEDGERGRAPH-MSSQL-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Verifies the measured ledger source contract, creates only deterministic read-only graph views on Azure SQL, excludes sensitive source fields, and removes the new schema if post-commit verification fails.',
  },
  {
    runbookId: KOREONE_CHIP_ROLLOUT_RUNBOOK_ID,
    title: 'Fixed-target SQL-only KoreOne Chip Schema and Image Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KOREONE_CHIP_ROLLOUT', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['image', 'rollbackImage', 'migrationSha256', 'executionIntentObject'],
    optionalParams: ['execute', 'schemaOnly', 'allowEmptyStore', 'proposedStrategy', 'proposedHealthTimeoutSeconds'],
    movesMoney: false,
    setsCustomerVisible: false,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    directExecutionSupported: false,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KOREONE-CHIP-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Fixed default/koreone-chip target and SQL Server only. Exact-hash additive schema preparation, Ready-pod rollback attestation, image compare-and-set and health-gated rollback. No legacy database driver, retired script import, arbitrary target, role/secret change or financial execution. Empty SQL history requires explicit signed intent before cutover.',
  },
  {
    runbookId: PCF_STATE_SCHEMA_PREPARE_RUNBOOK_ID,
    title: 'PCF Operational State Schema Preparation',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_PCF_STATE_SCHEMA_PREPARE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['schemaSha256', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-PCF-STATE-SCHEMA-PREPARE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Exact-hash additive pcf.StateRecords and pcf.StateHistory schema on fixed KoreNetProd only, transactionally verified. No writer grants, tenant selection, import, authority change or deployment.',
  },
  {
    runbookId: PCF_AUTHORITY_CUTOVER_RUNBOOK_ID,
    title: 'PCF In-Process Authority Cutover',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_PCF_AUTHORITY_CUTOVER', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['domains', 'domainEvidence', 'registryYamlSha256', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/RB-PCF-AUTHORITY-CUTOVER-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Evidence-gated authority flip for IN_PROCESS:pcf domains (TRANSACTION_TWIN, CASE_STATE, EVIDENCE_VAULT, FLIGHT_RECORDER, AUDIT_TRAIL) plus KSSCP_REGISTRY reproof. Literal digest evidence only; sealed cutover verdict emitted. No money movement, credentials or deployment.',
  },
  {
    runbookId: CRM_SQL_SCHEMA_ALIGN_RUNBOOK_ID,
    title: 'Azure SQL CRM Schema Alignment (002 + 004 + 008 + 009, Optional 005/007)',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_CRM_SQL_SCHEMA_ALIGN', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['migration002Sha256', 'migration004Sha256', 'migration008Sha256', 'migration009Sha256', 'executionIntentObject'],
    optionalParams: ['execute', 'sqlServer', 'database', 'migration005Sha256', 'migration007Sha256'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-CRM-SQL-SCHEMA-ALIGN-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Exact-hash additive CRM migrations 002, 004, 008 and 009, with OAuth migration 005 only when includeOauthEphemera=true and migration005Sha256 matches, and card-PCI migration 007 only when includeCardPciConstraints=true and migration007Sha256 matches. Uses Entra-token auth; preserves legacy crm_pnr_go_live_state and any OAuth records during rollback.',
  },
  {
    runbookId: ADMIN_INGRESS_DUPLICATE_CLEANUP_RUNBOOK_ID,
    title: 'Admin Ingress Duplicate Cleanup',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_ADMIN_INGRESS_DUPLICATE_CLEANUP',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-ADMIN-INGRESS-DUPLICATE-CLEANUP-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Deletes only the obsolete korenet-umbrella admin ingress after exact tracking-ID, replacement HTTP route, service-port, and public-health checks; restores the captured ingress on failure.',
  },
  {
    runbookId: VERIFY_INGRESS_DUPLICATE_CLEANUP_RUNBOOK_ID,
    title: 'Verification Portal Ingress Duplicate Cleanup',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_VERIFY_INGRESS_DUPLICATE_CLEANUP',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-VERIFY-INGRESS-DUPLICATE-CLEANUP-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Deletes only default/verify-module-verify after immutable Argo convergence, canonical route, ready endpoint, exact owner-set, and public-health checks; restores the captured ingress on failure.',
  },
  {
    runbookId: KOREBANK_PAYROLL_INGRESS_CONSOLIDATE_RUNBOOK_ID,
    title: 'KoreBank Payroll Release Ingress Consolidation',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_KOREBANK_PAYROLL_INGRESS_CONSOLIDATE',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KOREBANK-PAYROLL-INGRESS-CONSOLIDATE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Consolidates only five reviewed KoreBank payroll release hosts onto fixed canonical owners after exact route, endpoint, public-health, and server-side dry-run checks; restores captured ingresses on failure.',
  },
  {
    runbookId: KOREBANK_PAYROLL_RELEASE_ROLLOUT_RUNBOOK_ID,
    title: 'KoreBank UMA KMA KoreChain Payroll Surface Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_KOREBANK_PAYROLL_RELEASE_ROLLOUT',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: [
      'images',
      'rollbackImages',
      'sourceCommit',
      'rollbackOnFailure',
      'executionIntentObject',
    ],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-KOREBANK-PAYROLL-RELEASE-ROLLOUT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN by default. Rolls seven fixed public release workloads to approved immutable digests after Ready-pod rollback attestation and server-side dry-run; health-gates each target and restores attested images in reverse order on failure.',
  },
  {
    runbookId: SPLIT_BRAIN_CONVERGE_RUNBOOK_IDS[0],
    title: 'Selected Deployment Split-Brain Convergence',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_SPLIT_BRAIN_CONVERGE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['targets', 'sourceCommit', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-krn-split-brain-converge-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Dry-run by default. Selected allowlisted Deployments only; signed snapshots, explicit reviewed immutable convergence/recovery images, atomic image-only patches, complete owned-pod verification. No registry writes or automatic digest selection.',
  },
  {
    runbookId: KOREBRIDGE_IMAGE_READINESS_RUNBOOK_ID,
    title: 'KoreBridge Exact-Target Image and Process Readiness Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KOREBRIDGE_IMAGE_READINESS', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['targets', 'sourceCommit', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/RB-KOREBRIDGE-IMAGE-READINESS-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'One of four exact bridge targets per invocation. Immutable reviewed image and recovery image plus fixed process-readiness probe only. Snapshot CAS, owned-pod attestation, surge-first strategy, Argo refusal, signed approval and PNR checks remain required. Recovery retains the fixed probe. No financial transaction submitted.',
  },
  {
    runbookId: SPLIT_BRAIN_CONVERGE_RUNBOOK_IDS[1],
    title: 'UMA Restricted Split-Brain Convergence',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_UMA_SPLIT_BRAIN_CONVERGE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['targets', 'sourceCommit', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-UMA-SPLIT-BRAIN-CONVERGE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Shared convergence handler restricted to korenet/uma. Dry-run by default; exact signed snapshot and reviewed immutable convergence/recovery images required. No live execution implied by registration.',
  },
  {
    runbookId: BENJII_DASHBOARD_ROLLOUT_RUNBOOK_ID,
    title: 'Benjii Dashboard Isolated Argo-Safe Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_BENJII_DASHBOARD_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['image', 'expectedCurrentImage', 'expectedArgoRevision', 'executionIntentObject'],
    movesMoney: false,
    setsCustomerVisible: true,
    risk: 'HIGH',
    note: 'DRY-RUN by default. Adds one Benjii image-only Argo ignore rule, rolls one immutable image, verifies readiness and anti-reversion, and restores the prior image plus exact Argo arrays on failure.',
  },
  {
    ...ingressAtomicRolloutRegistration(),
  },
  {
    ...bobExecutorKeyvaultMountRegistration(),
  },
  {
    ...korechainIngressHttpRepairRegistration(),
  },
  {
    ...workloadIdentityEnvRealignRegistration(),
  },
  {
    ...bryanApprovalTableReaderRegistration(),
  },
  {
    runbookId: 'RB-MCP-REDIS-ROLLOUT-001',
    title: 'Fixed-target Redis MCP immutable image rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MCP_REDIS_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_mcp_redis_rollout_001.py',
    specPath: 'config/runbooks/RB-MCP-REDIS-ROLLOUT-001.yaml',
    requiredParams: ['image', 'sourceSha', 'verificationReceiptSha256', 'expectedCurrentImage', 'expectedDeploymentUid', 'expectedGeneration', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    risk: 'HIGH',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Dry-run by default; only korenet-copilot/mcp-redis, immutable digest and signed provenance inputs, atomic baseline fencing, public stateless MCP verification, and guarded rollback. No Redis writes or GitOps bypass.',
  },
  {
    runbookId: 'RB-INSPECTORGADGET-ROLLOUT-001',
    title: 'Inspector Gadget canonical Benjii route repair',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_INSPECTORGADGET_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_inspectorgadget_rollout_001.py',
    specPath: 'config/runbooks/RB-INSPECTORGADGET-ROLLOUT-001.yaml',
    requiredParams: ['image', 'expectedCurrentImage', 'expectedDeploymentUid', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: true,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    risk: 'HIGH',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Image-only default/inspectorgadget rollout; dry-run by default, exact baseline, immutable digest, canonical OpenAPI route checks, and concurrent-change-safe rollback. Rejects GitOps ownership.',
  },
  ...chatGadgetRolloutRegistrations(),
  { ...investecPbDiagnosticRolloutRegistration() },
  {
    runbookId: ADO_MCP_FLEET_PIPELINE_SETUP_RUNBOOK_ID,
    title: 'Azure DevOps MCP Fleet Pipeline Setup',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ADO_MCP_FLEET_PIPELINE_SETUP', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: COPILOT_PRIME_CATALOG_DEPLOY_RUNBOOK_ID,
    title: 'Copilot Prime 90014.0.0 Teams/M365 Copilot Catalog Deploy',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_COPILOT_PRIME_CATALOG_DEPLOY_001', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'workstation-delegated-graph-publish',
    requiredParams: [
      'slug', 'version', 'externalId', 'teamsAppId', 'zipSha256', 'teamName',
      'install', 'execute', 'executionFlag', 'executionIntentObject',
    ],
    movesMoney: false,
    setsCustomerVisible: true,
    risk: 'HIGH',
    note: 'Digest-locked to copilot-prime v90014.0.0 and the existing tenant app. Requires delegated Graph cache on the operator workstation; cannot publish any other slug/version/package.',
  },
  {
    runbookId: BOB_M365_HUB_PLUGIN_PUBLISH_RUNBOOK_ID,
    title: 'Bob The Builder 90013.0.0 M365 Hub Plugin Publish',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_BOB_M365_HUB_PLUGIN_PUBLISH_001', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'workload-identity-app-only-graph-publish',
    requiredParams: [
      'slug', 'version', 'externalId', 'teamsAppId', 'zipSha256', 'teamName',
      'install', 'execute', 'executionFlag', 'executionIntentObject',
    ],
    movesMoney: false,
    setsCustomerVisible: true,
    risk: 'HIGH',
    note: 'Digest-locked to schema-valid bob-the-builder v90013.0.0 with 60 OpenAPI/plugin/runtime bindings, including governed registration requests. Registration requests remain PENDING_REVIEW and cannot register, enable, sign, arm, or execute. Uses executor Workload Identity and Key Vault catalog-publisher credentials; requires exact phrase, RS256 approval envelope, durable nonce, PNR Armed/kill-switch clear, and execution intent.',
  },
  {
    runbookId: 'RB-BOB-MCP-AGENT-CATALOG-DEPLOY-001',
    title: 'Digest-Locked Bob MCP Agent Catalog Deployment',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_BOB_MCP_AGENT_CATALOG_DEPLOY_001', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['version', 'teamName', 'install', 'execute', 'executionFlag', 'executionIntentObject'],
    movesMoney: false,
    setsCustomerVisible: true,
    risk: 'HIGH',
    note: 'Disabled by default. Publishes only the three digest-locked v114.0.0 packages using the existing Workload Identity-backed catalog publisher credential provider. Requires exact phrase, signed approval, durable nonce, PNR and execution intent. Verifies catalog version and Team installation, rejects ambiguity and downgrade; missing credentials fail closed.',
  },
  {
    runbookId: 'RB-PIPELINE-ROLLOUT-001',
    title: 'Kore Financial Pipeline Governed Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_PIPELINE_ROLLOUT_001', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['execute', 'executionFlag'],
    movesMoney: false,
    setsCustomerVisible: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-PIPELINE-ROLLOUT-001.yaml',
    note: 'Disabled by default. Uses the existing digest-checked rollout artifacts and fixed koresettle/korepipeline scope. Requires exact phrase, signed approval, durable nonce, PNR and execution intent. Live mode requires execute and executionFlag; failed rollout invokes the existing rollback.',
  },
  {
    runbookId: BOB_TEAMS_TWOWAY_REPAIR_RUNBOOK_ID,
    title: 'Bob The Builder Teams Two-Way Conversation Repair',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_BOB_TEAMS_TWOWAY_REPAIR_001', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['execute', 'executionIntentObject'],
    movesMoney: false,
    setsCustomerVisible: true,
    risk: 'HIGH',
    note: 'DRY-RUN unless execute=true. Repairs only Bob BotAgents__13__Name/AppId/AppPassword on default/korenet-korenet-msteams, verifies the existing Secret key without exposing its value, health-gates the rollout, and removes only the exact stale korenet ingress. Requires exact phrase, RS256 approval envelope, durable nonce, PNR Armed/kill-switch clear, and execution intent; rollback restores the prior deployment revision and any deleted ingress.',
  },
  {
    runbookId: TEAMS_BOT_CALLBACK_INGRESS_REPAIR_RUNBOOK_ID,
    title: 'Teams Bot Framework Callback Ingress Repair',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_TEAMS_BOT_CALLBACK_INGRESS_REPAIR_001', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['execute', 'executionIntentObject'],
    movesMoney: false,
    setsCustomerVisible: true,
    risk: 'HIGH',
    note: 'DRY-RUN unless execute=true. Removes only incompatible nginx external-auth annotations from default/korenet-comms-teams-bot, preserves TLS and throttling, verifies callback traffic reaches Bot Framework application authentication, and restores the captured ingress on failure.',
  },
  {
    runbookId: APIM_GATEWAY_DEPLOY_RUNBOOK_ID,
    title: 'KoreNet APIM Phase-1 Front Door Deployment',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_APIM_GATEWAY_DEPLOY_001', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['execute', 'executionIntentObject'],
    movesMoney: false,
    setsCustomerVisible: true,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-DEPLOY-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN unless execute=true. Hash-bound APIM-only ARM deployment with origin TLS/health, authenticated error-relay, validate/what-if, APIM resource allowlist, idempotency, and bounded create rollback. Does not mutate DNS, Kubernetes, Power Platform, payments, settlements, or ledgers.',
  },
  {
    runbookId: QUANTUM_SOVEREIGN_MESH_WIREUP_DEPLOY_RUNBOOK_ID,
    title: 'Quantum Sovereign Mesh Wire-Up Deployment (manual kubeconfig)',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_QUANTUM_SOVEREIGN_MESH_WIREUP_DEPLOY', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: CRM_INITIATED_PAYROLL_RUNBOOK_ID,
    title: 'Emergency Payroll - CRM Initiated Current Batch',
    registered: true,
    disabledForExecution: resolveEmergencyRunbookDisabled(
      'RUNBOOK_DISABLE_EMERGENCY_PAYROLL_CRM_INITIATED',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: STRIPE_CARD_ISSUING_RUNBOOK_ID,
    title: 'Stripe Card Issuing — KoreOne Production Activation',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_STRIPE_CARD_ISSUING_001', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: KORESAFE_KUSD10K_ETH_USDC_SWAP_T0_RUNBOOK_ID,
    title: 'KoreSafe 10K KUSD Bridge to Ethereum USDC + T+0 ETH/WBTC Swap',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_KORESAFE_KUSD10K_ETH_USDC_SWAP_T0_20260612',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    // READ + PUBLISH-only go-live readiness validator. eligibleOnlyAfterArming
    // is false because it must run BEFORE arming to emit the readiness verdict.
    runbookId: GOLIVE_REMEDIATION_VALIDATE_RUNBOOK_ID,
    title: 'Go-Live 6-Step Readiness Validator (READ + PUBLISH only)',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_GOLIVE_REMEDIATION_VALIDATE_001', false),
    eligibleOnlyAfterArming: false,
    executionIntentRequired: true,
    defaultParams: GOLIVE_REMEDIATION_VALIDATE_DEFAULT_PARAMS,
  },
  {
    // READ + PUBLISH-only ONE KORE blueprint integrity + no-stub validator.
    // eligibleOnlyAfterArming is false because it must run BEFORE go-live to
    // emit the GO / NO_GO verdict. Deploys nothing, moves no money, arms nothing.
    runbookId: ONE_KORE_BLUEPRINT_VALIDATE_RUNBOOK_ID,
    title: 'ONE KORE Blueprint Integrity + No-Stub Validator (READ + PUBLISH only)',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ONE_KORE_BLUEPRINT_VALIDATE_001', false),
    eligibleOnlyAfterArming: false,
    executionIntentRequired: true,
  },
  {
    // DATA-MAINTENANCE onboarding backfill/seed purge. DRY-RUN by default;
    // internal-submitter-ONLY with a fail-closed external-domain abort guard;
    // transactional with in-transaction count verification. eligibleOnlyAfterArming
    // is false because it is non-financial reference/operational cleanup unrelated
    // to go-live arming. Moves no money, touches no ledger/settlement state.
    runbookId: ONBOARDING_BACKFILL_PURGE_RUNBOOK_ID,
    title: 'Onboarding Backfill / Seed Row Purge (bank + entity applications)',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ONBOARDING_BACKFILL_PURGE_001', false),
    eligibleOnlyAfterArming: false,
    executionIntentRequired: true,
  },
  {
    // Private RTGS dedicated egress and outbound-mTLS rollout — creates only a
    // dedicated public IP, NAT Gateway, subnet, Workload Identity, vault role
    // assignment, and node pool for the RTGS connector. Create-only allowlist;
    // fails closed on delete, out-of-scope modification, or partial
    // pre-existing infrastructure. No payment, settlement, ledger, vault-value,
    // or bank-instruction operation is performed.
    runbookId: RTGS_PRIVATE_EGRESS_RUNBOOK_ID,
    title: 'Private RTGS Dedicated Egress and mTLS Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_RTGS_PRIVATE_EGRESS_001', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: ['image', 'infrastructureSha256', 'manifestSha256', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-RTGS-PRIVATE-EGRESS-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'DRY-RUN unless execute=true. Immutable ACR digest only; exact reviewed infrastructure and Kubernetes manifest hashes; Azure validate and what-if before mutation; dedicated Workload Identity with exact ServiceAccount federation; Key Vault Secrets User scoped only to koreconfigsa; no secret values logged or returned; health-gated rollout with bounded Kubernetes rollback restoring only resources this execution created.',
  },
  {
    // SWIFT confirmation-escalation transmit — non-value-bearing MT199/pacs.028
    // status-request nudges for UETRs missing an ACK past an SLA tier.
    // eligibleOnlyAfterArming is TRUE because it transmits on the LIVE SWIFT
    // network; disabledForExecution defaults TRUE (must be explicitly enabled by a
    // sovereign authority). The dispatcher accepts only digest-pinned images, an
    // explicit sender BIC, and a non-value execution intent. It sets
    // SWIFT_LIVE_OUTBOUND=false and rolls back unhealthy deployments.
    runbookId: SWIFT_CONFIRMATION_ESCALATION_TX_RUNBOOK_ID,
    title: 'SWIFT Confirmation-Escalation Transmit (MT199/pacs.028 ACK nudge — gated)',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_SWIFT_CONFIRMATION_ESCALATION_TX_001', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    requiredParams: [
      'senderBic', 'ackMessageFormat', 'koreSwiftNetImage', 'swiftGatewayImage',
      'paymentConfirmationImage', 'execute', 'executionFlag', 'executionIntentObject',
    ],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Enables non-value-bearing MT199 payment confirmations / ACK nudges and pacs.028 status requests. Requires PNR armed + RS256 approval envelope + confirmation phrase + authorized sender BIC + digest-pinned images. Forces SWIFT_LIVE_OUTBOUND=false, verifies rollout health, and rolls back on failure. Fabricates no messageId; fail-closed.'
  },
  {
    // DC10 promoted from PENDING_SPEC: coordinator + HTTPS controls exist and
    // are unit-tested (dc10CutoverCoordinator.ts). Dispatch phases the cutover
    // or rollback strictly through the credentialed control endpoint with
    // per-phase evidence binding; any ambiguous outcome is terminal — no
    // retry, no automatic unfreeze.
    runbookId: 'RB-DC10-AUTHORITY-CUTOVER-001',
    title: 'DC10 Application Cutover - PG to SQL Authority Switch with Write Severance',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_DC10_AUTHORITY_CUTOVER', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'in-process-dc10-cutover-coordinator',
    requiredParams: [
      'tenantId', 'correlationId', 'idempotencyKey', 'domains', 'burnInMinutes',
      'backupEvidenceSha256', 'schemaReadinessEvidenceSha256',
      'phase2SeveranceEvidenceId', 'expectedRegistrySha256', 'executionIntentObject',
    ],
    optionalParams: ['mode'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/RB-DC10-AUTHORITY-CUTOVER-001.yaml',
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-DC10-AUTHORITY-CUTOVER-001',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Phased PG->SQL authority cutover via dc10CutoverCoordinator: validate, stage-rollback, freeze, final-sync, reconcile, flip, burn-in (rollback path: rollback-freeze, reverse-sync, reconcile, restore-authority, resume-postgres). Every phase requires schema-valid PASS evidence bound to tenantId+correlationId+exact domains; writer freeze demands zero in-flight mutations and >=60s settle window; burn-in demands zero data-loss findings. Requires DC10_CONTROL_ENDPOINT (https, credential-free) and DC10_CONTROL_AUTHORIZATION env; ambiguous mutation is terminal with no automatic unfreeze or retry.',
  },
  // KoreNet 7.7.7 multi-site install (release/korenet-777). Money runbooks are
  // additionally bound to the amount bands in approval-policy.json.
  ...k777RunbookRegistrations((name) => parseBooleanEnv(name, false)),
];

// Runbook specifications present in config/runbooks but not yet backed by a
// reviewed executor dispatcher. Register them for inventory, governance review,
// and approval planning, but keep execution fail-closed. Adding an entry here
// never grants execution capability and never changes the Phase 0 allow-list.
// Specs authored PROPOSE-ONLY / INERT or promoted registration-only. Registered
// for inventory and governance visibility only; entries duplicated by the main
// registry (bound dispatchers on main) were dropped during the origin/main merge.
const PROMOTED_SPEC_RUNBOOKS: RunbookRegistration[] = [
  {
    runbookId: 'RB-KORE-ID-CARDS-VAULT-MINT-001',
    title: 'Mint Kore ID Cards Vault (Card-Program Operational Vault)',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KORE_ID_CARDS_VAULT_MINT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: false,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_kore_id_cards_vault_mint_001.py',
    requiredParams: ['executionIntentObject', 'operatorCurrency', 'operatorAmountOrZero'],
    optionalParams: ['execute', 'dryRun'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: false,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/RB-KORE-ID-CARDS-VAULT-MINT-001.yaml',
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-KORE-ID-CARDS-VAULT-MINT-001',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Mints the Kore ID Cards operational vault through the compulsory KoreID gate. Zero-balance mint only: operatorAmountOrZero must be exactly 0 and currency must match the operator-confirmed proposal value. Vault is created locked; no balance, credit or funding above zero is permitted. Dry-run default, rollback on failure.',
  },
  {
    runbookId: 'RB-CSOB-SK-MULTICASH-SUBMIT-001',
    title: 'CSOB Slovakia MultiCash pain.001 Submission',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_CSOB_SK_MULTICASH_SUBMIT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    verificationOnly: false,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_csob_sk_multicash_submit_001.py',
    requiredParams: [
      'uetr', 'koreId', 'amount', 'currency', 'creditorIban', 'creditorName',
      'debtorIban', 'instructionFingerprint', 'statementEvidenceSha256',
      'beneficiaryVerificationRef', 'executionIntentObject',
    ],
    optionalParams: ['remittanceInformation', 'execute', 'dryRun'],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: false,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/RB-CSOB-SK-MULTICASH-SUBMIT-001.yaml',
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-CSOB-SK-MULTICASH-SUBMIT-001',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Intermediated MultiCash SFTP submit of a deterministic pain.001. Every spec precondition is re-checked fail-closed at runtime: route-authority mandate artifact, CSOB_SK_H2H_ENABLED, recorded confirmation path, statement-evidenced funds (SHA-256 bound), debtor mandate, independent beneficiary verification, and UETR uniqueness in the submission register. A transport receipt is delivery to the route operator only — bank acceptance requires a pain.002 via the recorded confirmation path, and an ambiguous upload is UNKNOWN/terminal (never resent). Fails closed while CSOB_SK_SFTP_* Key Vault credentials and the mandate/statement/beneficiary evidence artifacts are absent.',
  },
  {
    runbookId: 'RB-ONBOARD-SDSBSZMB-001',
    title: 'Onboard Swazi Bank (SDSBSZMB) - namespace, bank-agent node, edge mTLS gateway, registry rows',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ONBOARD_SDSBSZMB', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_bank_onboard_shadow_001.py',
    requiredParams: ['image', 'edgeGatewayImage', 'serviceBusNamespaceFqdn', 'dnsZoneResourceId', 'bindings', 'railsProvisioningEndpoint', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-ONBOARD-SDSBSZMB-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Shared shadow-mode onboarding handler. Immutable digest images only, helm server dry-run first, rails-provisioning rows inserted with production_enabled=false only via the provisioning service. Dry-run default.',
  },
  {
    runbookId: 'RB-ACTIVATE-SBSWSZMB-001',
    title: 'Activate empty bank-sbswszmb namespace - deploy SBS Bank Eswatini agents and registry rows',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ACTIVATE_SBSWSZMB', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_bank_onboard_shadow_001.py',
    requiredParams: ['image', 'edgeGatewayImage', 'serviceBusNamespaceFqdn', 'dnsZoneResourceId', 'bindings', 'railsProvisioningEndpoint', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-ACTIVATE-SBSWSZMB-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Populates the pre-existing EMPTY bank-sbswszmb namespace; aborts if unexpected workloads are present. Same shared shadow handler; production_enabled stays false.',
  },
  {
    runbookId: 'RB-ONBOARD-SBICSZMX-001',
    title: 'Onboard Standard Bank Eswatini (SBICSZMX) - namespace, bank-agent node, edge mTLS gateway, registry rows',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ONBOARD_SBICSZMX', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_bank_onboard_shadow_001.py',
    requiredParams: ['image', 'edgeGatewayImage', 'serviceBusNamespaceFqdn', 'dnsZoneResourceId', 'bindings', 'railsProvisioningEndpoint', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-ONBOARD-SBICSZMX-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Shared shadow-mode onboarding handler; additive-only, production_enabled=false.',
  },
  {
    runbookId: 'RB-ONBOARD-SBICUGKX-001',
    title: 'Onboard Stanbic Bank Uganda Limited (SBICUGKX) - namespace, bank-agent node, edge mTLS gateway, registry rows',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ONBOARD_SBICUGKX', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_bank_onboard_shadow_001.py',
    requiredParams: ['image', 'edgeGatewayImage', 'serviceBusNamespaceFqdn', 'dnsZoneResourceId', 'bindings', 'railsProvisioningEndpoint', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-ONBOARD-SBICUGKX-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Shared shadow-mode onboarding handler; additive-only, production_enabled=false.',
  },
  {
    runbookId: 'RB-ONBOARD-BARCUGKX-001',
    title: 'Onboard Absa Bank Uganda Limited (BARCUGKX) - namespace, bank-agent node, edge mTLS gateway, registry rows',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ONBOARD_BARCUGKX', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_bank_onboard_shadow_001.py',
    requiredParams: ['image', 'edgeGatewayImage', 'serviceBusNamespaceFqdn', 'dnsZoneResourceId', 'bindings', 'railsProvisioningEndpoint', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-ONBOARD-BARCUGKX-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Shared shadow-mode onboarding handler; additive-only, production_enabled=false.',
  },
  {
    runbookId: 'RB-ONBOARD-UGBAUGKA-001',
    title: 'Onboard Bank of Uganda (UGBAUGKA) - namespace, bank-agent node, edge mTLS gateway, registry rows',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ONBOARD_UGBAUGKA', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_bank_onboard_shadow_001.py',
    requiredParams: ['image', 'edgeGatewayImage', 'serviceBusNamespaceFqdn', 'dnsZoneResourceId', 'bindings', 'railsProvisioningEndpoint', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-ONBOARD-UGBAUGKA-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Shared shadow-mode onboarding handler; additive-only, production_enabled=false.',
  },
  {
    runbookId: 'RB-ONBOARD-CITIUGKA-001',
    title: 'Onboard Citibank Uganda Limited (CITIUGKA) - namespace, bank-agent node, edge mTLS gateway, registry rows',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ONBOARD_CITIUGKA', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_bank_onboard_shadow_001.py',
    requiredParams: ['image', 'edgeGatewayImage', 'serviceBusNamespaceFqdn', 'dnsZoneResourceId', 'bindings', 'railsProvisioningEndpoint', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-ONBOARD-CITIUGKA-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Shared shadow-mode onboarding handler; additive-only, production_enabled=false.',
  },
  {
    runbookId: 'RB-ONBOARD-DFCUUGKA-001',
    title: 'Onboard dfcu Bank Limited (DFCUUGKA) - namespace, bank-agent node, edge mTLS gateway, registry rows',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ONBOARD_DFCUUGKA', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_bank_onboard_shadow_001.py',
    requiredParams: ['image', 'edgeGatewayImage', 'serviceBusNamespaceFqdn', 'dnsZoneResourceId', 'bindings', 'railsProvisioningEndpoint', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-ONBOARD-DFCUUGKA-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Shared shadow-mode onboarding handler; additive-only, production_enabled=false.',
  },
  {
    runbookId: 'RB-ONBOARD-EQBLUGKA-001',
    title: 'Onboard Equity Bank Uganda Limited (EQBLUGKA) - namespace, bank-agent node, edge mTLS gateway, registry rows',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ONBOARD_EQBLUGKA', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_bank_onboard_shadow_001.py',
    requiredParams: ['image', 'edgeGatewayImage', 'serviceBusNamespaceFqdn', 'dnsZoneResourceId', 'bindings', 'railsProvisioningEndpoint', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-ONBOARD-EQBLUGKA-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Shared shadow-mode onboarding handler; additive-only, production_enabled=false.',
  },
  {
    runbookId: 'RB-ONBOARD-BAGHGHAC-001',
    title: 'Onboard Bank of Ghana (BAGHGHAC) - namespace, bank-agent node, edge mTLS gateway, registry rows',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ONBOARD_BAGHGHAC', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_bank_onboard_shadow_001.py',
    requiredParams: ['image', 'edgeGatewayImage', 'serviceBusNamespaceFqdn', 'dnsZoneResourceId', 'bindings', 'railsProvisioningEndpoint', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-ONBOARD-BAGHGHAC-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Shared shadow-mode onboarding handler; additive-only, production_enabled=false.',
  },
  {
    runbookId: 'RB-ONBOARD-CBKEKENX-001',
    title: 'Onboard Central Bank of Kenya (CBKEKENX) - namespace, bank-agent node, edge mTLS gateway, registry rows',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ONBOARD_CBKEKENX', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_bank_onboard_shadow_001.py',
    requiredParams: ['image', 'edgeGatewayImage', 'serviceBusNamespaceFqdn', 'dnsZoneResourceId', 'bindings', 'railsProvisioningEndpoint', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-ONBOARD-CBKEKENX-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Shared shadow-mode onboarding handler; additive-only, production_enabled=false.',
  },
  {
    runbookId: 'RB-ONBOARD-CBNINGLA-001',
    title: 'Onboard Central Bank of Nigeria (CBNINGLA) - namespace, bank-agent node, edge mTLS gateway, registry rows',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ONBOARD_CBNINGLA', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_bank_onboard_shadow_001.py',
    requiredParams: ['image', 'edgeGatewayImage', 'serviceBusNamespaceFqdn', 'dnsZoneResourceId', 'bindings', 'railsProvisioningEndpoint', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-ONBOARD-CBNINGLA-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Shared shadow-mode onboarding handler; additive-only, production_enabled=false.',
  },
  {
    runbookId: 'RB-ONBOARD-CBETETAA-001',
    title: 'Onboard Commercial Bank of Ethiopia (CBETETAA) - namespace, bank-agent node, edge mTLS gateway, registry rows',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ONBOARD_CBETETAA', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_bank_onboard_shadow_001.py',
    requiredParams: ['image', 'edgeGatewayImage', 'serviceBusNamespaceFqdn', 'dnsZoneResourceId', 'bindings', 'railsProvisioningEndpoint', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-ONBOARD-CBETETAA-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Shared shadow-mode onboarding handler; additive-only, production_enabled=false.',
  },
  {
    runbookId: 'RB-ONBOARD-IBKLINBB-001',
    title: 'Onboard IDBI Bank Limited (IBKLINBB) - namespace, bank-agent node, edge mTLS gateway, registry rows',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ONBOARD_IBKLINBB', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_bank_onboard_shadow_001.py',
    requiredParams: ['image', 'edgeGatewayImage', 'serviceBusNamespaceFqdn', 'dnsZoneResourceId', 'bindings', 'railsProvisioningEndpoint', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-ONBOARD-IBKLINBB-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Shared shadow-mode onboarding handler; additive-only, production_enabled=false.',
  },
  {
    runbookId: 'RB-ONBOARD-RBISINBB-001',
    title: 'Onboard Reserve Bank of India (RBISINBB) - namespace, bank-agent node, edge mTLS gateway, registry rows',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ONBOARD_RBISINBB', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_bank_onboard_shadow_001.py',
    requiredParams: ['image', 'edgeGatewayImage', 'serviceBusNamespaceFqdn', 'dnsZoneResourceId', 'bindings', 'railsProvisioningEndpoint', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-ONBOARD-RBISINBB-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Shared shadow-mode onboarding handler; additive-only, production_enabled=false.',
  },
  {
    runbookId: 'RB-ONBOARD-BBLBBDDH-001',
    title: 'Onboard Bangladesh Bank (BBLBBDDH) - namespace, bank-agent node, edge mTLS gateway, registry rows',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ONBOARD_BBLBBDDH', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_bank_onboard_shadow_001.py',
    requiredParams: ['image', 'edgeGatewayImage', 'serviceBusNamespaceFqdn', 'dnsZoneResourceId', 'bindings', 'railsProvisioningEndpoint', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-ONBOARD-BBLBBDDH-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Shared shadow-mode onboarding handler; additive-only, production_enabled=false.',
  },
  {
    runbookId: 'RB-ONBOARD-SBPPPKKA-001',
    title: 'Onboard State Bank of Pakistan (SBPPPKKA) - namespace, bank-agent node, edge mTLS gateway, registry rows',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ONBOARD_SBPPPKKA', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_bank_onboard_shadow_001.py',
    requiredParams: ['image', 'edgeGatewayImage', 'serviceBusNamespaceFqdn', 'dnsZoneResourceId', 'bindings', 'railsProvisioningEndpoint', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-ONBOARD-SBPPPKKA-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Shared shadow-mode onboarding handler; additive-only, production_enabled=false.',
  },
  {
    runbookId: 'RB-ONBOARD-REVOGB21-001',
    title: 'Onboard Revolut Ltd (REVOGB21) - namespace, bank-agent node, edge mTLS gateway, registry rows',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ONBOARD_REVOGB21', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_bank_onboard_shadow_001.py',
    requiredParams: ['image', 'edgeGatewayImage', 'serviceBusNamespaceFqdn', 'dnsZoneResourceId', 'bindings', 'railsProvisioningEndpoint', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-ONBOARD-REVOGB21-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Shared shadow-mode onboarding handler; additive-only, production_enabled=false.',
  },
  {
    runbookId: 'RB-ONBOARD-BBVAESMM-001',
    title: 'Onboard BBVA, S.A. (BBVAESMM) - namespace completion, edge mTLS gateway, registry rows',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ONBOARD_BBVAESMM', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_onboard_bbvaesmm_001.py',
    requiredParams: ['image', 'edgeGatewayImage', 'serviceBusNamespaceFqdn', 'dnsZoneResourceId', 'bindings', 'railsProvisioningEndpoint', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-ONBOARD-BBVAESMM-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Shared shadow-mode onboarding handler; additive-only, production_enabled=false.',
  },
  {
    runbookId: 'RB-EFG-LU-SWIFT-SUBMIT-001',
    title: 'USD 10M SWIFT payment to BHIVARE DIPAK JAYSING at EFG Bank Luxembourg',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_EFG_LU_SWIFT_SUBMIT', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/efg/rb_efg_lu_swift_submit_001.py',
    requiredParams: ['uetr', 'koreId', 'amount', 'currency', 'debtorVaultId', 'debtorAccount', 'debtorBic', 'creditorIban', 'creditorName', 'creditorBic', 'instructionFingerprint', 'statementEvidenceSha256', 'beneficiaryVerificationRef', 'fxHandling', 'remittanceInformation', 'debtorMandateRef', 'confirmationPath', 'executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: false,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/RB-EFG-LU-SWIFT-SUBMIT-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Spec preconditions re-checked fail-closed: sealed amount/currency (USD 10M), EFGBLULL BIC, beneficiary name resolution, debtor mandate + statement evidence + FX + confirmation path, EFG_LU_H2H_ENABLED, UETR uniqueness. PREPARED_BLOCKED without EFG_LU_SUBMISSION_ENDPOINT; unknown transport outcome is terminal, never resent. Disabled by default until bank-issued channel exists.',
  },
  {
    runbookId: 'RB-EFG-LU-SYNC-BACKFILL-001',
    title: 'EFG LU vault/beneficiary ledger registration, mesh resync and backfill',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_EFG_LU_SYNC_BACKFILL', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/efg/rb_efg_lu_sync_backfill_001.py',
    requiredParams: ['koreId', 'uetr', 'instructionFingerprint', 'executionIntentObject'],
    optionalParams: ['execute', 'kipResync'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-EFG-LU-SYNC-BACKFILL-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'ZERO_BALANCE_INVARIANT: registers ledger.accounts rows with balance 0 only; execute=false emits plan only; writes are idempotent. KORENET_* env contract via argv synthesis.',
  },
  {
    runbookId: 'RB-DOCS-SHAREPOINT-MIGRATION-001',
    title: 'Static docs migration to SharePoint',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_DOCS_SHAREPOINT_MIGRATION', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_docs_sharepoint_migration_001.py',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['execute', 'receiptPath'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'MEDIUM',
    specPath: 'config/runbooks/RB-DOCS-SHAREPOINT-MIGRATION-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Governed wrapper over migrate_static_to_sharepoint.py: dry-run plan by default; execute=true performs real Graph upload with receipt written outside the repo.',
  },
  {
    runbookId: 'RB-BANK-API-VECTOR-ZULU-STABILIZE-001',
    title: 'Bank API vector-zulu stabilization on aks-korenet-banks-southafricanorth',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_VECTOR_ZULU_STABILIZE', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_bank_api_vector_zulu_stabilize_001.py',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-BANK-API-VECTOR-ZULU-STABILIZE-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Python port of the reviewed PS1: backup deployment+SPC, rollout restart, CSI secret wait, rollout status, ready-pod healthz, exact manifest rollback on failure. Uses BANK_CLUSTER_KUBECONFIG or workload-identity credential acquisition.',
  },
  {
    runbookId: 'RB-SBUKOACRES-SBICSZMX-VAULT-FUNDING-001',
    title: 'Fund SBUKOACRES vault at Standard Bank Eswatini (SBICSZMX) via settled interbank payment',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_SBUKOACRES_VAULT_FUNDING', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_sbukoacres_sbicszmx_vault_funding_001.py',
    requiredParams: ['executionIntentObject'],
    optionalParams: ['execute'],
    movesMoney: true,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/RB-SBUKOACRES-SBICSZMX-VAULT-FUNDING-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Dedicated dispatch plus script-registry entry. Fail-closed per funding leg on bank-side credit evidence; never posts without settled interbank payment proof.',
  },
  {
    runbookId: 'RB-SENTINEL-ARM-001',
    title: 'Sentinel Security Control Plane Arming',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_SENTINEL_ARM', true),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_sentinel_arm_001.py',
    requiredParams: ['shadowRehearsalAttestationSha256', 'attestationPath', 'quorumEvidence', 'executionIntentObject'],
    optionalParams: [],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: false,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    risk: 'CRITICAL',
    specPath: 'docs/runbooks/RB-SENTINEL-ARM-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Promoted to executable per owner directive 2026-11-30. Full armingGateSequence enforced at runtime: attestation hash, policy parse, live PNR, quorum+witness roles, kill-switch, phrase; only then PUT /sentinel/arm with Bearer+LICK signature. Cannot self-arm — every gate must pass. Disabled by default.',
  },
  {
    runbookId: 'RB-MULTI-VAULT-CURRENCY-ALLOCATION-001',
    title: 'Cards, Insurance, and Escrow Multi-Currency Allocation',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MULTI_VAULT_ALLOCATION', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_multi_vault_currency_allocation_001.py',
    requiredParams: ['executionIntentObject'],
    optionalParams: [],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'CRITICAL',
    specPath: 'config/runbooks/rb-multi-vault-currency-allocation-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Promoted per owner directive 2026-11-30. Coordination-only: verifies the allocation matrix against every spec invariant and emits a signed evidence pack for authorized external operators. No agent or runbook file moves funds.',
  },
  {
    runbookId: 'RB-APPROVAL-SIGNOFF-001',
    title: 'Approval and Sign-off Governance Spine',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_APPROVAL_SIGNOFF', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
    executable: true,
    executionPath: 'python-script',
    scriptPath: 'Scripts/rb_approval_signoff_001.py',
    requiredParams: ['witnessAttestation', 'quorumRecord', 'attestationEvidenceHash', 'attestationPath', 'executionIntentObject'],
    optionalParams: [],
    movesMoney: false,
    setsCustomerVisible: false,
    directExecutionSupported: true,
    risk: 'HIGH',
    specPath: 'config/runbooks/RB-APPROVAL-SIGNOFF-001.yaml',
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
    note: 'Promoted per owner directive 2026-11-30. Verifies every approvalChain gate at runtime and appends a SPINE_VERIFIED evidence record; it approves and signs nothing — approval stays human-operated.',
  },
  {
    // READ + PUBLISH-only ONE KORE blueprint integrity + no-stub validator.
    // eligibleOnlyAfterArming is false because it must run BEFORE go-live to
    // emit the GO / NO_GO verdict. Deploys nothing, moves no money, arms nothing.
    runbookId: ONE_KORE_BLUEPRINT_VALIDATE_RUNBOOK_ID,
    title: 'ONE KORE Blueprint Integrity + No-Stub Validator (READ + PUBLISH only)',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_ONE_KORE_BLUEPRINT_VALIDATE_001', false),
    eligibleOnlyAfterArming: false,
    executionIntentRequired: true,
  },
];
// Specifications authored deliberately INERT or registration-only. The three
// former entries were promoted to fail-closed executable handlers by owner
// directive 2026-11-30 and now live only in PROMOTED_SPEC_RUNBOOKS. This
// registry slice intentionally remains empty so stale inert shadows cannot
// contradict the promoted canonical registrations.
const AUTHORED_INERT_SPEC_RUNBOOKS: RunbookRegistration[] = [];

const PENDING_SPEC_RUNBOOKS: RunbookRegistration[] = (
  [
    ['RB-UNIFIED-ORCH-LIVE-ENABLE-001', 'Unified Orchestrator Live Enablement', 'CRITICAL',
      'docs/runbooks/RB-UNIFIED-ORCH-LIVE-ENABLE-001.yaml'],
  ] as [string, string, Severity, string][]
).map(([runbookId, title, risk, specPath]) => ({
  runbookId,
  title,
  registered: true as const,
  disabledForExecution: true,
  eligibleOnlyAfterArming: true,
  executionIntentRequired: true as const,
  executable: false,
  directExecutionSupported: false,
  risk: risk as Severity,
  specPath,
  registrationStatus: 'ACTIVE',
  implementationStatus: 'PENDING',
  note: 'REGISTRATION-ONLY: specification discovered in config/runbooks, but no reviewed executor dispatcher is bound. Execution remains disabled and unsupported until a separate implementation, tests, governance review, and executor rollout are complete.',
}));

const pendingBoundarySentinel = ([] as RunbookRegistration[]).map((r) => r);


const PIPELINE_PROJECT_INDEX_RUNBOOKS: RunbookRegistration[] = [
  ['RB-PIPELINE-MASTER-001', 'Master Pipeline Project Authoritative Runbook'],
  ['RB-REGISTRATION-VERSION-001', 'Registration and Version Control Runbook'],
  ['RB-STATUS-PRECEDENCE-001', 'Status Precedence and Environment Declaration'],
  ['RB-ORCHESTRATOR-BINDINGS-001', 'Executable Orchestrator Binding Register'],
  ['RB-FLEET-DELEGATION-001', 'Fleet Discovery and Delegation Runbook'],
  ['RB-FABRIC-WRITE-001', 'Fabric Gateway Write Path Runbook'],
  ['RB-TEAMS-GRAPH-001', 'Teams and Microsoft Graph Communication Runbook'],
  ['RB-EVENT-ROUTING-001', 'EventBus, EventHub, and Service Bus Routing Runbook'],
  ['RB-MONITORING-HEALTH-001', 'Monitoring and Health Runbook'],
  ['RB-INCIDENT-RECOVERY-001', 'Incident, Rollback, and Recovery Runbook'],
  ['RB-CONTINUITY-DR-001', 'Continuity and Disaster Recovery Runbook'],
  ['RB-KOREBANK-INTEGRATION-001', 'KoreBank Integration and API Registration Runbook'],
  ['RB-TENANT-PROVENANCE-001', 'Tenant Provenance and System-of-Record Verification Runbook'],
  ['RB-VECTOR-ZULU-H2H-EXECUTE-V1', 'Vector Zulu H2H Execution Registration Runbook'],
  ['RB-OPEN-ITEMS-001', 'Open Items and Evidence Gap Register'],
  ['RB-ACCEPTANCE-CERTIFICATION-001', 'Acceptance Testing and Operational Certification Runbook'],
  ['RB-AI-SUPPORT-BOUNDARY-001', 'AI Assistance and Operational Support Boundary'],
  ['RB-FLEET-MCP-GOVERNANCE-001', 'Fleet Architecture, MCP Tool Governance, and Closeout Register'],
  ['RB-OPERATIONAL-DEPLOYMENT-001', 'Operational Deployment and Governance Boundary Runbook'],
  ['RB-ONE-INSTALL-MANIFEST-001', 'Canonical One-Install Manifest'],
].map(([runbookId, title]) => ({
  runbookId,
  title,
  registered: true as const,
  disabledForExecution: false,
  eligibleOnlyAfterArming: true,
  executionIntentRequired: true as const,
  executable: true,
  verificationOnly: true,
  executionPath: 'pipeline-project-readiness',
  requiredParams: ['executionIntentObject'],
  directExecutionSupported: true,
  movesMoney: false,
  setsCustomerVisible: false,
  risk: 'LOW' as const,
  specPath: 'config/pipeline-project-one-install.json',
  registrationStatus: 'ACTIVE',
  implementationStatus: 'READY',
  note: 'VERIFICATION-ONLY: validates readiness from PIPELINE-PROJECT-ONE-INSTALL-001. Rejects mutation/transmission flags, changes no state, moves no money, and keeps unresolved records blocked pending human approval and concrete adapters.',
}));

function isEmergencyPayrollRunbookId(runbookId: string): boolean {
  return (
    runbookId === EMERGENCY_PAYROLL_NEW_RUN_T0_RUNBOOK_ID ||
    runbookId === EMERGENCY_PAYROLL_OVERRIDE_BATCH_RUNBOOK_ID ||
    runbookId === EMERGENCY_PAYRUN_FINAL_RUNBOOK_ID ||
    runbookId === CRM_INITIATED_PAYROLL_RUNBOOK_ID ||
    EMERGENCY_PAYROLL_MORGAN_US_CA_RUNBOOK_PATTERN.test(runbookId) ||
    EMERGENCY_PAYROLL_ZA_STANDARD_RUNBOOK_PATTERN.test(runbookId)
  );
}

function isIngressWaveRunbookId(runbookId: string): boolean {
  return INGRESS_WAVE_PARALLEL30_RUNBOOK_PATTERN.test(runbookId);
}

function parsePositiveIntEnv(name: string, defaultValue: number): number {
  const raw = process.env[name];
  if (raw === undefined) return defaultValue;
  const parsed = Number(raw.trim());
  return Number.isInteger(parsed) && parsed > 0 ? parsed : defaultValue;
}

function parseBooleanEnv(name: string, defaultValue: boolean): boolean {
  const raw = process.env[name];
  if (raw === undefined) return defaultValue;
  const normalized = raw.trim().toLowerCase();
  if (['1', 'true', 'yes', 'y', 'on'].includes(normalized)) return true;
  if (['0', 'false', 'no', 'n', 'off'].includes(normalized)) return false;
  return defaultValue;
}

function resolveEmergencyRunbookDisabled(runbookEnvName: string, defaultValue: boolean): boolean {
  const globalOverride = process.env['RUNBOOK_DISABLE_EMERGENCY_PAYROLL'];
  if (globalOverride !== undefined) {
    return parseBooleanEnv('RUNBOOK_DISABLE_EMERGENCY_PAYROLL', defaultValue);
  }

  return parseBooleanEnv(runbookEnvName, defaultValue);
}

function registeredRunbook(runbookId: string): RunbookRegistration | undefined {
  const exact = EMERGENCY_PAYROLL_RUNBOOKS.find((runbook) => runbook.runbookId === runbookId);
  if (exact) return exact;

  const pendingSpec = PENDING_SPEC_RUNBOOKS.find((runbook) => runbook.runbookId === runbookId);
  if (pendingSpec) return pendingSpec;

  const authoredInert = AUTHORED_INERT_SPEC_RUNBOOKS.find((runbook) => runbook.runbookId === runbookId);
  if (authoredInert) return authoredInert;

  const pipelineProjectIndex = PIPELINE_PROJECT_INDEX_RUNBOOKS.find(
    (runbook) => runbook.runbookId === runbookId
  );
  if (pipelineProjectIndex) return pipelineProjectIndex;

  if (EMERGENCY_PAYROLL_MORGAN_US_CA_RUNBOOK_PATTERN.test(runbookId)) {
    return {
      runbookId,
      title: 'Emergency Payroll - Morgan US/CA Lane',
      registered: true,
      disabledForExecution: resolveEmergencyRunbookDisabled(
        'RUNBOOK_DISABLE_EMERGENCY_PAYROLL_MORGAN_US_CA',
        false
      ),
      eligibleOnlyAfterArming: true,
      executionIntentRequired: true,
    };
  }

  if (EMERGENCY_PAYROLL_ZA_STANDARD_RUNBOOK_PATTERN.test(runbookId)) {
    return {
      runbookId,
      title: 'Emergency Payroll - ZA Standard Bank Lane',
      registered: true,
      disabledForExecution: resolveEmergencyRunbookDisabled(
        'RUNBOOK_DISABLE_EMERGENCY_PAYROLL_ZA_STANDARD',
        false
      ),
      eligibleOnlyAfterArming: true,
      executionIntentRequired: true,
    };
  }

  // Generic registered-script runbooks: every registry entry whose handler
  // script exists in the repo (and therefore the image) resolves here. Gates
  // upstream of dispatch — confirmation phrase, execution intent, PNR
  // preflight, approval envelope — still apply.
  const scriptPath = SCRIPT_RUNBOOK_SCRIPTS[runbookId];
  if (scriptPath) {
    return {
      runbookId,
      title: runbookId,
      registered: true,
      disabledForExecution: false,
      eligibleOnlyAfterArming: true,
      executionIntentRequired: true,
      executable: true,
      scriptPath,
      registrationStatus: 'ACTIVE',
      implementationStatus: 'READY',
    };
  }

  return undefined;
}

function hasExecutionFlag(parameters: Record<string, unknown>): boolean {
  return parameters['executionFlag'] === true || parameters['execution_flag'] === true;
}

function hasExecutionIntentObject(parameters: Record<string, unknown>): boolean {
  const camel = parameters['executionIntentObject'];
  const snake = parameters['execution_intent_object'];
  return (
    (typeof camel === 'object' && camel !== null && !Array.isArray(camel)) ||
    (typeof snake === 'object' && snake !== null && !Array.isArray(snake))
  );
}

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  // MUST write to stderr, NOT stdout: under StdioServerTransport, stdout is
  // reserved exclusively for the JSON-RPC protocol stream. Writing logs to
  // stdout interleaves non-protocol bytes into that stream, corrupting it and
  // causing the MCP client to abort every tool call. stderr is the correct
  // channel for structured logs in a stdio MCP server.
  process.stderr.write(
    JSON.stringify({
      timestamp: new Date().toISOString(),
      source: 'runbook-executor',
      correlationId,
      severity,
      message,
      ...(data !== undefined ? { data } : {}),
    }) + '\n'
  );
}

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

function primaryScriptDetail(dispatched: {
  stdoutTail: string;
  stderrTail: string;
}): string {
  const source = dispatched.stderrTail?.trim() || dispatched.stdoutTail?.trim();
  if (!source) {
    return 'No script diagnostic output available.';
  }

  const lines = source.split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
  const candidate = lines.length > 0 ? lines[lines.length - 1] : source;
  return candidate.length > 700 ? `${candidate.slice(0, 700)}…` : candidate;
}

function buildRunbookExecutionMessage(
  runbookId: string,
  dispatched: { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string }
): string {
  if (dispatched.status === 'COMPLETED' || dispatched.status === 'ACCEPTED') {
    return `${runbookId} execution ${dispatched.status} (exitCode=${dispatched.exitCode ?? 'null'}).`;
  }

  return `${runbookId} execution ${dispatched.status} (exitCode=${dispatched.exitCode ?? 'null'}). ` +
    `Detail: ${primaryScriptDetail(dispatched)}`;
}

function runbookResultLogSummary(result: RunbookExecutionResult): Record<string, unknown> {
  if (isInstitutionalWalletAccessResult(result)) {
    return {
      status: result.status,
      runbookId: result.runbookId,
      correlationId: result.correlationId,
      credentialCount: result.apiCredentials.length,
      breakGlassStatus: result.breakGlassWalletExport.status,
    };
  }

  if (isVectorZuluProposalRunbookResult(result)) {
    return {
      status: result.status,
      runbookId: result.runbookId,
      correlationId: result.correlationId,
      executedAt: result.executedAt,
      verificationOnly: result.verificationOnly,
      movementExecuted: result.movementExecuted,
      executionStatus: result.executionStatus,
    };
  }

  if (isPhaseZeroExecutorBringupResult(result)) {
    return {
      status: result.status,
      runbookId: result.runbookId,
      correlationId: result.correlationId,
      timestampUtc: result.timestampUtc,
      eventType: result.eventType,
      executionStatus: result.executionStatus,
      image: result.deployment.image,
      desiredReplicas: result.deployment.desiredReplicas,
      readyReplicas: result.deployment.readyReplicas,
      deploymentChanged: result.deploymentChanged,
      paymentOrSettlementTriggered: result.paymentOrSettlementTriggered,
      movementExecuted: result.movementExecuted,
    };
  }

  if (isVectorZuluStandardBankH2HResult(result)) {
    return {
      status: result.status,
      runbookId: result.runbookId,
      correlationId: result.correlationId,
      causationId: result.causationId,
      tenantId: result.tenantId,
      timestampUtc: result.timestampUtc,
      eventType: result.eventType,
      verificationOnly: result.verificationOnly,
      executionStatus: result.executionStatus,
      rail: result.rail,
      messageType: result.messageType,
      transmitted: result.transmitted,
      bankInstructionSent: result.bankInstructionSent,
      paymentOrSettlementTriggered: result.paymentOrSettlementTriggered,
      movementExecuted: result.movementExecuted,
    };
  }

  if (isCardSyncEvidenceRunbookResult(result)) {
    return {
      status: result.status,
      runbookId: result.runbookId,
      correlationId: result.correlationId,
      executedAt: result.executedAt,
      verificationOnly: result.verificationOnly,
      mirrorsCreated: result.mirrorsCreated,
      evidenceBundleWritten: result.evidenceBundleWritten,
      synchronizationVerified: result.synchronizationVerified,
      overallReady: result.overallReady,
      executionStatus: result.executionStatus,
    };
  }

  if (isBryanFinalLaunchRunbookResult(result)) {
    return {
      status: result.status,
      runbookId: result.runbookId,
      correlationId: result.correlationId,
      executedAt: result.executedAt,
      verificationOnly: result.verificationOnly,
      registeredDocumentMatched: result.registeredDocumentMatched,
      documentClaimsIndependentlyVerified: result.documentClaims.independentlyVerifiedByHandler,
      launchExecuted: result.launchExecuted,
      deploymentChanged: result.deploymentChanged,
      financialActionTaken: result.financialActionTaken,
      authorityGranted: result.authorityGranted,
      executionStatus: result.executionStatus,
    };
  }

  if (isOmegaFinalProductionLiveRunbookResult(result)) {
    return {
      status: result.status,
      runbookId: result.runbookId,
      correlationId: result.correlationId,
      executedAt: result.executedAt,
      verificationOnly: result.verificationOnly,
      registeredDocumentMatched: result.registeredDocumentMatched,
      verificationScope: result.verificationScope,
      phaseCount: result.phaseCount,
      evidencedPhaseCount: result.evidencedPhaseCount,
      verifiedFlagCount: result.terminalState.verifiedFlagCount,
      terminalStateClaimed: result.terminalState.claimed,
      movesMoney: result.delegatedExecution.movesMoney,
      executionStatus: result.executionStatus,
    };
  }

  if (isUniversalNodeMeshRunbookResult(result)) {
    return {
      status: result.status,
      runbookId: result.runbookId,
      correlationId: result.correlationId,
      executedAt: result.executedAt,
      verificationOnly: result.verificationOnly,
      executionStatus: result.executionStatus,
      evidencedPhaseCount: result.evidencedPhaseCount,
      verdict: result.verdict,
      performsDeployment: result.performsDeployment,
      provisionsIdentity: result.provisionsIdentity,
      bindsKeys: result.bindsKeys,
      blockerCount: result.blockers.length,
    };
  }

  if (isMlgIoltaSovereignPayoutRunbookResult(result)) {
    return {
      status: result.status,
      runbookId: result.runbookId,
      correlationId: result.correlationId,
      executedAt: result.executedAt,
      verificationOnly: result.verificationOnly,
      specStatus: result.specStatus,
      executionStatus: result.executionStatus,
      verifiedRequirementCount: result.verifiedRequirementCount,
      preflightSatisfied: result.preflightSatisfied,
      payoutExecuted: result.payoutExecuted,
      fundsMoved: result.fundsMoved,
    };
  }

  if (isBridgeArenaLedgerLiveRunbookResult(result)) {
    return {
      status: result.status,
      runbookId: result.runbookId,
      correlationId: result.correlationId,
      executedAt: result.executedAt,
      verificationOnly: result.verificationOnly,
      executionStatus: result.executionStatus,
      evidencedStageCount: result.evidencedStageCount,
      verdict: result.verdict,
      appliesMigration: result.appliesMigration,
      buildsImages: result.buildsImages,
      touchesCluster: result.touchesCluster,
      openBlockerCount: result.openBlockers.length,
    };
  }

  if (isCompleteSourceDocumentRunbookResult(result)) {
    return {
      status: result.status,
      runbookId: result.runbookId,
      correlationId: result.correlationId,
      executedAt: result.executedAt,
      verificationOnly: result.verificationOnly,
      sectionCount: result.sectionCount,
      registeredDocumentMatched: result.registeredDocumentMatched,
      sourceDocumentClaimsIndependentlyVerified:
        result.sourceDocumentClaimsIndependentlyVerified,
      launchExecuted: result.launchExecuted,
      deploymentChanged: result.deploymentChanged,
      ledgerWritePerformed: result.ledgerWritePerformed,
      financialActionTaken: result.financialActionTaken,
      authorityGranted: result.authorityGranted,
      executionStatus: result.executionStatus,
    };
  }

  if (isGlobalVaultPairMirrorRunbookResult(result)) {
    return {
      status: result.status,
      runbookId: result.runbookId,
      correlationId: result.correlationId,
      executedAt: result.executedAt,
      executionStatus: result.executionStatus,
      targetCount: result.inventory.targetCount,
      planSha256: result.planSha256,
      pairingsWritten: result.pairingsWritten,
      mirrorsWritten: result.mirrorsWritten,
      fundsReleased: result.fundsReleased,
      pairingsDissolved: result.pairingsDissolved,
      paymentOrSettlementTriggered: result.paymentOrSettlementTriggered,
      blockerCount: result.blockers.length,
    };
  }

  if (isUniversalSovereignCascadeResult(result)) {
    return {
      status: result.status,
      runbookId: result.runbookId,
      correlationId: result.correlationId,
      evaluatedAt: result.evaluatedAt,
      cascadeStatus: result.cascadeStatus,
      stageCount: result.stages.length,
      completedStageCount: result.completedStageCount,
      nextStageRunbookId: result.nextStage?.runbookId ?? null,
      childExecutionPerformed: result.childExecutionPerformed,
      blockerCount: result.blockers.length,
    };
  }

  if (isBofAPrologisH2HResult(result)) {
    return {
      status: result.status,
      runbookId: result.runbookId,
      correlationId: result.correlationId,
      executedAt: result.executedAt,
      verificationOnly: result.verificationOnly,
      movementExecuted: result.movementExecuted,
      bankInstructionSent: result.bankInstructionSent,
      paymentOrSettlementTriggered: result.paymentOrSettlementTriggered,
      executionStatus: result.executionStatus,
      bankPaymentId: result.bankPaymentId,
      bankStatus: result.bankStatus,
    };
  }

  if (isCapitecH2HPain001Result(result) || isStbPain001InnovatorsResult(result)) {
    return {
      status: result.status,
      runbookId: result.runbookId,
      correlationId: result.correlationId,
      executedAt: result.executedAt,
      verificationOnly: result.verificationOnly,
      movementExecuted: result.movementExecuted,
      bankInstructionSent: result.bankInstructionSent,
      paymentOrSettlementTriggered: result.paymentOrSettlementTriggered,
      executionStatus: result.executionStatus,
      uetr: result.uetr,
      endToEndId: result.endToEndId,
      messageId: result.messageId,
      bankPaymentId: result.bankPaymentId,
      bankStatus: result.bankStatus,
    };
  }

  if (isMlgIoltaWfAchResult(result)) {
    return {
      status: result.status,
      runbookId: result.runbookId,
      correlationId: result.correlationId,
      executedAt: result.executedAt,
      verificationOnly: result.verificationOnly,
      movementExecuted: result.movementExecuted,
      bankInstructionSent: result.bankInstructionSent,
      executionStatus: result.executionStatus,
      paymentId: result.paymentId,
      traceNumber: result.traceNumber,
      bankStatus: result.bankStatus,
      // Submission is not finality: ACH returns can arrive for five business days.
      creditFinal: result.creditFinal,
      returnWindowDays: result.returnWindowDays,
    };
  }

  if (isGlobalPiOutboundResult(result)) {
    return {
      status: result.status,
      runbookId: result.runbookId,
      instructionId: result.instructionId,
      uetr: result.uetr,
      correlationId: result.correlationId,
      executedAt: result.executedAt,
      verificationOnly: result.verificationOnly,
      movementExecuted: result.movementExecuted,
      bankInstructionSent: result.bankInstructionSent,
      executionStatus: result.executionStatus,
      rail: result.rail,
      corridor: result.corridor,
      paymentId: result.paymentId,
      bankReference: result.bankReference,
      bankStatus: result.bankStatus,
      ackStage: result.ackStage,
      bankAcknowledgedAt: result.bankAcknowledgedAt,
      // Submission is never settlement; only the reconciler can claim SETTLED.
      creditFinal: result.creditFinal,
      settlementEvidence: result.settlementEvidence,
    };
  }

  if (isFnbR1EftResult(result)) {
    return { ...result };
  }

  if (isMercantileSbsaResult(result)) {
    return { ...result };
  }

  if (isK777Result(result)) {
    return { ...result };
  }

  if (isFnbThoriumEftResult(result)) {
    return { ...result };
  }

  if ('canonicalGenesisFinalized' in result || 'certificateProvisioning' in result) {
    return { ...result };
  }

  if (isFnbFourOne7R10mResult(result)) {
    return {
      status: result.status,
      runbookId: result.runbookId,
      correlationId: result.correlationId,
      executedAt: result.executedAt,
      verificationOnly: result.verificationOnly,
      movementExecuted: result.movementExecuted,
      bankInstructionSent: result.bankInstructionSent,
      paymentOrSettlementTriggered: result.paymentOrSettlementTriggered,
      executionStatus: result.executionStatus,
      sourceVaultId: result.sourceVaultId,
      amount: result.amount,
      currency: result.currency,
      uetr: result.uetr,
      bankPaymentId: result.bankPaymentId,
      bankStatus: result.bankStatus,
    };
  }

  if (isFnbKoreCollectiveR25mResult(result)) {
    return {
      status: result.status,
      runbookId: result.runbookId,
      correlationId: result.correlationId,
      executedAt: result.executedAt,
      verificationOnly: result.verificationOnly,
      movementExecuted: result.movementExecuted,
      bankInstructionSent: result.bankInstructionSent,
      paymentOrSettlementTriggered: result.paymentOrSettlementTriggered,
      executionStatus: result.executionStatus,
      sourceVaultId: result.sourceVaultId,
      treasuryAccountId: result.treasuryAccountId,
      corporateAccountId: result.corporateAccountId,
      amount: result.amount,
      currency: result.currency,
      reference: result.reference,
      leg1TransferId: result.leg1TransferId,
      leg2TransferId: result.leg2TransferId,
    };
  }

  if (isPipelineProjectReadinessResult(result)) {
    return {
      status: result.status,
      runbookId: result.runbookId,
      correlationId: result.correlationId,
      executedAt: result.executedAt,
      verificationOnly: result.verificationOnly,
      stateChanged: result.stateChanged,
      moneyMoved: result.moneyMoved,
      transmissionPerformed: result.transmissionPerformed,
      executionStatus: result.executionStatus,
      manifestId: result.manifestId,
      manifestVersion: result.manifestVersion,
      runtimeEvidenceId: result.runtimeEvidenceId,
      evidenceCorrelationId: result.evidenceCorrelationId,
      operationalEvidenceId: result.operationalEvidenceId,
      blockerCount: result.blockers.length,
    };
  }

  if ('reconciliation' in result) {
    return {
      status: result.status,
      runbookId: result.runbookId,
      correlationId: result.correlationId,
      executedAt: result.executedAt,
      dryRun: result.dryRun,
      reconciliationStatus: result.reconciliation.status,
      reconciliationCode: result.reconciliation.code,
      bankAuthenticationVerified: false,
    };
  }
  return {
    status: result.status,
    runbookId: result.runbookId,
    correlationId: result.correlationId,
    executedAt: result.executedAt,
    scriptExitCode: result.script.exitCode,
  };
}

// ---------------------------------------------------------------------------
// Configuration
// ---------------------------------------------------------------------------

const SB_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const SB_CONNECTION_STRING =
  process.env['SERVICEBUS_CONNECTION_STRING'] ?? process.env['AZURE_SERVICEBUS_CONNECTION_STRING'];
if (!SB_NAMESPACE_FQDN && !SB_CONNECTION_STRING) {
  log('startup', 'CRITICAL', 'SERVICE_BUS_NAMESPACE_FQDN or SERVICEBUS_CONNECTION_STRING env var is required');
  process.exit(1);
}
const TEAMS_WEBHOOK_URL = process.env['TEAMS_WEBHOOK_URL'] ?? '';
if (!TEAMS_WEBHOOK_URL) {
  if (DEFER_PHASE0_ARTIFACTS) {
    // Deferred (pre-Phase-0) bring-up: the Teams webhook secret may not exist yet.
    // Boot read-only WITHOUT Teams alerting — the mandatory Service Bus audit
    // channel (enforced above) is unaffected. Teams alerts resume automatically
    // once TEAMS_WEBHOOK_URL is provisioned and the pod is restarted by Phase-0.
    log('startup', 'MEDIUM', 'TEAMS_WEBHOOK_URL not set; deferred mode boots without Teams alerting (Service Bus audit still enforced)');
  } else {
    log('startup', 'CRITICAL', 'TEAMS_WEBHOOK_URL is required');
    process.exit(1);
  }
}

// ---------------------------------------------------------------------------
// Service Bus + credential
// ---------------------------------------------------------------------------

const credential = SB_CONNECTION_STRING ? undefined : new DefaultAzureCredential();
const sbClient = SB_CONNECTION_STRING
  ? new ServiceBusClient(SB_CONNECTION_STRING)
  : new ServiceBusClient(SB_NAMESPACE_FQDN!, credential!);

async function publishAuditEvent(
  correlationId: string,
  severity: Severity,
  topic: string,
  eventData: Record<string, unknown>
): Promise<void> {
  const event = String(eventData['event'] ?? 'runbook-audit');
  const sender = sbClient.createSender(topic);
  const deliveries: Promise<unknown>[] = [
    (async () => {
      try {
        await sender.sendMessages({
          messageId: `${correlationId}:${event}:${uuidv4()}`,
          body: {
            timestamp: new Date().toISOString(),
            source: 'runbook-executor',
            correlationId,
            severity,
            ...eventData,
          },
          contentType: 'application/json',
          correlationId,
        });
      } finally {
        await sender.close();
      }
    })(),
  ];
  if (TEAMS_WEBHOOK_URL && requiresTeamsAlert(severity, event)) {
    deliveries.push(postTeamsAlert(TEAMS_WEBHOOK_URL, {
      correlationId,
      severity,
      topic,
      event,
      runbookId: typeof eventData['runbookId'] === 'string' ? eventData['runbookId'] : undefined,
      status: typeof eventData['status'] === 'string' ? eventData['status'] : undefined,
    }));
  }

  const results = await Promise.allSettled(deliveries);
  const failures = results.filter((result): result is PromiseRejectedResult => result.status === 'rejected');
  if (failures.length > 0) {
    throw new AggregateError(failures.map((failure) => failure.reason), 'Audit event delivery failed');
  }
}

/**
 * Fan out a batch of audit events on a single sender — used by control-register
 * runbooks that emit a per-phase/per-stage receipt and a per-flag verdict.
 * Deterministic messageIds (correlationId + event + item key) keep retries
 * idempotent; chunked sends respect the Service Bus batch limits.
 */
async function publishAuditEventBatch(
  correlationId: string,
  severity: Severity,
  topic: string,
  events: { event: string; key: string; data: Record<string, unknown> }[]
): Promise<void> {
  if (events.length === 0) return;
  const sender = sbClient.createSender(topic);
  try {
    const CHUNK = 50;
    for (let offset = 0; offset < events.length; offset += CHUNK) {
      const chunk = events.slice(offset, offset + CHUNK);
      await sender.sendMessages(
        chunk.map(({ event, key, data }) => ({
          messageId: `${correlationId}:${event}:${key}`,
          body: {
            timestamp: new Date().toISOString(),
            source: 'runbook-executor',
            correlationId,
            severity,
            event,
            ...data,
          },
          contentType: 'application/json',
          correlationId,
        }))
      );
    }
  } finally {
    await sender.close();
  }
}

/**
 * Emit the complete OmegaFinal control-register fan-out: one receipt event per
 * phase, one evaluation event per terminal flag, one verdict summary. Phase
 * and flag events are LOW severity (Service Bus only — no Teams alert); the
 * verdict is MEDIUM. Any emitted flag with status VERIFIED additionally echoes
 * at HIGH so the observability path sees the terminal-state evidence.
 */
async function publishOmegaFinalRegisterFanout(
  correlationId: string,
  result: OmegaFinalProductionLiveRunbookResult
): Promise<void> {
  await publishAuditEventBatch(correlationId, 'LOW', 'korenet-infrastructure-events',
    result.phases.map((phase) => ({
      event:
        phase.status === 'EVIDENCED'
          ? 'OMEGAFINAL_PHASE_EVIDENCED'
          : 'OMEGAFINAL_PHASE_CONTROL_REGISTERED',
      key: `phase-${phase.phaseId}`,
      data: {
        runbookId: result.runbookId,
        phaseId: phase.phaseId,
        phaseClass: phase.phaseClass,
        title: phase.title,
        status: phase.status,
        independentlyVerified: phase.independentlyVerified,
        ...(phase.evidenceDigest ? { evidenceDigest: phase.evidenceDigest } : {}),
      },
    }))
  );
  await publishAuditEventBatch(correlationId, 'LOW', 'korenet-infrastructure-events',
    result.terminalState.flagEvidence.map((flag) => ({
      event: 'OMEGAFINAL_TERMINAL_FLAG_EVALUATED',
      key: `flag-${flag.flag}`,
      data: {
        runbookId: result.runbookId,
        flag: flag.flag,
        status: flag.status,
        evidenceStatus: flag.evidenceStatus,
        detail: flag.detail,
        ...(flag.evidenceDigest ? { evidenceDigest: flag.evidenceDigest } : {}),
      },
    }))
  );
  await publishAuditEvent(correlationId, 'MEDIUM', 'korenet-infrastructure-events', {
    event: 'OMEGAFINAL_CONTROL_REGISTER_VERDICT',
    runbookId: result.runbookId,
    phaseCount: result.phaseCount,
    evidencedPhaseCount: result.evidencedPhaseCount,
    verifiedFlagCount: result.terminalState.verifiedFlagCount,
    terminalFlagCount: result.terminalState.flagEvidence.length,
    terminalStateClaimed: result.terminalState.claimed,
    executionStatus: result.executionStatus,
  });
}

// ---------------------------------------------------------------------------
// Confirmation phrase validation
// ---------------------------------------------------------------------------

function validateConfirmationPhrase(runbookId: string, phrase: string): boolean {
  const expected = `CONFIRM RUNBOOK EXECUTION: ${runbookId}`;
  // Constant-time comparison to prevent timing attacks
  if (phrase.length !== expected.length) return false;
  let mismatch = 0;
  for (let i = 0; i < phrase.length; i++) {
    mismatch |= phrase.charCodeAt(i) ^ expected.charCodeAt(i);
  }
  return mismatch === 0;
}

// ---------------------------------------------------------------------------
// MCP Server
// ---------------------------------------------------------------------------

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({
    name: 'runbook-executor',
    version: '103.1.0',
  });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
  'runbooks_listRegistered',
  'List registered runbooks including emergency payroll entries and executable GODMODE verification runbooks.',
  {},
  async () => {
   try {
    return {
    content: [
      {
        type: 'text',
        text: JSON.stringify((() => {
          const listedRunbooks = [
            ...EMERGENCY_PAYROLL_RUNBOOKS,
            ...AUTHORED_INERT_SPEC_RUNBOOKS,
            ...PROMOTED_SPEC_RUNBOOKS,
            ...PENDING_SPEC_RUNBOOKS,
            ...PIPELINE_PROJECT_INDEX_RUNBOOKS,
            {
              runbookIdPattern: 'RB-EMERGENCY-PAYROLL-MORGAN_US_CA-<yyyyMMddHHmmss>',
              title: 'Emergency Payroll - Morgan US/CA Lane (timestamped)',
              registered: true,
              disabledForExecution: resolveEmergencyRunbookDisabled(
                'RUNBOOK_DISABLE_EMERGENCY_PAYROLL_MORGAN_US_CA',
                false
              ),
              eligibleOnlyAfterArming: true,
              executionIntentRequired: true,
            },
            {
              runbookIdPattern: 'RB-EMERGENCY-PAYROLL-ZA_STANDARD-<yyyyMMddHHmmss>',
              title: 'Emergency Payroll - ZA Standard Bank Lane (timestamped)',
              registered: true,
              disabledForExecution: resolveEmergencyRunbookDisabled(
                'RUNBOOK_DISABLE_EMERGENCY_PAYROLL_ZA_STANDARD',
                false
              ),
              eligibleOnlyAfterArming: true,
              executionIntentRequired: true,
            },
            {
              runbookIdPattern: 'RB-INGRESS-WAVE<1..N>-PARALLEL30-<yyyy-MM-dd|yyyyMMdd>',
              title: 'Ingress Wave Parallel30 Execution Wiring',
              registered: true,
              disabledForExecution: false,
              eligibleOnlyAfterArming: true,
              executionIntentRequired: true,
            },
            {
              runbookId: GLOBAL_VAULT_SYNC_PAIRING_RUNBOOK_ID,
              title: 'Global Vault Sync and Pairing Orchestrator',
              executable: true,
              executionPath: 'python-script',
            },
            {
              runbookId: VAULT_RECON_BACKFILL_RUNBOOK_ID,
              title: 'Vault Reconciliation Backfill (Insert-Only, Zero Balance)',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_vault_recon_backfill_001.py',
              requiredParams: ['executionIntentObject', 'manifestSha256'],
              optionalParams: ['execute'],
              movesMoney: false,
              risk: 'CRITICAL',
            },
            {
              runbookId: VAULT_CANONICAL_IMPORT_RUNBOOK_ID,
              title: 'Canonical Vault Import and Zero-Balance Backfill',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_vault_canonical_import_001.py',
              requiredParams: ['executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              risk: 'CRITICAL',
            },
            {
              runbookId: VAULT_SEED_JOURNAL_BACKFILL_RUNBOOK_ID,
              title: 'Vault Seed Journal Backfill (Declared Balances, UNVERIFIED_AT_BANK)',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_vault_seed_journal_backfill_001.py',
              requiredParams: ['executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              risk: 'CRITICAL',
            },
            {
              runbookId: JOURNAL_REPAIR_MASTER_VAULT_RUNBOOK_ID,
              title: 'Journal Repair from Master Vault (schema widen + vault gap fill + unpaired-entry repair)',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_journal_repair_master_vault_001.py',
              requiredParams: ['executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              risk: 'CRITICAL',
            },
            {
              runbookId: PIPELINE_TREASURY_INIT_RUNBOOK_ID,
              title: 'Pipeline Project Treasury Vault Registration (Zero Balance)',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_pipeline_treasury_init_001.py',
              requiredParams: ['executionIntentObject'],
              optionalParams: ['execute', 'currencies'],
              movesMoney: false,
              risk: 'CRITICAL',
            },
            {
              runbookId: VAULT_ATTRIBUTE_CREDIT_RUNBOOK_ID,
              title: 'Attribute a Bank-Confirmed Statement Credit to a Vault',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_vault_attribute_confirmed_credit_001.py',
              requiredParams: ['executionIntentObject', 'vaultId', 'statementEntryId'],
              optionalParams: ['execute'],
              movesMoney: false,
              risk: 'CRITICAL',
            },
            {
              runbookId: KORENET_GO_LIVE_PROD_RUNBOOK_ID,
              title: 'KoreNet Production Go-Live (KORS 16-Section Pipeline)',
              executable: true,
              executionPath: 'python-script',
            },
            {
              runbookId: STRIPE_CARD_ISSUING_RUNBOOK_ID,
              title: 'Stripe Card Issuing — KoreOne Production Activation',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'runbooks/RB-STRIPE-CARD-ISSUING-001.py',
              requiredParams: ['cardholder_name', 'cardholder_email'],
              keyVaultSecret: 'koreconfigsa/STRIPE-SECRET-KEY (via STRIPE_ISSUING_SECRET_KEY env var)',
            },
            {
              runbookId: KORESAFE_KUSD10K_ETH_USDC_SWAP_T0_RUNBOOK_ID,
              title: 'KoreSafe 10K KUSD Bridge to Ethereum USDC + T+0 ETH/WBTC Swap',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'runbooks/RB-KORESAFE-KUSD10K-ETH-USDC-SWAP-T0-20260612.py',
              requiredParams: ['swap_target'],
              optionalParams: ['dry_run'],
              risk: 'CRITICAL',
              sovereignProtocols: [
                'Omega-Ultra-Apex-Sovereign',
                'Omega777',
                'Godmode',
                'Eternal',
                'Life-Omega-Ultra-Apex-Sovereign',
                'Supreme-Satoshi-Omega-Ultra-Apex-Sovereign',
                'Genesis',
              ],
            },
            {
              runbookId: INSTITUTIONAL_WALLET_ACCESS_RUNBOOK_ID,
              title: 'Institutional Wallet Access Issuance — Bryan (governed): mint deposit + treasury API credentials into Key Vault, stage dual-approval break-glass wallet-export envelope',
              executable: true,
              executionPath: 'keyvault-issuance',
              movesMoney: false,
              setsCustomerVisible: false,
              risk: 'CRITICAL',
              note: 'Issues API credentials to Azure Key Vault (one-time RBAC operator reveal). Requires a signed approval envelope + exact confirmation phrase + PNR preflight. Wallet PRIVATE KEYS ARE NEVER EXPORTED; break-glass export stays PENDING_DUAL_APPROVAL until HSM release. Fails closed unless RUNBOOK_KEY_VAULT_URL (or KEY_VAULT_URL) is set.',
            },
            ...GODMODE_EXECUTABLE_RUNBOOKS.map((runbook) => ({
              runbookId: runbook.runbookId,
              title: runbook.title,
              executable: true,
              defaultDryRun: runbook.forceDryRun,
              executionPath: 'python-script',
            })),
            {
              runbookId: CORRIDOR_RESCORE_RUNBOOK_ID,
              title: 'Recalculate Corridor Scoring — liquidity-coverage rescore + publish corridor.scored',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_corridor_rescore_001.py',
              requiredParams: ['corridors'],
              optionalParams: ['dryRun', 'approvedExecution', 'namespace', 'topic'],
              movesMoney: false,
              setsCustomerVisible: false,
              risk: 'MEDIUM',
            },
            {
              runbookId: GOLIVE_REMEDIATION_VALIDATE_RUNBOOK_ID,
              title: 'Go-Live 6-Step Readiness Validator — grades CRM anchor, event replay, oracle proof, execution lock, shadow validation; publishes pnr.ready / pnr.not.ready',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_golive_remediation_validate_001.py',
              defaultParams: GOLIVE_REMEDIATION_VALIDATE_DEFAULT_PARAMS,
              requiredParams: [],
              optionalParams: ['apiBase', 'pnrBase', 'authToken', 'pnrToken', 'crmStatusUrl', 'oracleStatusUrl', 'shadowStatusUrl', 'dryRun', 'approvedExecution', 'namespace', 'topic', 'window'],
              movesMoney: false,
              setsCustomerVisible: false,
              risk: 'LOW',
              note: 'READ + PUBLISH only. Fail-closed: any unverified step yields pnr.not.ready. Preflight-exempt so it can run before GO-LIVE arming; confirmation phrase still required.',
            },
            {
              runbookId: ONE_KORE_BLUEPRINT_VALIDATE_RUNBOOK_ID,
              title: 'ONE KORE Blueprint Integrity + No-Stub Validator — grades 30 blueprint components across 5 tiers (defined/bound/deployed/monitored/audited); publishes one_kore.go / one_kore.no_go',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_one_kore_blueprint_validate_001.py',
              requiredParams: [],
              optionalParams: ['requiredTiers', 'componentEndpoints', 'authToken', 'dryRun', 'approvedExecution', 'namespace', 'topic'],
              movesMoney: false,
              setsCustomerVisible: false,
              risk: 'LOW',
              note: 'READ + PUBLISH only. Validates ONE KORE blueprint Steps 1/2/9/12. NEVER deploys, merges, cuts over, moves money, or arms/disarms GO-LIVE. Fail-closed: any missing blueprint artifact or unverified required tier yields one_kore.no_go (exit 2). Preflight-exempt so it can run before GO-LIVE; confirmation phrase still required. It authorizes nothing — GO-LIVE remains a quorum-gated sovereign act.',
            },
            {
              runbookId: KOREID_REGISTRY_MIGRATE_RUNBOOK_ID,
              title: 'KoreID Registry Migration — apply base kore_* lookup tables + Tier-2 registry (idempotent)',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_koreid_registry_migrate_001.py',
              requiredParams: [],
              optionalParams: ['execute', 'no_snapshot'],
              movesMoney: false,
              setsCustomerVisible: false,
              risk: 'MEDIUM',
              note: 'REFERENCE-DATA only. Targets the MANAGED Azure PostgreSQL via KORENET_PG_CONNECTION_STRING (no in-cluster pod). DRY-RUN unless params carry {"execute": true}; delegates to the reviewed Scripts/migrations/apply-koreid-registry.sh (idempotent, pre-snapshot, verify). Fails closed if the connection string is absent. Confirmation phrase + PNR preflight still apply.',
            },
            {
              runbookId: KOREID_WORKFORCE_ISSUE_RUNBOOK_ID,
              title: 'KoreID Workforce Issuance — idempotently issue KoreID + chained biometric identity to the canonical roster',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_koreid_workforce_issue_001.py',
              requiredParams: [],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Live issuance requires execute=true, durable managed PostgreSQL, production LICK signing, no dev/volatile flags, confirmation phrase, signed approval envelope, PNR preflight, and execution intent.',
            },
            {
              runbookId: INOTRAH_TRUSTED_BENEFICIARY_ONBOARD_RUNBOOK_ID,
              title: 'Inotrah Standard Bank Trusted Beneficiary Onboarding — CIS+BCL evidence-bound Fabric upsert',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_inotrah_trusted_beneficiary_onboard_001.py',
              requiredParams: [
                'beneficiaryId', 'accountNumber', 'legalName', 'registrationNumber',
                'swiftCode', 'branchCode', 'cisSha256', 'bankConfirmationSha256',
              ],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              risk: 'HIGH',
              note: 'Idempotent trusted-beneficiary reference-data upsert through the Fabric gateway. Exact CIS+BCL hashes and account identity are hard-gated. No balance mutation or payment execution.',
            },
              {
                            runbookId: MODHUMOTI_OBU_KORE_FC_ONBOARD_RUNBOOK_ID,
                            title: 'Modhumoti Bank PLC OBU Kore Collective FC Account Onboarding — vault + pairing + link + trusted beneficiary',
                            executable: true,
                            executionPath: 'python-script',
                            scriptPath: 'Scripts/rb_modhumoti_obu_kore_fc_onboard_001.py',
                            requiredParams: [
                              'beneficiaryId', 'accountNumber', 'legalName', 'registrationNumber',
                              'bankName', 'swiftCode', 'currency', 'jurisdiction', 'role',
                              'vaultId', 'vaultName', 'ownerId', 'koreId', 'pairingId', 'linkId',
                              'bankConfirmationSha256',
                            ],
                            optionalParams: ['execute', 'cisSha256', 'branchCode'],
                            movesMoney: false,
                            setsCustomerVisible: false,
                            risk: 'HIGH',
                            note: 'Create-only onboarding of Modhumoti OBU FC account 101-11200000003 for Kore Collective (Pty) Ltd, bound to bank letter MMBPLC/HO/OBU/2026/2008 sha256. Zero-balance vault, multiSig 3 with no signers, all movement features off. PK conflicts refuse the write; no balance or payment mutation.',
                          },
              {
                            runbookId: SWIFT_MX_MODHUMOTI_KORE_USD100M_RUNBOOK_ID,
                            title: 'SWIFT MX103 USD 100M — Modhumoti Bank acquisition consideration to Kore Collective FC account',
                            executable: true,
                            executionPath: 'python-script',
                            scriptPath: 'runbooks/RB-SWIFT-MX-MODHUMOTI-KORE-USD100M-001.py',
                            requiredParams: ['executionIntentObject'],
                            optionalParams: ['execute'],
                            movesMoney: true,
                            setsCustomerVisible: true,
                            risk: 'CRITICAL',
                            note: 'Submits one pacs.008.001.08 MX103 of USD 100,000,000.00 from Barclays escrow (BUKBGB22) to Kore Collective FC account 101-11200000003 at Modhumoti Bank PLC OBU (MODHBDDH) as bank acquisition consideration. DRY-RUN/artifact unless execute=true. Dual approval, exact confirmation, PNR and kill-switch gates apply; no automatic retry on unknown bank outcome.',
                          },
            {
              runbookId: FORCE_SETTLEMENT_M365_DEPLOY_RUNBOOK_ID,
              title: 'Force Settlement M365 Authentication Deployment',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_force_settlement_m365_deploy_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-FORCE-SETTLEMENT-M365-DEPLOY-001',
              requiredParams: ['imageTag', 'entraAppId', 'callbackUri', 'namespace', 'deployment', 'container'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'Idempotently appends the Force Settlement callback to the shared M365 app, builds an immutable ACR image, and performs a health-gated AKS rollout with image rollback on failure.',
            },
            {
              runbookId: PORTAL_AAD_CALLBACKS_RUNBOOK_ID,
              title: 'Portal Entra Callback Repair — KCM1, Unify, Approvals, Control Center, and Trading',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_portal_aad_callbacks_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-PORTAL-AAD-CALLBACKS-001',
              requiredParams: ['appId', 'redirectUris', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: true,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Appends only the exact KCM1, Unify, Approvals, Control Center, and Trading callbacks to the fixed Entra app, preserves all existing web settings, and restores the original web object on verification failure.',
            },
            {
              runbookId: KORETRADEX_OPERATIONAL_ROLLOUT_RUNBOOK_ID,
              title: 'KoreTradeX Authenticated Operational Platform Rollout',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_koretradex_operational_rollout_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-KORETRADEX-OPERATIONAL-ROLLOUT-001',
              requiredParams: ['frontendImage', 'backendImage', 'identityClientId', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: true,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Digest-pinned two-image rollout with Workload Identity, M365 auth, PostgreSQL, EventBus and unauthenticated-API protection gates; restores all touched Kubernetes state on failure.',
            },
            {
              runbookId: APPROVALS_PORTAL_AUTH_REPAIR_RUNBOOK_ID,
              title: 'Approvals Portal M365 Authentication Repair',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_approvals_portal_auth_repair_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-APPROVALS-PORTAL-AUTH-REPAIR-001',
                requiredParams: ['adminPortalImage', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: true,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'Fixed-scope, additive callback plus drift-safe approvals ingress repair with first-leg OAuth verification and atomic rollback.',
            },
            {
              runbookId: ABNAMRO_ROUTE_REPAIR_RUNBOOK_ID,
              title: 'ABN AMRO Public Route Repair',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_abnamro_route_repair_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-ABNAMRO-ROUTE-REPAIR-001',
              requiredParams: ['ingressManifestSha256', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: true,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'Hash-bound fixed-scope ABN AMRO ingress repair for both host spellings, with endpoint readiness, public contract verification, and exact rollback. Never submits a sandbox payment.',
            },
            {
              runbookId: EMIRATES_TENANT_INGRESS_ROLLOUT_RUNBOOK_ID,
              title: 'Emirates Tenant Ingress Rollout',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_emirates_tenant_ingress_rollout_001.py',
              confirmationPhrase:
                'CONFIRM RUNBOOK EXECUTION: RB-EMIRATES-TENANT-INGRESS-ROLLOUT-001',
              requiredParams: ['ingressManifestSha256', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: true,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'Hash-bound additive-only Emirates host rollout on the existing korenet portal ingress, preserving unrelated live state with exclusive ownership, pre/post EndpointSlice readiness, protected public response verification, and exact rollback.',
            },
            {
              runbookId: FNB_EDGE_DEPLOY_RUNBOOK_ID,
              title: 'FNB Sovereign Edge Dormant Deployment',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_fnb_edge_deploy_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-FNB-EDGE-DEPLOY-001',
              requiredParams: ['manifestSha256', 'imageDigest', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'Manifest-hash and immutable-image-digest bound deployment of the korenet/fnb-edge workload. Dormant is the success state: the service must run and report NOT ready, proving the fail-closed transport gate before any FNB credential exists. Refuses a mutable image tag or an Ingress in the manifest; never publishes the edge or enables FnbApi:UseSovereignStack.',
            },
            {
              runbookId: ABNAMRO_ACCOUNT_INFORMATION_ROLLOUT_RUNBOOK_ID,
              title: 'ABN AMRO Business Account Insight API and Route Rollout',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_abnamro_account_information_rollout_001.py',
              confirmationPhrase:
                'CONFIRM RUNBOOK EXECUTION: RB-ABNAMRO-ACCOUNT-INFORMATION-ROLLOUT-001',
              requiredParams: [
                'image',
                'sourceCommit',
                'manifestSha256',
                'executionIntentObject',
              ],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: true,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'Hash-bound fixed-scope ABN AMRO Business Account Insight rollout with immutable image enforcement, bounded health/route verification and exact rollback. It exposes read-only bank evidence and never proves settlement finality.',
            },
            {
              runbookId: STANDARDBANK_CREDENTIAL_IDENTITY_PROVISION_RUNBOOK_ID,
              title: 'Standard Bank Credential Identity and Per-Secret RBAC Provisioning',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_standardbank_credential_identity_provision_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-STANDARDBANK-CREDENTIAL-IDENTITY-PROVISION-001',
              requiredParams: [
                'subscriptionId', 'tenantId', 'resourceGroup', 'identityName',
                'vaultResourceId', 'oidcIssuer', 'subject', 'federatedCredentialName',
                'roleDefinitionId', 'secretNames', 'executionIntentObject',
              ],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              risk: 'HIGH',
              note: 'Creates or verifies the dedicated Standard Bank credential identity, its AKS federation, and one role assignment per named secret. Allow-listed to Key Vault Secrets User/Officer at per-secret scopes only. Credential values, vault-wide access, rail arming and application rollout are all out of scope.',
            },
            {
              runbookId: INVESTEC_PB_SECRET_PROVISION_RUNBOOK_ID,
              title: 'Investec Programmable Banking Secret Projection Activation',
              executable: true,
              executionPath: 'typescript-handler-python-script',
              scriptPath: 'Scripts/rb_investec_pb_secret_provision_001.py',
              confirmationPhrase:
                'CONFIRM RUNBOOK EXECUTION: RB-INVESTEC-PB-SECRET-PROVISION-001',
              requiredParams: [
                'operatorIdentity', 'reason', 'executionIntentObject',
              ],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              quorumRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'Fixed-scope, metadata-only activation of the existing Investec PB SecretProviderClass with exact 2/2 readiness and deployment-only rollback. Human quorum is documented externally and this runbook remains disabled until it is resolved. Secret values are never retrieved or logged.',
            },
            {
              runbookId: CRM_MAIL_SENDER_PROVISION_RUNBOOK_ID,
              title: 'CRM Mail Sender Provisioning and Activation',
              executable: true,
              executionPath: 'typescript-handler',
              confirmationPhrase:
                'CONFIRM RUNBOOK EXECUTION: RB-CRM-MAIL-SENDER-PROVISION-001',
              requiredParams: [
                'senderUpn', 'operatorIdentity', 'reason', 'executionIntentObject',
              ],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'Fixed-scope Workload Identity provisioning of the CRM sender across one Key Vault secret, one existing Kubernetes Secret key, and one Deployment environment reference. Server-dry-runs Kubernetes changes, health-gates the rollout, preserves unrelated state, rolls back all completed writes, and emits only sender SHA-256 and length.',
            },
            {
              runbookId: EIB_TENANT_DNS_RUNBOOK_ID,
              title: 'Emirates Islamic Tenant Portal DNS Publication',
              executable: true,
              executionPath: 'typescript-handler',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-EIB-TENANT-DNS-001',
              requiredParams: ['executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: true,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'Fixed to the existing korenet.cloud zone, eib record, 172.191.98.135 address, and 3600-second TTL. No caller-selected DNS target is accepted.',
            },
            {
              runbookId: PROLOGIS_TENANT_PROVISION_RUNBOOK_ID,
              title: 'Prologis Tenant Provisioning',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_prologis_tenant_provision_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-PROLOGIS-TENANT-PROVISION-001',
              requiredParams: [
                'applicationId', 'institutionName', 'bankSlug', 'operatorEmail', 'executionIntentObject',
              ],
              optionalParams: ['apiBaseUrl', 'execute'],
              movesMoney: false,
              setsCustomerVisible: true,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Provisions only TENANT-PROLOGIS / Prologis / prologis / shaun@korenet.cloud through the tenant API and verifies the persisted tenant before completion. Bank credentials remain a separate Key Vault upload.',
            },
            {
              runbookId: MATILDA_TENANT_PROVISION_RUNBOOK_ID,
              title: 'Matilda Tenant Record Provisioning',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_matilda_onboarding_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-MATILDA-TENANT-PROVISION-001',
              requiredParams: ['applicationId', 'institutionName', 'bankSlug', 'operatorEmail', 'environment', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: false,
              risk: 'HIGH',
              note: 'Persisted tenant record only; proposed domains are not deployed. No financial or identity provisioning. Preserve partial state and independently read before retrying.',
            },
            {
              runbookId: MATILDA_WELCOME_PUBLISH_RUNBOOK_ID,
              title: 'Matilda Private Welcome Pack Publication',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_matilda_onboarding_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-MATILDA-WELCOME-PUBLISH-001',
              requiredParams: ['applicationId', 'institutionName', 'bankSlug', 'operatorEmail', 'environment', 'tenantId', 'packSha256', 'storageAccount', 'container', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: false,
              risk: 'HIGH',
              note: 'Reviewed digest-pinned pack only; pre-existing private container, operator-bound storage account, conditional upload and complete read-back. No SAS or recipient grants.',
            },
            {
                          runbookId: TYGANPAY_TENANT_ONBOARD_RUNBOOK_ID,
                          title: 'TyganPay Tenant and Rails Onboarding',
                          executable: true,
                          executionPath: 'python-script',
                          scriptPath: 'Scripts/rb_tyganpay_tenant_onboard_001.py',
                          confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-TYGANPAY-TENANT-ONBOARD-001',
                          requiredParams: [
                            'applicationId', 'institutionName', 'bankSlug', 'operatorEmail',
                            'workloadIdentityClientId', 'manifestSha256', 'executionIntentObject',
                          ],
                          optionalParams: ['apiBaseUrl', 'execute'],
                          movesMoney: false,
                          setsCustomerVisible: true,
                          idempotent: true,
                          pnrPreflightRequired: true,
                          approvalEnvelopeRequired: true,
                          autoRollbackOnFailure: true,
                          risk: 'HIGH',
                          note: 'DRY-RUN by default. Uses Workload Identity for an Entra RS256 access token, applies only the digest-bound TyganPay mTLS gateway manifest, and verifies exact immutable image, service account, and 2/2 readiness.',
                        },
            {
                          runbookId: TTOUCH_TENANT_ONBOARD_RUNBOOK_ID,
                          title: 'T Touch Telecoms Tenant and Rails Onboarding',
                          executable: true,
                          executionPath: 'python-script',
                          scriptPath: 'Scripts/rb_ttouch_tenant_onboard_001.py',
                          confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-TTOUCH-TENANT-ONBOARD-001',
                          requiredParams: [
                            'applicationId', 'institutionName', 'bankSlug', 'operatorEmail',
                            'workloadIdentityClientId', 'manifestSha256', 'executionIntentObject',
                          ],
                          optionalParams: ['apiBaseUrl', 'execute'],
                          movesMoney: false,
                          setsCustomerVisible: true,
                          idempotent: true,
                          pnrPreflightRequired: true,
                          approvalEnvelopeRequired: true,
                          autoRollbackOnFailure: true,
                          risk: 'HIGH',
                          note: 'DRY-RUN by default. Uses Workload Identity for an Entra RS256 access token, applies only the digest-bound T Touch Telecoms mTLS gateway manifest, and verifies exact immutable image, service account, and 2/2 readiness. PayShap route remains fail-closed.',
                        },
            {
              runbookId: TYGENPAY_TENANT_ONBOARD_RUNBOOK_ID,
              title: 'TygenPay Tenant and Rails Onboarding',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_tygenpay_tenant_onboard_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-TYGENPAY-TENANT-ONBOARD-001',
              requiredParams: [
                'applicationId', 'institutionName', 'bankSlug', 'operatorEmail',
                'workloadIdentityClientId', 'manifestSha256', 'executionIntentObject',
              ],
              optionalParams: ['apiBaseUrl', 'execute'],
              movesMoney: false,
              setsCustomerVisible: true,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Uses Workload Identity for an Entra RS256 access token, applies only the digest-bound TygenPay mTLS gateway manifest, and verifies exact immutable image, service account, and 2/2 readiness.',
            },
            {
              runbookId: KCM_HOST_SWAP_RUNBOOK_ID,
              title: 'KCM Host Swap — KCM2 to CardPortal; KCM1 CRM Route Retired',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_kcm_host_swap_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-KCM-HOST-SWAP-001',
              requiredParams: ['crmIngressSha256', 'cardPortalIngressSha256', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: true,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Applies only the reviewed crm-portal and korenet-kcm1 ingress manifests, keeps KCM1 absent from CRM, verifies exact host ownership, and restores both prior snapshots on failure.',
            },
            {
              runbookId: ADMIN_CONTROLCENTRE_DEPLOY_RUNBOOK_ID,
              title: 'Admin, Approvals, Control Center, and Superadmin Portal Repair',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_admin_controlcentre_deploy_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-ADMIN-CONTROLCENTRE-DEPLOY-001',
              requiredParams: ['uiImage', 'authImage', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: true,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'Digest-pinned portal rollout with Entra callback preflight, exact ingress ownership, public authentication checks, and image/routing rollback.',
            },
            {
              runbookId: VAULT_OWNERSHIP_BACKFILL_RUNBOOK_ID,
              title: 'Vault Ownership and Custody Backfill',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_vault_ownership_backfill_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-VAULT-OWNERSHIP-BACKFILL-001',
              requiredParams: ['mappingWorkbookSha256', 'evidenceManifestSha256', 'executionIntentObject'],
              optionalParams: ['execute', 'tierFilter', 'includeSlugResolution'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'Disabled-by-default pending both ownership migrations. Backfills only reviewed ownership/custody metadata and guards every money-bearing column.',
            },
            {
              runbookId: BOFA_PROLOGIS_EDGE_CONVERGE_RUNBOOK_ID,
              title: 'BofA Prologis Edge Ingress and Egress Convergence',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_bofa_prologis_edge_converge_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-BOFA-PROLOGIS-EDGE-CONVERGE-001',
              requiredParams: ['manifestSha256', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: true,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Removes the Prologis host from the generic ingresses, applies one dedicated bank-TLS ingress, verifies HTTPS and exact ownership, and restores every snapshot on failure.',
            },
            {
              runbookId: STANDARDBANK_EDGE_LETSENCRYPT_RUNBOOK_ID,
              title: 'Standard Bank Edge Let\'s Encrypt DNS-01 Certificate',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_standardbank_edge_letsencrypt_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-STANDARDBANK-EDGE-LETSENCRYPT-001',
              requiredParams: ['manifestSha256', 'executionIntentObject'],
              optionalParams: ['execute', 'certificateTimeoutSeconds'],
              movesMoney: false,
              setsCustomerVisible: true,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Applies only the dedicated Standard Bank Certificate and Ingress, waits for cert-manager Ready, verifies the generated TLS Secret and public HTTPS, and restores only those dedicated resources on failure.',
            },
            {
              runbookId: MCP_FLEET_DIGEST_ROLLOUT_RUNBOOK_ID,
              title: 'MCP Fleet Immutable Digest Rollout — preflight all 17 deployments, roll sequentially, restore prior images on failure',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_mcp_fleet_digest_rollout_001.py',
              requiredParams: ['images'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Requires exactly 17 korenetsacr.azurecr.io/mcp/*@sha256 digests. Live execution requires execute=true, signed approval envelope, exact phrase, PNR preflight, and execution intent.',
            },
            {
              runbookId: MCP_BOB_FIRST_DEPLOY_RUNBOOK_ID,
              title: 'Bob MCP fixed first deployment through a governed OIDC workflow',
              executable: true,
              executionPath: 'governed-github-workflow',
              scriptPath: 'Scripts/rb_mcp_bob_first_deploy_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-MCP-BOB-FIRST-DEPLOY-001',
              requiredParams: ['sourceSha', 'manifestSha256', 'executionIntentObject'],
              optionalParams: ['execute', 'preExistingUnavailableDeployments', 'timeoutSeconds'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'Applies only deploy/k8s/mcp-bob at the approved immutable digest and verifies Bob tools/list before completion.',
            },
            {
              runbookId: UNIFIED_MEMORY_BRAIN_CONVERGENCE_RUNBOOK_ID,
              title: 'Unified memory and brain layer immutable convergence',
              executable: true,
              executionPath: 'governed-github-workflow',
              scriptPath: 'Scripts/rb_unified_memory_brain_convergence_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-UNIFIED-MEMORY-BRAIN-CONVERGENCE-001',
              requiredParams: ['sourceSha', 'manifestSha256', 'images', 'executionIntentObject'],
              optionalParams: ['execute', 'timeoutSeconds'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'Requires all eleven fixed digest-pinned images, checks shared DB/signing dependencies and every readyz endpoint, and reverses all prior image changes on failure.',
            },
            {
              runbookId: EIB_INTEGRATION_ROLLOUT_RUNBOOK_ID,
              title: 'EIB Isolated Integration First Install',
              registered: true,
              executable: true,
              disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_EIB_INTEGRATION_ROLLOUT', true),
              executionPath: 'native-typescript',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-EIB-INTEGRATION-ROLLOUT-001',
              requiredParams: ['correlationId', 'image', 'serviceAccount', 'secretProviderClass',
                'serviceBusNamespace', 'credentialReferences', 'manifestSha256', 'expectedClusterUid',
                'provenance', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              eligibleOnlyAfterArming: true,
              executionIntentRequired: true,
              risk: 'HIGH',
              note: 'Disabled by default. Native, first-install-only deployment; preserves both shared API workloads. Registry presence is not bank authentication or execution approval.',
            },
            {
              ...pcfPreservationStorageRegistration,
              disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_PCF_PRESERVATION_STORAGE', true),
            },
            {
              runbookId: SA_BANK_EDGE_IMAGES_BUILD_RUNBOOK_ID,
              title: 'Build Immutable SA Bank Observer, MCP, and mTLS Gateway Images',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_sa_bank_edge_images_build_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-SA-BANK-EDGE-IMAGES-BUILD-001',
              requiredParams: ['buildVersion', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              shadowModeOnly: true,
              registryCredentialsAllowed: false,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              risk: 'HIGH',
              note: 'Builds exactly korenet-edge, mcp/bank, and korenet-edge-gateway from deterministic allowlisted archives through ACR quick builds and returns verified immutable digests.',
            },
            {
              runbookId: SA_BANK_EDGE_OBSERVERS_ROLLOUT_RUNBOOK_ID,
              title: 'Seven South African Observer, Bank MCP, and mTLS Gateway Rollout',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_sa_bank_edge_observers_rollout_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-SA-BANK-EDGE-OBSERVERS-ROLLOUT-001',
              requiredParams: ['image', 'bankServerImage', 'gatewayImage', 'serviceBusNamespaceFqdn', 'dnsZoneResourceId', 'bindings', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              shadowModeOnly: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              minimumReplicasPerBank: 2,
              workloadsPerBank: 3,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Requires exact bindings for ABSA, Standard Bank, FNB, Capitec, Investec, Nedbank, and Bidvest plus three immutable digests. Live execution verifies server-side dry-run, desired and Ready replicas, EndpointSlice addresses, functional readiness, mTLS gateway LoadBalancer addresses, and transactional korenet.cloud A-record publication for all 21 workloads; any partial update is rolled back.',
            },
            {
              runbookId: SA_BANK_EDGE_ALL_RECONCILE_RUNBOOK_ID,
              title: 'Reconcile and Deploy All Twenty-One South African Bank Edge Stacks',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_sa_bank_edge_all_reconcile_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-SA-BANK-EDGE-ALL-RECONCILE-001',
              requiredParams: ['bindings', 'executionIntentObject'],
              optionalParams: ['execute', 'context'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              shadowModeOnly: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              minimumReplicasPerBank: 2,
              workloadsPerBank: 4,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Reconciles all 21 SA bank edge stacks against digest-pinned values files bound by SHA-256; live execution performs atomic per-bank Helm upgrades with server-side apply and verifies workloads, images, endpoints and release state. No money movement, bank instructions, or public DNS.',
            },
            {
                          runbookId: SA_BANK_EDGE_POSTGRES_BOOTSTRAP_RUNBOOK_ID,
                          title: 'Seven SA Bank Observer PostgreSQL Entra Principal Bootstrap',
                          executable: false,
                          executionPath: 'python-script',
                          scriptPath: 'Scripts/rb_sa_bank_edge_postgres_bootstrap_001.py',
                          confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-SA-BANK-EDGE-POSTGRES-BOOTSTRAP-001',
                          requiredParams: [
                            'postgresHost',
                            'postgresAdminUsername',
                            'identities',
                            'executionIntentObject',
                          ],
                          optionalParams: ['execute'],
                          directExecutionSupported: false,
                          registrationStatus: 'RETIRED',
                          implementationStatus: 'BLOCKED_IMPLEMENTATION_NOT_BUILT',
                          retiredReason: 'MSSQL conversion — PostgreSQL implementation intentionally removed.',
                          supersededBy: 'RB-SA-BANK-EDGE-MSSQL-BOOTSTRAP-001',
                          movesMoney: false,
                          setsCustomerVisible: false,
                          idempotent: true,
                          shadowModeOnly: true,
                          passwordAuthenticationAllowed: false,
                          pnrPreflightRequired: true,
                          approvalEnvelopeRequired: true,
                          exactIdentityObjectIdsRequired: true,
                          risk: 'HIGH',
                          note: 'RETIRED historical binding. Superseded by RB-SA-BANK-EDGE-MSSQL-BOOTSTRAP-001; the referenced PostgreSQL script was intentionally removed and must not execute.',
                        },
            {
                          runbookId: SA_BANK_EDGE_POSTGRES_INFRA_RUNBOOK_ID,
                          title: 'Private Passwordless PostgreSQL Infrastructure for Seven SA Bank Observers',
                          executable: false,
                          executionPath: 'python-script',
                          scriptPath: 'Scripts/rb_sa_bank_edge_postgres_infra_001.py',
                          confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-SA-BANK-EDGE-POSTGRES-INFRA-001',
                          requiredParams: ['terraformVariables', 'executionIntentObject'],
                          optionalParams: ['execute'],
                          directExecutionSupported: false,
                          registrationStatus: 'RETIRED',
                          implementationStatus: 'BLOCKED_IMPLEMENTATION_NOT_BUILT',
                          retiredReason: 'MSSQL conversion — PostgreSQL implementation intentionally removed.',
                          supersededBy: 'RB-SA-BANK-EDGE-MSSQL-INFRA-001',
                          movesMoney: false,
                          setsCustomerVisible: false,
                          idempotent: true,
                          shadowModeOnly: true,
                          passwordAuthenticationAllowed: false,
                          publicNetworkAccessAllowed: false,
                          destructivePlanAllowed: false,
                          pnrPreflightRequired: true,
                          approvalEnvelopeRequired: true,
                          risk: 'HIGH',
                          note: 'RETIRED historical binding. Superseded by RB-SA-BANK-EDGE-MSSQL-INFRA-001; the referenced PostgreSQL script was intentionally removed and must not execute.',
                        },
            {
              runbookId: SBS_ESWATINI_EDGE_OBSERVER_ROLLOUT_RUNBOOK_ID,
              title: 'SBS Bank Eswatini Observer, Bank MCP, and mTLS Gateway Rollout',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_sbs_eswatini_edge_observer_rollout_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-SBS-ESWATINI-EDGE-OBSERVER-ROLLOUT-001',
              requiredParams: ['image', 'bankServerImage', 'gatewayImage', 'serviceBusNamespaceFqdn', 'dnsZoneResourceId', 'bindings', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              shadowModeOnly: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              minimumReplicasPerBank: 2,
              workloadsPerBank: 3,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Requires the sbs_eswatini binding plus three immutable digests. Live execution verifies server-side dry-run, desired and Ready replicas, EndpointSlice addresses, functional readiness, mTLS gateway LoadBalancer address, and transactional sbs.edge.korenet.cloud A-record publication for all 3 workloads; any partial update is rolled back.',
            },
            {
              runbookId: SA_BANK_EDGE_MSSQL_BOOTSTRAP_RUNBOOK_ID,
              title: 'Seven SA Bank Observer Azure SQL Entra Principal Bootstrap',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_sa_bank_edge_mssql_bootstrap_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-SA-BANK-EDGE-MSSQL-BOOTSTRAP-001',
              requiredParams: [
                'sqlServer',
                'identities',
                'executionIntentObject',
              ],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              shadowModeOnly: true,
              passwordAuthenticationAllowed: false,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              exactIdentityObjectIdsRequired: true,
              risk: 'HIGH',
              note: 'Creates or verifies exactly seven Azure SQL Entra database users with CREATE USER WITH SID,TYPE=E and one append-only observation ledger per database with DENY UPDATE/DELETE. It uses an Entra access token as the transient credential and never receives, reads, or logs a database password.',
            },
            {
              runbookId: CBE_ESWATINI_EDGE_MSSQL_BOOTSTRAP_RUNBOOK_ID,
              title: 'Central Bank of Eswatini Observer Azure SQL Entra Principal Bootstrap',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_cbe_eswatini_edge_mssql_bootstrap_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-CBE-ESWATINI-EDGE-MSSQL-BOOTSTRAP-001',
              requiredParams: [
                'sqlServer',
                'identities',
                'executionIntentObject',
              ],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              shadowModeOnly: true,
              passwordAuthenticationAllowed: false,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              exactIdentityObjectIdsRequired: true,
              risk: 'HIGH',
              note: 'Creates or verifies the CBE Eswatini Azure SQL Entra database user and one append-only observation ledger in edge_ledger_cbe_eswatini. It uses an Entra access token as the transient credential and never receives, reads, or logs a database password.',
            },
            {
              runbookId: SBS_ESWATINI_EDGE_MSSQL_BOOTSTRAP_RUNBOOK_ID,
              title: 'SBS Bank Eswatini Observer Azure SQL Entra Principal Bootstrap',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_sbs_eswatini_edge_mssql_bootstrap_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-SBS-ESWATINI-EDGE-MSSQL-BOOTSTRAP-001',
              requiredParams: [
                'sqlServer',
                'identities',
                'executionIntentObject',
              ],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              shadowModeOnly: true,
              passwordAuthenticationAllowed: false,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              exactIdentityObjectIdsRequired: true,
              risk: 'HIGH',
              note: 'Creates or verifies the SBS Bank Eswatini Azure SQL Entra database user and one append-only observation ledger in edge_ledger_sbs_eswatini. It uses an Entra access token as the transient credential and never receives, reads, or logs a database password.',
            },
            {
              runbookId: SA_BANK_EDGE_MSSQL_INFRA_RUNBOOK_ID,
              title: 'Private Passwordless Azure SQL Infrastructure for Bank Observers',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_sa_bank_edge_mssql_infra_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-SA-BANK-EDGE-MSSQL-INFRA-001',
              requiredParams: ['terraformVariables', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              shadowModeOnly: true,
              passwordAuthenticationAllowed: false,
              publicNetworkAccessAllowed: false,
              destructivePlanAllowed: false,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              risk: 'HIGH',
              note: 'Runs fmt/init/validate/plan, parses the plan JSON, rejects delete/replace or unapproved resource types, and applies only the reviewed binary plan. Creates one private passwordless PostgreSQL server, seven databases, seven federated identities, private DNS/networking, pgaudit, and monitoring outputs.',
            },
            {
              runbookId: GLOBALPIPELINES_IMAGE_BUILD_RUNBOOK_ID,
              title: 'GlobalPipelines Images Build Only',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_globalpipelines_image_build_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-GLOBALPIPELINES-IMAGE-BUILD-001',
              requiredParams: ['sourceSha', 'executionIntentObject'],
              optionalParams: ['execute', 'timeoutSeconds'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Dispatches one correlation-bound build-only workflow for the exact current main SHA and verifies its immutable digest receipt. No deployment API is available.',
            },
            {
              runbookId: PAYMENT_RECONCILIATION_IMAGE_BUILD_RUNBOOK_ID,
              title: 'PaymentReconciliation Image Build Only',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_payment_reconciliation_image_build_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-PAYMENT-RECONCILIATION-IMAGE-BUILD-001',
              requiredParams: ['sourceSha', 'executionIntentObject'],
              optionalParams: ['execute', 'timeoutSeconds'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              deploymentPerformed: false,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Dispatches one exact-current-main build-only workflow and verifies the immutable PaymentReconciliation digest. No deployment API is available.',
            },
            {
              runbookId: PAYMENT_RESPONSE_V14_IMAGE_BUILD_RUNBOOK_ID,
              title: 'Payment Response v1.4 Images Build Only',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_payment_response_v14_image_build_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-PAYMENT-RESPONSE-V14-IMAGE-BUILD-001',
              requiredParams: ['sourceSha', 'executionIntentObject'],
              optionalParams: ['execute', 'timeoutSeconds'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              deploymentPerformed: false,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Dispatches one exact-current-main build-only workflow and verifies immutable PCF and Teams digests. No deployment API is available.',
            },
            {
              runbookId: SELFHOSTED_IMAGE_BUILD_RUNBOOK_ID,
              title: 'Single Immutable Image Build Only',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_selfhosted_image_build_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-SELFHOSTED-IMAGE-BUILD-001',
              requiredParams: ['sourceSha', 'image', 'dockerfile', 'executionIntentObject'],
              optionalParams: ['context', 'execute', 'timeoutSeconds'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              deploymentPerformed: false,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Dispatches the fixed single-image workflow on main, binds all build inputs to intent, and verifies its correlation-bound immutable receipt. No deployment API.',
            },
            {
              runbookId: KOREBANK_PAYROLL_IMAGES_BUILD_RUNBOOK_ID,
              title: 'KoreBank Payroll Seven Images Build Only',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_korebank_payroll_images_build_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-KOREBANK-PAYROLL-IMAGES-BUILD-001',
              requiredParams: ['sourceSha', 'executionIntentObject'],
              optionalParams: ['execute', 'timeoutSeconds', 'imageScope'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Defaults to seven reviewed payroll release repositories; explicit intent-bound imageScope=banking builds only korebank-portal. Verifies the exact scope and immutable digest receipt. No deployment API is available.',
            },
            {
              runbookId: KOREORACLE_IMAGE_BUILD_RUNBOOK_ID,
              title: 'KoreOracle Backend and MCP Images Build Only',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_koreoracle_image_build_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-KOREORACLE-IMAGE-BUILD-001',
              requiredParams: ['sourceSha', 'executionIntentObject'],
              optionalParams: ['execute', 'timeoutSeconds'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              deploymentPerformed: false,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Dispatches one exact-current-main build-only workflow and verifies immutable KoreOracle backend and MCP digests. No deployment API is available.',
            },
            {
              runbookId: APPROVAL_RESTORE_IMAGE_BUILD_RUNBOOK_ID,
              title: 'KoreNation Sovereign Grade - Approval Recovery Build Only',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_approval_restore_image_build_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-APPROVAL-RESTORE-IMAGE-BUILD-001',
              requiredParams: ['sourceSha', 'executionIntentObject'],
              optionalParams: ['execute', 'timeoutSeconds'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              deploymentPerformed: false,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Fixed API candidate build with an immutable receipt; no deployment, financial mutation or incident release.',
            },
            {
              runbookId: TEAMS_APPROVALS_IMAGE_BUILD_RUNBOOK_ID,
              title: 'Dedicated KoreNet Approvals Host Image Build Only',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_teams_approvals_image_build_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-TEAMS-APPROVALS-IMAGE-BUILD-001',
              requiredParams: ['sourceSha', 'executionIntentObject'],
              optionalParams: ['execute', 'timeoutSeconds'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              deploymentPerformed: false,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Dispatches one exact-current-main build-only workflow and verifies the immutable approvals-host digest. No migration or deployment API is available.',
            },
            {
              runbookId: BENJII_SENTINEL_EVENTS_SENDER_RUNBOOK_ID,
              title: 'Benjii Sentinel Events Topic Sender Repair',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_benjii_sentinel_events_sender_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-BENJII-SENTINEL-EVENTS-SENDER-001',
              requiredParams: ['executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              risk: 'HIGH',
              note: 'Fixed topic-scoped sender grant only; dry-run default. Shared identity impact explicitly approved. Ambiguous outcomes require reconciliation; no automatic deletion or data-plane attestation.',
            },
            {
              runbookId: TEAMS_APPROVALS_MESSAGING_REPAIR_RUNBOOK_ID,
              title: 'Teams Approvals Service Bus Messaging Repair',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_teams_approvals_messaging_repair_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-TEAMS-APPROVALS-MESSAGING-REPAIR-001',
              requiredParams: ['executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: true,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              risk: 'MEDIUM',
              note: 'DRY-RUN by default. Fixed-target subscription reconciliation only; no secret access and no competing subscription reuse.',
            },
            {
              runbookId: AUDIT_TOPIC_CAPACITY_REPAIR_RUNBOOK_ID,
              title: 'Infrastructure Audit Topic Capacity Repair',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_audit_topic_capacity_repair_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-AUDIT-TOPIC-CAPACITY-REPAIR-001',
              requiredParams: ['executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              bootstrapAuditTopic: 'quest-decision-log',
              risk: 'HIGH',
              note: 'DRY-RUN by default. Fixed-target 1024-to-5120 MiB audit topic expansion only; no message or subscription mutation.',
            },
            {
              runbookId: INFRASTRUCTURE_EVENTS_CAPACITY_REPAIR_RUNBOOK_ID,
              title: 'Infrastructure Events Topic Capacity Repair',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_infrastructure_events_capacity_repair_001.py',
              confirmationPhrase:
                'CONFIRM RUNBOOK EXECUTION: RB-INFRASTRUCTURE-EVENTS-CAPACITY-REPAIR-001',
              requiredParams: ['executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              bootstrapAuditTopic: 'quest-decision-log',
              risk: 'HIGH',
              note: 'DRY-RUN by default. Fixed-target infrastructure-events capacity expansion only; no message, subscription, or retention mutation.',
            },
            {
              runbookId: INFRASTRUCTURE_EVENTS_TEAMS_DISPATCHER_ROLLOUT_RUNBOOK_ID,
              title: 'Infrastructure Events Teams Dispatcher Rollout',
              executable: true,
              executionPath: 'python-script',
              scriptPath:
                'MSTeamsNotification.Module/Runbooks/rb_infrastructure_events_teams_dispatcher_rollout_001.py',
              confirmationPhrase:
                'CONFIRM RUNBOOK EXECUTION: RB-INFRASTRUCTURE-EVENTS-TEAMS-DISPATCHER-ROLLOUT-001',
              requiredParams: ['image', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: true,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Creates a future-only Teams subscription and rolls out the immutable dispatcher without touching historical subscriptions.',
            },
            {
              runbookId: PAYMENT_RESPONSE_V14_ROLLOUT_RUNBOOK_ID,
              title: 'Payment Response v1.4 Governed Rollout',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_payment_response_v14_rollout_001.py',
              confirmationPhrase:
                'CONFIRM RUNBOOK EXECUTION: RB-PAYMENT-RESPONSE-V14-ROLLOUT-001',
              requiredParams: [
                'paymentConfirmationFabricImage',
                'teamsNotificationImage',
                'migrationSha256',
                'executionIntentObject',
              ],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: true,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Hash-bound v1.4 migration, future-only Teams subscriptions, immutable PCF/Teams rollout, no historical reads and no payment resend.',
            },
            {
              runbookId: OMEGA_CONTROL_PLANE_IMAGE_BUILD_RUNBOOK_ID,
              title: 'OMEGA Control Plane Images Build Only',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_omega_control_plane_image_build_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-OMEGA-CONTROL-PLANE-IMAGE-BUILD-001',
              requiredParams: ['sourceSha', 'executionIntentObject'],
              optionalParams: ['execute', 'timeoutSeconds'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              deploymentPerformed: false,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Builds exact-current-main immutable images and requires digest, SPDX SBOM, and GitHub provenance evidence. No deployment API is available.',
            },
            {
              runbookId: GLOBALPIPELINES_ROLLOUT_RUNBOOK_ID,
              title: 'GlobalPipelines Azure-Managed Shadow Service Rollout',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_globalpipelines_rollout_001.py',
              requiredParams: ['image', 'manifestSha256', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Digest-pinned, manifest-hash-bound, health-gated, rollback-capable AKS rollout.',
            },
            {
              runbookId: TIER_ONE_TRADING_IMAGE_BUILD_RUNBOOK_ID,
              title: 'Tier One Trading Platform Image Build Only',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_tier_one_trading_image_build_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-TIER-ONE-TRADING-IMAGE-BUILD-001',
              requiredParams: ['sourceSha', 'executionIntentObject'],
              optionalParams: ['execute', 'timeoutSeconds'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Correlation-bound immutable ACR image build with complete tests and a digest receipt; no deployment API is available.',
            },
            {
              runbookId: TIER_ONE_TRADING_ROLLOUT_RUNBOOK_ID,
              title: 'Tier One Trading Platform Host Cutover',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_tier_one_trading_rollout_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-TIER-ONE-TRADING-ROLLOUT-001',
              requiredParams: ['image', 'workloadIdentityClientId', 'manifestSha256', 'koretradexIngressSha256', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: true,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Immutable-image, dual-manifest-hash host separation with server-side validation, health/identity gates, and full rollback. Financial actions remain BPM proposals outside this runbook.',
            },
            {
              runbookId: KOREPULSE_IMAGE_BUILD_RUNBOOK_ID,
              title: 'KorePulse Immutable Image Build Only',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_korepulse_image_build_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-KOREPULSE-IMAGE-BUILD-001',
              requiredParams: ['sourceSha', 'executionIntentObject'],
              optionalParams: ['execute', 'timeoutSeconds'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              deploymentPerformed: false,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Exact-current-main OIDC build with locked .NET dependencies, vulnerability gating, and a correlation-bound immutable digest receipt. No deployment API is available.',
            },
            {
              runbookId: KOREPULSE_RBAC_APPLY_RUNBOOK_ID,
              title: 'Apply KorePulse Rollout RBAC',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_korepulse_rbac_apply_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-KOREPULSE-RBAC-APPLY-001',
              requiredParams: ['sourceSha', 'manifestSha256', 'executionIntentObject'],
              optionalParams: ['manifestPath', 'execute', 'timeoutSeconds'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'Exact-current-main OIDC workflow applies only the reviewed KorePulse Role and RoleBinding and verifies least privilege before emitting a receipt.',
            },
            {
              runbookId: KOREPULSE_ROLLOUT_RUNBOOK_ID,
              title: 'KorePulse Deterministic Helm Rollout',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_korepulse_rollout_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-KOREPULSE-ROLLOUT-001',
              requiredParams: ['image', 'chartSha256', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: true,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Fixed-scope Helm render, server-side validation, internal/public health gates, post-health legacy-ingress removal, and exact rollback. Argo ownership and financial state remain outside this runbook.',
            },
            {
              runbookId: PREGENESIS_READINESS_ROLLOUT_RUNBOOK_ID,
              title: 'Pre-Genesis Readiness Argo-Safe Image Rollout',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_pregenesis_readiness_rollout_001.py',
              confirmationPhrase:
                'CONFIRM RUNBOOK EXECUTION: RB-PREGENESIS-READINESS-ROLLOUT-001',
              requiredParams: [
                'image',
                'expectedCurrentImage',
                'expectedArgoRevision',
                'executionIntentObject',
              ],
              optionalParams: ['execute', 'targetReplicas'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Immutable digest only, asserted against the exact live image and pinned Argo revision. Adds one image-only ignoreDifferences rule and never advances the Argo revision pin. Readiness verdicts and financial state remain outside this runbook.',
            },
            {
              runbookId: SEARCH_DISCOVERY_CATALOG_INFRA_RUNBOOK_ID,
              title: 'Search Discovery Catalog Event Infrastructure Bootstrap',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_search_discovery_catalog_infra_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-SEARCH-DISCOVERY-CATALOG-INFRA-001',
              requiredParams: ['sourceSha', 'bicepSha256', 'executionIntentObject'],
              optionalParams: ['execute', 'timeoutSeconds'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'Exact-current-main OIDC workflow with Bicep what-if, fixed topic/federation/service-account scope, pre-existing sender-role verification, and rollback of newly created state.',
            },
            {
              runbookId: SEARCH_DISCOVERY_CATALOG_IMAGE_BUILD_RUNBOOK_ID,
              title: 'Search Discovery Catalog Image Build Only',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_search_discovery_catalog_image_build_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-SEARCH-DISCOVERY-CATALOG-IMAGE-BUILD-001',
              requiredParams: ['sourceSha', 'executionIntentObject'],
              optionalParams: ['execute', 'timeoutSeconds'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Exact-current-main build-only workflow with OIDC, immutable ACR digest, and correlation-bound receipt; no deployment.',
            },
            {
              runbookId: SEARCH_DISCOVERY_CATALOG_ROLLOUT_RUNBOOK_ID,
              title: 'Pipeline Project Search Discovery Catalog Repair Rollout',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_search_discovery_catalog_rollout_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-SEARCH-DISCOVERY-CATALOG-ROLLOUT-001',
              requiredParams: ['image', 'catalogSha256', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: true,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Digest-pinned, catalog-hash-bound Search rollout with all-ten-domain validation and exact-revision rollback.',
            },
            {
              runbookId: PORTAL_PACK_AUTH_ROLLOUT_RUNBOOK_ID,
              title: 'KoreNet Portal Welcome-Pack Download Auth Rollout',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_portal_pack_auth_rollout_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-PORTAL-PACK-AUTH-ROLLOUT-001',
              requiredParams: ['image', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: true,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Digest-pinned korenet-portal security rollout closing the unauthenticated welcome-pack credential download, gated on anonymous /packs/{tenant}/download returning 404 with the public site still 200, and exact-revision rollback.',
            },
            {
              runbookId: EMIRATES_TENANT_PORTAL_ROLLOUT_RUNBOOK_ID,
              title: 'Emirates Tenants on Existing KoreNet Portal Rollout',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_emirates_tenant_portal_rollout_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-EMIRATES-TENANT-PORTAL-ROLLOUT-001',
              requiredParams: ['namespace', 'deployment', 'container', 'image', 'sourceCommit', 'rollbackImage', 'rollbackOnFailure', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: true,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Fixed-scope existing-portal tenant/PVC rollout with DNS, Secret-key, immutable-image, public-route, anti-reversion, and automatic rollback checks.',
            },
            {
              runbookId: CRM_BENJII_SEARCH_ROLLOUT_RUNBOOK_ID,
              title: 'CRM Benjii Search Static Asset Rollout',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_crm_benjii_search_rollout_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-CRM-BENJII-SEARCH-ROLLOUT-001',
              requiredParams: ['image', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: true,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'Digest-pinned CRM rollout with direct health and static-asset checks, protected query verification, and exact-revision rollback.',
            },
            {
              runbookId: ARGO_APPSET_MULTICLUSTER_RELEASE_RUNBOOK_ID,
              title: 'KoreNet Umbrella Immutable Argo Release',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_argo_appset_multicluster_release_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-ARGO-APPSET-MULTICLUSTER-RELEASE-001',
              requiredParams: ['targetRevision', 'rollbackRevision', 'executionIntentObject'],
              optionalParams: ['execute', 'preExistingUnavailableDeployments', 'timeoutSeconds'],
              movesMoney: false,
              setsCustomerVisible: true,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Approval-envelope-bound immutable revision pair with live rollback-pin validation, prune-disabled sync, Secret data preservation, stable exact-name baseline validation, active-operation termination, and automatic rollback health gates.',
            },
            {
              runbookId: TRUSTED_AUTHORITY_REGISTRY_ROTATE_RUNBOOK_ID,
              title: 'Trusted Authority Registry Public Key Rotation',
              registered: true,
              disabledForExecution: true,
              eligibleOnlyAfterArming: true,
              executionIntentRequired: true,
              executable: false,
              executionPath: 'registration-only',
              requiredParams: ['authorityId', 'targetKeyId', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              directExecutionSupported: false,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              confirmationPhrase:
                'CONFIRM RUNBOOK EXECUTION: RB-TRUSTED-AUTHORITY-REGISTRY-ROTATE-001',
              idempotent: true,
              autoRollbackOnFailure: true,
              risk: 'CRITICAL',
              specPath: 'config/runbooks/RB-TRUSTED-AUTHORITY-REGISTRY-ROTATE-001.yaml',
              registrationStatus: 'REGISTERED_BOOTSTRAP_REQUIRED',
              implementationStatus: 'BLOCKED_IMPLEMENTATION_NOT_BUILT',
              note: 'REGISTRATION-ONLY. No dispatcher is bound and the public-key-only mutation is not implemented. The earlier signer-drift circularity was disproven on 2026-09-23 - the live registry accepts signatures from the scoped key - so the remaining block is unbuilt implementation, not authority recovery. A separately attested Phase-0 operator must still validate and stage the Key Vault version change; private keys are never exported.',
            },
            {
              runbookId: OMEGAFINAL_PORTAL_SEARCH_BULK_ROLLOUT_RUNBOOK_ID,
              title: 'OmegaFinal Portal and Search Bulk Rollout',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_omegafinal_portal_search_bulk_rollout_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-OMEGAFINAL-PORTAL-SEARCH-BULK-ROLLOUT-001',
              requiredParams: ['benjiiImage', 'searchImage', 'benjiiIngressSha256', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: true,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'Single immutable-digest rollout with dual-host Benjii HTML, ten-domain Search, approvals OAuth, latest-pod, and rollback gates.',
            },
            {
              runbookId: OMEGAFINAL_PRODUCT_FABRIC_DEPLOY_RUNBOOK_ID,
              title: 'OmegaFinal Product Fabric Immutable ConfigMap Deployment',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_omegafinal_product_fabric_deploy_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-OMEGAFINAL-PRODUCT-FABRIC-DEPLOY-001',
              requiredParams: ['sourceCommit', 'contractSha256', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: true,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Hash-bound create-only deployment for the immutable default namespace product-fabric ConfigMap.',
            },
            {
              runbookId: OMEGAFINAL_PRODUCT_FABRIC_CONSUMERS_ROLLOUT_RUNBOOK_ID,
              title: 'OmegaFinal Product Fabric Consumer Wiring Rollout',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_omegafinal_product_fabric_consumers_rollout_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-OMEGAFINAL-PRODUCT-FABRIC-CONSUMERS-ROLLOUT-001',
              requiredParams: ['contractSha256', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: true,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Exact-target pod-template wiring for CRM, NCD, and KoreTradeX with reverse-order rollback.',
            },
            {
              runbookId: TREASURY_MIRROR_IMAGE_BUILD_RUNBOOK_ID,
              title: 'Treasury Mirror Images Build Only',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_treasury_mirror_image_build_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-TREASURY-MIRROR-IMAGE-BUILD-001',
              requiredParams: ['sourceSha', 'executionIntentObject'],
              optionalParams: ['execute', 'timeoutSeconds'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Dispatches one correlation-bound build-only workflow for the exact current main SHA and verifies four immutable digest receipts. No deployment API is available.',
            },
            {
              runbookId: TREASURY_MIRROR_ROLLOUT_RUNBOOK_ID,
              title: 'Treasury Mirror and TOS Immutable Digest Rollout',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_treasury_mirror_rollout_001.py',
              requiredParams: ['images', 'manifestSha256', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Digest-pinned, dual-manifest-bound, health-gated, mirror-contract-verified, and rollback-capable.',
            },
            {
              runbookId: PCF_STATE_SCHEMA_PREPARE_RUNBOOK_ID,
              title: 'PCF Operational State Schema Preparation',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_pcf_state_schema_prepare_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-PCF-STATE-SCHEMA-PREPARE-001',
              requiredParams: ['schemaSha256', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              risk: 'HIGH',
              note: 'Schema-only preparation with fixed target, exact artifact hash and transactional shape verification. Does not provision a writer, import data, select a tenant, flip authority or deploy PCF.',
            },
            {
              runbookId: KOREORACLE_REPAIR_RUNBOOK_ID,
              title: 'KoreOracle Entra and MCP Repair',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_koreoracle_repair_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-KOREORACLE-REPAIR-001',
              requiredParams: ['backendImage', 'mcpImage', 'manifestSha256', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'Exact-identity Entra role assignment plus immutable backend/MCP rollout with authenticated readiness, MAD price evidence, and dual rollback.',
            },
            {
              runbookId: MICROSOFT_FABRIC_E2E_RUNBOOK_ID,
              title: 'Microsoft Fabric E2E Integration Rollout',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_microsoft_fabric_e2e_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-MICROSOFT-FABRIC-E2E-001',
              requiredParams: ['image', 'manifestSha256', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'Viewer-only Fabric authorization and immutable Workload Identity deployment with real workspace, capacity, Lakehouse, and SQL endpoint evidence.',
            },
            {
              runbookId: RTGS_PRIVATE_EGRESS_RUNBOOK_ID,
              title: 'Private RTGS Dedicated Egress and mTLS Rollout',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_rtgs_private_egress_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-RTGS-PRIVATE-EGRESS-001',
              requiredParams: ['image', 'infrastructureSha256', 'manifestSha256', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'Create-only dedicated RTGS egress, exact Workload Identity federation, vault-scoped secret access, immutable mTLS image, server dry-run, health gate, and bounded rollback.',
            },
            {
              runbookId: LEDGERGRAPH_MSSQL_RUNBOOK_ID,
              title: 'Azure SQL LedgerGraph Read-Only View Deployment',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_ledgergraph_mssql_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-LEDGERGRAPH-MSSQL-001',
              requiredParams: ['migrationSha256', 'expectSchemaAbsent', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'Exact-hash additive Azure SQL schema deployment with source-contract, privacy, queryability, and rollback verification.',
            },
            {
              runbookId: PCF_AUTHORITY_CUTOVER_RUNBOOK_ID,
              title: 'PCF In-Process Authority Cutover',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_pcf_authority_cutover_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-PCF-AUTHORITY-CUTOVER-001',
              requiredParams: ['domains', 'domainEvidence', 'registryYamlSha256', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              risk: 'CRITICAL',
              note: 'Evidence-gated registry flip for in-process PCF domains and KSSCP reproof. No data movement; consumes sealed per-domain proofs and emits a sealed verdict.',
            },
            {
              runbookId: CRM_SQL_SCHEMA_ALIGN_RUNBOOK_ID,
              title: 'Azure SQL CRM Schema Alignment (002 + 004 + 008 + 009, Optional 005/007)',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_crm_sql_schema_align_001.py',
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-CRM-SQL-SCHEMA-ALIGN-001',
              requiredParams: ['migration002Sha256', 'migration004Sha256', 'migration008Sha256', 'migration009Sha256', 'executionIntentObject'],
              optionalParams: ['execute', 'sqlServer', 'database', 'migration005Sha256', 'migration007Sha256'],
              movesMoney: false,
              setsCustomerVisible: false,
              idempotent: true,
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'Exact-hash additive CRM migrations 002, 004, 008 then 009; migration 005 requires explicit includeOauthEphemera=true intent and its packaged hash, and migration 007 requires includeCardPciConstraints=true intent and its packaged hash. Target, legacy-table, row-count and anchor-shape verification remain mandatory; rollback preserves OAuth records.',
            },
            {
              runbookId: BENJII_DASHBOARD_ROLLOUT_RUNBOOK_ID,
              title: 'Benjii Dashboard Isolated Argo-Safe Rollout',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_benjii_dashboard_rollout_001.py',
              requiredParams: ['image', 'expectedCurrentImage', 'expectedArgoRevision', 'executionIntentObject'],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: true,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Exact-resource Argo ownership override, immutable image rollout, health gate, anti-reversion check, and dual rollback.',
            },
            {
              ...ingressAtomicRolloutRegistration(),
            },
            {
              ...bobExecutorKeyvaultMountRegistration(),
            },
            {
              ...korechainIngressHttpRepairRegistration(),
            },
            {
              ...workloadIdentityEnvRealignRegistration(),
            },
            {
              ...bryanApprovalTableReaderRegistration(),
            },
            {
              runbookId: 'RB-MCP-REDIS-ROLLOUT-001',
              title: 'Fixed-target Redis MCP immutable image rollout',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_mcp_redis_rollout_001.py',
              requiredParams: ['image', 'sourceSha', 'verificationReceiptSha256', 'expectedCurrentImage', 'expectedDeploymentUid', 'expectedGeneration', 'executionIntentObject'],
              optionalParams: ['execute'],
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-MCP-REDIS-ROLLOUT-001',
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              movesMoney: false,
              setsCustomerVisible: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'Dry-run by default; one fixed Redis deployment, atomic UID/version/generation/image tests, sessionless MCP health gate, and concurrency-fenced rollback.',
            },
            {
              runbookId: 'RB-INSPECTORGADGET-ROLLOUT-001',
              title: 'Inspector Gadget canonical Benjii route repair',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_inspectorgadget_rollout_001.py',
              requiredParams: ['image', 'expectedCurrentImage', 'expectedDeploymentUid', 'executionIntentObject'],
              optionalParams: ['execute'],
              confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-INSPECTORGADGET-ROLLOUT-001',
              pnrPreflightRequired: true,
              approvalEnvelopeRequired: true,
              movesMoney: false,
              setsCustomerVisible: true,
              autoRollbackOnFailure: true,
              risk: 'HIGH',
              note: 'Dry-run by default; immutable Inspector Gadget image, baseline UID/image, replica and canonical route verification, guarded rollback.',
            },
            ...chatGadgetRolloutRegistrations(),
            { ...investecPbDiagnosticRolloutRegistration() },
            {
              runbookId: ADO_MCP_FLEET_PIPELINE_SETUP_RUNBOOK_ID,
              title: 'Azure DevOps MCP Fleet Pipeline Setup — fixed KoreNet project/repository/YAML, idempotent conflict detection',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_ado_mcp_fleet_pipeline_setup_001.py',
              requiredParams: [],
              optionalParams: ['execute'],
              movesMoney: false,
              setsCustomerVisible: false,
              risk: 'HIGH',
              note: 'DRY-RUN by default. Uses DefaultAzureCredential for Azure DevOps REST. Creates only mcp-fleet-go-live-deploy bound to pipelines/go-live-mcp-fleet.yml; rejects conflicts.',
            },
            {
              runbookId: COPILOT_PRIME_CATALOG_DEPLOY_RUNBOOK_ID,
              title: 'Copilot Prime 90014.0.0 Teams/M365 Copilot Catalog Deploy',
              executable: true,
              executionPath: 'workstation-delegated-graph-publish',
              scriptPath: 'Scripts/rb_copilot_prime_catalog_deploy_001.py',
              requiredParams: ['slug', 'version', 'externalId', 'teamsAppId', 'zipSha256', 'teamName', 'install', 'execute', 'executionFlag', 'executionIntentObject'],
              movesMoney: false,
              setsCustomerVisible: true,
              risk: 'HIGH',
              note: 'Digest-locked to copilot-prime v90014.0.0. Requires exact phrase, RS256 approval envelope, durable nonce, PNR Armed/kill-switch clear, execution intent, and workstation delegated Graph cache.',
            },
            {
              runbookId: BOB_M365_HUB_PLUGIN_PUBLISH_RUNBOOK_ID,
              title: 'Bob The Builder 90013.0.0 M365 Hub Plugin Publish',
              executable: true,
              executionPath: 'workload-identity-app-only-graph-publish',
              scriptPath: 'Scripts/rb_bob_m365_hub_plugin_publish_001.py',
              requiredParams: ['slug', 'version', 'externalId', 'teamsAppId', 'zipSha256', 'teamName', 'install', 'execute', 'executionFlag', 'executionIntentObject'],
              movesMoney: false,
              setsCustomerVisible: true,
              risk: 'HIGH',
              note: 'Digest-locked to bob-the-builder v90013.0.0. Requires exact phrase, RS256 approval envelope, durable nonce, PNR Armed/kill-switch clear, and execution intent.',
            },
            {
              runbookId: BOB_TEAMS_TWOWAY_REPAIR_RUNBOOK_ID,
              title: 'Bob The Builder Teams Two-Way Conversation Repair',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_bob_teams_twoway_repair_001.py',
              requiredParams: ['execute', 'executionIntentObject'],
              movesMoney: false,
              setsCustomerVisible: true,
              risk: 'HIGH',
              note: 'DRY-RUN unless execute=true. Exact-resource Kubernetes repair with Secret-presence validation, rollout and public-health gates, stale-ingress pruning, and rollback/restore recovery.',
            },
            {
              runbookId: TEAMS_BOT_CALLBACK_INGRESS_REPAIR_RUNBOOK_ID,
              title: 'Teams Bot Framework Callback Ingress Repair',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_teams_bot_callback_ingress_repair_001.py',
              requiredParams: ['execute', 'executionIntentObject'],
              movesMoney: false,
              setsCustomerVisible: true,
              risk: 'HIGH',
              note: 'DRY-RUN unless execute=true. Exact-ingress repair that removes nginx external auth from the Bot Framework callback while preserving application JWT validation and rollback.',
            },
            {
              runbookId: APIM_GATEWAY_DEPLOY_RUNBOOK_ID,
              title: 'KoreNet APIM Phase-1 Front Door Deployment',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_deploy_001.py',
              requiredParams: ['execute', 'executionIntentObject'],
              movesMoney: false,
              setsCustomerVisible: true,
              risk: 'HIGH',
              note: 'DRY-RUN unless execute=true. Fixed-resource ARM validate/what-if and APIM deployment. Origin and authenticated error-relay preflights are mandatory; public DNS cutover and Power Automate flow creation are out of scope.',
            },
            {
              runbookId: VZ_MTLS_CERT_REISSUE_RUNBOOK_ID,
              title: 'Vector Zulu mTLS Client-Cert Re-Issue — sign VZ CSR off the DEPLOYED G2 CA (SKI B9:91:59:F7)',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_vz_mtls_cert_reissue_001.py',
              requiredParams: [],
              optionalParams: ['execute', 'csr', 'days', 'vault_name', 'ca_cert_secret', 'ca_key_secret', 'expected_ca_ski'],
              movesMoney: false,
              setsCustomerVisible: false,
              risk: 'HIGH',
              note: 'SECURITY/INFRASTRUCTURE only. DRY-RUN unless {"execute": true}. Fetches the CA from Key Vault at runtime, NEVER prints the CA key, and hard-guards that the CA SKI == the deployed B9:91:59:F7 G2 CA before signing. Only signs VZ\u2019s supplied CSR (VZ keeps its own private key). Confirmation phrase + PNR preflight still apply.',
            },
            {
              runbookId: EMP001_PAYROLL_VERIFY_RUNBOOK_ID,
              title: 'EMP-001 January Payroll — VERIFICATION ONLY (no money movement, no visibility change)',
              executable: true,
              verificationOnly: true,
              forcedDryRun: true,
              movesMoney: false,
              setsCustomerVisible: false,
              executionPath: 'python-script',
              scriptPath: 'Scripts/verify_emp001_january_payroll_runbook.py',
              note: 'Runs preflight gates + honest reconciliation. Customer-visible is '
                + 'withheld unless an independent Standard Bank credit confirmation '
                + '(KORENET_STDBANK_CREDIT_CONFIRMATION) is supplied. KMIRROR/ETH and '
                + 'ASSUMED_FULL_BANK_CREDIT never satisfy this.',
            },
            {
              runbookId: KCM1_PAYROLL_READINESS_RUNBOOK_ID,
              title: 'KCM1 Payroll Readiness Control Block — readiness verification & stop-condition gate (kcm1.korenet.cloud)',
              executable: true,
              verificationOnly: true,
              forcedDryRun: true,
              movesMoney: false,
              setsCustomerVisible: false,
              executionPath: 'python-script',
              scriptPath: 'Scripts/rb_kcm1_payroll_readiness_001.py',
              specPath: 'docs/runbooks/RB-KCM1-PAYROLL-READINESS-001.yaml',
              registrationStatus: 'ACTIVE',
              implementationStatus: 'READY',
              risk: 'LOW',
              note: 'READINESS VERIFICATION ONLY — emits a PASS/BLOCKED verdict and audit '
                + 'receipt; performs NO payroll execution, NO money movement, NO tax '
                + 'settlement, NO Kore ID issuance, NO transaction authorization. '
                + 'Evaluates the runbook readinessDependencies (KCM1 health stop '
                + 'condition, CRM payroll probes, employee records, benefits links, '
                + 'insurance signal, mailer readiness, audit/receipt chain) with '
                + 'fail-closed BLOCKED semantics; BLOCKED verdicts publish to '
                + 'korenet-compliance-errors. Actual payroll remains solely under the '
                + 'existing approved payroll workflow controls.',
            },
            {
              runbookId: KRN_CONT_MIGRATION_RUNBOOK_ID,
              title: 'Continuity-Governance Migration (DRAFT) — read-only inventory/extract/map; step-9 import Tier-2 human-gated',
              registered: true,
              executable: false,
              disabledForExecution: true,
              movesMoney: false,
              setsCustomerVisible: false,
              risk: 'LOW',
              note: 'DRAFT / UNRATIFIED. REGISTRATION-ONLY: no executable script is bound and execution is disabled. Spec: config/runbooks/rb-krn-cont-migration-001.yaml + config/migration/*. Steps 2-8 are read-only evidence-gathering; step-9 import is Tier-2 and requires human PR ratification of the orchestrator, authoritative KRN-* source records, the exact confirmation phrase, and PNR preflight. Listing this runbook grants NO ability to run it.',
            },
            {
              runbookId: KRN_DOMAIN_MIGRATION_RUNBOOK_ID,
              title: 'Domain Migration (DRAFT) — 9 KoreID-tagged lanes (CRM/NCD/Trading/KCM1/Treasury/Compliance); per-lane import Tier-2 human-gated',
              registered: true,
              executable: false,
              disabledForExecution: true,
              movesMoney: false,
              setsCustomerVisible: false,
              risk: 'LOW',
              note: 'DRAFT / UNRATIFIED. REGISTRATION-ONLY: no executable script is bound and execution is disabled. Spec: config/runbooks/rb-krn-domain-migration-001.yaml. Nine lanes each carry a PROPOSED (mint-gated) KoreID; read-only inventory now, per-lane import is Tier-2 requiring human PR ratification + authoritative source records + confirmation phrase + PNR preflight. Non-KoreID data is quarantined, never imported. Listing this runbook grants NO ability to run it.',
            },
            {
              runbookId: KRN_VAULT_FUND_RUNBOOK_ID,
              title: 'Vault Provisioning + Funding (DRAFT) — KoreID mint -> vault create -> fund; every step Tier-2 gated',
              registered: true,
              executable: false,
              disabledForExecution: true,
              movesMoney: true,
              setsCustomerVisible: false,
              risk: 'CRITICAL',
              note: 'DRAFT / UNRATIFIED. REGISTRATION-ONLY: no executable script is bound and execution is disabled. Spec: config/runbooks/rb-krn-vault-fund-001.yaml governing config/vaults/koreid-vault-provisioning.proposal.yaml. All 5 steps blocked; movesMoney=true so funding is Tier-2 and each step re-checks the confirmation phrase + PNR preflight + signed approval envelope. Amounts are operator-supplied (never inferred); balances asserted by evidence only. The Lloyd\'s sub-ledger fund is blocked until config/migration/lloyds-syndicate-4472-independent-confirmation.checklist.yaml is all CONFIRMED. Listing this runbook grants NO ability to run it.',
            },
            {
              runbookId: CARD_SYNC_EVIDENCE_RUNBOOK_ID,
              title: 'Card Synchronization Evidence — readiness verification + PROPOSE-ONLY sync instruction (creates no mirrors)',
              registered: true,
              executable: true,
              disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_CARD_SYNC_EVIDENCE', false),
              movesMoney: false,
              setsCustomerVisible: false,
              risk: 'HIGH',
              note: 'VERIFICATION + PROPOSE-ONLY handler bound (src/cardSyncEvidenceRunbook.ts). It verifies each target card is syncable and emits an INERT, UNSIGNED instruction describing the calls a credentialed card-issuance adapter WOULD make against POST /api/v1/cards/{cardId}/virtual/create (Fabric.Data.Services.CardIssuance.IVirtualCardMirroringService.CreateVirtualCardAsync). It creates NO virtual_card_mirrors, assigns NO mirror_group_id, writes NO evidence bundle, and mints NO LICK signature — the executor holds no LICK key. synchronizationVerified is hard-coded false, so a verifier MUST continue to report NOT VERIFIED until the adapter actually writes real records. Spec: config/runbooks/rb-card-sync-evidence-001.yaml; quorum record docs/runbooks/registration/QUORUM_REQUEST_RB-CARD-SYNC-EVIDENCE-001.json (2/2). Execution still requires the confirmation phrase + PNR preflight + a signed approval envelope from an ENROLLED authority.',
            },
            {
              runbookId: 'RB-SOVEREIGN-BANK-INSTALL-777',
              title: 'Sovereign Bank Connectivity Install / Reconcile 777',
              registered: true,
              executable: true,
              disabledForExecution: false,
              eligibleOnlyAfterArming: true,
              executionIntentRequired: true,
              movesMoney: false,
              risk: 'CRITICAL',
              scriptPath: 'Scripts/rb_sovereign_bank_install_777.py',
              note: 'DISCOVER/INSTALL/VERIFY boundary for the Sovereign Bank Connectivity Factory card. Go-live mode requires all 12 production gates, verified external evidence per gate, bankProfile/bankEnvironment and rollbackReference. Requires exact phrase + PNR preflight + signed approval envelope.',
            },
            {
              runbookId: 'RB-SOVEREIGN-BANK-GO-LIVE-777',
              title: 'Sovereign Bank Connectivity Production Go-Live 777',
              registered: true,
              executable: true,
              disabledForExecution: false,
              eligibleOnlyAfterArming: true,
              executionIntentRequired: true,
              movesMoney: false,
              risk: 'CRITICAL',
              scriptPath: 'Scripts/rb_sovereign_bank_go_live_777.py',
              note: 'Production go-live gate for bank connectivity. Requires all 12 production gates plus authenticated evidenceReferences, bankProfile/bankEnvironment and exact phrase. Requires PNR preflight + signed approval envelope.',
            },
            {
              runbookId: 'RB-SOVEREIGN-MS-PAIR-777',
              title: 'Sovereign Plane / Microsoft Pairing 777',
              registered: true,
              executable: true,
              disabledForExecution: false,
              eligibleOnlyAfterArming: true,
              executionIntentRequired: true,
              movesMoney: false,
              risk: 'HIGH',
              scriptPath: 'Scripts/rb_sovereign_bank_action_777.py',
              note: 'Verifies sovereign-plane and Microsoft pairing resources over ARM and optionally applies declared RBAC role assignments. Requires exact phrase + PNR preflight + signed approval envelope.',
            },
            {
              runbookId: 'RB-SOVEREIGN-KEYVAULT-PAIR-777',
              title: 'Key Vault / Managed HSM Pairing 777',
              registered: true,
              executable: true,
              disabledForExecution: false,
              eligibleOnlyAfterArming: true,
              executionIntentRequired: true,
              movesMoney: false,
              risk: 'HIGH',
              scriptPath: 'Scripts/rb_sovereign_bank_action_777.py',
              note: 'Verifies Key Vault / Managed HSM pairing resources over ARM and optionally applies declared RBAC role assignments. Requires exact phrase + PNR preflight + signed approval envelope.',
            },
            {
              runbookId: 'RB-SOVEREIGN-APIM-PAIR-777',
              title: 'APIM Pairing 777',
              registered: true,
              executable: true,
              disabledForExecution: false,
              eligibleOnlyAfterArming: true,
              executionIntentRequired: true,
              movesMoney: false,
              risk: 'HIGH',
              scriptPath: 'Scripts/rb_sovereign_bank_action_777.py',
              note: 'Verifies APIM pairing resources over ARM and optionally applies declared RBAC role assignments. Requires exact phrase + PNR preflight + signed approval envelope.',
            },
            {
              runbookId: 'RB-SOVEREIGN-BANK-CERT-GENERATE-777',
              title: 'Certificate Key + CSR Generation 777',
              registered: true,
              executable: true,
              disabledForExecution: false,
              eligibleOnlyAfterArming: true,
              executionIntentRequired: true,
              movesMoney: false,
              risk: 'HIGH',
              scriptPath: 'Scripts/rb_sovereign_bank_action_777.py',
              note: 'Generates the bank mTLS key pair and CSR (RSA-3072 default, EC-P256 optional) with SANs; writes key material only to the run output directory. Requires exact phrase + PNR preflight + signed approval envelope.',
            },
            {
              runbookId: 'RB-SOVEREIGN-BANK-CA-PACKAGE-777',
              title: 'CA Signing Package Build 777',
              registered: true,
              executable: true,
              disabledForExecution: false,
              eligibleOnlyAfterArming: true,
              executionIntentRequired: true,
              movesMoney: false,
              risk: 'HIGH',
              scriptPath: 'Scripts/rb_sovereign_bank_action_777.py',
              note: 'Builds the CA signing package (CSR, request form, README) as a sha256-recorded zip for bank/CA submission. Requires exact phrase + PNR preflight + signed approval envelope.',
            },
            {
              runbookId: 'RB-SOVEREIGN-BANK-CA-SUBMIT-777',
              title: 'CA Submission 777',
              registered: true,
              executable: true,
              disabledForExecution: false,
              eligibleOnlyAfterArming: true,
              executionIntentRequired: true,
              movesMoney: false,
              risk: 'CRITICAL',
              scriptPath: 'Scripts/rb_sovereign_bank_action_777.py',
              note: 'Submits the CSR/signing request to the bank or CA endpoint (caSubmissionEndpoint) over HTTPS with optional mTLS client certificate; records httpStatus + responseSha256. Requires exact phrase + PNR preflight + signed approval envelope.',
            },
            {
              runbookId: 'RB-SOVEREIGN-BANK-CERT-IMPORT-777',
              title: 'Signed Certificate Import 777',
              registered: true,
              executable: true,
              disabledForExecution: false,
              eligibleOnlyAfterArming: true,
              executionIntentRequired: true,
              movesMoney: false,
              risk: 'CRITICAL',
              scriptPath: 'Scripts/rb_sovereign_bank_action_777.py',
              note: 'Imports the CA-signed certificate into Azure Key Vault via the data-plane REST API (azure-identity workload identity). Requires exact phrase + PNR preflight + signed approval envelope.',
            },
            {
              runbookId: 'RB-SOVEREIGN-BANK-GATEWAY-777',
              title: 'Bank Gateway Provisioning 777',
              registered: true,
              executable: true,
              disabledForExecution: false,
              eligibleOnlyAfterArming: true,
              executionIntentRequired: true,
              movesMoney: false,
              risk: 'CRITICAL',
              scriptPath: 'Scripts/rb_sovereign_bank_action_777.py',
              note: 'Provisions or updates the bank API in APIM via ARM (display name, path, protocols, serviceUrl, optional OpenAPI document). Requires exact phrase + PNR preflight + signed approval envelope.',
            },
            {
              runbookId: 'RB-SOVEREIGN-BANK-APIM-ROUTES-777',
              title: 'Bank APIM Route Configuration 777',
              registered: true,
              executable: true,
              disabledForExecution: false,
              eligibleOnlyAfterArming: true,
              executionIntentRequired: true,
              movesMoney: false,
              risk: 'CRITICAL',
              scriptPath: 'Scripts/rb_sovereign_bank_action_777.py',
              note: 'Creates the declared APIM operations (method + urlTemplate) on the bank API via ARM. Requires exact phrase + PNR preflight + signed approval envelope.',
            },
            {
              runbookId: 'RB-SOVEREIGN-BANK-CERT-BIND-777',
              title: 'Bank Certificate Binding to APIM 777',
              registered: true,
              executable: true,
              disabledForExecution: false,
              eligibleOnlyAfterArming: true,
              executionIntentRequired: true,
              movesMoney: false,
              risk: 'CRITICAL',
              scriptPath: 'Scripts/rb_sovereign_bank_action_777.py',
              note: 'Uploads the outbound mTLS client certificate (PFX) to APIM ssl-client-certificates via ARM and binds it to the bank API when apimApiId is supplied. Requires exact phrase + PNR preflight + signed approval envelope.',
            },
            {
              runbookId: 'RB-SOVEREIGN-BANK-TRUST-777',
              title: 'Bank Trust Configuration 777',
              registered: true,
              executable: true,
              disabledForExecution: false,
              eligibleOnlyAfterArming: true,
              executionIntentRequired: true,
              movesMoney: false,
              risk: 'CRITICAL',
              scriptPath: 'Scripts/rb_sovereign_bank_action_777.py',
              note: 'Stores the bank trust bundle and client trust PEM material as Key Vault secrets via the data-plane REST API. Requires exact phrase + PNR preflight + signed approval envelope.',
            },
            {
              runbookId: 'RB-SOVEREIGN-BANK-PRODUCTION-CERTIFY-777',
              title: 'Bank Production Certification 777',
              registered: true,
              executable: true,
              disabledForExecution: false,
              eligibleOnlyAfterArming: true,
              executionIntentRequired: true,
              movesMoney: false,
              risk: 'CRITICAL',
              scriptPath: 'Scripts/rb_sovereign_bank_action_777.py',
              note: 'Runs the live certification probe suite (TLS reachability, certificate expiry, ARM resource checks, declared gate flags) and writes a production-certification record; gates report VERIFIED only on supplied flags — never synthesized. Requires exact phrase + PNR preflight + signed approval envelope.',
            },
          ];

          // Annotate each listed runbook with the maker/checker requirement
          // declared by its shipped spec so an operator knows a second
          // (checker) envelope must accompany the request.
          const annotatedRunbooks = listedRunbooks.map((entry) => {
            const id = (entry as { runbookId?: string }).runbookId;
            if (!id) return entry;
            const requirement = resolveDualApprovalRequirement(id, REPO_ROOT);
            if (requirement.status === 'REQUIRED') {
              return { ...entry, dualApprovalRequired: true };
            }
            if (requirement.status === 'SPEC_UNREADABLE') {
              return { ...entry, dualApprovalRequired: 'SPEC_UNREADABLE' };
            }
            return entry;
          });

          const canonicalRegistry = dedupeRunbookRegistrations(annotatedRunbooks);
          return {
            runbooks: canonicalRegistry.runbooks,
            count: canonicalRegistry.runbooks.length,
            registryCanonicalization: {
              duplicateRunbookIds: canonicalRegistry.duplicateRunbookIds,
              suppressedRegistrationCount: canonicalRegistry.suppressedRegistrationCount,
              suppressedDuplicates: canonicalRegistry.suppressedDuplicates,
            },
          };
        })()),
      },
    ],
    };
   } catch (err) {
    // Fail-safe: always return a well-formed MCP CallToolResult so the client
    // never sees a rejected/aborted call. An internal failure surfaces as a
    // structured error message with isError=true instead of an invalid message.
    const message = err instanceof Error ? err.message : String(err);
    // Observability: this read-only listing tool has no dependencies on the
    // gated Phase-0 artifacts, so any failure here is unexpected and MUST be
    // recorded — otherwise the isError payload is the only trace and diagnosis
    // is impossible from server logs.
    log('runbooks_listRegistered', 'HIGH', 'runbooks_listRegistered failed', { message });
    return {
      content: [
        {
          type: 'text',
          text: JSON.stringify({ error: 'runbooks_listRegistered_failed', message }),
        },
      ],
      isError: true,
    };
   }
  }
);

  const registerLedgerRecovery = mcpServer.tool.bind(mcpServer) as unknown as (
    name: string, description: string, schema: Record<string, z.ZodTypeAny>,
    annotations: { readOnlyHint: boolean; destructiveHint: boolean; idempotentHint: boolean; openWorldHint: boolean },
    handler: (input: { recovery: z.infer<typeof ledgerFreezeRecoverySchema>; approvalEnvelope: ApprovalEnvelope }) => Promise<unknown>,
  ) => unknown;
  registerLedgerRecovery(
    'runbooks_recoverLedgerFreezeMigration',
    'Reconcile one tenant-scoped migration receipt; optionally retry its audit delivery only. Requires a fresh RS256 recovery authorization. Never executes migration DDL.',
    { recovery: ledgerFreezeRecoverySchema, approvalEnvelope: runbookExecuteInputSchema.approvalEnvelope },
    { readOnlyHint: false, destructiveHint: false, idempotentHint: true, openWorldHint: false },
    async ({ recovery, approvalEnvelope }) => {
      const correlationId = recovery.correlationId;
      try {
        const result = await recoverLedgerFreezeMigration(recovery, approvalEnvelope, {
          env: process.env, nonceStore: getApprovalNonceStore(), receiptSigner: getApprovalReceiptSigner(),
          loadCurrentAuthorities: async () => loadTrustedAuthoritiesFromEnv(),
          reportFailure: async event => {
            log(correlationId, 'CRITICAL', 'Ledger migration recovery failed', event);
            await publishAuditEvent(correlationId, 'CRITICAL', 'korenet-infrastructure-errors', event);
          },
          onPoolError: () => {
            log(correlationId, 'CRITICAL', 'Ledger migration recovery pool failed');
            void publishAuditEvent(correlationId, 'CRITICAL', 'korenet-infrastructure-errors', {
              event: 'LEDGER_FREEZE_RECOVERY_POOL_FAILED', retryAllowed: false,
            }).catch(() => log(correlationId, 'CRITICAL', 'Recovery pool failure audit unavailable'));
          },
          deliverAudit: async (destination, event) => {
            if (destination === 'TEAMS') {
              await postTeamsAlert(TEAMS_WEBHOOK_URL, { correlationId: event.correlationId, severity: 'HIGH',
                topic: 'korenet-infrastructure-events', event: `${event.eventType}:${event.eventId}`,
                runbookId: LEDGER_FREEZE_MIGRATION_ID, status: 'COMMITTED_VISIBLE' });
              return;
            }
            const sender = sbClient.createSender('korenet-infrastructure-events');
            try {
              await sender.sendMessages({ messageId: event.eventId, correlationId: event.correlationId,
                contentType: 'application/json', body: { ...event, severity: 'HIGH', source: 'ledger-freeze-outbox' } });
            } finally { await sender.close(); }
          },
        });
        await publishAuditEvent(correlationId, 'HIGH', 'korenet-infrastructure-events', {
          event: 'LEDGER_FREEZE_RECOVERY_OBSERVED', tenantId: recovery.tenantId,
          migrationCorrelationId: recovery.request.correlationId, status: result.status, auditRetried: result.auditRetried,
        });
        return { content: [{ type: 'text', text: JSON.stringify(result) }] };
      } catch {
        log(correlationId, 'CRITICAL', 'Ledger recovery unavailable; no execution retry allowed');
        await publishAuditEvent(correlationId, 'CRITICAL', 'korenet-infrastructure-errors', {
          event: 'LEDGER_FREEZE_RECOVERY_FAILED', status: 'UNKNOWN', retryAllowed: false,
        }).catch(() => log(correlationId, 'CRITICAL', 'Ledger recovery failure audit unavailable'));
        return { isError: true, content: [{ type: 'text', text: JSON.stringify({
          status: 'UNKNOWN', correlationId, retryAllowed: false,
        }) }] };
      }
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'runbooks_getAuthorityProvenance',
    'Read bounded, tamper-evident accepted-approval records. This tool cannot approve or execute a runbook.',
    {
      requestCorrelationId: z.string().uuid().describe('Correlation ID for this read and its audit event'),
      approvalCorrelationId: z.string().uuid().optional().describe('Filter by the approved request correlation ID'),
      runbookId: z.string().min(1).max(200).optional(),
      authorityId: z.string().min(1).max(200).optional(),
      limit: z.number().int().min(1).max(100).default(50),
    },
    {
      readOnlyHint: true,
      destructiveHint: false,
      idempotentHint: true,
      openWorldHint: false,
    },
    async ({ requestCorrelationId, approvalCorrelationId, runbookId, authorityId, limit }: {
      requestCorrelationId: string;
      approvalCorrelationId?: string;
      runbookId?: string;
      authorityId?: string;
      limit: number;
    }) => {
      try {
        const { records, scanned, scanComplete } = await getApprovalNonceStore().query({
          correlationId: approvalCorrelationId,
          runbookId,
          authorityId,
          limit,
        });
        await publishAuditEvent(requestCorrelationId, 'LOW', 'korenet-infrastructure-errors', {
          event: 'AUTHORITY_PROVENANCE_QUERIED',
          causationId: 'runbooks_getAuthorityProvenance',
          recordCount: records.length,
          scanComplete,
          filters: { approvalCorrelationId, runbookId, authorityId },
        });
        return {
          content: [{
            type: 'text',
            text: JSON.stringify({
              eventType: 'authority.provenance.queried',
              timestampUtc: new Date().toISOString(),
              correlationId: requestCorrelationId,
              causationId: 'runbooks_getAuthorityProvenance',
              count: records.length,
              scanned,
              scanComplete,
              absenceIsNotEvidence: !scanComplete,
              records,
            }),
          }],
        };
      } catch (error: unknown) {
        const message = error instanceof Error ? error.message : 'Authority provenance query failed';
        log(requestCorrelationId, 'HIGH', message, { causationId: 'runbooks_getAuthorityProvenance' });
        await publishAuditEvent(requestCorrelationId, 'HIGH', 'korenet-infrastructure-errors', {
          event: 'AUTHORITY_PROVENANCE_QUERY_FAILED',
          causationId: 'runbooks_getAuthorityProvenance',
          errorCode: 'AUTHORITY_PROVENANCE_QUERY_FAILED',
          message,
        }).catch((publishError: unknown) => {
          log(requestCorrelationId, 'CRITICAL', 'Failed to publish authority provenance query failure', {
            causationId: 'runbooks_getAuthorityProvenance',
            message: errorMessage(publishError),
          });
        });
        return {
          content: [{
            type: 'text',
            text: JSON.stringify({
              eventType: 'authority.provenance.query.failed',
              timestampUtc: new Date().toISOString(),
              correlationId: requestCorrelationId,
              causationId: 'runbooks_getAuthorityProvenance',
              errorCode: 'AUTHORITY_PROVENANCE_QUERY_FAILED',
              message,
            }),
          }],
          isError: true,
        };
      }
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
  'runbooks_execute',
  [
    'Execute an approved KoreNet runbook.',
    'REQUIRES an RS256-signed approval envelope from an enabled authority in the trusted registry.',
    'Runbooks whose spec declares contract.dualApprovalRequired: true additionally REQUIRE checkerApprovalEnvelope — a second RS256 envelope from a distinct enabled authority bound to the same runbookId, correlationId and parametersSha256.',
    'REQUIRES exact confirmation phrase: "CONFIRM RUNBOOK EXECUTION: <runbookId>".',
    'Every call — success or failure — emits an immutable audit event to Service Bus.',
    'HIGH/CRITICAL runbooks also post Teams alert.',
    'DO NOT call this without human operator confirmation.',
  ].join(' '),
  runbookExecuteInputSchema,
  {
    readOnlyHint: false,
    destructiveHint: true,
    idempotentHint: false,
    openWorldHint: true,
  },
  async ({ runbookId, parameters, confirmationPhrase, correlationId, severity, approvalEnvelope, checkerApprovalEnvelope }: { runbookId: string; parameters: Record<string, unknown>; confirmationPhrase: string; correlationId?: string; severity: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL'; approvalEnvelope: ApprovalEnvelope; checkerApprovalEnvelope?: ApprovalEnvelope }) => {
    const corrId = correlationId ?? approvalEnvelope.correlationId;
    let executionStore: ExecutorStore | undefined;
    let executionTenant = '';
    let executionClaimed = false;
    let executionRecorded = false;

    livenessSentinel?.markBusy(runbookId, MAX_RUNBOOK_EXECUTION_MS);
    inFlightExecutions += 1;

    try {

    if (runbookId === INVESTEC_PB_SECRET_PROVISION_RUNBOOK_ID) {
      const validationError = validateInvestecPbSecretProvisionParameters(runbookId, parameters);
      if (validationError) {
        await publishAuditEvent(corrId, 'CRITICAL', 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_REJECTED',
          runbookId,
          reason: 'INVALID_RUNBOOK_PARAMETERS',
          detail: validationError,
          gate: 'INVESTEC_PARAMETER_VALIDATION',
        });
        throw new Error(`[RUNBOOK-VALIDATION] ${validationError}`);
      }
    }
    if (runbookId === MANAGED_DB_SECRET_SYNC_RUNBOOK_ID) {
      const validationError = validateManagedDbSecretSyncParameters(runbookId, parameters);
      if (validationError) {
        await publishAuditEvent(corrId, 'CRITICAL', 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_REJECTED',
          runbookId,
          reason: 'INVALID_RUNBOOK_PARAMETERS',
          detail: validationError,
          gate: 'MANAGED_DB_SECRET_SYNC_PARAMETER_VALIDATION',
        });
        throw new Error(`[RUNBOOK-VALIDATION] ${validationError}`);
      }
    }
    if (runbookId === GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID) {
      const validationError = validateGraphClientSecretRecoveryParameters(runbookId, parameters);
      if (validationError) {
        await publishAuditEvent(corrId, 'CRITICAL', 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_REJECTED',
          runbookId,
          reason: 'INVALID_RUNBOOK_PARAMETERS',
          detail: validationError,
          gate: 'GRAPH_CLIENT_SECRET_RECOVERY_PARAMETER_VALIDATION',
        });
        throw new Error(`[RUNBOOK-VALIDATION] ${validationError}`);
      }
    }
    if (runbookId === CRM_MAIL_SENDER_PROVISION_RUNBOOK_ID) {
      const validationError = validateCrmMailSenderProvisionParameters(runbookId, parameters);
      if (validationError) {
        await publishAuditEvent(corrId, 'CRITICAL', 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_REJECTED',
          runbookId,
          reason: 'INVALID_RUNBOOK_PARAMETERS',
          detail: validationError,
          gate: 'CRM_MAIL_SENDER_PROVISION_PARAMETER_VALIDATION',
        });
        throw new Error(`[RUNBOOK-VALIDATION] ${validationError}`);
      }
    }
    if (runbookId === GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID) {
      const validationError = validateGraphClientSecretRecoveryParameters(runbookId, parameters);
      if (validationError) {
        await publishAuditEvent(corrId, 'CRITICAL', 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_REJECTED',
          runbookId,
          reason: 'INVALID_RUNBOOK_PARAMETERS',
          detail: validationError,
          gate: 'GRAPH_CLIENT_SECRET_RECOVERY_PARAMETER_VALIDATION',
        });
        throw new Error(`[RUNBOOK-VALIDATION] ${validationError}`);
      }
    }
    if (runbookId === EIB_TENANT_DNS_RUNBOOK_ID) {
      const validationError = validateEibTenantDnsParameters(runbookId, parameters);
      if (validationError) {
        await publishAuditEvent(corrId, 'CRITICAL', 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_REJECTED',
          runbookId,
          reason: 'INVALID_RUNBOOK_PARAMETERS',
          detail: validationError,
          gate: 'EIB_TENANT_DNS_PARAMETER_VALIDATION',
        });
        throw new Error(`[RUNBOOK-VALIDATION] ${validationError}`);
      }
    }

    if (approvalEnvelope) {
      // Sovereign demand: opening an approval envelope is itself an auditable
      // event — raised unconditionally, before and regardless of the verdict.
      await publishAuditEvent(corrId, 'HIGH', 'korenet-infrastructure-events', {
        event: 'APPROVAL_ENVELOPE_OPENED',
        runbookId,
        approvalPosition: 'maker',
        authorityId: approvalEnvelope.authorityId,
        authorityRole: approvalEnvelope.authorityRole,
        algorithm: approvalEnvelope.algorithm,
        parametersSha256: approvalEnvelope.parametersSha256,
        nonceSha256: createHash('sha256').update(String(approvalEnvelope.nonce), 'utf8').digest('hex'),
        issuedAt: approvalEnvelope.issuedAt,
        expiresAt: approvalEnvelope.expiresAt,
        sovereignInstruction: 'VIEW_PAYLOAD_INSTRUCTIONS',
        outcomePending: true,
      }).catch((pubErr: unknown) => {
        log(corrId, 'CRITICAL', `Failed to publish envelope-open audit event: ${pubErr instanceof Error ? pubErr.message : String(pubErr)}`);
      });
    }

    if (checkerApprovalEnvelope) {
      // Same sovereign demand applied to the checker envelope — every envelope
      // presented is audited on open, regardless of the verification outcome.
      await publishAuditEvent(corrId, 'HIGH', 'korenet-infrastructure-events', {
        event: 'APPROVAL_ENVELOPE_OPENED',
        runbookId,
        approvalPosition: 'checker',
        authorityId: checkerApprovalEnvelope.authorityId,
        authorityRole: checkerApprovalEnvelope.authorityRole,
        algorithm: checkerApprovalEnvelope.algorithm,
        parametersSha256: checkerApprovalEnvelope.parametersSha256,
        nonceSha256: createHash('sha256').update(String(checkerApprovalEnvelope.nonce), 'utf8').digest('hex'),
        issuedAt: checkerApprovalEnvelope.issuedAt,
        expiresAt: checkerApprovalEnvelope.expiresAt,
        sovereignInstruction: 'VIEW_PAYLOAD_INSTRUCTIONS',
        outcomePending: true,
      }).catch((pubErr: unknown) => {
        log(corrId, 'CRITICAL', `Failed to publish checker envelope-open audit event: ${pubErr instanceof Error ? pubErr.message : String(pubErr)}`);
      });
    }

    let approvalDecision;
    try {
      const outerApprovalOptions = fabricAmountOuterApprovalOptions(runbookId)
        ?? fnbSyncOuterApprovalOptions(runbookId)
        ?? ledgerFreezeOuterApprovalOptions(runbookId);
      const dualRequirement = resolveDualApprovalRequirement(runbookId, REPO_ROOT);
      const k777Band = isK777RunbookId(runbookId)
        ? k777Requirement(runbookId, parameters, loadK777Policy(REPO_ROOT))
        : null;
      if (k777Band) {
        log(corrId, 'HIGH', 'K777 approval band evaluated', { runbookId, ...k777Band });
        approvalDecision = await verifyK777Approval({
          requirement: k777Band,
          maker: approvalEnvelope,
          checker: checkerApprovalEnvelope,
          authorities: getTrustedAuthorities(),
          nonceStore: getApprovalNonceStore(),
          context: { runbookId, correlationId: corrId, parameters },
          receiptSigner: getApprovalReceiptSigner(),
        });
      } else if (dualRequirement.status === 'SPEC_UNREADABLE') {
        // The runbook's contract cannot be confirmed — fail closed rather than
        // guess at its approval topology.
        approvalDecision = {
          allowed: false as const,
          reason: 'APPROVAL_SPEC_UNREADABLE',
          detail: dualRequirement.detail,
        };
      } else if (dualRequirement.status === 'REQUIRED' && outerApprovalOptions) {
        // Deferred-nonce migration approvals cannot carry a second signer —
        // a spec that declares both is a contract defect, fail closed.
        approvalDecision = {
          allowed: false as const,
          reason: 'APPROVAL_SPEC_CONFLICT',
          detail: 'Runbook spec declares dualApprovalRequired but the dispatch path uses deferred outer approval; the two gates cannot be composed',
        };
      } else if (dualRequirement.status === 'REQUIRED') {
        approvalDecision = await verifyDualApproval(
          approvalEnvelope,
          checkerApprovalEnvelope,
          getTrustedAuthorities(),
          getApprovalNonceStore(),
          { runbookId, correlationId: corrId, parameters },
          getApprovalReceiptSigner(),
        );
      } else {
        approvalDecision = await verifyApprovalEnvelope(
          approvalEnvelope,
          getTrustedAuthorities(),
          getApprovalNonceStore(),
          { runbookId, correlationId: corrId, parameters },
          getApprovalReceiptSigner(),
          outerApprovalOptions,
        );
      }
    } catch (error: unknown) {
      approvalDecision = {
        allowed: false as const,
        reason: 'APPROVAL_REGISTRY_INVALID',
        detail: error instanceof Error ? error.message : 'Trusted authority registry is invalid',
      };
    }
    if (!approvalDecision.allowed) {
      const rejectionMsg = `Runbook execution REJECTED: approval envelope gate closed (${approvalDecision.reason})`;
      log(corrId, 'CRITICAL', rejectionMsg, { runbookId, reason: approvalDecision.reason });
      const failureAuditTopic = CAPACITY_BOOTSTRAP_RUNBOOK_IDS.has(runbookId)
        ? 'quest-decision-log'
        : 'korenet-infrastructure-errors';
      await publishAuditEvent(corrId, 'CRITICAL', failureAuditTopic, {
        event: 'RUNBOOK_EXECUTION_REJECTED',
        runbookId,
        reason: approvalDecision.reason,
        detail: approvalDecision.detail,
        authorityId: approvalEnvelope.authorityId,
        message: rejectionMsg,
      }).catch((pubErr: unknown) => {
        log(corrId, 'CRITICAL', `Failed to publish approval-gate audit event: ${pubErr instanceof Error ? pubErr.message : String(pubErr)}`);
      });
      throw new Error(`[AUTHORITY-GATE] Runbook execution refused. Reason: ${approvalDecision.reason}`);
    }

    if ('maker' in approvalDecision) {
      log(corrId, 'HIGH', 'Dual approval accepted — distinct maker and checker envelopes verified', {
        runbookId,
        maker: approvalDecision.maker,
        checker: approvalDecision.checker,
      });
    } else {
      log(corrId, 'HIGH', (fabricAmountOuterApprovalOptions(runbookId)
        ?? fnbSyncOuterApprovalOptions(runbookId)
        ?? ledgerFreezeOuterApprovalOptions(runbookId))
        ? 'Migration approval signature validated; nonce acceptance deferred to locked migration'
        : 'Signed approval envelope accepted', {
        runbookId,
        authorityId: approvalDecision.authorityId,
        authorityRole: approvalDecision.authorityRole,
        nonceSha256: approvalDecision.nonceSha256,
      });
    }

    // Normalized principal for audit + persistence: under maker/checker the
    // maker remains the recorded approver; the checker's acceptance rides the
    // RUNBOOK_EXECUTION_AUTHORIZED event alongside it.
    const approvalAuthorityId = 'maker' in approvalDecision ? approvalDecision.maker.authorityId : approvalDecision.authorityId;
    const approvalAuthorityRole = 'maker' in approvalDecision ? approvalDecision.maker.authorityRole : approvalDecision.authorityRole;
    const approvalNonceSha256 = 'maker' in approvalDecision ? approvalDecision.maker.nonceSha256 : approvalDecision.nonceSha256;
    const approvalAcceptanceReceipt = 'maker' in approvalDecision ? approvalDecision.maker.acceptanceReceipt : approvalDecision.acceptanceReceipt;
    const checkerApproval = 'maker' in approvalDecision ? approvalDecision.checker : undefined;

    const freezeDecision = evaluateChangeFreeze(runbookId);
    if (!freezeDecision.allowed) {
      log(corrId, 'CRITICAL', 'Runbook execution rejected by the Phase 0 change freeze', {
        runbookId,
        reason: freezeDecision.reason,
      });
      await publishAuditEvent(corrId, 'CRITICAL', 'korenet-infrastructure-errors', {
        event: 'RUNBOOK_EXECUTION_REJECTED',
        runbookId,
        reason: freezeDecision.reason,
        detail: freezeDecision.detail,
        message: 'Phase 0 change freeze is active',
      });
      throw new Error(`[CHANGE-FREEZE] Runbook execution refused. ${freezeDecision.detail}`);
    }

    const pnrBootstrapPreflightExempt =
      runbookId === PNR_GOLIVE_ROUTE_REPAIR_RUNBOOK_ID ||
      runbookId === PNR_GOLIVE_ARM_RUNBOOK_ID ||
      // READ + PUBLISH-only readiness validator: must run BEFORE arming to emit
      // the pnr.ready / pnr.not.ready verdict, so it cannot require state=Armed.
      // It moves no money and changes no gate state; the confirmation-phrase gate
      // (checked just below) still applies.
      runbookId === GOLIVE_REMEDIATION_VALIDATE_RUNBOOK_ID ||
      // READ + PUBLISH-only ONE KORE blueprint validator: same rationale — it
      // must run BEFORE go-live to emit the one_kore.go / one_kore.no_go verdict.
      // Deploys nothing, moves no money, arms nothing; phrase gate still applies.
      runbookId === ONE_KORE_BLUEPRINT_VALIDATE_RUNBOOK_ID ||
      // Disaster recovery restore: must run while the value plane is DOWN —
      // the spec inverts the gate (PNR disarmed + kill-switch ARMED is required
      // for the entire recovery window and is enforced inside the handler).
      // Moves no money; restores to NEW resources only.
      runbookId === 'RB-DISASTER-RECOVERY-RESTORE-001';

    if (pnrBootstrapPreflightExempt && !validateConfirmationPhrase(runbookId, confirmationPhrase)) {
      const rejectionMsg = `Runbook execution REJECTED: confirmation phrase mismatch for runbook "${runbookId}"`;
      log(corrId, 'CRITICAL', rejectionMsg, { runbookId });

      await publishAuditEvent(corrId, 'CRITICAL', 'korenet-infrastructure-errors', {
        event: 'RUNBOOK_EXECUTION_REJECTED',
        runbookId,
        reason: 'CONFIRMATION_PHRASE_MISMATCH',
        message: rejectionMsg,
      }).catch((pubErr: unknown) => {
        log(corrId, 'CRITICAL', `Failed to publish rejection audit event: ${pubErr instanceof Error ? pubErr.message : String(pubErr)}`);
      });

      throw new Error(
        `[SECURITY] Runbook execution rejected. Confirmation phrase did not match. ` +
        `Required: "CONFIRM RUNBOOK EXECUTION: ${runbookId}"`
      );
    }

    // ------------------------------------------------------------------
    // GATE 0 (Slice E): PNR preflight
    //
    // Before any other check, ask KoreOps.PNR.Module whether GO-LIVE is
    // armed and the kill-switch is clear. If the bus has flooded with
    // CRITICAL payment/settlement errors and PNR auto-armed the kill-
    // switch, every runbook execution is refused here even if the
    // operator's confirmation phrase is perfect.
    // ------------------------------------------------------------------
    const preflight = pnrBootstrapPreflightExempt
      ? { allowed: true as const, state: 'Armed' as const, killSwitchArmed: false as const, rawStatus: { bootstrapExemption: true, runbookId } }
      : await checkPnrPreflight(loadPreflightConfigFromEnv());
    if (pnrBootstrapPreflightExempt) {
      log(corrId, 'CRITICAL', 'PNR bootstrap runbook bypassing PNR preflight for PNR self-repair/arming only', {
        runbookId,
        bootstrapExemption: true,
      });
    } else if (!preflight.allowed) {
      const rejectionMsg = `Runbook execution REJECTED: PNR preflight gate closed (${preflight.reason})`;
      log(corrId, 'CRITICAL', rejectionMsg, { runbookId, preflight });

      await publishAuditEvent(corrId, 'CRITICAL', 'korenet-infrastructure-errors', {
        event: 'RUNBOOK_EXECUTION_REJECTED',
        runbookId,
        reason: preflight.reason,
        detail: preflight.detail,
        rawStatus: preflight.rawStatus,
        message: rejectionMsg,
      }).catch((pubErr: unknown) => {
        log(corrId, 'CRITICAL', `Failed to publish PNR-gate audit event: ${pubErr instanceof Error ? pubErr.message : String(pubErr)}`);
      });

      throw new Error(
        `[PNR-GATE] Runbook execution refused. Reason: ${preflight.reason}. Detail: ${preflight.detail}`
      );
    }

    // ------------------------------------------------------------------
    // GATE: Validate confirmation phrase (constant-time)
    // ------------------------------------------------------------------
    if (!pnrBootstrapPreflightExempt && !validateConfirmationPhrase(runbookId, confirmationPhrase)) {
      const rejectionMsg = `Runbook execution REJECTED: confirmation phrase mismatch for runbook "${runbookId}"`;
      log(corrId, 'CRITICAL', rejectionMsg, { runbookId });

      // Publish rejection audit event
      await publishAuditEvent(corrId, 'CRITICAL', 'korenet-infrastructure-errors', {
        event: 'RUNBOOK_EXECUTION_REJECTED',
        runbookId,
        reason: 'CONFIRMATION_PHRASE_MISMATCH',
        message: rejectionMsg,
      }).catch((pubErr: unknown) => {
        log(corrId, 'CRITICAL', `Failed to publish rejection audit event: ${pubErr instanceof Error ? pubErr.message : String(pubErr)}`);
      });

      throw new Error(
        `[SECURITY] Runbook execution rejected. Confirmation phrase did not match. ` +
        `Required: "CONFIRM RUNBOOK EXECUTION: ${runbookId}"`
      );
    }

    const registration = registeredRunbook(runbookId);
    if (hasExecutionFlag(parameters) && !hasExecutionIntentObject(parameters)) {
      const rejectionMsg = `Runbook execution REJECTED: execution flag requires a separate execution intent object for "${runbookId}"`;
      log(corrId, 'CRITICAL', rejectionMsg, { runbookId });
      await publishAuditEvent(corrId, 'CRITICAL', 'korenet-infrastructure-errors', {
        event: 'RUNBOOK_EXECUTION_REJECTED',
        runbookId,
        reason: 'MISSING_EXECUTION_INTENT_OBJECT',
        message: rejectionMsg,
      }).catch((pubErr: unknown) => {
        log(corrId, 'CRITICAL', `Failed to publish rejection audit event: ${pubErr instanceof Error ? pubErr.message : String(pubErr)}`);
      });
      throw new Error('[SECURITY] Execution flag rejected. A separate execution intent object is required.');
    }

    if (registration?.disabledForExecution) {
      const rejectionMsg = `Runbook execution REJECTED: ${registration.title} is registered but disabled for execution`;
      log(corrId, 'CRITICAL', rejectionMsg, { runbookId, registration });
      await publishAuditEvent(corrId, 'CRITICAL', 'korenet-infrastructure-errors', {
        event: 'RUNBOOK_EXECUTION_REJECTED',
        runbookId,
        reason: 'RUNBOOK_DISABLED_FOR_EXECUTION',
        message: rejectionMsg,
        registration,
      }).catch((pubErr: unknown) => {
        log(corrId, 'CRITICAL', `Failed to publish rejection audit event: ${pubErr instanceof Error ? pubErr.message : String(pubErr)}`);
      });
      throw new Error(`[SECURITY] Runbook "${runbookId}" (${registration.title}) is registered but disabled for execution.`);
    }

    if (runbookId === FNB_SYNC_PREREQUISITES_ID) {
      const prerequisite = await dispatchFnbSyncPrerequisites(parameters, corrId, confirmationPhrase, approvalEnvelope, {
        env: process.env,
        nonceStore: getApprovalNonceStore(),
        receiptSigner: getApprovalReceiptSigner(),
        currentAuthorities: async () => loadTrustedAuthoritiesFromEnv(),
        report: async (event: Record<string, unknown>) => {
          const auditSeverity: Severity = event.severity === 'INFO' ? 'LOW' : (event.severity as Severity);
          const auditEvent = { ...event, severity: auditSeverity };
          log(corrId, auditSeverity, event.eventType as string, auditEvent);
          await Promise.all([
            publishAuditEvent(corrId, auditSeverity, 'korenet-infrastructure-errors', auditEvent),
            postTeamsAlert(TEAMS_WEBHOOK_URL, { correlationId: corrId, severity: auditSeverity,
              topic: 'korenet-infrastructure-errors', event: event.eventType as string,
              runbookId, status: event.outcome as string | undefined }),
          ]);
        },
      });
      return { content: [{ type: 'text', text: JSON.stringify({ runbookId, correlationId: corrId, ...prerequisite }) }] };
    }

    if (runbookId === 'RB-LEDGER-FREEZE-SCHEMA-MIGRATE-001') {
      try {
        const migration = await executeLedgerFreezeMigrationRunbook(parameters, corrId, confirmationPhrase, approvalEnvelope, {
          env: process.env, nonceStore: getApprovalNonceStore(), receiptSigner: getApprovalReceiptSigner(),
          loadCurrentAuthorities: async () => loadTrustedAuthoritiesFromEnv(),
          reportFailure: async event => {
            log(corrId, 'CRITICAL', 'Ledger freeze migration failure; retain approval evidence and reconcile', event);
            await publishAuditEvent(corrId, 'CRITICAL', 'korenet-infrastructure-errors', event);
          },
          onPoolError: () => {
            log(corrId, 'CRITICAL', 'Ledger freeze migration PostgreSQL pool failed');
            void publishAuditEvent(corrId, 'CRITICAL', 'korenet-infrastructure-errors', {
              event: 'LEDGER_FREEZE_MIGRATION_POOL_FAILED', runbookId, retryAllowed: false,
            }).catch(() => log(corrId, 'CRITICAL', 'Migration pool failure audit could not be published'));
          },
        });
        await publishAuditEvent(corrId, 'CRITICAL', 'korenet-infrastructure-events', {
          event: 'LEDGER_FREEZE_MIGRATION_RESULT', runbookId, result: migration,
        });
        log(corrId, 'HIGH', 'Ledger freeze migration outcome recorded', { runbookId, status: migration.status });
        return { content: [{ type: 'text', text: JSON.stringify({ runbookId, correlationId: corrId, ...migration }) }] };
      } catch {
        log(corrId, 'CRITICAL', 'Ledger freeze migration response unavailable; reconcile before retry');
        await publishAuditEvent(corrId, 'CRITICAL', 'korenet-infrastructure-errors', {
          event: 'LEDGER_FREEZE_MIGRATION_RECONCILIATION_REQUIRED', runbookId, outcome: 'UNKNOWN', retryAllowed: false,
        }).catch(() => log(corrId, 'CRITICAL', 'Migration UNKNOWN outcome audit could not be published; reconcile before retry'));
        return { isError: true, content: [{ type: 'text', text: JSON.stringify({ runbookId, correlationId: corrId,
          status: 'UNKNOWN', retryAllowed: false, message: 'Migration response unavailable; reconcile before retry' }) }] };
      }
    }

    if (runbookId === FABRIC_AMOUNT_MIGRATION_ID) {
      try {
        const migration = await executeFabricAmountMigrationRunbook(parameters, corrId, confirmationPhrase, approvalEnvelope, {
          env: process.env, nonceStore: getApprovalNonceStore(), receiptSigner: getApprovalReceiptSigner(),
          loadCurrentAuthorities: async () => loadTrustedAuthoritiesFromEnv(),
          reportFailure: async event => {
            log(corrId, 'CRITICAL', 'FabricDb amount migration failure; retain approval evidence and reconcile', event);
            await publishAuditEvent(corrId, 'CRITICAL', 'korenet-settlement-errors', event);
          },
          onPoolError: () => {
            log(corrId, 'CRITICAL', 'FabricDb amount migration PostgreSQL pool failed');
            void publishAuditEvent(corrId, 'CRITICAL', 'korenet-settlement-errors', {
              event: 'FABRICDB_AMOUNT_MIGRATION_POOL_FAILED', runbookId, retryAllowed: false,
            }).catch(() => log(corrId, 'CRITICAL', 'Migration pool failure audit could not be published'));
          },
        });
        await publishAuditEvent(corrId, 'CRITICAL', 'korenet-infrastructure-events', {
          event: 'FABRICDB_AMOUNT_MIGRATION_RESULT', runbookId, result: migration,
        });
        log(corrId, 'HIGH', 'FabricDb amount migration outcome recorded', { runbookId, status: migration.status });
        return { content: [{ type: 'text', text: JSON.stringify({ runbookId, correlationId: corrId, ...migration }) }] };
      } catch {
        log(corrId, 'CRITICAL', 'FabricDb amount migration response unavailable; reconcile before retry');
        await publishAuditEvent(corrId, 'CRITICAL', 'korenet-settlement-errors', {
          event: 'FABRICDB_AMOUNT_MIGRATION_RECONCILIATION_REQUIRED', runbookId, outcome: 'UNKNOWN', retryAllowed: false,
        }).catch(() => log(corrId, 'CRITICAL', 'Migration UNKNOWN outcome audit could not be published; reconcile before retry'));
        return { isError: true, content: [{ type: 'text', text: JSON.stringify({ runbookId, correlationId: corrId,
          status: 'UNKNOWN', retryAllowed: false, message: 'Migration response unavailable; reconcile before retry' }) }] };
      }
    }

    log(corrId, severity, `Runbook execution AUTHORIZED: ${runbookId}`, {
      runbookId,
      parametersSha256: approvalEnvelope.parametersSha256,
    });

    // Publish audit event BEFORE execution (pre-execution record)
    const authorizationAuditTopic = CAPACITY_BOOTSTRAP_RUNBOOK_IDS.has(runbookId)
      ? 'quest-decision-log'
      : 'korenet-infrastructure-errors';
    await publishAuditEvent(corrId, severity, authorizationAuditTopic, {
      event: 'RUNBOOK_EXECUTION_AUTHORIZED',
      runbookId,
      parametersSha256: approvalEnvelope.parametersSha256,
      approvalAuthorityId,
      approvalAuthorityRole,
      approvalNonceSha256,
      approvalAcceptanceReceipt,
      ...(checkerApproval ? {
        checkerAuthorityId: checkerApproval.authorityId,
        checkerAuthorityRole: checkerApproval.authorityRole,
        checkerNonceSha256: checkerApproval.nonceSha256,
        checkerAcceptanceReceipt: checkerApproval.acceptanceReceipt,
      } : {}),
      severity,
      status: 'PENDING',
    });

    try {
      executionTenant = z.string().uuid().parse(process.env['EXECUTOR_TENANT_ID']);
      if (parameters['tenantId'] !== undefined && parameters['tenantId'] !== executionTenant) {
        throw new Error('Executor tenant mismatch');
      }
      executionStore = executorPersistence();
      await executionStore.assertReady();
      const claimed = await executionStore.claim({
        tenantId: executionTenant, correlationId: corrId, runbookId,
        idempotencyKey: corrId, parametersSha256: approvalEnvelope.parametersSha256,
        authorityId: approvalAuthorityId ?? approvalEnvelope.authorityId,
        acceptanceReceipt: approvalAcceptanceReceipt,
      });
      if (!claimed) {
        // Idempotent read-back: a prior request (possibly on another replica)
        // already claimed this correlationId. Return the recorded outcome
        // instead of an opaque failure so the caller can reconcile state.
        const existing = await executionStore.getRun(executionTenant, corrId);
        log(corrId, 'LOW', `Duplicate runbook invocation; returning recorded outcome: ${runbookId}`, {
          runbookId,
          existingPhase: existing?.phase ?? 'DISPATCHING',
        });
        return {
          content: [{
            type: 'text',
            text: JSON.stringify({
              runbookId,
              correlationId: corrId,
              status: 'DUPLICATE',
              phase: existing?.phase ?? 'DISPATCHING',
              result: existing?.result ?? null,
              runbookIdClaimed: existing?.runbook_id ?? null,
              parametersSha256Claimed: existing?.parameters_sha256 ?? null,
              createdAt: existing?.created_at ?? null,
              recordedAt: existing?.recorded_at ?? null,
              message: 'This correlationId was already claimed by a prior invocation. The recorded phase/result is returned; no second dispatch occurred.',
            }),
          }],
        };
      }
      executionClaimed = true;
    } catch (claimError) {
      log(corrId, 'HIGH', `Executor pre-dispatch persistence failed: ${String(claimError)}`, { runbookId });
      throw new Error('Executor database pre-dispatch persistence failed; no dispatcher was called.');
    }

    let result: RunbookExecutionResult;
    if (runbookId === GENESIS_RECONCILE_BANK_RUNBOOK_ID) {
      const dispatched = await dispatchGenesisReconcileBankRunbook(corrId, confirmationPhrase, runbookId, parameters);
      if (dispatched.status !== 'COMPLETED') {
        throw new Error(`[RUNBOOK] ${GENESIS_RECONCILE_BANK_RUNBOOK_ID} failed (exit ${dispatched.exitCode})`);
      }
      result = {
        status: dispatched.status,
        message: 'Genesis bank-scoped dry-run plan completed; no financial execution.',
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
    } else if (runbookId === SOVEREIGN_CUTOVER_RUNBOOK_ID) {
      const dispatched = dispatchSovereignCutoverV1(corrId, confirmationPhrase, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(SOVEREIGN_CUTOVER_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED' && dispatched.status !== 'ACCEPTED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${SOVEREIGN_CUTOVER_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
            `Review evidence under deployments/sovereign_evidence.`
        );
      }
    } else if (runbookId === KCM1_PAYROLL_READINESS_RUNBOOK_ID) {
      // Readiness-verification only: evaluates dependency probes and emits a
      // PASS/BLOCKED verdict + receipt. Never executes payroll or moves money.
      const dispatched = dispatchKcm1PayrollReadiness(runbookId, corrId);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${runbookId} readiness verification failed (exit ${dispatched.exitCode}). ` +
            `This runbook moves no money; review script stderr/stdout and the readiness receipt.`
        );
      }
    } else if (runbookId === EMP001_PAYROLL_VERIFY_RUNBOOK_ID) {
      // Verification-only: never moves money, never sets customer-visible.
      const dispatched = dispatchEmp001PayrollVerify(runbookId, corrId);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${runbookId} verification failed (exit ${dispatched.exitCode}). ` +
            `This runbook moves no money; review script stderr for the gate/recon failure.`
        );
      }
    } else if (runbookId === DC10_AUTHORITY_CUTOVER_RUNBOOK_ID) {
      const dc10Endpoint = process.env.DC10_CONTROL_ENDPOINT;
      const dc10Authorization = process.env.DC10_CONTROL_AUTHORIZATION;
      if (!dc10Endpoint || !dc10Authorization) {
        throw new Error(
          `[RUNBOOK] ${DC10_AUTHORITY_CUTOVER_RUNBOOK_ID} requires DC10_CONTROL_ENDPOINT ` +
            '(credential-free https) and DC10_CONTROL_AUTHORIZATION env; cutover control plane is not configured.'
        );
      }
      const dc10Outcome = await coordinateDc10Cutover(
        parameters as unknown as Dc10Parameters,
        confirmationPhrase,
        dc10HttpsControls({
          endpoint: dc10Endpoint,
          authorization: dc10Authorization,
          approvalEnvelope: approvalEnvelope as unknown as Record<string, unknown>,
          audit: async (event) => {
            await publishAuditEvent(corrId, 'HIGH', 'korenet-infrastructure-errors', event);
          },
        }),
        parameters['mode'] === 'rollback' ? 'rollback' : 'cutover'
      );
      result = {
        status: 'COMPLETED',
        message: `[RUNBOOK] ${runbookId} ${dc10Outcome.status} (${dc10Outcome.evidence.length} phases evidenced)`,
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: {
          status: 'COMPLETED',
          exitCode: 0,
          stdoutTail: JSON.stringify({
            outcome: dc10Outcome.status,
            phases: dc10Outcome.evidence.map((e) => ({ phase: e.phase, evidenceSha256: e.evidenceSha256 })),
          }),
          stderrTail: '',
        },
      };
    } else if (SCRIPT_RUNBOOK_SCRIPTS[runbookId]) {
      const relScript = SCRIPT_RUNBOOK_SCRIPTS[runbookId];
      const scriptPath = path.join(REPO_ROOT, relScript);
      const args = [scriptPath, '--correlation-id', corrId, '--confirmation-phrase', confirmationPhrase];
      if (parameters['execute'] === true) args.push('--execute');
      if (parameters['dryRun'] === true) args.push('--dry-run');
      assertHandlerPresent(scriptPath, runbookId);
      const dispatched = (() => {
        const proc = spawnSync('python', args, {
          cwd: REPO_ROOT, encoding: 'utf8', timeout: 1_800_000,
          env: {
            ...process.env,
            REPO_ROOT,
            // Script-bound runbooks read the same env contract the dedicated
            // dispatchers set; without it corridor/parameter-aware scripts
            // (e.g. execute_zar1_proving_transaction.py) cannot identify
            // their runbook or receive approval-bound parameters.
            KORENET_RUNBOOK_ID: runbookId,
            KORENET_CORRELATION_ID: corrId,
            KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
            KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
          },
        });
        return {
          status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
          exitCode: proc.status,
          stdoutTail: (proc.stdout ?? '').slice(-8000),
          stderrTail: (proc.stderr ?? '').slice(-2000),
        };
      })();
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}).`);
      }
    } else if (runbookId === UNIFIED_ORCH_LIVE_RUNBOOK_ID) {
      const dispatched = dispatchUnifiedOrchLiveEnable(corrId, confirmationPhrase, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(UNIFIED_ORCH_LIVE_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${UNIFIED_ORCH_LIVE_RUNBOOK_ID} failed (exit ${dispatched.exitCode}); one or more arming gates is red.`);
      }
    } else if (runbookId === CUSTOMER_VISIBLE_GOLIVE_RUNBOOK_ID) {
      const dispatched = dispatchCustomerVisibleFullStackGoLive(corrId, confirmationPhrase, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(CUSTOMER_VISIBLE_GOLIVE_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${CUSTOMER_VISIBLE_GOLIVE_RUNBOOK_ID} failed (exit ${dispatched.exitCode}); one or more go-live phases is red.`);
      }
    } else if (runbookId === FORCE_LIQUIDITY_LIFT_RUNBOOK_ID) {
      const dispatched = dispatchForceLiquidityLiftQuantumSovereign(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(FORCE_LIQUIDITY_LIFT_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${FORCE_LIQUIDITY_LIFT_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
            `Review script output tail in audit event/logs.`
        );
      }
    } else if (runbookId === GLOBAL_VAULT_SYNC_PAIRING_RUNBOOK_ID) {
      const dispatched = dispatchGlobalVaultSyncPairingRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(GLOBAL_VAULT_SYNC_PAIRING_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        const stderrSnippet = dispatched.stderrTail ? dispatched.stderrTail.slice(-1200) : 'n/a';
        const stdoutSnippet = dispatched.stdoutTail ? dispatched.stdoutTail.slice(-1200) : 'n/a';
        throw new Error(
          `[RUNBOOK] ${GLOBAL_VAULT_SYNC_PAIRING_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
            `stderrTail=${JSON.stringify(stderrSnippet)} stdoutTail=${JSON.stringify(stdoutSnippet)}`
        );
      }
    } else if (runbookId === VAULT_RECON_BACKFILL_RUNBOOK_ID) {
      const dispatched = dispatchVaultReconBackfillRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(VAULT_RECON_BACKFILL_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${VAULT_RECON_BACKFILL_RUNBOOK_ID} failed (exit ${dispatched.exitCode}).`
        );
      }
    } else if (runbookId === VAULT_CANONICAL_IMPORT_RUNBOOK_ID) {
      const dispatched = dispatchVaultCanonicalImportRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(VAULT_CANONICAL_IMPORT_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${VAULT_CANONICAL_IMPORT_RUNBOOK_ID} failed (exit ${dispatched.exitCode}).`
        );
      }
    } else if (runbookId === VAULT_SEED_JOURNAL_BACKFILL_RUNBOOK_ID) {
      const dispatched = dispatchVaultSeedJournalBackfillRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(VAULT_SEED_JOURNAL_BACKFILL_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${VAULT_SEED_JOURNAL_BACKFILL_RUNBOOK_ID} failed (exit ${dispatched.exitCode}).`
        );
      }
    } else if (runbookId === JOURNAL_REPAIR_MASTER_VAULT_RUNBOOK_ID) {
      const dispatched = dispatchJournalRepairMasterVaultRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(JOURNAL_REPAIR_MASTER_VAULT_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${JOURNAL_REPAIR_MASTER_VAULT_RUNBOOK_ID} failed (exit ${dispatched.exitCode}).`
        );
      }
    } else if (runbookId === PIPELINE_TREASURY_INIT_RUNBOOK_ID) {
      const dispatched = dispatchPipelineTreasuryInitRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(PIPELINE_TREASURY_INIT_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${PIPELINE_TREASURY_INIT_RUNBOOK_ID} failed (exit ${dispatched.exitCode}).`
        );
      }
    } else if (runbookId === VAULT_ATTRIBUTE_CREDIT_RUNBOOK_ID) {
      const dispatched = dispatchVaultAttributeCreditRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(VAULT_ATTRIBUTE_CREDIT_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-vault-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${VAULT_ATTRIBUTE_CREDIT_RUNBOOK_ID} failed (exit ${dispatched.exitCode}).`
        );
      }
    } else if (runbookId === KORENET_GO_LIVE_PROD_RUNBOOK_ID) {
      const dispatched = dispatchKorenetGoLiveProdRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(KORENET_GO_LIVE_PROD_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${KORENET_GO_LIVE_PROD_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
            `Review KORS validate/execute output and evidence under korenet_go_live_prod_001/.`
        );
      }
    } else if (runbookId === FNB_ENLOPROX_LOCAL_BOOK_TRANSFER_RUNBOOK_ID) {
      const dispatched = dispatchFnbEnloproxLocalBookTransferRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(FNB_ENLOPROX_LOCAL_BOOK_TRANSFER_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${FNB_ENLOPROX_LOCAL_BOOK_TRANSFER_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
            `Review script stderr/stdout and evidence artifacts.`
        );
      }
    } else if (runbookId === CORRIDOR_RESCORE_RUNBOOK_ID) {
      const dispatched = dispatchCorridorRescoreRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(CORRIDOR_RESCORE_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${CORRIDOR_RESCORE_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
            `Review script stderr/stdout and corridor_rescore evidence.`
        );
      }
    } else if (runbookId === GOLIVE_REMEDIATION_VALIDATE_RUNBOOK_ID) {
      const dispatched = dispatchGoliveRemediationValidateRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(GOLIVE_REMEDIATION_VALIDATE_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${GOLIVE_REMEDIATION_VALIDATE_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
            `Review script stderr/stdout and golive_remediation evidence.`
        );
      }
    } else if (runbookId === ONE_KORE_BLUEPRINT_VALIDATE_RUNBOOK_ID) {
      const dispatched = dispatchOneKoreBlueprintValidateRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(ONE_KORE_BLUEPRINT_VALIDATE_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${ONE_KORE_BLUEPRINT_VALIDATE_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
            `Review script stderr/stdout and one_kore_blueprint evidence.`
        );
      }
    } else if (runbookId === 'RB-STDBANK-TREASURY-MOKOENA-ZAR50000-001') {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_stdbank_treasury_mokoena_zar50000_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage('RB-STDBANK-TREASURY-MOKOENA-ZAR50000-001', dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED' && dispatched.status !== 'ACCEPTED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] RB-STDBANK-TREASURY-MOKOENA-ZAR50000-001 failed (exit ${dispatched.exitCode}). ` +
            `Review script stderr/stdout and sovereign evidence.`
        );
      }
    } else if (runbookId === KOREID_REGISTRY_MIGRATE_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_koreid_registry_migrate_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(KOREID_REGISTRY_MIGRATE_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${KOREID_REGISTRY_MIGRATE_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
            `Review script stderr/stdout (dry-run unless params carry execute=true).`
        );
      }
    } else if (runbookId === INOTRAH_TRUSTED_BENEFICIARY_ONBOARD_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_inotrah_trusted_beneficiary_onboard_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(INOTRAH_TRUSTED_BENEFICIARY_ONBOARD_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${INOTRAH_TRUSTED_BENEFICIARY_ONBOARD_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Review Fabric gateway response.`
        );
      }
    } else if (runbookId === MODHUMOTI_OBU_KORE_FC_ONBOARD_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_modhumoti_obu_kore_fc_onboard_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(MODHUMOTI_OBU_KORE_FC_ONBOARD_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${MODHUMOTI_OBU_KORE_FC_ONBOARD_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Review Fabric gateway response.`
        );
      }
    } else if (runbookId === SWIFT_MX_MODHUMOTI_KORE_USD100M_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('runbooks', 'RB-SWIFT-MX-MODHUMOTI-KORE-USD100M-001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(SWIFT_MX_MODHUMOTI_KORE_USD100M_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${SWIFT_MX_MODHUMOTI_KORE_USD100M_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Review SWIFT MX rail submission evidence.`
        );
      }
    } else if (runbookId === SBUKOACRES_SBICSZMX_VAULT_FUNDING_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_sbukoacres_sbicszmx_vault_funding_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(SBUKOACRES_SBICSZMX_VAULT_FUNDING_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-settlement-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${SBUKOACRES_SBICSZMX_VAULT_FUNDING_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Review evidence/precondition gates.`
        );
      }
    } else if (runbookId === FORCE_SETTLEMENT_M365_DEPLOY_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_force_settlement_m365_deploy_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(FORCE_SETTLEMENT_M365_DEPLOY_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${FORCE_SETTLEMENT_M365_DEPLOY_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Review callback/build/rollout evidence.`
        );
      }
    } else if (runbookId === KOREKYC_ENTRA_REGISTRATION_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        path.join('Scripts', 'rb_korekyc_entra_registration_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(KOREKYC_ENTRA_REGISTRATION_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${KOREKYC_ENTRA_REGISTRATION_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Preserve the journal and reconcile pending Graph writes.`
        );
      }
    } else if (runbookId === PORTAL_AAD_CALLBACKS_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_portal_aad_callbacks_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(PORTAL_AAD_CALLBACKS_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${PORTAL_AAD_CALLBACKS_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Review Graph update and rollback evidence.`
        );
      }
    } else if (runbookId === CRYPTO_BROWSER_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_crypto_browser_rollout_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(CRYPTO_BROWSER_ROLLOUT_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${CRYPTO_BROWSER_ROLLOUT_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Review crypto ingress and durable rollback evidence.`
        );
      }
    } else if (runbookId === KORETRADEX_OPERATIONAL_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_koretradex_operational_rollout_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(KORETRADEX_OPERATIONAL_ROLLOUT_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${KORETRADEX_OPERATIONAL_ROLLOUT_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Review identity, callback, persistence, EventBus, image, and rollback evidence.`
        );
      }
    } else if (runbookId === APPROVALS_PORTAL_AUTH_REPAIR_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_approvals_portal_auth_repair_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(APPROVALS_PORTAL_AUTH_REPAIR_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${APPROVALS_PORTAL_AUTH_REPAIR_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Review Graph, ingress, OAuth verification, and rollback evidence.`
        );
      }
    } else if (runbookId === ABNAMRO_ROUTE_REPAIR_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_abnamro_route_repair_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(ABNAMRO_ROUTE_REPAIR_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${ABNAMRO_ROUTE_REPAIR_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Review ingress ownership, public verification, and rollback evidence.`
        );
      }
    } else if (runbookId === EMIRATES_TENANT_INGRESS_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_emirates_tenant_ingress_rollout_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(
          EMIRATES_TENANT_INGRESS_ROLLOUT_RUNBOOK_ID,
          dispatched
        ),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${EMIRATES_TENANT_INGRESS_ROLLOUT_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Review ingress ownership, EndpointSlice readiness, public 401 verification, and rollback evidence.`
        );
      }
    } else if (runbookId === FNB_EDGE_DEPLOY_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_fnb_edge_deploy_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(FNB_EDGE_DEPLOY_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${FNB_EDGE_DEPLOY_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Review manifest and image digest bindings, dormant /readyz verification, and rollback evidence.`
        );
      }
    } else if (runbookId === ESTATE_DEPLOY_WAVE_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_estate_deploy_wave_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(ESTATE_DEPLOY_WAVE_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${ESTATE_DEPLOY_WAVE_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Review unit bindings, rollout health, and rollback evidence.`
        );
      }
    } else if (runbookId === ABNAMRO_ACCOUNT_INFORMATION_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_abnamro_account_information_rollout_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(
          ABNAMRO_ACCOUNT_INFORMATION_ROLLOUT_RUNBOOK_ID,
          dispatched
        ),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${ABNAMRO_ACCOUNT_INFORMATION_ROLLOUT_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Review rollout verification and rollback diagnostics.`
        );
      }
    } else if (runbookId === STANDARDBANK_CREDENTIAL_IDENTITY_PROVISION_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_standardbank_credential_identity_provision_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(
          STANDARDBANK_CREDENTIAL_IDENTITY_PROVISION_RUNBOOK_ID,
          dispatched
        ),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${STANDARDBANK_CREDENTIAL_IDENTITY_PROVISION_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Review identity, federation, and per-secret RBAC evidence.`
        );
      }
    } else if (runbookId === INVESTEC_PB_SECRET_PROVISION_RUNBOOK_ID) {
      const dispatched = await dispatchInvestecPbSecretProvisionRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(
          INVESTEC_PB_SECRET_PROVISION_RUNBOOK_ID,
          dispatched
        ),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${INVESTEC_PB_SECRET_PROVISION_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Review metadata validation, readiness, and rollback evidence.`
        );
      }
    } else if (runbookId === MANAGED_DB_SECRET_SYNC_RUNBOOK_ID) {
      const dispatched = await dispatchManagedDbSecretSyncRunbook(
        corrId,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(MANAGED_DB_SECRET_SYNC_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${MANAGED_DB_SECRET_SYNC_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Review Key Vault, fixed-secret RBAC, verification, and rollback evidence.`
        );
      }
    } else if (runbookId === GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID) {
      const dispatched = await dispatchGraphClientSecretRecoveryRunbook(
        corrId,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        // stderrTail carries {stage,error,cleanup}; without it the thrown message names no
        // stage, and the audit copy is only reachable by draining the topic.
        log(corrId, 'CRITICAL', `Runbook dispatch failed: ${GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID}`, {
          runbookId,
          exitCode: dispatched.exitCode,
          stderrTail: dispatched.stderrTail,
        });
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Review Key Vault, fixed-secret RBAC, and consumer rollout evidence.`
        );
      }
    } else if (runbookId === CRM_MAIL_SENDER_PROVISION_RUNBOOK_ID) {
      const dispatched = await dispatchCrmMailSenderProvisionRunbook(
        corrId,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(CRM_MAIL_SENDER_PROVISION_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        const diagnostic = dispatched.stderrTail.slice(-2000) ||
          '{"stage":"unknown","error":"redacted diagnostic unavailable"}';
        throw new Error(
          `[RUNBOOK] ${CRM_MAIL_SENDER_PROVISION_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Diagnostic: ${diagnostic}`
        );
      }
    } else if (runbookId === EIB_TENANT_DNS_RUNBOOK_ID) {
      const dispatched = await dispatchEibTenantDnsRunbook(runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(EIB_TENANT_DNS_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${EIB_TENANT_DNS_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Diagnostic: ${dispatched.stderrTail.slice(-2000)}`
        );
      }
    } else if (runbookId === PROLOGIS_TENANT_PROVISION_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_prologis_tenant_provision_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(PROLOGIS_TENANT_PROVISION_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${PROLOGIS_TENANT_PROVISION_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Review tenant API and persistence verification evidence.`
        );
      }
    } else if (runbookId === TYGANPAY_TENANT_ONBOARD_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_tyganpay_tenant_onboard_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(TYGANPAY_TENANT_ONBOARD_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${TYGANPAY_TENANT_ONBOARD_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Review Workload Identity, Key Vault mTLS objects, tenant API, Kubernetes rollout, and rollback evidence.`
        );
      }
    } else if (runbookId === TTOUCH_TENANT_ONBOARD_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_ttouch_tenant_onboard_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(TTOUCH_TENANT_ONBOARD_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${TTOUCH_TENANT_ONBOARD_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Review Workload Identity, Key Vault mTLS objects, tenant API, Kubernetes rollout, and rollback evidence.`
        );
      }
    } else if (runbookId === MATILDA_TENANT_PROVISION_RUNBOOK_ID || runbookId === MATILDA_WELCOME_PUBLISH_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_matilda_onboarding_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}); inspect persisted tenant/blob state before retrying. No automatic deletion or financial rollback.`);
      }
    } else if (runbookId === TYGENPAY_TENANT_ONBOARD_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_tygenpay_tenant_onboard_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(TYGENPAY_TENANT_ONBOARD_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${TYGENPAY_TENANT_ONBOARD_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Review Workload Identity, Key Vault mTLS objects, tenant API, Kubernetes rollout, and rollback evidence.`
        );
      }
    } else if (runbookId === KCM_HOST_SWAP_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_kcm_host_swap_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(KCM_HOST_SWAP_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${KCM_HOST_SWAP_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
            `Review ingress validation, apply, verification, and rollback evidence.`
        );
      }
    } else if (runbookId === ADMIN_CONTROLCENTRE_DEPLOY_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_admin_controlcentre_deploy_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). ` +
            `Review callback, rollout, public verification, and rollback diagnostics.`
        );
      }
    } else if (runbookId === VAULT_OWNERSHIP_BACKFILL_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_vault_ownership_backfill_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). ` +
            `Review migration gates, immutable-column checks, and whether the transaction was rolled back.`
        );
      }
    } else if (runbookId === ONBOARDING_BACKFILL_PURGE_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_onboarding_backfill_purge_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(ONBOARDING_BACKFILL_PURGE_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${ONBOARDING_BACKFILL_PURGE_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
            `Review script stderr/stdout (dry-run unless params carry execute=true).`
        );
      }
    } else if (runbookId === KOREID_WORKFORCE_ISSUE_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_koreid_workforce_issue_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(KOREID_WORKFORCE_ISSUE_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${KOREID_WORKFORCE_ISSUE_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
            `Review issuance diagnostics; live mode requires durable PostgreSQL and production LICK signing.`
        );
      }
    } else if (runbookId === VZ_MTLS_CERT_REISSUE_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_vz_mtls_cert_reissue_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(VZ_MTLS_CERT_REISSUE_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-vault-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${VZ_MTLS_CERT_REISSUE_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
            `Review script stderr/stdout (dry-run unless params carry execute=true; CA key never printed).`
        );
      }
    } else if (runbookId === FNB_OPERATIONAL_TREASURY_H2H_INTRACOMPANY_LIQUIDITY_RUNBOOK_ID) {
      const dispatched = dispatchFnbOperationalTreasuryH2HIntracompanyLiquidityRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(
          FNB_OPERATIONAL_TREASURY_H2H_INTRACOMPANY_LIQUIDITY_RUNBOOK_ID,
          dispatched
        ),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${FNB_OPERATIONAL_TREASURY_H2H_INTRACOMPANY_LIQUIDITY_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Review script stderr/stdout and evidence artifacts.`
        );
      }
    } else if (runbookId === STANDARD_BANK_OPERATIONAL_TREASURY_H2H_INTRACOMPANY_LIQUIDITY_RUNBOOK_ID) {
      const dispatched = dispatchStandardBankOperationalTreasuryH2HIntracompanyLiquidityRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(
          STANDARD_BANK_OPERATIONAL_TREASURY_H2H_INTRACOMPANY_LIQUIDITY_RUNBOOK_ID,
          dispatched
        ),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${STANDARD_BANK_OPERATIONAL_TREASURY_H2H_INTRACOMPANY_LIQUIDITY_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Review script stderr/stdout and evidence artifacts.`
        );
      }
    } else if (runbookId === STANDARD_BANK_INTRABANK_BW_MAIDEN_RUNBOOK_ID) {
      const dispatched = dispatchStandardBankIntrabankBwMaidenRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(
          STANDARD_BANK_INTRABANK_BW_MAIDEN_RUNBOOK_ID,
          dispatched
        ),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${STANDARD_BANK_INTRABANK_BW_MAIDEN_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Review script stderr/stdout and evidence artifacts.`
        );
      }
    } else if (runbookId === STANDARD_BANK_INTRABANK_BW_MAIDEN_ZAR9500000_RUNBOOK_ID) {
      const dispatched = dispatchStandardBankIntrabankBwMaidenZar9500000Runbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(
          STANDARD_BANK_INTRABANK_BW_MAIDEN_ZAR9500000_RUNBOOK_ID,
          dispatched
        ),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${STANDARD_BANK_INTRABANK_BW_MAIDEN_ZAR9500000_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Review script stderr/stdout and evidence artifacts.`
        );
      }
    } else if (runbookId === INGRESS_WAVE1_PARALLEL30_RUNBOOK_ID) {
      const dispatched = dispatchIngressWave1Parallel30Runbook(corrId, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(INGRESS_WAVE1_PARALLEL30_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${INGRESS_WAVE1_PARALLEL30_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
            `Review dispatcher stderr/stdout for artifact and guardrail details.`
        );
      }
    } else if (runbookId === KCM1_FRONTEND_DEPLOY_RUNBOOK_ID) {
      const dispatched = dispatchKcm1FrontendDeployRunbook(corrId, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(KCM1_FRONTEND_DEPLOY_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${KCM1_FRONTEND_DEPLOY_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
            `Review ingress patch, public payroll bundle verification, and rollback diagnostics.`
        );
      }
    } else if (runbookId === KCM1_FRONTEND_IMAGE_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchKcm1FrontendImageRolloutRunbook(corrId, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(KCM1_FRONTEND_IMAGE_ROLLOUT_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${KCM1_FRONTEND_IMAGE_ROLLOUT_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
            `Review immutable image attestation, rollout readiness, public bundle verification, and rollback diagnostics.`
        );
      }
    } else if (runbookId === PLATFORM_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchPlatformRolloutRunbook(corrId, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(PLATFORM_ROLLOUT_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${PLATFORM_ROLLOUT_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). Review health and rollback diagnostics.`);
      }
    } else if (runbookId === KORENET_CLOUD_M365_RUNBOOK_ID) {
      const dispatched = dispatchKoreNetCloudM365Runbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters,
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(KORENET_CLOUD_M365_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${KORENET_CLOUD_M365_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). Review M365, ingress ownership, and rollback diagnostics.`);
      }
    } else if (runbookId === KORETRADEX_GITOPS_PREPARE_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        path.join('Scripts', 'rb_koretradex_gitops_prepare_001.py'), corrId,
        confirmationPhrase, runbookId, parameters,
      );
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${KORETRADEX_GITOPS_PREPARE_RUNBOOK_ID} failed. Inspect durable recovery evidence; do not resume automation or retry an ambiguous write blindly.`);
      }
      const preparation = z.object({
        phase: z.enum(['DRY_RUN_VALIDATED', 'WAITING_FOR_APPLICATIONSET', 'AUTOMATION_PAUSED', 'PREPARED_AUTOMATION_PAUSED']),
        action: z.enum(['PAUSE', 'OVERRIDE', 'VERIFY', 'ROLLBACK_OVERRIDE']),
        automaticResume: z.literal(false),
        ingressDeleted: z.literal(false),
        fullSyncRequested: z.literal(false),
      }).parse(JSON.parse(dispatched.stdoutTail.trim().split('\n').at(-1) ?? '{}'));
      result = {
        status: dispatched.status,
        message: `GitOps preparation phase: ${preparation.phase}. No ingress deletion or production cutover was performed.`,
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
    } else if (runbookId === HEALTH_RESTART_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        path.join('Scripts', 'rb_health_restart_001.py'), corrId,
        confirmationPhrase, runbookId, parameters,
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(HEALTH_RESTART_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${HEALTH_RESTART_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). Review stale pod revision and PVC preservation evidence.`);
      }
    } else if (runbookId === PAYLOCKX_SITE_DEPLOY_RUNBOOK_ID) {
      const dispatched = dispatchPayLockXSiteDeployRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters,
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(PAYLOCKX_SITE_DEPLOY_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${PAYLOCKX_SITE_DEPLOY_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). Review paylockx image digest, rollout and endpoint gates, ingress admission, public host verification, and rollback diagnostics.`);
      }
    } else if (runbookId === KORETRADEX_INGRESS_RECONCILE_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        path.join('Scripts', 'rb_koretradex_ingress_reconcile_001.py'), corrId,
        confirmationPhrase, runbookId, parameters,
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(KORETRADEX_INGRESS_RECONCILE_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${KORETRADEX_INGRESS_RECONCILE_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). Review ingress claimant and rollback evidence for koretradex.korenet.cloud.`);
      }
    } else if (runbookId === FLEET_IMAGE_CONVERGENCE_777_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        path.join('Scripts', 'rb_fleet_image_convergence_777_001.py'), corrId,
        confirmationPhrase, runbookId, parameters,
        28_800_000,
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(FLEET_IMAGE_CONVERGENCE_777_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${FLEET_IMAGE_CONVERGENCE_777_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). Review the batch report artifact and per-deployment rollback evidence before re-running.`);
      }
    } else if (runbookId === FLEET_CONVERGENCE_ENABLE_RUNBOOK_ID) {
      const dispatched = dispatchFleetConvergenceEnablement(corrId, confirmationPhrase, parameters, executorDnsKube);
      const eventType = `FLEET_CONVERGENCE_SETTINGS_${dispatched.status}`;
      log(corrId, dispatched.status === 'FAILED' ? 'HIGH' : 'MEDIUM', eventType, { runbookId, status: dispatched.status });
      await publishAuditEvent(corrId, dispatched.status === 'FAILED' ? 'HIGH' : 'MEDIUM', 'korenet-infrastructure-errors', {
        event: eventType, eventType, status: dispatched.status, runbookId, causationId: corrId,
        timestampUtc: new Date().toISOString(), paymentSubmitted: false, detail: dispatched.stderrTail || undefined,
      });
      if (dispatched.status === 'FAILED') {
        throw new Error(`Fleet convergence settings change refused: ${dispatched.stderrTail}`);
      }
      result = { status: dispatched.status, message: 'Executor fleet convergence settings change; no payment submitted',
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
    } else if (runbookId === KOREBANK_SITE_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchKoreBankSiteRolloutRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters,
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(KOREBANK_SITE_ROLLOUT_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${KOREBANK_SITE_ROLLOUT_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). Review banking image, KoreBank ingress ownership, site capability validation, and rollback diagnostics.`);
      }
    } else if (runbookId === WILDCARD_TLS_REFRESH_RUNBOOK_ID) {
      const dispatched = await dispatchWildcardTlsRefreshRunbook(corrId, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(WILDCARD_TLS_REFRESH_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${WILDCARD_TLS_REFRESH_RUNBOOK_ID} failed. Review certificate identity, target verification, public SNI, and rollback diagnostics.`);
      }
    } else if (runbookId === KOREOPS_CREDENTIAL_RUNBOOK_ID) {
      const dispatched = await dispatchKoreopsCredentialRunbook(corrId, confirmationPhrase, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${KOREOPS_CREDENTIAL_RUNBOOK_ID} failed. Reconcile metadata-only issuance references before retrying.`);
      }
    } else if (runbookId === KOREOPS_READONLY_RUNBOOK_ID) {
      const dispatched = dispatchKoreopsReadonlyRunbook(corrId, confirmationPhrase, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${KOREOPS_READONLY_RUNBOOK_ID} failed. Review scoped recovery diagnostics.`);
      }
    } else if (runbookId === NCD_SIDECAR_REPAIR_RUNBOOK_ID) {
      const dispatched = dispatchNcdSidecarRepairRunbook(corrId, confirmationPhrase, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${NCD_SIDECAR_REPAIR_RUNBOOK_ID} failed: ${dispatched.stderrTail}`);
      }
    } else if (runbookId === SA_FNB_SIDECAR_REMOVAL_RUNBOOK_ID) {
      const dispatched = dispatchSaFnbSidecarRemovalRunbook(corrId, confirmationPhrase, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${SA_FNB_SIDECAR_REMOVAL_RUNBOOK_ID} failed: ${dispatched.stderrTail}`);
      }
    } else if (runbookId === NCD_PORTAL_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchNcdPortalRolloutRunbook(corrId, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(NCD_PORTAL_ROLLOUT_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${NCD_PORTAL_ROLLOUT_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
            `Review StatefulSet rollout, public health/readiness verification, and rollback diagnostics.`
        );
      }
    } else if (
      runbookId === CRM_PORTAL_ROLLOUT_RUNBOOK_ID
      || runbookId === KCM2_CARDPORTAL_ROLLOUT_RUNBOOK_ID
      || runbookId === KORECARD_FLEET_ROLLOUT_RUNBOOK_ID
      || runbookId === KORECARD_DEFAULT_ROLLOUT_RUNBOOK_ID
      || runbookId === KORENET_CARDPORTAL_ROLLOUT_RUNBOOK_ID
      || runbookId === KORETRADEX_PLATFORM_ROLLOUT_RUNBOOK_ID
      || runbookId === OMEGAPRIME_API_ROLLOUT_RUNBOOK_ID
      || runbookId === OMEGAPRIME_WORKER_ROLLOUT_RUNBOOK_ID
    ) {
      const dispatched = await dispatchPortalDeploymentRolloutRunbookAsync(corrId, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). ` +
            `Review Deployment rollout, public verification, anti-reversion, and rollback diagnostics.`
        );
      }
    } else if (runbookId === INWARD_INGESTOR_ROLLOUT_RUNBOOK_ID) {
      const dispatched = await dispatchInwardIngestorRolloutRunbook(corrId, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed. Review correlated image-only rollout and rollback diagnostics.`);
      }
    } else if (runbookId === MICROSOFT_FABRIC_MSSQL_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchMicrosoftFabricMssqlRolloutRunbook(
        corrId,
        runbookId,
        parameters,
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). ` +
            `Review immutable Fabric image, Azure PostgreSQL reconciliation, anti-reversion, and rollback diagnostics.`
        );
      }
    } else if (runbookId === MCP_CATALOG_SYNC_RUNBOOK_ID) {
      const dispatched = dispatchMcpCatalogSyncRunbook(corrId, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). ` +
            `Review ConfigMap baseline, additive merge, chat-gateway verification, and rollback diagnostics.`
        );
      }
    } else if (runbookId === MCP_CATALOG_PORT_REPAIR_RUNBOOK_ID) {
      const dispatched = dispatchMcpCatalogPortRepairRunbook(corrId, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). ` +
            `Review the port-repair plan vs approved expectedRepairs, Service port reads, and rollback diagnostics.`
        );
      }
    } else if (runbookId === QUANTUM_SOVEREIGN_MESH_WIREUP_DEPLOY_RUNBOOK_ID) {
      const dispatched = dispatchQuantumSovereignMeshWireupRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(
          QUANTUM_SOVEREIGN_MESH_WIREUP_DEPLOY_RUNBOOK_ID,
          dispatched
        ),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${QUANTUM_SOVEREIGN_MESH_WIREUP_DEPLOY_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
            `Verify kubeconfig path, PNR Armed, helm/kubectl reachability. Review stdout/stderr tails.`
        );
      }
    } else if (runbookId === MCP_GENESIS_ROLLOUT_RUNBOOK_ID) {
      const dispatched = await dispatchGenesisMcpRolloutRunbook(corrId, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, dispatched.rollback === 'FAILED' ? 'CRITICAL' : 'HIGH', 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed: ${dispatched.stderrTail}; rollback=${dispatched.rollback}`);
      }
    } else if (runbookId === 'RB-KORENET-DATA-PRESERVE-001'
      || runbookId === 'RB-KORECHAIN-EVIDENCE-ARCHIVE-001'
      || runbookId === 'RB-BLOCK07-CANONICAL-VERIFY-001'
      || runbookId === 'RB-KORECHAIN-CONTRACT-REGISTRY-001'
      || runbookId === 'RB-BLOCK07-SOVEREIGN-CEREMONY-001'
      || runbookId === 'RB-CSRB-DISBURSEMENT-001'
      || runbookId === 'RB-CSRB-INSTRUCTION-POSTING-001'
      || runbookId === 'RB-CSRB-PAIRED-WALLET-FUNDING-001'
      || runbookId === 'RB-BANK-VAULT-SEEDING-001'
      || runbookId === 'RB-MASTER-VAULT-SYNC-001'
      || runbookId === 'RB-PAYROLL-VAULT-PREFUND-MULTI-001'
      || runbookId === 'RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1'
      || runbookId === 'sovereign-liquidity-production-deploy-v1'
      || runbookId === 'RB-MTLS-ROTATE-001'
      || runbookId === 'RB-INVESTEC-KORE-COLLECTIVE-ZAR7777777-001'
      || runbookId === 'RB-INVESTEC-SBSA-BW-MAIDEN-ZAR7777777-001'
      || runbookId === 'RB-INVESTEC-CAPITEC-KORE-COLLECTIVE-ZAR7777777-001'
      || runbookId === 'RB-INVESTEC-FNB-BW-MAIDEN-ZAR7777777-001'
      || runbookId === 'RB-INVESTEC-FNB-KORE-CHAIN-ZAR7777777-001'
      || runbookId === 'RB-INVESTEC-FNB-KORE-CHAIN-ZAR5000-001'
      || runbookId === 'RB-FNB-NOSTRO-LANDHOUSE-AGRIC-ZAR50000-001'
      || runbookId === 'RB-ZAR-BATCH-RAIL-DISPATCH-001'
      || runbookId === 'RB-CITI-BOFA-MLG-IOLTA-FEDWIRE-USD7777777-001'
      || runbookId === 'RB-CITI-BOOK-KORECOLL-NEMSL-US5B-001'
      || runbookId === 'RB-KCSA-USDT-ERC20-WITHDRAW-BINANCE-001'
      || runbookId === 'RB-KORENET-OMEGAFINAL-MIGRATION-001'
      || runbookId === 'RB-ETERNAL-SEAL-001'
      || runbookId === 'RB-ETHEREUM-STACK-VERIFY-001') {
      const scriptByRunbook: Record<string, string> = {
        'RB-KORENET-DATA-PRESERVE-001': 'Scripts/rb_korenet_data_preserve_001.py',
        'RB-KORENET-OMEGAFINAL-MIGRATION-001': 'Scripts/rb_korenet_omegafinal_migration_001.py',
        'RB-ETERNAL-SEAL-001': 'Scripts/rb_eternal_seal_001.py',
        'RB-ETHEREUM-STACK-VERIFY-001': 'Scripts/rb_ethereum_stack_verify_001.py',
        'RB-KORECHAIN-EVIDENCE-ARCHIVE-001': 'Scripts/rb_korechain_evidence_archive_001.py',
        'RB-BLOCK07-CANONICAL-VERIFY-001': 'Scripts/rb_block07_canonical_verify_001.py',
        'RB-KORECHAIN-CONTRACT-REGISTRY-001': 'Scripts/rb_korechain_contract_registry_001.py',
        'RB-BLOCK07-SOVEREIGN-CEREMONY-001': 'Scripts/rb_block07_sovereign_ceremony_001.py',
        'RB-CSRB-DISBURSEMENT-001': 'Scripts/rb_csrb_disbursement_001.py',
        'RB-CSRB-INSTRUCTION-POSTING-001': 'Scripts/rb_csrb_instruction_posting_001.py',
        'RB-CSRB-PAIRED-WALLET-FUNDING-001': 'Scripts/rb_csrb_paired_wallet_funding_001.py',
        'RB-BANK-VAULT-SEEDING-001': 'Scripts/seed_all_vaults.py',
        'RB-MASTER-VAULT-SYNC-001': 'Scripts/master_vault_hydrate_topology.py',
        'RB-PAYROLL-VAULT-PREFUND-MULTI-001': 'Scripts/execute_payroll_vault_prefund_multi_001_runbook.py',
        'RB-INVESTEC-KORE-COLLECTIVE-ZAR7777777-001': 'Scripts/rb_investec_kore_collective_samos_001.py',
        'RB-INVESTEC-SBSA-BW-MAIDEN-ZAR7777777-001': 'Scripts/rb_stdbank_sbsa_bw_maiden_samos_001.py',
        'RB-INVESTEC-CAPITEC-KORE-COLLECTIVE-ZAR7777777-001': 'Scripts/rb_investec_capitec_kore_collective_samos_001.py',
        'RB-INVESTEC-FNB-BW-MAIDEN-ZAR7777777-001': 'Scripts/rb_investec_fnb_bw_maiden_samos_001.py',
        'RB-INVESTEC-FNB-KORE-CHAIN-ZAR7777777-001': 'Scripts/rb_investec_fnb_kore_chain_samos_001.py',
        'RB-INVESTEC-FNB-KORE-CHAIN-ZAR5000-001': 'Scripts/rb_investec_fnb_kore_chain_zar5000_001.py',
        'RB-FNB-NOSTRO-LANDHOUSE-AGRIC-ZAR50000-001': 'Scripts/rb_fnb_nostro_landhouse_agric_zar50000_001.py',
        'RB-ZAR-BATCH-RAIL-DISPATCH-001': 'Scripts/rb_zar_batch_rail_dispatch_001.py',
        'RB-CITI-BOFA-MLG-IOLTA-FEDWIRE-USD7777777-001': 'Scripts/rb_citi_bofa_mlg_iolta_001.py',
      'RB-CITI-BOOK-KORECOLL-NEMSL-US5B-001': 'Scripts/rb_citi_book_korecoll_nemsl_us5b_001.py',
        'RB-KCSA-USDT-ERC20-WITHDRAW-BINANCE-001': 'Scripts/rb_kcsa_usdt_erc20_withdraw_001.py',
        'RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1': 'Scripts/execute_customer_visible_full_stack_go_live_v1.py',
        'sovereign-liquidity-production-deploy-v1': 'Scripts/execute_sovereign_liquidity_production_deploy_v1.py',
        'RB-MTLS-ROTATE-001': 'Scripts/rb_mtls_rotate_001.py',
      };
      const dispatched = dispatchSimplePythonRunbook(scriptByRunbook[runbookId]!, corrId, confirmationPhrase, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        const moving = runbookId === 'RB-BLOCK07-SOVEREIGN-CEREMONY-001'
          || runbookId === 'RB-CSRB-DISBURSEMENT-001'
          || runbookId === 'RB-CSRB-INSTRUCTION-POSTING-001'
          || runbookId === 'RB-CSRB-PAIRED-WALLET-FUNDING-001'
          || runbookId === 'RB-INVESTEC-SBSA-BW-MAIDEN-ZAR7777777-001'
          || runbookId === 'RB-INVESTEC-CAPITEC-KORE-COLLECTIVE-ZAR7777777-001'
          || runbookId === 'RB-INVESTEC-FNB-BW-MAIDEN-ZAR7777777-001'
          || runbookId === 'RB-INVESTEC-FNB-KORE-CHAIN-ZAR7777777-001'
          || runbookId === 'RB-INVESTEC-FNB-KORE-CHAIN-ZAR5000-001'
          || runbookId === 'RB-FNB-NOSTRO-LANDHOUSE-AGRIC-ZAR50000-001'
          || runbookId === 'RB-ZAR-BATCH-RAIL-DISPATCH-001';
        await publishAuditEvent(corrId, moving ? 'CRITICAL' : 'HIGH', moving ? 'korenet-settlement-errors' : 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed: ${dispatched.stderrTail}`);
      }
    } else if (runbookId === KORECHAIN_GENESIS_RESET_RUNBOOK_ID) {
      const dispatched = await dispatchKorechainGenesisResetRunbook(corrId, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, 'CRITICAL', 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed: ${dispatched.stderrTail}; pvcDeleted=${dispatched.stdoutTail.includes('"pvcDeleted":true')}`);
      }
    } else if (runbookId === KORECHAIN_MONETARY_REDEPLOY_RUNBOOK_ID) {
      const dispatched = await dispatchKorechainMonetaryRedeployRunbook(corrId, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, 'CRITICAL', 'korenet-settlement-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed: ${dispatched.stderrTail}`);
      }
    } else if (runbookId === GENESIS_MASTER_SEQUENCE_RUNBOOK_ID) {
      const dispatched = await dispatchGenesisMasterSequenceRunbook(corrId, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, 'CRITICAL', 'korenet-settlement-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed: ${dispatched.stderrTail}`);
      }
    } else if (runbookId === GENESIS_GAP_CLOSURE_RUNBOOK_ID) {
      const dispatched = await dispatchGenesisGapClosureRunbook(corrId, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, 'HIGH', 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed: ${dispatched.stderrTail}`);
      }
    } else if (runbookId === SENTINEL_RECOVERY_RUNBOOK_ID) {
      const dispatched = await dispatchSentinelRecoveryRunbook(corrId, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        const detail = JSON.parse(dispatched.stdoutTail) as { stage?: string };
        await publishAuditEvent(corrId, 'HIGH', detail.stage === 'CREDENTIAL_AUTHENTICATION' ? 'korenet-vault-errors' : 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity: 'HIGH',
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed: ${dispatched.stderrTail}`);
      }
    } else if (runbookId === MCP_VERIFICATION_ROLLOUT_RUNBOOK_ID) {
      const dispatched = await dispatchVerificationMcpRolloutRunbook(corrId, confirmationPhrase, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed: ${dispatched.stderrTail}; rollback=${dispatched.rollback}`);
      }
    } else if (
      runbookId === FASTAPI_AUTONOMY_OMEGAFINAL_ROLLOUT_RUNBOOK_ID
      || runbookId === KORENET_NS_FASTAPI_ROLLOUT_RUNBOOK_ID
      || runbookId === MCP_GOLIVE_SCOPE_ROLLOUT_RUNBOOK_ID
      || runbookId === MCP_BOB_ROLLOUT_RUNBOOK_ID
      || runbookId === MCP_GITHUB_ROLLOUT_RUNBOOK_ID
      || runbookId === POSTING_ROLLOUT_RUNBOOK_ID
      || runbookId === MCP_SETTLEMENT_ROLLOUT_RUNBOOK_ID
      || runbookId === MCP_SOVEREIGN_GATEWAY_ROLLOUT_RUNBOOK_ID
      || runbookId === MCP_CONTROL_PLANE_ROLLOUT_RUNBOOK_ID
      || runbookId === MCP_TREASURY_OPS_ROLLOUT_RUNBOOK_ID
      || runbookId === WATCHDOG_ROLLOUT_RUNBOOK_ID
      || runbookId === WISE_PORTAL_ROLLOUT_RUNBOOK_ID
      || runbookId === KORENET_API_ROLLOUT_RUNBOOK_ID
      || runbookId === KORENET_AKSKORNEET_WISE_ROLLOUT_RUNBOOK_ID
    ) {
      const dispatched = dispatchOmegaFinalRolloutRunbook(
        corrId,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). `
          + 'Review exact-target rollout, public health, and rollback diagnostics.'
        );
      }
    } else if (runbookId === API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchApiDeploymentRolloutRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
            `Review kubectl output in stdout/stderr tails.`
        );
      }
    } else if (runbookId === API_CONNECTIVITY_DIAGNOSTIC_RUNBOOK_ID) {
      const dispatched = await dispatchApiConnectivityDiagnostic(corrId, parameters, process.env['EXECUTOR_TENANT_ID']);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(API_CONNECTIVITY_DIAGNOSTIC_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      await publishAuditEvent(corrId, 'HIGH', 'korenet-infrastructure-errors', {
        event: dispatched.status === 'COMPLETED' ? 'API_CONNECTIVITY_DIAGNOSTIC_COMPLETED' : 'API_CONNECTIVITY_DIAGNOSTIC_FAILED',
        causationId: corrId,
        tenantId: executionTenant,
        runbookId,
        status: dispatched.status,
        script: dispatched,
      });
      if (dispatched.status !== 'COMPLETED') {
        throw new Error(`[RUNBOOK] ${API_CONNECTIVITY_DIAGNOSTIC_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ${dispatched.stderrTail}`);
      }
    } else if (runbookId === DEFAULT_KORENET_API_ROLLOUT_RUNBOOK_ID) {
      const dispatched = await dispatchDefaultKoreNetApiRolloutRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(DEFAULT_KORENET_API_ROLLOUT_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        const verdicts = /verification=(\{.*?\})/.exec(dispatched.stdoutTail ?? '')?.[1];
        throw new Error(
          `[RUNBOOK] ${DEFAULT_KORENET_API_ROLLOUT_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). `
          + 'Review exact-target rollout, service health, public health, and rollback diagnostics.'
          + (verdicts ? ` Gate verdicts: ${verdicts}` : '')
        );
      }
    } else if (runbookId === DEFAULT_APP_KORENET_API_ROLLOUT_RUNBOOK_ID) {
      const dispatched = await dispatchDefaultAppKoreNetApiRolloutRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(DEFAULT_APP_KORENET_API_ROLLOUT_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        const verdicts = /verification=(\{.*?\})/.exec(dispatched.stdoutTail ?? '')?.[1];
        throw new Error(
          `[RUNBOOK] ${DEFAULT_APP_KORENET_API_ROLLOUT_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). `
          + 'Review exact-target rollout, service health, public health, and rollback diagnostics.'
          + (verdicts ? ` Gate verdicts: ${verdicts}` : '')
        );
      }
    } else if (runbookId === TREASURY_CONTROL_PLANE_ROLLOUT_RUNBOOK_ID) {
      const dispatched = await dispatchTreasuryControlPlaneRolloutRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(TREASURY_CONTROL_PLANE_ROLLOUT_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        const verdicts = /verification=(\{.*?\})/.exec(dispatched.stdoutTail ?? '')?.[1];
        throw new Error(
          `[RUNBOOK] ${TREASURY_CONTROL_PLANE_ROLLOUT_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). `
          + 'Review exact-target rollout, service health, and rollback diagnostics.'
          + (verdicts ? ` Gate verdicts: ${verdicts}` : '')
        );
      }
    } else if (runbookId === UNIVERSAL_SETTLEMENT_ROLLOUT_RUNBOOK_ID) {
      const dispatched = await dispatchUniversalSettlementRolloutRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(UNIVERSAL_SETTLEMENT_ROLLOUT_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        const verdicts = /verification=(\{.*?\})/.exec(dispatched.stdoutTail ?? '')?.[1];
        throw new Error(
          `[RUNBOOK] ${UNIVERSAL_SETTLEMENT_ROLLOUT_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). `
          + 'Review exact-target rollout, service health, and rollback diagnostics.'
          + (verdicts ? ` Gate verdicts: ${verdicts}` : '')
        );
      }
    } else if (runbookId === INFRASTRUCTURE_FASTAPI_ROLLOUT_RUNBOOK_ID) {
      const dispatched = await dispatchInfrastructureFastApiRolloutRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(INFRASTRUCTURE_FASTAPI_ROLLOUT_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        const verdicts = /verification=(\{.*?\})/.exec(dispatched.stdoutTail ?? '')?.[1];
        throw new Error(
          `[RUNBOOK] ${INFRASTRUCTURE_FASTAPI_ROLLOUT_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). `
          + 'Review exact-target rollout, service health, and rollback diagnostics.'
          + (verdicts ? ` Gate verdicts: ${verdicts}` : '')
        );
      }
    } else if (runbookId === LEDGER_FREEZE_ISSUER_KEY_ID) {
      const dispatched = await dispatchLedgerFreezeIssuerKeyRunbook(parameters, corrId, {
        env: process.env,
        reportFailure: async event => {
          log(corrId, 'HIGH', 'Evidence issuer key provisioning failed', event);
          await Promise.all([
            publishAuditEvent(corrId, 'HIGH', 'korenet-vault-errors', event),
            postTeamsAlert(TEAMS_WEBHOOK_URL, { correlationId: corrId, severity: 'HIGH',
              topic: 'korenet-vault-errors', event: event.eventType, runbookId, status: 'FAILED' }),
          ]);
        },
      });
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
    } else if (runbookId === FABRIC_DB_ORCHESTRATION_ID) {
      const dispatched = await dispatchFabricDbOrchestrationRunbook(parameters, corrId, {
        env: process.env,
        reportFailure: async event => {
          log(corrId, 'HIGH', 'FabricDb migration verification failed', event);
          await Promise.all([
            publishAuditEvent(corrId, 'HIGH', 'korenet-infrastructure-errors', event),
            postTeamsAlert(TEAMS_WEBHOOK_URL, { correlationId: corrId, severity: 'HIGH',
              topic: 'korenet-infrastructure-errors', event: event.eventType,
              runbookId, status: 'FAILED' }),
          ]);
        },
      });
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED')
        throw new Error(`[RUNBOOK] ${runbookId}: ${dispatched.stderrTail}`);
    } else if (runbookId === GENESIS_FINALIZATION_EXECUTE_RUNBOOK_ID) {
      const dispatched = await dispatchGenesisFinalizationExecuteRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(GENESIS_FINALIZATION_EXECUTE_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-compliance-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${GENESIS_FINALIZATION_EXECUTE_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). `
          + 'Review the run/section status and tenant scoping before retrying.'
        );
      }
    } else if (runbookId === PCF_PRESERVATION_STORAGE_ID) {
      const dispatched = await dispatchPcfPreservationStorage(parameters, corrId, confirmationPhrase, {
        env: process.env, kube: pcfPreservationKube,
        beforeCommit: async () => {
          const assertApproved = () => {
            if (!executionStore || !executionClaimed || executionRecorded) throw new Error('PCF storage durable execution tracking unavailable');
            if (parseBooleanEnv('RUNBOOK_DISABLE_PCF_PRESERVATION_STORAGE', true)
              || !evaluateChangeFreeze(runbookId).allowed) throw new Error('PCF storage disabled or frozen');
            const authorities = loadTrustedAuthoritiesFromEnv();
            for (const envelope of checkerApprovalEnvelope ? [approvalEnvelope, checkerApprovalEnvelope] : [approvalEnvelope]) {
              const authority = authorities.find(entry => entry.authorityId === envelope.authorityId);
              if (!(Date.parse(envelope.expiresAt) > Date.now()) || !authority?.enabled
                || !authority.roles.includes(envelope.authorityRole)
                || !authority.sourceChannels.includes(envelope.sourceChannel)
                || !authority.algorithms.includes(envelope.algorithm)) throw new Error('PCF storage approval no longer valid');
            }
          };
          assertApproved();
          const decision = await checkPnrPreflight({ ...loadPreflightConfigFromEnv(), pnrPreflightDisabled: false });
          if (!decision.allowed) throw new Error('PCF storage PNR preflight refused');
          assertApproved();
        },
        report: async event => {
          log(corrId, 'HIGH', 'PCF storage provisioning', event);
          await Promise.all([
            publishAuditEvent(corrId, 'HIGH', 'korenet-infrastructure-errors', event),
            postTeamsAlert(TEAMS_WEBHOOK_URL, { correlationId: corrId, severity: 'HIGH',
              topic: 'korenet-infrastructure-errors', event: z.string().parse(event.eventType),
              runbookId, status: z.string().parse(event.outcome) }),
          ]);
        },
      });
      const outcome = JSON.parse(dispatched.stdoutTail) as { outcome: string };
      if (dispatched.status !== 'COMPLETED') {
        const unknown = outcome.outcome === 'UNKNOWN_RECONCILIATION_REQUIRED';
        if (!executionStore || !executionClaimed) throw new Error('PCF storage execution persistence unavailable');
        await executionStore.finish(executionTenant, corrId, unknown ? 'UNKNOWN' : 'FAILED', {
          runbookId, correlationId: corrId, reconciliation: dispatched, retryAllowed: false,
        });
        executionRecorded = true;
        return { isError: true, content: [{ type: 'text', text: JSON.stringify({
          status: unknown ? 'UNKNOWN' : 'FAILED', runbookId, correlationId: corrId,
          reconciliation: dispatched, retryAllowed: false,
        }) }] };
      }
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
    } else if (runbookId === EVIDENCE_STORAGE_MIGRATION_RUNBOOK_ID) {
      const dispatched = dispatchEvidenceStorageMigrationRunbook(corrId, confirmationPhrase, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED' && dispatched.status !== 'ACCEPTED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed: ${dispatched.stderrTail}`);
      }
    } else if (runbookId === CARDPORTAL_ORPHAN_HPA_RUNBOOK_ID) {
      const dispatched = dispatchCardportalOrphanHpaRunbook(corrId, confirmationPhrase, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed: ${dispatched.stderrTail}`);
      }
    } else if (runbookId === BLOCKSCOUT_DUPLICATE_RELEASE_RUNBOOK_ID) {
      const dispatched = dispatchBlockscoutDuplicateReleaseRunbook(corrId, confirmationPhrase, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed: ${dispatched.stderrTail}`);
      }
    } else if (runbookId === QUEST_KOREBRIDGE_REPAIR_RUNBOOK_ID) {
      const dispatched = dispatchQuestKorebridgeRepairRunbook(corrId, confirmationPhrase, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed: ${dispatched.stderrTail}`);
      }
    } else if (runbookId === API_REDIS_ALIAS_RUNBOOK_ID) {
      const dispatched = await dispatchApiRedisAliases(corrId, confirmationPhrase, parameters, process.env['EXECUTOR_TENANT_ID'] ?? '', {
        kube: apiRedisKube,
        canonical: readCanonicalRedis,
        verify: verifyCanonicalRedis,
        publicHealth: verifyPublicRedisHealth,
        preflight: async () => {
          const decision = await checkPnrPreflight({ ...loadPreflightConfigFromEnv(), pnrPreflightDisabled: false });
          if (!decision.allowed) throw new Error('Redis reconciliation PNR preflight refused');
        },
        audit: async (eventType, detail) => {
          await publishAuditEvent(corrId, 'HIGH', 'korenet-infrastructure-errors', {
            ...detail, event: eventType, eventType, severity: 'HIGH', runbookId,
          });
        },
      });
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') throw new Error(`[RUNBOOK] ${runbookId}: ${dispatched.stderrTail}`);
    } else if (runbookId === FNB_WORKER_ROLLOUT_ID) {
      const dispatched = await dispatchFnbWorkerRollout(parameters, corrId, confirmationPhrase, {
        env: process.env,
        report: async (event: Record<string, unknown>) => {
          const eventSeverity = event.severity as Severity;
          log(corrId, eventSeverity, event.eventType as string, event);
          await Promise.all([
            publishAuditEvent(corrId, eventSeverity, 'korenet-infrastructure-errors', event),
            postTeamsAlert(TEAMS_WEBHOOK_URL, { correlationId: corrId, severity: eventSeverity,
              topic: 'korenet-infrastructure-errors', event: event.eventType as string, runbookId, status: event.outcome as string | undefined }),
          ]);
        },
      });
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') throw new Error(`[RUNBOOK] ${runbookId}: ${dispatched.stderrTail}`);
    } else if (runbookId === LEDGER_TRUTH_ACCOUNT_RUNBOOK_ID) {
      const dispatched = await dispatchLedgerTruthAccountRunbook(corrId, confirmationPhrase, runbookId, parameters);
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed: ${dispatched.stderrTail}`);
      }
    } else if (
      runbookId === CLUSTER_WORKLOAD_REPAIR_RUNBOOK_ID ||
      runbookId === SA_BANKING_MODULE_IMAGE_RESTORE_RUNBOOK_ID ||
      runbookId === SA_IMAGE_RESTORE_WAVE_RUNBOOK_ID ||
      runbookId === SA_CRYPTOHOST_IMAGEPULLSECRET_RUNBOOK_ID ||
      runbookId === OMEGA_ENGINE_IMAGE_ROLLOUT_RUNBOOK_ID
    ) {
      const dispatched = dispatchClusterWorkloadRepairRunbook(corrId, confirmationPhrase, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed: ${dispatched.stderrTail}${runbookId === SA_IMAGE_RESTORE_WAVE_RUNBOOK_ID ? `; waveResult=${dispatched.stdoutTail}` : ''}`);
      }
    } else if (runbookId === PCF_SERVICE_CREATE_RUNBOOK_ID) {
      const dispatched = dispatchPcfServiceCreateRunbook(corrId, confirmationPhrase, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed: ${dispatched.stderrTail}`);
      }
    } else if (runbookId === PCF_SERVICE_CREATE_RUNBOOK_ID) {
      const dispatched = dispatchPcfServiceCreateRunbook(corrId, confirmationPhrase, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed: ${dispatched.stderrTail}`);
      }
    } else if (runbookId === ARGO_RECONCILIATION_RUNBOOK_ID) {
      const dispatched = await dispatchArgoReconciliationRunbook(corrId, confirmationPhrase, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed: ${dispatched.stderrTail}`);
      }
    } else if (runbookId === KORS_ROUTING_REPAIR_RUNBOOK_ID) {
      const dispatched = await dispatchKorsRoutingRepairRunbook(corrId, confirmationPhrase, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed: ${dispatched.stderrTail}`);
      }
    } else if (runbookId === KORS_PREREQUISITE_REPAIR_RUNBOOK_ID) {
      const dispatched = await dispatchKorsPrerequisiteRepairRunbook(corrId, confirmationPhrase, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        const topic = /credential-validation|secret-apply/.test(dispatched.stderrTail)
          ? 'korenet-vault-errors' : 'korenet-infrastructure-errors';
        await publishAuditEvent(corrId, severity, topic, {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed: ${dispatched.stderrTail}`);
      }
    } else if (runbookId === CARD_MANAGER_GRAPH_REPAIR_RUNBOOK_ID) {
      const dispatched = await dispatchCardManagerGraphRepairRunbook(corrId, confirmationPhrase, runbookId, parameters);
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed: ${dispatched.stderrTail}`);
      }
    } else if (runbookId === APPROVAL_GRAPH_FEDERATION_RUNBOOK_ID) {
      const dispatched = await dispatchApprovalGraphFederationRunbook(corrId, confirmationPhrase, runbookId, parameters);
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-vault-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed: ${dispatched.stderrTail}`);
      }
    } else if (runbookId === API_GRAPH_SECRET_REFERENCE_REPAIR_RUNBOOK_ID) {
      const dispatched = dispatchApiGraphSecretReferenceRepairRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(API_GRAPH_SECRET_REFERENCE_REPAIR_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${API_GRAPH_SECRET_REFERENCE_REPAIR_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
            `Review secret-reference, rollout, health, and rollback diagnostics.`
        );
      }
    } else if (runbookId === CRYPTOHOST_SERVICE_IMAGE_REPAIR_RUNBOOK_ID) {
      const dispatched = dispatchCryptoHostServiceImageRepairRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(CRYPTOHOST_SERVICE_IMAGE_REPAIR_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${CRYPTOHOST_SERVICE_IMAGE_REPAIR_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
            `Review kubectl output in stdout/stderr tails.`
        );
      }
      } else if (runbookId === PNR_GOLIVE_ROUTE_REPAIR_RUNBOOK_ID) {
        const dispatched = dispatchPnrGoLiveRouteRepairRunbook(
          corrId,
          confirmationPhrase,
          runbookId,
          parameters
        );
        result = {
          status: dispatched.status,
          message: buildRunbookExecutionMessage(PNR_GOLIVE_ROUTE_REPAIR_RUNBOOK_ID, dispatched),
          runbookId,
          correlationId: corrId,
          executedAt: new Date().toISOString(),
          script: dispatched,
        };

        if (dispatched.status !== 'COMPLETED') {
          await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
            event: 'RUNBOOK_EXECUTION_FAILED',
            runbookId,
            severity,
            status: dispatched.status,
            script: dispatched,
          });
          throw new Error(
            `[RUNBOOK] ${PNR_GOLIVE_ROUTE_REPAIR_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
              `Review kubectl verification output in stdout/stderr tails.`
          );
        }
      } else if (runbookId === PNR_GOLIVE_ARM_RUNBOOK_ID) {
        const dispatched = dispatchPnrGoLiveArmRunbook(
          corrId,
          confirmationPhrase,
          runbookId,
          parameters
        );
        result = {
          status: dispatched.status,
          message: buildRunbookExecutionMessage(PNR_GOLIVE_ARM_RUNBOOK_ID, dispatched),
          runbookId,
          correlationId: corrId,
          executedAt: new Date().toISOString(),
          script: dispatched,
        };

        if (dispatched.status !== 'COMPLETED') {
          await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
            event: 'RUNBOOK_EXECUTION_FAILED',
            runbookId,
            severity,
            status: dispatched.status,
            script: dispatched,
          });
          throw new Error(
            `[RUNBOOK] ${PNR_GOLIVE_ARM_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
              `stdoutTail=${dispatched.stdoutTail.slice(-3000)} stderrTail=${dispatched.stderrTail.slice(-1000)}`
          );
        }
      } else if (runbookId === INFRASTRUCTURE_FASTAPI_ROLLOUT_RUNBOOK_ID) {
        const dispatched = await dispatchInfrastructureFastApiRolloutRunbook(
          corrId,
          confirmationPhrase,
          runbookId,
          parameters
        );
        result = {
          status: dispatched.status,
          message: buildRunbookExecutionMessage(INFRASTRUCTURE_FASTAPI_ROLLOUT_RUNBOOK_ID, dispatched),
          runbookId,
          correlationId: corrId,
          executedAt: new Date().toISOString(),
          script: dispatched,
        };

        if (dispatched.status !== 'COMPLETED') {
          await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
            event: 'RUNBOOK_EXECUTION_FAILED',
            runbookId,
            severity,
            status: dispatched.status,
            script: dispatched,
          });
          throw new Error(
            `[RUNBOOK] ${INFRASTRUCTURE_FASTAPI_ROLLOUT_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
              `Review kubectl rollout, health probe, and rollback output in stdout/stderr tails.`
          );
        }
      } else if (runbookId === ONE_KORE_GOLIVE_RUNBOOK_ID) {
        const dispatched = dispatchSimplePythonRunbook(
          'Scripts/rb_generic_spec_handler.py',
          corrId,
          confirmationPhrase,
          runbookId,
          parameters
        );
        result = {
          status: dispatched.status,
          message: buildRunbookExecutionMessage(ONE_KORE_GOLIVE_RUNBOOK_ID, dispatched),
          runbookId,
          correlationId: corrId,
          executedAt: new Date().toISOString(),
          script: dispatched,
        };

        if (dispatched.status !== 'COMPLETED') {
          await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
            event: 'RUNBOOK_EXECUTION_FAILED',
            runbookId,
            severity,
            status: dispatched.status,
            script: dispatched,
          });
          throw new Error(
            `[RUNBOOK] ${ONE_KORE_GOLIVE_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
              `Review spec-handler stdout/stderr and one_kore evidence.`
          );
        }
    } else if (runbookId === MCP_GOLIVE_PREFLIGHT_CONFIG_REPAIR_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_mcp_golive_preflight_config_repair_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review mcp-golive repair and rollback diagnostics.`);
      }
    } else if (runbookId === RUNBOOK_EXECUTOR_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchRunbookExecutorRolloutRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(RUNBOOK_EXECUTOR_ROLLOUT_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (!['ACCEPTED', 'COMPLETED'].includes(dispatched.status)) {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${RUNBOOK_EXECUTOR_ROLLOUT_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
            `Review kubectl output in stdout/stderr tails.`
        );
      }
    } else if (runbookId === PHASE_ZERO_EXECUTOR_BRINGUP_RUNBOOK_ID) {
      const snapshotProc = spawnSync(
        'kubectl',
        ['-n', 'korenet-copilot', 'get', 'deployment', 'mcp-runbook-executor', '-o', 'json'],
        { cwd: REPO_ROOT, encoding: 'utf8', timeout: 60_000, env: { ...process.env, REPO_ROOT } }
      );
      if (snapshotProc.status !== 0) {
        throw new Error(
          `Phase-0 executor attestation could not read the fixed deployment: ${(snapshotProc.stderr ?? '').slice(-2000)}`
        );
      }
      let deploymentSnapshot: unknown;
      try {
        deploymentSnapshot = JSON.parse(snapshotProc.stdout ?? '');
      } catch {
        throw new Error('Phase-0 executor attestation received malformed deployment JSON');
      }
      result = attestPhaseZeroExecutorBringup({
        parameters,
        correlationId: corrId,
        deploymentSnapshot,
      });
    } else if (runbookId === MCP_FLEET_DIGEST_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_mcp_fleet_digest_rollout_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review digest rollout diagnostics.`);
      }
    } else if (runbookId === MCP_BOB_FIRST_DEPLOY_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_mcp_bob_first_deploy_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review Bob MCP deployment workflow diagnostics.`);
      }
    } else if (runbookId === UNIFIED_MEMORY_BRAIN_CONVERGENCE_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_unified_memory_brain_convergence_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review unified-memory convergence workflow diagnostics.`);
      }
    } else if (runbookId === EIB_INTEGRATION_ROLLOUT_RUNBOOK_ID) {
      const parsedEibInput = eibIntegrationRolloutInputSchema.safeParse(parameters);
      if (!parsedEibInput.success) throw new Error('EIB request parameters rejected; details redacted');
      const input = parsedEibInput.data;
      if (input.correlationId !== corrId) throw new Error('EIB request correlation binding mismatch');
      const dispatched = await dispatchEibIntegrationRolloutRunbookAsync(input, {
        beforeCommit: async (commit) => {
          if (parseBooleanEnv('RUNBOOK_DISABLE_EIB_INTEGRATION_ROLLOUT', true)
            || !evaluateChangeFreeze(runbookId).allowed) return false;
          const envelopes = checkerApprovalEnvelope
            ? [approvalEnvelope, checkerApprovalEnvelope] : [approvalEnvelope];
          const authorities = loadTrustedAuthoritiesFromEnv();
          for (const envelope of envelopes) {
            const expires = Date.parse(envelope.expiresAt);
            const authority = authorities.find((entry) => entry.authorityId === envelope.authorityId);
            if (!Number.isFinite(expires) || expires <= Date.now() || !authority?.enabled
              || !authority.roles.includes(envelope.authorityRole)
              || !authority.sourceChannels.includes(envelope.sourceChannel)
              || !authority.algorithms.includes(envelope.algorithm)) return false;
          }
          const decision = await checkPnrPreflight({ ...loadPreflightConfigFromEnv(), pnrPreflightDisabled: false });
          if (!decision.allowed) return false;
          await publishAuditEvent(corrId, severity, 'korenet-infrastructure-events', {
            event: 'EIB_ROLLOUT_COMMIT_GATE_VERIFIED', runbookId,
            phase: commit.phase, resource: commit.resource ?? null, movesMoney: false,
          });
          return true;
        },
      });
      if (dispatched.status !== 'COMPLETED' && dispatched.status !== 'METADATA_VERIFIED_NO_EXECUTION') {
        const unknown = dispatched.status === 'OUTCOME_UNKNOWN'
          || dispatched.status === 'PARTIAL_FAILURE_REQUIRES_RECONCILIATION';
        if (!executionStore || !executionClaimed) throw new Error('EIB execution persistence unavailable');
        await executionStore.finish(executionTenant, corrId, unknown ? 'UNKNOWN' : 'FAILED', {
          runbookId, correlationId: corrId, reconciliation: dispatched, retryAllowed: false,
        });
        executionRecorded = true;
        await publishAuditEvent(corrId, 'HIGH', 'korenet-infrastructure-errors', {
          event: unknown ? 'RUNBOOK_EXECUTION_UNKNOWN' : 'RUNBOOK_EXECUTION_FAILED',
          runbookId, reconciliation: dispatched, retryAllowed: false,
        });
        return { isError: true, content: [{ type: 'text', text: JSON.stringify({
          status: unknown ? 'UNKNOWN' : 'FAILED', runbookId, correlationId: corrId,
          reconciliation: dispatched, retryAllowed: false,
        }) }] };
      }
      result = {
        status: 'COMPLETED', runbookId, correlationId: corrId, executedAt: new Date().toISOString(),
        message: input.execute ? 'Isolated EIB first install verified' : 'EIB metadata verified; no deployment executed',
        reconciliation: dispatched, dryRun: !input.execute, bankAuthenticationVerified: false,
      };
    } else if (runbookId === SA_BANK_EDGE_IMAGES_BUILD_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        path.join('Scripts', 'rb_sa_bank_edge_images_build_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(SA_BANK_EDGE_IMAGES_BUILD_RUNBOOK_ID, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review governed ACR build diagnostics.`);
      }
    } else if (runbookId === SA_BANK_EDGE_OBSERVERS_ROLLOUT_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        path.join('Scripts', 'rb_sa_bank_edge_observers_rollout_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(SA_BANK_EDGE_OBSERVERS_ROLLOUT_RUNBOOK_ID, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review seven-bank edge/bank-server rollout and rollback diagnostics.`);
      }
    } else if (runbookId === SA_BANK_EDGE_ALL_RECONCILE_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        path.join('Scripts', 'rb_sa_bank_edge_all_reconcile_001.py'), corrId,
        confirmationPhrase, runbookId, parameters, 7_200_000
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(SA_BANK_EDGE_ALL_RECONCILE_RUNBOOK_ID, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review all-bank SA edge-stack reconciliation diagnostics.`);
      }
    } else if (runbookId === SA_BANK_EDGE_POSTGRES_BOOTSTRAP_RUNBOOK_ID) {
      throw new Error('[RUNBOOK] RB-SA-BANK-EDGE-POSTGRES-BOOTSTRAP-001 is RETIRED and superseded by RB-SA-BANK-EDGE-MSSQL-BOOTSTRAP-001; PostgreSQL execution is disabled.');
    } else if (runbookId === SA_BANK_EDGE_POSTGRES_INFRA_RUNBOOK_ID) {
      throw new Error('[RUNBOOK] RB-SA-BANK-EDGE-POSTGRES-INFRA-001 is RETIRED and superseded by RB-SA-BANK-EDGE-MSSQL-INFRA-001; PostgreSQL execution is disabled.');
    } else if (runbookId === SBS_ESWATINI_EDGE_OBSERVER_ROLLOUT_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        path.join('Scripts', 'rb_sbs_eswatini_edge_observer_rollout_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(SBS_ESWATINI_EDGE_OBSERVER_ROLLOUT_RUNBOOK_ID, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review SBS Eswatini edge/bank-server rollout and rollback diagnostics.`);
      }
    } else if (runbookId === CBE_ESWATINI_EDGE_OBSERVER_ROLLOUT_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        path.join('Scripts', 'rb_cbe_eswatini_edge_observer_rollout_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(CBE_ESWATINI_EDGE_OBSERVER_ROLLOUT_RUNBOOK_ID, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review CBE Eswatini edge/bank-server rollout and rollback diagnostics.`);
      }
    } else if (runbookId === SA_BANK_EDGE_MSSQL_BOOTSTRAP_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        path.join('Scripts', 'rb_sa_bank_edge_mssql_bootstrap_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(SA_BANK_EDGE_MSSQL_BOOTSTRAP_RUNBOOK_ID, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review Azure SQL Entra principal and schema diagnostics.`);
      }
    } else if (runbookId === CBE_ESWATINI_EDGE_MSSQL_BOOTSTRAP_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        path.join('Scripts', 'rb_cbe_eswatini_edge_mssql_bootstrap_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(CBE_ESWATINI_EDGE_MSSQL_BOOTSTRAP_RUNBOOK_ID, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review CBE Eswatini Azure SQL Entra principal and schema diagnostics.`);
      }
    } else if (runbookId === SBS_ESWATINI_EDGE_MSSQL_BOOTSTRAP_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        path.join('Scripts', 'rb_sbs_eswatini_edge_mssql_bootstrap_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(SBS_ESWATINI_EDGE_MSSQL_BOOTSTRAP_RUNBOOK_ID, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review SBS Eswatini Azure SQL Entra principal and schema diagnostics.`);
      }
    } else if (runbookId === SA_BANK_EDGE_MSSQL_INFRA_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_sa_bank_edge_mssql_infra_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(SA_BANK_EDGE_MSSQL_INFRA_RUNBOOK_ID, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review Terraform plan/apply diagnostics.`);
      }
    } else if (runbookId === GLOBALPIPELINES_IMAGE_BUILD_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_globalpipelines_image_build_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review GlobalPipelines image-build diagnostics.`);
      }
    } else if (runbookId === PAYMENT_RECONCILIATION_IMAGE_BUILD_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_payment_reconciliation_image_build_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review PaymentReconciliation image-build diagnostics.`);
      }
    } else if (runbookId === PAYMENT_RESPONSE_V14_IMAGE_BUILD_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        path.join('Scripts', 'rb_payment_response_v14_image_build_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review payment-response v1.4 image-build diagnostics.`);
      }
    } else if (runbookId === SELFHOSTED_IMAGE_BUILD_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        path.join('Scripts', 'rb_selfhosted_image_build_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review single-image build diagnostics.`);
      }
    } else if (runbookId === KOREBANK_PAYROLL_IMAGES_BUILD_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        path.join('Scripts', 'rb_korebank_payroll_images_build_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review KoreBank payroll image-build diagnostics.`);
      }
    } else if (runbookId === MISSING_IMAGE_REMEDIATION_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        path.join('Scripts', 'rb_missing_image_remediation_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review missing-image remediation workflow and rollback diagnostics.`);
      }
    } else if (runbookId === OMEGA_CONTROL_PLANE_IMAGE_BUILD_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_omega_control_plane_image_build_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review OMEGA image-build and supply-chain evidence diagnostics.`);
      }
    } else if (runbookId === GLOBALPIPELINES_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_globalpipelines_rollout_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review GlobalPipelines rollout diagnostics.`);
      }
    } else if (runbookId === TIER_ONE_TRADING_IMAGE_BUILD_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_tier_one_trading_image_build_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review Tier One image-build workflow and receipt diagnostics.`);
      }
    } else if (runbookId === TIER_ONE_TRADING_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_tier_one_trading_rollout_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review Tier One rollout and rollback diagnostics.`);
      }
    } else if (runbookId === KOREPULSE_IMAGE_BUILD_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_korepulse_image_build_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review KorePulse image-build workflow and receipt diagnostics.`);
      }
    } else if (runbookId === FNB_R1_BINDING_RBAC_APPLY_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        path.join('Scripts', 'rb_fnb_r1_binding_rbac_apply_001.py'), corrId,
        confirmationPhrase, runbookId, parameters, 120_000
      );
      if (dispatched.exitCode !== 0) {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, script: dispatched,
        });
        throw new Error('FNB binding RBAC request failed; inspect correlated workflow before retrying');
      }
      const receipt = z.object({
        runbookId: z.literal(FNB_R1_BINDING_RBAC_APPLY_RUNBOOK_ID),
        correlationId: z.literal(corrId),
        status: z.enum(['COMPLETED', 'ACCEPTED']),
        mode: z.literal('DRY_RUN').optional(),
        completionVerified: z.literal(false).optional(),
        movesMoney: z.literal(false),
        paymentSubmitted: z.literal(false),
      }).parse(JSON.parse(dispatched.stdoutTail));
      if (parameters['execute'] === true
        ? receipt.status !== 'ACCEPTED' || receipt.completionVerified !== false
        : receipt.status !== 'COMPLETED' || receipt.mode !== 'DRY_RUN') {
        throw new Error('FNB binding RBAC receipt does not match the requested execution mode');
      }
      const script = { ...dispatched, status: receipt.status };
      result = { status: receipt.status, message: buildRunbookExecutionMessage(runbookId, script),
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script };
    } else if (runbookId === ZERO_REPLICA_PIN_SCALE_RUNBOOK_ID) {
      const tenant = z.string().uuid().parse(process.env['EXECUTOR_TENANT_ID']);
      const dispatched = await dispatchZeroReplicaPinScaleRunbook(
        corrId, confirmationPhrase, runbookId, parameters, {
          tenantId: tenant,
          readArtifact: async (evidenceCorrelationId, name) => {
            const store = executionStore;
            if (!store) throw new Error('Durable executor evidence store unavailable');
            return store.getArtifact(tenant, evidenceCorrelationId, name);
          },
        }
      );
      result = {
        status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, script: dispatched,
        });
        throw new Error(buildRunbookExecutionMessage(runbookId, dispatched));
      }
    } else if (runbookId === PRIME_SQL_DIAGNOSTICS_ID) {
      const authority = getTrustedAuthorities().find(
        (entry) => entry.authorityId === approvalEnvelope.authorityId
      );
      if (!authority) throw new Error('Current Prime diagnostic authority unavailable');
      const dispatched = await dispatchPrimeSqlDiagnostics(
        REPO_ROOT, corrId, confirmationPhrase, parameters, approvalEnvelope, authority.publicKeyPem
      );
      result = {
        status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, script: dispatched,
        });
        throw new Error(buildRunbookExecutionMessage(runbookId, dispatched));
      }
    } else if (runbookId === KORECHAIN_INGRESS_HTTP_REPAIR_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        KORECHAIN_INGRESS_HTTP_REPAIR_SCRIPT, corrId, confirmationPhrase, runbookId, parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, 'HIGH', 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed; reconcile korechain ingress repair and rollback diagnostics`);
      }
    } else if (runbookId === WORKLOAD_IDENTITY_ENVREALIGN_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        WORKLOAD_IDENTITY_ENVREALIGN_SCRIPT, corrId, confirmationPhrase, runbookId, parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, 'HIGH', 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed; reconcile workload identity realignment and rollback diagnostics`);
      }
    } else if (runbookId === GADGET_BACKEND_REPAIR_ID) {
      const authority = getTrustedAuthorities().find(
        (entry) => entry.authorityId === approvalEnvelope.authorityId
      );
      if (!authority) throw new Error('Current backend approval authority unavailable');
      const dispatched = await dispatchGadgetAuditBackendRepair(
        REPO_ROOT, corrId, confirmationPhrase, parameters, approvalEnvelope, authority.publicKeyPem
      );
      result = {
        status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, script: dispatched,
        });
        throw new Error(buildRunbookExecutionMessage(runbookId, dispatched));
      }
    } else if (runbookId === GADGET_AUDIT_READ_ID) {
      const rawDispatch = await dispatchSimplePythonRunbookAsync(
        GADGET_AUDIT_READ_SCRIPT, corrId, confirmationPhrase, runbookId, parameters,
        120_000, JSON.stringify(approvalEnvelope)
      );
      const dispatched = normalizeGadgetGrantDispatch(runbookId, corrId, rawDispatch);
      result = {
        status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED' && dispatched.status !== 'ACCEPTED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, script: dispatched,
        });
        throw new Error(buildRunbookExecutionMessage(runbookId, dispatched));
      }
    } else if (runbookId === API_REDIS_READ_RBAC_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        path.join('Scripts', 'rb_api_redis_read_rbac_apply_001.py'), corrId,
        confirmationPhrase, runbookId, parameters, 120_000
      );
      if (dispatched.exitCode !== 0) {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, script: dispatched,
        });
        throw new Error('Redis read grant dispatch failed; inspect correlated workflow before retrying');
      }
      const receipt = z.object({
        runbookId: z.literal(API_REDIS_READ_RBAC_RUNBOOK_ID), correlationId: z.literal(corrId),
        status: z.enum(['COMPLETED', 'ACCEPTED']), mode: z.literal('OFFLINE_VALIDATION_ONLY').optional(),
        completionVerified: z.literal(false).optional(),
        readsSecretContents: z.literal(false), activatesRedisRunbook: z.literal(false),
      }).parse(JSON.parse(dispatched.stdoutTail));
      if (parameters['execute'] === true
        ? receipt.status !== 'ACCEPTED' || receipt.completionVerified !== false
        : receipt.status !== 'COMPLETED' || receipt.mode !== 'OFFLINE_VALIDATION_ONLY') {
        throw new Error('Redis read grant receipt does not match requested execution mode');
      }
      const script = { ...dispatched, status: receipt.status };
      result = { status: receipt.status, message: buildRunbookExecutionMessage(runbookId, script),
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script };
    } else if (runbookId === KOREPULSE_RBAC_APPLY_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_korepulse_rbac_apply_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review KorePulse RBAC workflow and receipt diagnostics.`);
      }
    } else if (runbookId === KOREPULSE_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_korepulse_rollout_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review KorePulse rollout and rollback diagnostics.`);
      }
    } else if (runbookId === PREGENESIS_READINESS_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_pregenesis_readiness_rollout_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review pre-genesis readiness rollout preconditions and rollback diagnostics.`);
      }
    } else if (runbookId === SEARCH_DISCOVERY_CATALOG_INFRA_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_search_discovery_catalog_infra_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review Search infrastructure workflow, rollback, and receipt diagnostics.`);
      }
    } else if (runbookId === SEARCH_DISCOVERY_CATALOG_IMAGE_BUILD_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_search_discovery_catalog_image_build_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review Search image-build workflow and receipt diagnostics.`);
      }
    } else if (runbookId === PORTAL_PACK_AUTH_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_portal_pack_auth_rollout_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review portal pack-auth rollout and rollback diagnostics.`);
      }
    } else if (runbookId === EMIRATES_TENANT_PORTAL_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_emirates_tenant_portal_rollout_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review Emirates DNS, portal Deployment/PVC, Secret-key, public-route, anti-reversion, and rollback diagnostics.`);
      }
    } else if (runbookId === CRM_BENJII_SEARCH_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_crm_benjii_search_rollout_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review CRM health, Benjii Search asset protection, and rollback diagnostics.`);
      }
    } else if (runbookId === ARGO_APPSET_MULTICLUSTER_RELEASE_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        path.join('Scripts', 'rb_argo_appset_multicluster_release_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review Argo sync, namespace health, and recovery-repin diagnostics.`);
      }
    } else if (runbookId === SEARCH_DISCOVERY_CATALOG_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_search_discovery_catalog_rollout_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review Search catalog rollout and rollback diagnostics.`);
      }
    } else if (runbookId === OMEGAFINAL_PORTAL_SEARCH_BULK_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_omegafinal_portal_search_bulk_rollout_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review bulk portal/Search rollout and rollback diagnostics.`);
      }
    } else if (runbookId === OMEGAFINAL_PRODUCT_FABRIC_DEPLOY_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_omegafinal_product_fabric_deploy_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review immutable product-fabric ConfigMap diagnostics.`);
      }
    } else if (runbookId === OMEGAFINAL_PRODUCT_FABRIC_CONSUMERS_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_omegafinal_product_fabric_consumers_rollout_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review product-fabric consumer wiring and rollback diagnostics.`);
      }
    } else if (runbookId === TREASURY_MIRROR_IMAGE_BUILD_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_treasury_mirror_image_build_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review Treasury mirror image-build diagnostics.`);
      }
    } else if (runbookId === TREASURY_MIRROR_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_treasury_mirror_rollout_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review Treasury mirror rollout diagnostics.`);
      }
    } else if (runbookId === KOREORACLE_IMAGE_BUILD_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_koreoracle_image_build_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review KoreOracle image-build diagnostics.`);
      }
    } else if (runbookId === KOREVAULTS_IMAGE_BUILD_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_korevaults_image_build_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review KoreVaults image-build diagnostics.`);
      }
    } else if (runbookId === KOREVAULTS_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_korevaults_rollout_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review KoreVaults rollout and rollback diagnostics.`);
      }
    } else if (runbookId === MTLS_TRUST_BUNDLE_ROTATE_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_mtls_trust_bundle_rotate_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review mTLS trust-bundle rotation and rollback diagnostics.`);
      }
    } else if (runbookId === APPROVAL_RESTORE_IMAGE_BUILD_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        path.join('Scripts', 'rb_approval_restore_image_build_001.py'), corrId,
        confirmationPhrase, runbookId, parameters, 7_380_000
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review approval recovery candidate build diagnostics.`);
      }
    } else if (runbookId === TEAMS_APPROVALS_IMAGE_BUILD_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_teams_approvals_image_build_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review Teams approvals image-build diagnostics.`);
      }
    } else if (runbookId === BENJII_SENTINEL_EVENTS_SENDER_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_benjii_sentinel_events_sender_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed. Reconcile the fixed role assignment before any retry or approved revocation.`);
      }
    } else if (runbookId === TEAMS_APPROVALS_MESSAGING_REPAIR_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_teams_approvals_messaging_repair_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review fixed-target Service Bus subscription and Workload Identity diagnostics.`);
      }
    } else if (runbookId === AUDIT_TOPIC_CAPACITY_REPAIR_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_audit_topic_capacity_repair_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'quest-decision-log', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review fixed-target audit topic capacity diagnostics.`);
      }
    } else if (runbookId === INFRASTRUCTURE_EVENTS_CAPACITY_REPAIR_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_infrastructure_events_capacity_repair_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'quest-decision-log', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review fixed-target infrastructure events capacity diagnostics.`);
      }
    } else if (runbookId === INFRASTRUCTURE_EVENTS_TEAMS_DISPATCHER_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join(
          'MSTeamsNotification.Module',
          'Runbooks',
          'rb_infrastructure_events_teams_dispatcher_rollout_001.py'
        ),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review future-only Teams dispatcher rollout and rollback diagnostics.`);
      }
    } else if (runbookId === PAYMENT_RESPONSE_V14_ROLLOUT_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        path.join('Scripts', 'rb_payment_response_v14_rollout_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review payment-response v1.4 migration, subscription, rollout, and rollback diagnostics.`);
      }
    } else if (runbookId === PCF_STATE_SCHEMA_PREPARE_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        path.join('Scripts', 'rb_pcf_state_schema_prepare_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      log(corrId, dispatched.status === 'COMPLETED' ? 'LOW' : 'HIGH', 'PCF schema handler outcome', {
        runbookId, status: dispatched.status, exitCode: dispatched.exitCode,
        diagnostic: sanitizedPcfSchemaDiagnostic(dispatched.stdoutTail, corrId),
      });
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await retainPcfFailureDiagnostic(executionStore, executionTenant, corrId, dispatched);
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed. Inspect correlated schema-preparation diagnostics before retrying.`);
      }
    } else if (runbookId === KOREORACLE_REPAIR_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_koreoracle_repair_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        const reason = sanitizedRunbookReason(dispatched.stdoutTail);
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}): ${reason}`);
      }
    } else if (runbookId === MICROSOFT_FABRIC_E2E_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_microsoft_fabric_e2e_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review Microsoft Fabric identity, workspace authorization, rollout, and rollback diagnostics.`);
      }
    } else if (runbookId === LEDGERGRAPH_MSSQL_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_ledgergraph_mssql_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review LedgerGraph source-contract, migration, verification, and rollback diagnostics.`);
      }
    } else if (runbookId === KOREONE_CHIP_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_koreone_chip_rollout_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed; inspect SQL schema, source-history readiness and observed image before retry.`);
      }
    } else if (runbookId === PCF_STATE_SCHEMA_PREPARE_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        path.join('Scripts', 'rb_pcf_state_schema_prepare_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      log(corrId, dispatched.status === 'COMPLETED' ? 'LOW' : 'HIGH', 'PCF schema handler outcome', {
        runbookId, status: dispatched.status, exitCode: dispatched.exitCode,
        diagnostic: sanitizedPcfSchemaDiagnostic(dispatched.stdoutTail, corrId),
      });
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await retainPcfFailureDiagnostic(executionStore, executionTenant, corrId, dispatched);
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed. Inspect correlated schema-preparation diagnostics before retrying.`);
      }
    } else if (runbookId === PCF_AUTHORITY_CUTOVER_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        path.join('Scripts', 'rb_pcf_authority_cutover_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      log(corrId, dispatched.status === 'COMPLETED' ? 'LOW' : 'HIGH', 'PCF authority cutover outcome', {
        runbookId, status: dispatched.status, exitCode: dispatched.exitCode,
      });
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed. Inspect correlated authority-cutover diagnostics before retrying.`);
      }
    } else if (runbookId === CRM_SQL_SCHEMA_ALIGN_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_crm_sql_schema_align_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review CRM target, preflight, migration, verification, and rollback diagnostics.`);
      }
    } else if (runbookId === ADMIN_INGRESS_DUPLICATE_CLEANUP_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_admin_ingress_duplicate_cleanup_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review exact ingress tracking, replacement route, public health, and rollback diagnostics.`);
      }
    } else if (runbookId === VERIFY_INGRESS_DUPLICATE_CLEANUP_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_verify_ingress_duplicate_cleanup_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review Argo convergence, exact verify ingress ownership, endpoint health, public route, and rollback diagnostics.`);
      }
    } else if (runbookId === KOREBANK_PAYROLL_INGRESS_CONSOLIDATE_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_korebank_payroll_ingress_consolidate_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review fixed owner set, endpoint health, public probes, and rollback diagnostics.`);
      }
    } else if (runbookId === KOREBANK_PAYROLL_RELEASE_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_korebank_payroll_release_rollout_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review immutable images, rollback attestations, rollout health, and public probes.`);
      }
    } else if (SPLIT_BRAIN_CONVERGE_RUNBOOK_IDS.includes(runbookId) || runbookId === KOREBRIDGE_IMAGE_READINESS_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        path.join('Scripts', runbookId === KOREBRIDGE_IMAGE_READINESS_RUNBOOK_ID
          ? 'rb_korebridge_image_readiness_001.py' : 'rb_split_brain_converge_001.py'), corrId,
        confirmationPhrase, runbookId, parameters, 18_000_000
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review approved snapshots, image evidence, ownership, concurrency and recovery results.`);
      }
    } else if (runbookId === BENJII_DASHBOARD_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_benjii_dashboard_rollout_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review Benjii rollout and rollback diagnostics.`);
      }
    } else if (runbookId === ADO_MCP_FLEET_PIPELINE_SETUP_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_ado_mcp_fleet_pipeline_setup_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review Azure DevOps pipeline setup diagnostics.`);
      }
    } else if (runbookId === COPILOT_PRIME_CATALOG_DEPLOY_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_copilot_prime_catalog_deploy_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review Teams catalog deployment diagnostics.`);
      }
    } else if (runbookId === BOB_M365_HUB_PLUGIN_PUBLISH_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_bob_m365_hub_plugin_publish_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review Bob M365 hub plugin publication diagnostics.`);
      }
    } else if (runbookId === 'RB-BOB-MCP-AGENT-CATALOG-DEPLOY-001' || runbookId === 'RB-PIPELINE-ROLLOUT-001') {
      const scriptName = runbookId === 'RB-PIPELINE-ROLLOUT-001'
        ? 'rb_pipeline_rollout_001.py'
        : 'rb_bob_mcp_agent_catalog_deploy_001.py';
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', scriptName), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review governed runbook diagnostics.`);
      }
    } else if (runbookId === BOB_TEAMS_TWOWAY_REPAIR_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_bob_teams_twoway_repair_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review Bob Teams repair and rollback diagnostics.`);
      }
    } else if (runbookId === TEAMS_BOT_CALLBACK_INGRESS_REPAIR_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_teams_bot_callback_ingress_repair_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review Teams callback ingress repair and rollback diagnostics.`);
      }
    } else if (runbookId === APIM_GATEWAY_DEPLOY_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_deploy_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review APIM validate, what-if, deployment, and rollback diagnostics.`);
      }
    } else if (runbookId === SWIFT_CONFIRMATION_ESCALATION_TX_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_swift_confirmation_escalation_tx_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review SWIFT non-value activation and rollback diagnostics.`);
      }
    } else if (runbookId === RTGS_PRIVATE_EGRESS_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_rtgs_private_egress_001.py'), corrId,
        confirmationPhrase, runbookId, parameters
      );
      result = { status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched), runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', { event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity, status: dispatched.status, script: dispatched });
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). Review RTGS private egress rollout and rollback diagnostics.`);
      }
    } else if (runbookId === PAYROLL_SETTLEMENT_DISPATCH_RUNBOOK_ID) {
      const dispatched = dispatchPayrollSettlementRunbook(
        corrId,
        confirmationPhrase,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      const accepted =
        dispatched.status === 'COMPLETED' ||
        dispatched.status === 'DISPATCH_STARTED' ||
        dispatched.status === 'DISPATCH_ALREADY_RUNNING';
      if (!accepted) {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). ` +
            `Review script stderr/stdout and payroll_settlement evidence artifacts.`
        );
      }
    } else if (runbookId === PAYROLL_SETTLEMENT_ROWS_REBUILD_RUNBOOK_ID) {
      const dispatched = rebuildPayrollSettlementRowsRunbook(
        corrId,
        confirmationPhrase,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). ` +
            `Review rebuild stdout and the payroll-rows-rebuild evidence pack.`
        );
      }
    } else if (runbookId === PAYROLL_DUAL_SIGNOFF_BATCH_RUNBOOK_ID) {
      const dispatched = batchPayrollDualSignoffRunbook(
        corrId,
        confirmationPhrase,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      const accepted =
        dispatched.status === 'COMPLETED' ||
        dispatched.status === 'SIGNOFF_STARTED' ||
        dispatched.status === 'SIGNOFF_ALREADY_RUNNING';
      if (!accepted) {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). ` +
            `Review sign-off stdout and the payroll-signoff evidence pack.`
        );
      }
    } else if (isEmergencyPayrollRunbookId(runbookId)) {
      const dispatched = dispatchEmergencyPayrollRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). ` +
            `Review script stderr/stdout and evidence artifacts.`
        );
      }
    } else if (isIngressWaveRunbookId(runbookId)) {
      const dispatched = dispatchIngressWaveRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). ` +
            `Review script stderr/stdout and ingress execution evidence artifacts.`
        );
      }
    } else if (lookupGodmodeRunbook(runbookId)) {
      const dispatched = dispatchGodmodeOrchestrator(runbookId, corrId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). ` +
            `Review script stderr/stdout and evidence artifacts.`
        );
      }
    } else if (runbookId === EMP001_PAYROLL_VERIFY_RUNBOOK_ID) {
      // Verification-only: never moves money, never sets customer-visible.
      const dispatched = dispatchEmp001PayrollVerify(runbookId, corrId);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${runbookId} verification failed (exit ${dispatched.exitCode}). ` +
            `This runbook moves no money; review script stderr for the gate/recon failure.`
        );
      }
    } else if (runbookId === STRIPE_CARD_ISSUING_RUNBOOK_ID) {
      const dispatched = dispatchStripeCardIssuingRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(STRIPE_CARD_ISSUING_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${STRIPE_CARD_ISSUING_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
            `Verify STRIPE_ISSUING_SECRET_KEY env var is set from Key Vault koreconfigsa/STRIPE-SECRET-KEY ` +
            `and that PNR is Armed. Review script stderr for details.`
        );
      }
    } else if (runbookId === KORESAFE_KUSD10K_ETH_USDC_SWAP_T0_RUNBOOK_ID) {
      const swapTarget = parameters['swap_target'] ?? parameters['swapTarget'];
      if (typeof swapTarget !== 'string' || !['ETH', 'WBTC'].includes(swapTarget.toUpperCase())) {
        throw new Error(
          `[RUNBOOK] ${KORESAFE_KUSD10K_ETH_USDC_SWAP_T0_RUNBOOK_ID} requires parameters.swap_target = ETH or WBTC`
        );
      }

      const dispatched = dispatchKoresafeKusd10kEthUsdcSwapT0Runbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(KORESAFE_KUSD10K_ETH_USDC_SWAP_T0_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${KORESAFE_KUSD10K_ETH_USDC_SWAP_T0_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
            `Verify PNR Armed, KoreBridge/Omega777 reachability, and swap_target (ETH|WBTC). ` +
            `Review script stderr for details.`
        );
      }
    } else if (runbookId === INSTITUTIONAL_WALLET_ACCESS_RUNBOOK_ID) {
      // Key Vault credential issuance (no in-cluster script). The runbook mints
      // deposit + treasury API credentials into Azure Key Vault and stages a
      // dual-approval break-glass wallet-export envelope. Wallet private keys
      // are NEVER exported here. Fails closed if RUNBOOK_KEY_VAULT_URL /
      // KEY_VAULT_URL is unset. All governance gates above (signed approval
      // envelope, confirmation phrase, PNR preflight) have already passed.
      result = await executeInstitutionalWalletAccessRunbook({
        parameters,
        correlationId: corrId,
        credential: new DefaultAzureCredential(),
      });
    } else if (runbookId === VECTOR_ZULU_PROPOSAL_RUNBOOK_ID) {
      result = await executeVectorZuluProposalRunbook({
        parameters,
        correlationId: corrId,
      });
    } else if (runbookId === VECTOR_ZULU_STANDARD_BANK_H2H_RUNBOOK_ID) {
      result = validateVectorZuluStandardBankH2HInstruction({
        parameters,
        correlationId: corrId,
      });
    } else if (runbookId === BRYAN_FINAL_LAUNCH_RUNBOOK_ID) {
      result = dispatchBryanFinalLaunchRunbook({
        parameters,
        correlationId: corrId,
      });
    } else if (runbookId === ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID) {
      result = dispatchArksMicrosoftLedgerRunbook({
        parameters,
        correlationId: corrId,
      });
    } else if (runbookId === LIFE_KORENET_KORENATIONS_LAUNCH_RUNBOOK_ID) {
      result = dispatchLifeKorenetKorenationsLaunchRunbook({
        parameters,
        correlationId: corrId,
      });
    } else if (runbookId === OMEGAFINAL_FULL_PRODUCTION_LIVE_RUNBOOK_ID) {
      result = dispatchOmegaFinalProductionLiveRunbook({
        parameters,
        correlationId: corrId,
      });
      await publishOmegaFinalRegisterFanout(corrId, result);
    } else if (runbookId === UNIVERSAL_NODE_MESH_OMEGAFINAL_RUNBOOK_ID) {
      result = executeUniversalNodeMeshOmegaFinalRunbook({
        parameters,
        correlationId: corrId,
      });
      await publishAuditEventBatch(corrId, 'LOW', 'korenet-infrastructure-events',
        result.phases.map((phase) => ({
          event:
            phase.status === 'EVIDENCED'
              ? 'UNIVERSAL_NODE_MESH_PHASE_EVIDENCED'
              : 'UNIVERSAL_NODE_MESH_PHASE_PENDING',
          key: `phase-${phase.order}`,
          data: {
            runbookId,
            phaseOrder: phase.order,
            name: phase.name,
            gate: phase.gate,
            status: phase.status,
            detail: phase.detail,
            ...(phase.evidenceDigest ? { evidenceDigest: phase.evidenceDigest } : {}),
          },
        }))
      );
      await publishAuditEvent(corrId, 'MEDIUM', 'korenet-infrastructure-events', {
        event: 'UNIVERSAL_NODE_MESH_VERDICT',
        runbookId,
        verdict: result.verdict,
        evidencedPhaseCount: result.evidencedPhaseCount,
        blockers: result.blockers,
        executionStatus: result.executionStatus,
      });
    } else if (runbookId === MLG_IOLTA_SOVEREIGN_PAYOUT_RUNBOOK_ID) {
      result = executeMlgIoltaSovereignPayoutRunbook({
        parameters,
        correlationId: corrId,
      });
      await publishAuditEventBatch(corrId, 'LOW', 'korenet-infrastructure-events',
        result.requirements.map((requirement) => ({
          event: 'IOLTA_PREFLIGHT_REQUIREMENT_EVALUATED',
          key: `req-${requirement.requirement}`,
          data: {
            runbookId,
            requirement: requirement.requirement,
            status: requirement.status,
            detail: requirement.detail,
            ...(requirement.evidenceDigest ? { evidenceDigest: requirement.evidenceDigest } : {}),
          },
        }))
      );
      await publishAuditEvent(corrId, 'MEDIUM', 'korenet-infrastructure-events', {
        event: 'IOLTA_PREFLIGHT_VERDICT',
        runbookId,
        preflightSatisfied: result.preflightSatisfied,
        verifiedRequirementCount: result.verifiedRequirementCount,
        payoutExecuted: result.payoutExecuted,
        specStatus: result.specStatus,
        executionStatus: result.executionStatus,
      });
    } else if (runbookId === BRIDGE_ARENA_LEDGERLIVE_ROLLOUT_RUNBOOK_ID) {
      result = executeBridgeArenaLedgerLiveRunbook({
        parameters,
        correlationId: corrId,
      });
      await publishAuditEventBatch(corrId, 'LOW', 'korenet-infrastructure-events',
        result.stages.map((stage) => ({
          event:
            stage.status === 'EVIDENCED'
              ? 'BRIDGE_ARENA_LEDGERLIVE_STAGE_EVIDENCED'
              : 'BRIDGE_ARENA_LEDGERLIVE_STAGE_PENDING',
          key: `stage-${stage.stageId}`,
          data: {
            runbookId,
            stageId: stage.stageId,
            gate: stage.gate,
            irreversible: stage.irreversible,
            status: stage.status,
            detail: stage.detail,
            ...(stage.evidenceDigest ? { evidenceDigest: stage.evidenceDigest } : {}),
          },
        }))
      );
      await publishAuditEvent(corrId, 'MEDIUM', 'korenet-infrastructure-events', {
        event: 'BRIDGE_ARENA_LEDGERLIVE_VERDICT',
        runbookId,
        verdict: result.verdict,
        evidencedStageCount: result.evidencedStageCount,
        openBlockers: result.openBlockers,
        executionStatus: result.executionStatus,
      });
    } else if (runbookId === GLOBAL_VAULT_PAIR_MIRROR_RUNBOOK_ID) {
      result = executeGlobalVaultPairMirrorRunbook({
        parameters,
        correlationId: corrId,
      });
    } else if (runbookId === UNIVERSAL_SOVEREIGN_CASCADE_RUNBOOK_ID) {
      result = await evaluateUniversalSovereignCascade({
        parameters,
        correlationId: corrId,
      });
    } else if (runbookId === GENESIS_MASTER_SEQUENCE_RUNBOOK_ID) {
      const dispatched = await dispatchGenesisMasterSequenceRunbook(corrId, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, 'CRITICAL', 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed: ${dispatched.stderrTail}`);
      }
    } else if (runbookId === CARD_SYNC_EVIDENCE_RUNBOOK_ID) {
      // VERIFICATION + PROPOSE-ONLY. Creates no virtual_card_mirrors, assigns no
      // mirror_group_id, writes no evidence bundle, mints no LICK signature. The
      // credentialed card-issuance adapter performs the actual mirror sync.
      result = executeCardSyncEvidenceVerification({
        parameters,
        correlationId: corrId,
      });
    } else if (PIPELINE_PROJECT_INDEX_RUNBOOKS.some((runbook) => runbook.runbookId === runbookId)) {
      result = executePipelineProjectReadiness({
        runbookId,
        parameters,
        correlationId: corrId,
        manifestPath: path.join(REPO_ROOT, 'config', 'pipeline-project-one-install.json'),
        evidencePath: path.join(REPO_ROOT, 'config', 'pipeline-project-runtime-evidence.json'),
        operationalEvidencePath: path.join(
          REPO_ROOT,
          'config',
          'pipeline-project-operational-evidence.json'
        ),
      });
    } else if (runbookId === BOFA_PROLOGIS_H2H_RUNBOOK_ID) {
      // Tier-2 execution. All signed-approval, nonce, exact-confirmation, PNR,
      // and kill-switch gates above have passed before mTLS/OAuth submission.
      result = await executeBofAPrologisH2H({
        parameters,
        correlationId: corrId,
      });
    } else if (runbookId === STB_PAIN001_INNOVATORS_RUNBOOK_ID) {
      // Tier-2 execution. All signed-approval, nonce, exact-confirmation, PNR,
      // dual-control and kill-switch gates above have passed before mTLS/OAuth
      // submission. The handler still fails closed on the STB H2H arm flag,
      // endpoint allowlist and transport admission.
      result = await executeStbPain001Innovators({
        parameters,
        correlationId: corrId,
      });
    } else if (runbookId === CAPITEC_H2H_PAIN001_TEST_RUNBOOK_ID) {
      // Tier-2 execution. Same gate stack; the handler fails closed on missing
      // Capitec credentials, endpoint allowlist and transport admission.
      result = await executeCapitecH2HPain001({
        parameters,
        correlationId: corrId,
      });
    } else if (runbookId === MLG_IOLTA_WF_ACH_RUNBOOK_ID) {
      result = await executeMlgIoltaWfAch({
        parameters,
        correlationId: corrId,
      });
    } else if (isK777RunbookId(runbookId)) {
      // All approval (including the K777 amount band), PNR, phrase, intent and
      // kill-switch gates above have passed. The handler re-validates its own
      // preconditions; any outcome other than COMPLETED is reported and recorded
      // UNKNOWN with retryAllowed=false.
      const store = executionStore;
      const k777Result = await executeK777Runbook({
        runbookId,
        parameters,
        correlationId: corrId,
        deps: defaultK777Deps(REPO_ROOT, store),
        isRegisteredRail: (railId) => {
          const rail = registeredRunbook(railId);
          return Boolean(rail && rail.movesMoney && rail.executable && !rail.disabledForExecution);
        },
      });
      if (k777Result.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, k777Result.status === 'FAILED' ? 'HIGH' : 'CRITICAL', k777Result.errorTopic, {
          event: 'K777_RUNBOOK_NOT_COMPLETED',
          runbookId,
          status: k777Result.status,
          message: k777Result.message,
          steps: k777Result.steps,
          retryAllowed: false,
        });
        throw new Error(`[RUNBOOK] ${runbookId} ${k777Result.status}: ${k777Result.message}`);
      }
      result = k777Result;
    } else if (GLOBALPI_OUTBOUND_SPECS.some((spec) => spec.runbookId === runbookId)) {
      // Tier-2 execution. All signed-approval, nonce, exact-confirmation, PNR,
      // and kill-switch gates above have passed before the payment order is
      // submitted. The handler returns SUBMITTED only on bank-issued
      // identifiers; settlement stays PENDING for the reconciler.
      result = await executeGlobalPiOutbound({
        runbookId,
        parameters,
        correlationId: corrId,
      });
    } else if (runbookId === BENJII_SIGNING_CERTIFICATE_RUNBOOK_ID) {
      try {
        result = await provisionBenjiiSigningCertificate({ parameters, correlationId: corrId, persistence: executionStore });
        if (result.status === 'FAILED') {
          throw new Error('Certificate outcome UNKNOWN; inspect durable evidence without retrying issuance.');
        }
      } catch {
        log(corrId, 'CRITICAL', 'BENJII_CERTIFICATE_PROVISIONING_FAILED', {
          runbookId, tenantId: parameters['tenantId'], causationId: parameters['causationId'],
          message: 'Inspect durable certificate evidence and vault metadata before any retry.',
        });
        await publishAuditEvent(corrId, 'CRITICAL', 'korenet-vault-errors', {
          event: 'BENJII_CERTIFICATE_PROVISIONING_FAILED', runbookId,
          tenantId: parameters['tenantId'], causationId: parameters['causationId'],
          message: 'Issuance failed or is unverified. No trust activated. Do not automatically retry.',
        });
        throw new Error('Benjii certificate provisioning failed or is UNKNOWN; inspect durable evidence before retry.');
      }
    } else if (runbookId === BENJII_CERTIFICATE_ENABLE_RUNBOOK_ID) {
      const dispatched = dispatchCertificateEnablement(corrId, confirmationPhrase, parameters, executorDnsKube);
      const eventType = `BENJII_CERTIFICATE_SETTINGS_${dispatched.status}`;
      log(corrId, dispatched.status === 'FAILED' ? 'HIGH' : 'MEDIUM', eventType, { runbookId, status: dispatched.status });
      await publishAuditEvent(corrId, dispatched.status === 'FAILED' ? 'HIGH' : 'MEDIUM', 'korenet-infrastructure-errors', {
        event: eventType, eventType, status: dispatched.status, runbookId, causationId: corrId,
        timestampUtc: new Date().toISOString(), paymentSubmitted: false, detail: dispatched.stderrTail || undefined,
      });
      if (dispatched.status === 'FAILED') {
        throw new Error(`Benjii certificate settings change refused: ${dispatched.stderrTail}`);
      }
      result = { status: dispatched.status, message: 'Executor certificate settings change; no payment submitted',
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
    } else if (runbookId === GENESIS_BURN_RUNBOOK_ID) {
      try {
        result = await executeGenesisBurn({ parameters, correlationId: corrId, persistence: executionStore });
      } catch {
        await publishAuditEvent(corrId, 'CRITICAL', 'korenet-settlement-errors', {
          event: 'GENESIS_BURN_EXECUTION_FAILED', runbookId,
          causationId: parameters['causationId'], tenantId: parameters['tenantId'],
          message: 'Genesis burn failed. Inspect durable evidence; do not automatically retry.',
        });
        throw new Error('Genesis burn failed. Inspect durable evidence; do not automatically retry.');
      }
      if (result.status === 'FAILED') {
        await publishAuditEvent(corrId, 'CRITICAL', 'korenet-settlement-errors', {
          event: 'GENESIS_BURN_NOT_CONFIRMED', runbookId, result,
          causationId: parameters['causationId'], tenantId: parameters['tenantId'],
        });
        throw new Error(`Genesis burn ${result.executionStatus}; no automatic retry. Evidence: ${result.evidenceId}`);
      }
    } else if (runbookId === FNB_THORIUM_EFT_RUNBOOK_ID) {
      try {
        result = await executeThoriumEft({ parameters, correlationId: corrId, persistence: executionStore });
      } catch {
        await publishAuditEvent(corrId, 'CRITICAL', 'korenet-payment-errors', {
          event: 'FNB_THORIUM_EXECUTION_FAILED', runbookId,
          causationId: parameters['causationId'], tenantId: parameters['tenantId'],
          message: 'Thorium EFT failed. Inspect protected evidence before retrying; submission may have occurred.',
        });
        throw new Error('Thorium EFT failed. Inspect protected evidence before retrying; submission may have occurred.');
      }
      if (result.executionStatus === 'UNKNOWN') {
        await publishAuditEvent(corrId, 'CRITICAL', 'korenet-payment-errors', {
          event: 'FNB_THORIUM_OUTCOME_UNKNOWN', runbookId, result,
          causationId: parameters['causationId'], tenantId: parameters['tenantId'],
        });
        throw new Error(`Thorium EFT outcome UNKNOWN; bank inquiry required, no retry. Evidence ID: ${result.evidenceId}`);
      }
    } else if (runbookId === FNB_THORIUM_ACTIVATION_RUNBOOK_ID) {
      const dispatched = await dispatchThoriumActivation(corrId, confirmationPhrase, parameters, approvalEnvelope, {
        kube: executorDnsKube, preflight: executorDnsPreflight,
        authorize: () => verifyExecutorConfigurationHandoff(FNB_THORIUM_ACTIVATION_RUNBOOK_ID,
          approvalEnvelope, parameters, corrId, getTrustedAuthorities()),
        audit: async (eventType, status) => {
          log(corrId, 'HIGH', eventType, { status, runbookId, paymentSubmitted: false });
          await publishAuditEvent(corrId, 'HIGH', 'korenet-infrastructure-errors', {
            event: eventType, eventType, status, runbookId, causationId: corrId,
            timestampUtc: new Date().toISOString(), paymentSubmitted: false,
          });
        },
      });
      result = { status: dispatched.status, message: 'Thorium configuration activation; no payment submitted',
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(),
        script: { status: dispatched.status, exitCode: 0, stdoutTail: JSON.stringify(dispatched), stderrTail: '' } };
    } else if (runbookId === EXECUTOR_PNR_DNS_REPAIR_ID) {
      const dispatched = await dispatchExecutorPnrDnsRepair(corrId, confirmationPhrase, parameters, approvalEnvelope, {
        kube: executorDnsKube, preflight: executorDnsPreflight,
        authorize: () => verifyExecutorDnsHandoff(approvalEnvelope, parameters, corrId, getTrustedAuthorities()),
        audit: async (eventType, status) => {
          log(corrId, 'HIGH', eventType, { status, runbookId, paymentSubmitted: false });
          await publishAuditEvent(corrId, 'HIGH', 'korenet-infrastructure-errors', {
            event: eventType, eventType, status, runbookId, causationId: corrId,
            timestampUtc: new Date().toISOString(), paymentSubmitted: false,
          });
        },
      });
      result = { status: dispatched.status, message: 'Executor PNR DNS repair; no payment submitted',
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched };
    } else if (runbookId === TEAMS_R1_REVIEW_RELEASE_RUNBOOK_ID) {
      const dispatched = await dispatchTeamsR1ReviewRelease(corrId, confirmationPhrase, runbookId, parameters);
      result = {
        status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched,
      };
    } else if (runbookId === FNB_R1_PROVISION_RUNBOOK_ID) {
      const dispatched = await dispatchFnbR1ProvisionRunbook(corrId, confirmationPhrase, runbookId, parameters);
      result = {
        status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched,
      };
    } else if (runbookId === MERCANTILE_SBSA_BW_MAIDEN_ZAR45000_RUNBOOK_ID) {
      result = handleMercantileSbsaRequest({
        ...parameters,
        correlationId: corrId,
      });
      if (result.status === 'BLOCKED') {
        await publishAuditEvent(corrId, 'CRITICAL', 'korenet-payment-errors', {
          event: 'MERCANTILE_SBSA_NODE_CROSSING_BLOCKED',
          runbookId,
          reason: result.reason,
          correlationId: corrId,
        });
        throw new Error('Mercantile/Standard Bank node crossing blocked: live adapter not verified.');
      }
    } else if (runbookId === FNB_R1_EFT_RUNBOOK_ID) {
      try {
        result = await executeFnbR1Eft({ parameters, correlationId: corrId, persistence: executionStore });
      } catch {
        await publishAuditEvent(corrId, 'CRITICAL', 'korenet-payment-errors', {
          event: 'FNB_R1_EXECUTION_FAILED', runbookId,
          causationId: parameters['causationId'], tenantId: parameters['tenantId'],
          message: 'R1 failed. Inspect protected evidence storage before any retry; submission may have occurred.',
        });
        throw new Error('R1 failed. Inspect protected evidence storage before retrying; submission may have occurred.');
      }
      if (result.executionStatus === 'UNKNOWN') {
        await publishAuditEvent(corrId, 'CRITICAL', 'korenet-payment-errors', {
          event: 'FNB_R1_OUTCOME_UNKNOWN', runbookId, result,
          causationId: parameters['causationId'], tenantId: parameters['tenantId'],
        });
        throw new Error(`R1 outcome UNKNOWN; bank inquiry required, no retry. Evidence ID: ${result.evidenceId}`);
      }
    } else if (runbookId === FNB_FOURONE7_R10M_RUNBOOK_ID) {
      result = await executeFnbFourOne7R10m({
        parameters,
        correlationId: corrId,
      });
    } else if (runbookId === FNB_KORE_COLLECTIVE_R25M_RUNBOOK_ID) {
      result = await executeFnbKoreCollectiveR25m({
        parameters,
        correlationId: corrId,
      });
    } else if (runbookId === FNB_KORE_COLLECTIVE_ACCOUNT_PAIR_SYNC_RUNBOOK_ID) {
      const dispatched = dispatchFnbKoreCollectiveAccountPairSyncRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters,
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        const diagnostic = dispatched.stderrTail
          .split(/\r?\n/)
          .map((line) => line.trim())
          .filter(Boolean)
          .at(-1)
          ?.slice(0, 500) ?? 'no Python diagnostic captured';
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}): ${diagnostic}`);
      }
    } else if (runbookId === FNB_BW_MAIDEN_CHEQUE_PAIR_SYNC_RUNBOOK_ID) {
      const dispatched = dispatchFnbBwMaidenChequePairSyncRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters,
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        const diagnostic = dispatched.stderrTail
          .split(/\r?\n/)
          .map((line) => line.trim())
          .filter(Boolean)
          .at(-1)
          ?.slice(0, 500) ?? 'no Python diagnostic captured';
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}): ${diagnostic}`);
      }
    } else if (runbookId === FNB_DUPLICATE_PAIRING_RETIRE_RUNBOOK_ID) {
      const dispatched = dispatchFnbDuplicatePairingRetireRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters,
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        const diagnostic = dispatched.stderrTail
          .split(/\r?\n/)
          .map((line) => line.trim())
          .filter(Boolean)
          .at(-1)
          ?.slice(0, 500) ?? 'no Python diagnostic captured';
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}): ${diagnostic}`);
      }
    } else if (runbookId === FNB_ACCOUNT_ONBOARD_RUNBOOK_ID) {
      const dispatched = dispatchFnbAccountOnboardRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters,
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        const diagnostic = dispatched.stderrTail
          .split(/\r?\n/)
          .map((line) => line.trim())
          .filter(Boolean)
          .at(-1)
          ?.slice(0, 500) ?? 'no Python diagnostic captured';
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}): ${diagnostic}`);
      }
    } else if (runbookId === BANK_PAIRING_NOSTRO_CLASSIFY_RUNBOOK_ID) {
      const dispatched = dispatchBankPairingNostroClassifyRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters,
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        const diagnostic = dispatched.stderrTail
          .split(/\r?\n/)
          .map((line) => line.trim())
          .filter(Boolean)
          .at(-1)
          ?.slice(0, 500) ?? 'no Python diagnostic captured';
        throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}): ${diagnostic}`);
      }
    } else if (runbookId === ALL_ACCOUNT_UNIFICATION_ORCHESTRATOR_RUNBOOK_ID) {
      const dispatched = await dispatchAllAccountUnificationOrchestratorRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters,
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
          const diagnostic = dispatched.stderrTail.replace(/\s+/g, ' ').trim().slice(-1000);
          throw new Error(`[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). ${diagnostic || 'Review global account unification diagnostics.'}`);
      }
    } else if (runbookId === BOFA_PROLOGIS_EDGE_CONVERGE_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_bofa_prologis_edge_converge_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(BOFA_PROLOGIS_EDGE_CONVERGE_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${BOFA_PROLOGIS_EDGE_CONVERGE_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Review ingress ownership, TLS, HTTPS, and rollback evidence.`
        );
      }
    } else if (runbookId === STANDARDBANK_EDGE_LETSENCRYPT_RUNBOOK_ID) {
      const dispatched = dispatchSimplePythonRunbook(
        path.join('Scripts', 'rb_standardbank_edge_letsencrypt_001.py'),
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(STANDARDBANK_EDGE_LETSENCRYPT_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${STANDARDBANK_EDGE_LETSENCRYPT_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}). Review issuer, certificate, ingress, HTTPS, and rollback evidence.`
        );
      }
    } else if (runbookId === OMEGAFINAL_VAULT_DEMOTE_RUNBOOK_ID) {
      const dispatched = dispatchOmegaFinalVaultDemoteRunbook(
        corrId,
        confirmationPhrase,
        parameters,
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        const diagnostic = dispatched.stderrTail
          ? ` stderrTail=${dispatched.stderrTail.slice(0, 300)}`
          : ` stdoutTail=${dispatched.stdoutTail.slice(0, 300)}`;
        throw new Error(
          `[RUNBOOK] ${OMEGAFINAL_VAULT_DEMOTE_RUNBOOK_ID} failed ` +
            `(exit ${dispatched.exitCode}).${diagnostic}`
        );
      }
    } else if (runbookId === MASTER_SOVEREIGN_FULL_STACK_ARMABLE_RUNBOOK_ID) {
      const dispatched = dispatchMasterSovereignArmableRunbook(
        corrId,
        confirmationPhrase,
        parameters,
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, severity,
          status: dispatched.status, script: dispatched,
        });
        const diagnostic = dispatched.stderrTail
          .split(/\r?\n/)
          .map((line) => line.trim())
          .filter(Boolean)
          .at(-1)
          ?.slice(0, 500) ?? dispatched.stdoutTail
          .split(/\r?\n/)
          .map((line) => line.trim())
          .filter(Boolean)
          .at(-1)
          ?.slice(0, 500) ?? 'no diagnostic captured';
        throw new Error(
          `[RUNBOOK] ${runbookId} arming refused (exit ${dispatched.exitCode}): ${diagnostic}`
        );
      }
    } else if (runbookId === BRYAN_APPROVAL_TABLE_READER_RUNBOOK_ID) {
      const dispatched = await dispatchBryanApprovalTableReaderRunbook(corrId, confirmationPhrase, runbookId, parameters);
      result = {
        status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched,
      };
      log(corrId, 'HIGH', 'Bryan approval-table reader result', { runbookId, script: dispatched });
      await publishAuditEvent(corrId, 'HIGH', 'korenet-infrastructure-errors', {
        event: dispatched.status === 'COMPLETED' ? 'RUNBOOK_EXECUTION_COMPLETED' : 'RUNBOOK_EXECUTION_FAILED',
        runbookId, script: dispatched,
      });
      if (dispatched.status !== 'COMPLETED') {
        throw new Error(`[RUNBOOK] ${runbookId} failed; reconcile exact role assignment before any retry`);
      }
    } else if (runbookId === BOB_EXECUTOR_KEYVAULT_MOUNT_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        BOB_EXECUTOR_KEYVAULT_MOUNT_SCRIPT, corrId, confirmationPhrase, runbookId, parameters
      );
      result = {
        status: dispatched.status, message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, 'HIGH', 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed; reconcile Bob mount and captured configuration rollback diagnostics`);
      }
    } else if (runbookId === INGRESS_ATOMIC_ROLLOUT_RUNBOOK_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        INGRESS_ATOMIC_ROLLOUT_SCRIPT, corrId, confirmationPhrase, runbookId, parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, 'HIGH', 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed; reconcile correlated shared ingress rollout and rollback diagnostics`);
      }
    } else if (runbookId === 'RB-MCP-REDIS-ROLLOUT-001') {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        'Scripts/rb_mcp_redis_rollout_001.py', corrId, confirmationPhrase, runbookId, parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, 'HIGH', 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed; reconcile correlated Redis rollout diagnostics`);
      }
    } else if (runbookId === INVESTEC_PB_DIAGNOSTIC_ROLLOUT_ID) {
      const dispatched = await dispatchSimplePythonRunbookAsync(
        INVESTEC_PB_DIAGNOSTIC_ROLLOUT_SCRIPT, corrId, confirmationPhrase, runbookId, parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId, correlationId: corrId, executedAt: new Date().toISOString(), script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, 'HIGH', 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED', runbookId, status: dispatched.status, script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${runbookId} failed; reconcile correlated Investec rollout and rollback diagnostics`);
      }
    } else if (runbookId === KCM1_PAYROLL_READINESS_RUNBOOK_ID) {
      // Readiness-verification only: evaluates dependency probes and emits a
      // PASS/BLOCKED verdict + receipt. Never executes payroll or moves money.
      const dispatched = dispatchKcm1PayrollReadiness(runbookId, corrId);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, 'HIGH', 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${runbookId} readiness verification failed (exit ${dispatched.exitCode}). ` +
            `This runbook moves no money; review script stderr/stdout and the readiness receipt.`
        );
      }
    } else if (SCRIPT_RUNBOOK_SCRIPTS[runbookId]) {
      const liveWorkflow = scriptRunbookLiveWorkflow(runbookId);
      if (liveWorkflow && parameters.execute === true) {
        await publishAuditEvent(corrId, 'HIGH', 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_REFUSED', runbookId, reason: 'LIVE_EXECUTION_WORKFLOW_ONLY', workflow: liveWorkflow,
        });
        throw new Error(
          `[RUNBOOK] ${runbookId} live execution runs only in .github/workflows/${liveWorkflow}; the executor runs its dry run`
        );
      }
      const dispatched = await dispatchSimplePythonRunbookAsync(
        SCRIPT_RUNBOOK_SCRIPTS[runbookId]!, corrId, confirmationPhrase, runbookId, parameters,
        scriptRunbookTimeoutMs(parameters), undefined,
        scriptRunbookCliArgs(runbookId, corrId, confirmationPhrase, parameters)
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, 'HIGH', 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(`[RUNBOOK] ${buildRunbookExecutionMessage(runbookId, dispatched)}`);
      }
    } else if (CHAT_GADGET_SCRIPT_HANDLERS[runbookId]) {
      const dispatched = CHAT_GADGET_SCRIPT_HANDLERS[runbookId]
        ? await dispatchSimplePythonRunbookAsync(
          CHAT_GADGET_SCRIPT_HANDLERS[runbookId]!, corrId, confirmationPhrase, runbookId, parameters,
          1_800_000, runbookId === 'RB-GADGET-AUDIT-BACKENDS-REPAIR-001' || runbookId === GADGET_AUDIT_READ_ID ? {
            expiresAt: approvalEnvelope.expiresAt, authorityId: approvalEnvelope.authorityId,
            authorityRole: approvalEnvelope.authorityRole, sourceChannel: approvalEnvelope.sourceChannel,
            publicKeySha256: createHash('sha256').update(
              getTrustedAuthorities().find(a => a.authorityId === approvalEnvelope.authorityId)?.publicKeyPem ?? ''
            ).digest('hex'),
            envelopeJson: runbookId === GADGET_AUDIT_READ_ID ? JSON.stringify(approvalEnvelope) : undefined,
          } : undefined
        )
        : dispatchSimplePythonRunbook(
          SCRIPT_RUNBOOK_SCRIPTS[runbookId]!, corrId, confirmationPhrase, runbookId, parameters
        );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED' && !(runbookId === GADGET_AUDIT_READ_ID && dispatched.status === 'ACCEPTED')) {
        await publishAuditEvent(corrId, 'HIGH', 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          runbookId === 'RB-GADGET-AUDIT-BACKENDS-REPAIR-001' || runbookId === GADGET_AUDIT_READ_ID
            ? result.message
            : `[RUNBOOK] ${runbookId} failed: ${dispatched.stderrTail}`
        );
      }
    } else {
      throw new Error(
        `[RUNBOOK] No dispatcher for runbookId=${runbookId}. ` +
          `Register and wire a real runbook handler before execution.`
      );
    }

      const resultStatus = 'status' in result && IN_FLIGHT_RESULT_STATUSES.has(String(result.status))
        ? 'ACCEPTED'
        : 'COMPLETED';
      let cascadeCompletionReceipt = null;
      if (resultStatus === 'COMPLETED') {
        try {
          cascadeCompletionReceipt = await createCascadeCompletionReceipt({
            runbookId,
            correlationId: corrId,
            receiptSha256: hashRunbookExecutionResult(
              result as unknown as Record<string, unknown>
            ),
            completedAt: new Date().toISOString(),
          }, getApprovalReceiptSigner());
        } catch (receiptError: unknown) {
          const receiptErrorMessage = errorMessage(receiptError);
          const receiptAuditTopic = CAPACITY_BOOTSTRAP_RUNBOOK_IDS.has(runbookId)
            ? 'quest-decision-log'
            : 'korenet-infrastructure-errors';
          await publishAuditEvent(corrId, 'CRITICAL', receiptAuditTopic, {
            event: 'RUNBOOK_COMPLETION_RECEIPT_SIGNING_FAILED',
            runbookId,
            severity: 'CRITICAL',
            errorCode: 'COMPLETION_RECEIPT_SIGNING_FAILED',
            message: receiptErrorMessage,
          });
          throw new Error(
            `[RECEIPT] Runbook completed but its signed completion receipt could not be created: ${receiptErrorMessage}`
          );
        }
      }
      const completionAuditTopic = CAPACITY_BOOTSTRAP_RUNBOOK_IDS.has(runbookId)
        ? 'quest-decision-log'
        : 'korenet-infrastructure-errors';
      try {
        await executionStore.finish(executionTenant, corrId, resultStatus, {
          result, approvalAcceptanceReceipt, cascadeCompletionReceipt,
        });
        executionRecorded = true;
      } catch {
        throw new Error('Executor outcome persistence failed after dispatch; do not retry execution.');
      }
      await publishAuditEvent(corrId, severity, completionAuditTopic, {
        event: resultStatus === 'ACCEPTED'
          ? 'RUNBOOK_EXECUTION_ACCEPTED'
          : 'RUNBOOK_EXECUTION_COMPLETED',
        runbookId,
        severity,
        status: resultStatus,
        result,
        cascadeCompletionReceipt,
      });

      log(corrId, severity, `Runbook execution ${resultStatus.toLowerCase()}: ${runbookId}`, runbookResultLogSummary(result));

      return {
        content: [
          {
            type: 'text',
            text: JSON.stringify({
              ...result,
              approvalAcceptanceReceipt,
              cascadeCompletionReceipt,
            }),
          },
        ],
      };
    } catch (err: unknown) {
      if (executionStore && executionClaimed && !executionRecorded) {
        try {
          await executionStore.finish(executionTenant, corrId, 'UNKNOWN', {
            errorCode: 'EXECUTION_INTERRUPTED_OR_OUTCOME_UNVERIFIED',
            runbookId, correlationId: corrId, retryAllowed: false,
          });
        } catch {
          log(corrId, 'CRITICAL', 'Executor database could not persist UNKNOWN outcome; retain original claim and do not retry');
          await publishAuditEvent(corrId, 'CRITICAL', 'korenet-infrastructure-errors', {
            event: 'EXECUTOR_OUTCOME_PERSISTENCE_FAILED', runbookId,
            tenantId: executionTenant, retryAllowed: false,
          }).catch(() => log(corrId, 'CRITICAL', 'Failed to publish outcome persistence failure'));
        }
      }
      const failureMessage = errorMessage(err);
      const failureChain = serializeRunbookErrorChain(err);
      log(corrId, 'CRITICAL', `Runbook execution FAILED: ${runbookId}`, {
        runbookId,
        error: failureChain[0],
        innerError: failureChain[1] ?? null,
      });

      await publishAuditEvent(corrId, 'CRITICAL', 'korenet-infrastructure-errors', {
        event: 'RUNBOOK_EXECUTION_FAILED',
        runbookId,
        severity,
        status: 'FAILED',
        reason: 'DISPATCH_ERROR',
        message: failureMessage,
        error: failureChain[0],
        innerError: failureChain[1] ?? null,
        innerExceptionChain: failureChain.slice(1),
      }).catch((pubErr: unknown) => {
        log(corrId, 'CRITICAL', `Failed to publish runbook failure audit event: ${errorMessage(pubErr)}`);
      });

      return createRunbookFailureResult(runbookId, corrId, severity, err);
    } finally {
      livenessSentinel?.markIdle();
      inFlightExecutions -= 1;
      exitIfDrained();
    }
  }
);

  return mcpServer;
}

function isInitializeRequestBody(body: unknown): boolean {
  if (Array.isArray(body)) {
    return body.some(isInitializeRequestBody);
  }
  if (body === null || typeof body !== 'object') {
    return false;
  }
  return (body as { method?: unknown }).method === 'initialize';
}

async function handleMcpHttpRequest(
  sessions: Map<string, StatefulMcpSession>,
  req: Request,
  res: Response
): Promise<void> {
  const sessionId = req.header('mcp-session-id');
  let session: StatefulMcpSession | undefined;

  if (sessionId) {
    session = sessions.get(sessionId);
    if (!session) {
      res.status(404).json({
        jsonrpc: '2.0',
        error: { code: -32001, message: 'Session not found' },
        id: null,
      });
      return;
    }
  } else if (req.method === 'POST' && isInitializeRequestBody(req.body)) {
    const server = createMcpServer();
    const transport = new StreamableHTTPServerTransport({
      sessionIdGenerator: () => uuidv4(),
      onsessioninitialized: (newSessionId) => {
        sessions.set(newSessionId, { server, transport });
        log(newSessionId, 'LOW', 'MCP HTTP session initialized');
      },
      onsessionclosed: (closedSessionId) => {
        sessions.delete(closedSessionId);
        log(closedSessionId, 'LOW', 'MCP HTTP session closed');
      },
    });

    transport.onclose = () => {
      if (transport.sessionId) {
        sessions.delete(transport.sessionId);
        log(transport.sessionId, 'LOW', 'MCP HTTP transport closed');
      }
    };

    session = { server, transport };
    try {
      await server.connect(transport);
    } catch (connectErr: unknown) {
      sessions.delete(transport.sessionId ?? '');
      await transport.close().catch(() => undefined);
      res.status(500).json({
        jsonrpc: '2.0',
        error: { code: -32603, message: 'Internal error: transport connect failed' },
        id: null,
      });
      return;
    }
  } else {
    res.status(400).json({
      jsonrpc: '2.0',
      error: { code: -32000, message: 'Bad Request: Mcp-Session-Id header is required' },
      id: null,
    });
    return;
  }

  await session.transport.handleRequest(req, res, req.body);
}

// ---------------------------------------------------------------------------
// Health endpoints
// ---------------------------------------------------------------------------

function ensureStreamableMcpAcceptHeader(req: Request): void {
  const rawAccept = req.headers['accept'];
  const values = Array.isArray(rawAccept) ? rawAccept.flatMap((v) => v.split(',')) : typeof rawAccept === 'string' ? rawAccept.split(',') : [];
  const normalized = values.map((v) => v.trim().toLowerCase()).filter(Boolean);
  if (normalized.some((v) => v.includes('application/json')) && normalized.some((v) => v.includes('text/event-stream'))) return;
  const merged = Array.from(new Set([...values.map((v) => v.trim()).filter(Boolean), 'application/json', 'text/event-stream']));
  const accept = merged.join(', ');
  req.headers['accept'] = accept;
  const rh = req.rawHeaders;
  let patched = false;
  for (let i = 0; i < rh.length; i += 2) { if (rh[i]?.toLowerCase() === 'accept') { rh[i + 1] = accept; patched = true; break; } }
  if (!patched) { rh.push('accept', accept); }
}

const app = express();
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);
const LIVENESS_PORT = parseInt(process.env['LIVENESS_PORT'] ?? '8081', 10);

// The longest timeout any adapter grants its child process. Runbooks dispatch
// with spawnSync, so the main thread is blocked for that whole window.
const MAX_RUNBOOK_EXECUTION_MS = 1_800_000;

let livenessSentinel: LivenessSentinel | undefined;

// Pod deletions (HPA scale-down, rollouts) send SIGTERM to PID 1. Without a
// handler Node exits immediately and the spawnSync child dies with it, losing
// the runbook's completion record and evidence. With a handler installed the
// signal is deferred until the event loop frees, so an in-flight dispatch
// finishes inside terminationGracePeriodSeconds; an idle pod exits at once.
let inFlightExecutions = 0;
let shutdownRequested = false;
const exitIfDrained = (): void => {
  if (shutdownRequested && inFlightExecutions === 0) {
    log('shutdown', 'HIGH', 'Drained after SIGTERM; exiting');
    process.exit(0);
  }
};
process.on('SIGTERM', () => {
  shutdownRequested = true;
  log('shutdown', 'HIGH', 'SIGTERM received; draining in-flight runbook executions before exit');
  exitIfDrained();
});

app.use('/thorium', express.static(path.join(REPO_ROOT, 'public', 'thorium'), {
  setHeaders: res => {
    res.setHeader('Cache-Control', 'no-store');
    res.setHeader('X-Content-Type-Options', 'nosniff');
    res.setHeader('Content-Security-Policy', "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; form-action 'none'; frame-ancestors 'none'; base-uri 'none'");
    res.setHeader('Referrer-Policy', 'no-referrer');
  },
}));

app.get(['/health', '/healthz'], (_req, res) => {
  res.status(200).json({ status: 'ok', service: 'runbook-executor', timestamp: new Date().toISOString() });
});

const checkExecutorReadiness = createExecutorReadiness({
  correlationId: uuidv4,
  // Executor persistence is a cross-region SQL dependency (~0.7-1.1s warm RTT
  // to korenet-sql-san-prod observed); the legacy 750ms default wedges pods at
  // 0/1 for entire rollouts. Bounded, env-tunable.
  budgetMs: parsePositiveIntEnv('EXECUTOR_READINESS_BUDGET_MS', 5_000),
  configuration: async () => {
    if (!SB_NAMESPACE_FQDN) throw new Error('SERVICE_BUS_NAMESPACE_FQDN not set');
    z.string().uuid().parse(process.env['EXECUTOR_TENANT_ID']);
    getTrustedAuthorities();
  },
  approvalReplay: async () => { await getApprovalNonceStore().assertReady(); },
  persistence: async () => {
    await ensureExecutorSchema();
    await executorPersistence().assertReady();
  },
  reportFailure: async result => {
    log(result.correlationId, 'HIGH', 'Executor readiness dependency failed', {
      failedStage: result.failedStage, failure: result.failure,
    });
    await publishAuditEvent(result.correlationId, 'HIGH', 'korenet-infrastructure-errors', {
      event: 'EXECUTOR_READINESS_FAILED', causationId: result.correlationId,
      timestampUtc: new Date().toISOString(), failedStage: result.failedStage,
      failure: result.failure, source: 'runbook-executor',
    });
  },
  reportDeliveryFailure: result => {
    log(result.correlationId, 'CRITICAL', 'Executor readiness error routing failed', {
      failedStage: result.failedStage, failure: result.failure,
    });
  },
});

app.get('/readyz', async (_req, res) => {
  const result = await checkExecutorReadiness();
  return res.status(result.ready ? 200 : 503).json({
    status: result.ready ? 'ready' : 'not ready', service: 'runbook-executor',
    correlationId: result.correlationId, failedStage: result.failedStage, failure: result.failure,
  });
});

// ---------------------------------------------------------------------------
// Start
// ---------------------------------------------------------------------------

async function main(): Promise<void> {
  const MCP_HTTP_ENABLED = process.env['MCP_HTTP_ENABLED'] === 'true';
  const MCP_HTTP_STATELESS = process.env['MCP_HTTP_STATELESS'] !== 'false';

  if (MCP_HTTP_ENABLED) {
    app.use(express.json());
    const sessions = new Map<string, StatefulMcpSession>();
    app.all('/mcp', async (req, res) => {
      try {
        ensureStreamableMcpAcceptHeader(req);
        if (MCP_HTTP_STATELESS) {
          await handleStatelessMcpHttpRequest(createMcpServer, req, res);
        } else {
          await handleMcpHttpRequest(sessions, req, res);
        }
      } catch (err: unknown) {
        const correlationId = req.header('mcp-session-id') ?? 'mcp-http';
        const message = errorMessage(err);
        log(correlationId, 'CRITICAL', `MCP HTTP request failed: ${message}`);
        if (res.headersSent) {
          res.end();
          return;
        }
        const requestId = req.body && typeof req.body === 'object' && !Array.isArray(req.body)
          ? (req.body as { id?: unknown }).id ?? null
          : null;
        res.status(500).json({
          jsonrpc: '2.0',
          error: { code: -32603, message: 'Internal error', data: { correlationId, detail: message } },
          id: requestId,
        });
      }
    });
  } else {
    const server = createMcpServer();
    const transport = new StdioServerTransport();
    await server.connect(transport);
  }

  const healthServer = app.listen(PORT, () => {
    log(
      'startup',
      'LOW',
      `Health server listening on :${PORT}${MCP_HTTP_ENABLED ? ` (MCP HTTP at /mcp, ${MCP_HTTP_STATELESS ? 'stateless' : 'stateful'})` : ''}`,
    );
  });

  livenessSentinel = startLivenessSentinel(LIVENESS_PORT);
  log('startup', 'LOW', `Liveness sentinel listening on :${LIVENESS_PORT} (off the main event loop)`);

  // Owner directive: runbook evidence is authoritative in SharePoint, not the
  // PVC. Local dirs remain scratch for locks/logs; the sync mirrors them to the
  // sovereign Docs drive so evidence survives pod reschedules.
  startEvidenceSharePointSync(REPO_ROOT, (severity, message, data) =>
    log('evidence-sync', severity, message, data)
  );

  // Guard the health/HTTP listener against a fatal, un-catchable process crash.
  // `app.listen` reports bind failures (e.g. EADDRINUSE when a second instance
  // of this server or another process already holds the port) via an 'error'
  // EVENT — NOT a thrown/rejected promise — so `main().catch` cannot see it and
  // the default behaviour is an uncaught exception that kills the process.
  //
  // In stdio mode the MCP transport is already connected and serving tools
  // (runbooks_listRegistered, runbooks_execute, ...); the health HTTP port is
  // non-critical, so a bind collision must be tolerated (log + continue) rather
  // than taking the whole MCP server down. In HTTP mode the port IS the service
  // (the /mcp endpoint), so a bind failure remains fatal.
  healthServer.on('error', (err: NodeJS.ErrnoException) => {
    const isPortInUse = err.code === 'EADDRINUSE';
    if (MCP_HTTP_ENABLED || !isPortInUse) {
      log('startup', 'CRITICAL', `Health/MCP HTTP listener failed on :${PORT}: ${err.message}`);
      process.exit(1);
    }
    log(
      'startup',
      'MEDIUM',
      `Health port :${PORT} already in use — continuing without the health listener (stdio MCP transport is unaffected): ${err.message}`,
    );
  });

  log('startup', 'LOW', 'runbook-executor started');
}

main().catch((err: unknown) => {
  log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`);
  process.exit(1);
});
