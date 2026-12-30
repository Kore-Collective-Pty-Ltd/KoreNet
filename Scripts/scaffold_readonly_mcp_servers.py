#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Scaffold read-only, config-driven MCP servers for KoreNet fleet services.

Each generated server under Tools/mcp-<name>-server/ shares one generic
TypeScript server (index.ts) that loads its tool set from src/tools.json. Every
tool is a READ-ONLY HTTP GET against a real backend route discovered from the
service's controllers. There is no write/execute surface anywhere: the server
can only issue HTTP GET (fail-closed). Errors route to Service Bus.

Only services with VERIFIED real GET endpoints are included. Nothing is stubbed
or invented.
"""

from __future__ import annotations

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS_DIR = os.path.join(ROOT, "Tools")

# ---------------------------------------------------------------------------
# Verified service manifests (route bases + GET paths confirmed from controllers)
# ---------------------------------------------------------------------------
SERVICES: dict[str, dict] = {
    "kors": {
        "desc": "KORS Go-Live observability (monitoring, KORS UETR/KoreID search, institutions, recovery)",
        "baseEnv": "KORS_API_URL",
        "baseDefault": "http://kors-golive.default.svc.cluster.local:8080",
        "errorTopic": "korenet-infrastructure-errors",
        "category": "infrastructure",
        "tools": [
            (
                "kors_getGoLiveMonitoring",
                "Get KORS go-live monitoring state by monitor type.",
                "/api/v1/golive/monitoring/{monitorType}",
                [("monitorType", "path")],
            ),
            (
                "kors_getWeaponsStatus",
                "Get KORS go-live weapons status.",
                "/api/v1/kors/weapons/status",
                [],
            ),
            (
                "kors_searchByUetr",
                "Search KORS by payment UETR.",
                "/api/v1/kors/uetr/{uetr}",
                [("uetr", "path")],
            ),
            (
                "kors_searchByKoreId",
                "Search KORS by KoreID.",
                "/api/v1/kors/koreid/{koreId}",
                [("koreId", "path")],
            ),
            (
                "kors_getSyncUetr",
                "Get KORS UETR sync status.",
                "/api/v1/kors/sync/uetr",
                [],
            ),
            (
                "kors_getSyncLedger",
                "Get KORS ledger sync status.",
                "/api/v1/kors/sync/ledger",
                [],
            ),
            (
                "kors_listInstitutions",
                "List KORS go-live institutions.",
                "/api/v1/institutions",
                [],
            ),
            (
                "kors_getTopologyInstitutions",
                "Get KORS topology institutions.",
                "/api/v1/topology/institutions",
                [],
            ),
            (
                "kors_getUnresolvedRecovery",
                "List KORS unresolved recovery transactions.",
                "/api/v1/recovery/unresolved-transactions",
                [],
            ),
            (
                "kors_getMissingArtifacts",
                "List KORS missing artifacts.",
                "/api/v1/artifacts/missing",
                [],
            ),
        ],
    },
    "pnr": {
        "desc": "KoreOps PNR observability (go-live armed state, kill-switch, campaigns, emergency-payroll reads)",
        "baseEnv": "PNR_API_URL",
        "baseDefault": "http://koreops-pnr.default.svc.cluster.local:8080",
        "errorTopic": "korenet-infrastructure-errors",
        "category": "infrastructure",
        "tools": [
            (
                "pnr_getGoLiveStatus",
                "Get PNR go-live armed status (armed / kill-switch state).",
                "/api/v1/pnr/go-live/status",
                [],
            ),
            (
                "pnr_getKillSwitchStatus",
                "Get PNR kill-switch status.",
                "/api/v1/pnr/kill/status",
                [],
            ),
            (
                "pnr_getCampaignsStatus",
                "Get PNR campaigns status.",
                "/api/v1/campaigns/status",
                [],
            ),
            (
                "pnr_getEmergencyPayrollTicket",
                "Get a PNR emergency-payroll ticket by id.",
                "/api/v1/pnr/emergency-payroll/{ticketId}",
                [("ticketId", "path")],
            ),
            (
                "pnr_getEmergencyPayrollReportPack",
                "Get the report pack for a PNR emergency-payroll ticket.",
                "/api/v1/pnr/emergency-payroll/{ticketId}/report-pack",
                [("ticketId", "path")],
            ),
        ],
    },
    "gbcc": {
        "desc": "GBCC TransactionFlow observability (dashboard, transactions, ledger, audit, authority)",
        "baseEnv": "GBCC_API_URL",
        "baseDefault": "http://gbcc-transactionflow.default.svc.cluster.local:8080",
        "errorTopic": "korenet-settlement-errors",
        "category": "settlement",
        "tools": [
            (
                "gbcc_getDashboard",
                "Get the GBCC dashboard.",
                "/api/v1/gbcc/dashboard",
                [],
            ),
            (
                "gbcc_getTransaction",
                "Get a GBCC transaction by id.",
                "/api/v1/gbcc/transactions/{transactionId}",
                [("transactionId", "path")],
            ),
            (
                "gbcc_listTransactions",
                "List GBCC transactions.",
                "/api/v1/gbcc/transactions",
                [],
            ),
            (
                "gbcc_getLedgerRecognition",
                "Get GBCC ledger recognition state.",
                "/api/v1/gbcc/ledger/recognition",
                [],
            ),
            (
                "gbcc_getLedgerSettlement",
                "Get GBCC ledger settlement state.",
                "/api/v1/gbcc/ledger/settlement",
                [],
            ),
            (
                "gbcc_getAudit",
                "Get GBCC audit for a transaction.",
                "/api/v1/gbcc/audit/{transactionId}",
                [("transactionId", "path")],
            ),
            (
                "gbcc_verifyAudit",
                "Verify GBCC audit for a transaction.",
                "/api/v1/gbcc/audit/{transactionId}/verify",
                [("transactionId", "path")],
            ),
            (
                "gbcc_getSlaBreaches",
                "List GBCC authority SLA breaches.",
                "/api/v1/gbcc/authority/sla-breaches",
                [],
            ),
            (
                "gbcc_getBankProfile",
                "Get a GBCC authority bank profile by bank code.",
                "/api/v1/gbcc/authority/bank-profiles/{bankCode}",
                [("bankCode", "path")],
            ),
        ],
    },
    "koreops": {
        "desc": "KoreOps UETR search + sync-status observability",
        "baseEnv": "KOREOPS_API_URL",
        "baseDefault": "http://koreops.default.svc.cluster.local:8080",
        "errorTopic": "korenet-infrastructure-errors",
        "category": "infrastructure",
        "tools": [
            (
                "koreops_searchByUetr",
                "Search KoreOps by UETR.",
                "/api/v1/koreops/uetr/search/{uetr}",
                [("uetr", "path")],
            ),
            (
                "koreops_searchByKoreId",
                "Search KoreOps by KoreID.",
                "/api/v1/koreops/uetr/search-by-kore-id/{koreId}",
                [("koreId", "path")],
            ),
            (
                "koreops_getSyncStatusUetr",
                "Get KoreOps UETR sync status.",
                "/api/v1/koreops/uetr/sync-status/uetr",
                [],
            ),
            (
                "koreops_getSyncStatusLedger",
                "Get KoreOps ledger sync status.",
                "/api/v1/koreops/uetr/sync-status/ledger",
                [],
            ),
            (
                "koreops_getSyncStatusTopology",
                "Get KoreOps topology sync status.",
                "/api/v1/koreops/uetr/sync-status/topology",
                [],
            ),
        ],
    },
    "korerouter": {
        "desc": "KoreRouter observability (AI triage, ML predictions, foundry, personas)",
        "baseEnv": "KOREROUTER_API_URL",
        "baseDefault": "http://korerouter.default.svc.cluster.local:8080",
        "errorTopic": "korenet-infrastructure-errors",
        "category": "infrastructure",
        "tools": [
            (
                "korerouter_getAiTriage",
                "Get KoreRouter AI triage.",
                "/api/ai/triage",
                [],
            ),
            (
                "korerouter_getMlPredictions",
                "Get KoreRouter ML predictions.",
                "/api/ml/predictions",
                [],
            ),
            (
                "korerouter_getNvidiaFoundry",
                "Get KoreRouter NVIDIA foundry status.",
                "/api/nvidia/foundry",
                [],
            ),
            ("korerouter_getPersonas", "Get KoreRouter personas.", "/api/personas", []),
        ],
    },
    "korebridge": {
        "desc": "KoreBridge observability (BTC/fiat bridge, cross-chain, Omega777, sovereign stack) — read-only",
        "baseEnv": "KOREBRIDGE_API_URL",
        "baseDefault": "http://korenet-akskoreneet-korebridge.korenet.svc.cluster.local:8008",
        "errorTopic": "korenet-infrastructure-errors",
        "category": "infrastructure",
        "tools": [
            (
                "korebridge_getTransferStatus",
                "Get a BTC/fiat bridge transfer status.",
                "/api/bridge/btc-fiat/transfer/{transferId}/status",
                [("transferId", "path")],
            ),
            (
                "korebridge_getPendingTransfers",
                "List pending BTC/fiat bridge transfers.",
                "/api/bridge/btc-fiat/transfers/pending",
                [],
            ),
            (
                "korebridge_getAuditByTxid",
                "Get bridge audit by on-chain txid.",
                "/api/bridge/btc-fiat/audit/txid/{txid}",
                [("txid", "path")],
            ),
            (
                "korebridge_getAuditByUetr",
                "Get bridge audit by UETR.",
                "/api/bridge/btc-fiat/audit/uetr/{uetr}",
                [("uetr", "path")],
            ),
            (
                "korebridge_getChainExplorer",
                "Get cross-chain explorer info for a chain.",
                "/api/CrossChain/explorers/{chain}",
                [("chain", "path")],
            ),
            (
                "korebridge_getCrossChainHealth",
                "Get cross-chain health.",
                "/api/CrossChain/health",
                [],
            ),
            (
                "korebridge_getOmega777Nav",
                "Get Omega777 NAV.",
                "/api/v1/omega777/nav",
                [],
            ),
            (
                "korebridge_getOmega777RiskGate",
                "Get Omega777 risk-gate state.",
                "/api/v1/omega777/risk-gate",
                [],
            ),
            (
                "korebridge_getOmega777Status",
                "Get Omega777 status.",
                "/api/v1/omega777/status",
                [],
            ),
            (
                "korebridge_getSovereignStackStatus",
                "Get sovereign-stack status.",
                "/api/v1/sovereign-stack/status",
                [],
            ),
        ],
    },
    "koretradex": {
        "desc": "KoreTradeX observability (UETR/KoreID search + sync status) — read-only, no trade execution",
        "baseEnv": "KORETRADEX_API_URL",
        "baseDefault": "http://koretradex.default.svc.cluster.local:8080",
        "errorTopic": "korenet-settlement-errors",
        "category": "settlement",
        "tools": [
            (
                "koretradex_searchByUetr",
                "Search KoreTradeX by UETR.",
                "/api/v1/koretradex/uetr/search/{uetr}",
                [("uetr", "path")],
            ),
            (
                "koretradex_searchByKoreId",
                "Search KoreTradeX by KoreID.",
                "/api/v1/koretradex/uetr/search-by-kore-id/{koreId}",
                [("koreId", "path")],
            ),
            (
                "koretradex_getSyncStatusUetr",
                "Get KoreTradeX UETR sync status.",
                "/api/v1/koretradex/uetr/sync-status/uetr",
                [],
            ),
            (
                "koretradex_getSyncStatusLedger",
                "Get KoreTradeX ledger sync status.",
                "/api/v1/koretradex/uetr/sync-status/ledger",
                [],
            ),
        ],
    },
    "flashloan": {
        "desc": "FlashLoan observability (operation status, history, chain config, health) — read-only, no execution",
        "baseEnv": "FLASHLOAN_API_URL",
        "baseDefault": "http://flashloan.default.svc.cluster.local:8080",
        "errorTopic": "korenet-infrastructure-errors",
        "category": "infrastructure",
        "tools": [
            (
                "flashloan_getOperationStatus",
                "Get a flash-loan operation status by id.",
                "/api/v1/flashloan/{operationId}/status",
                [("operationId", "path")],
            ),
            (
                "flashloan_getHistory",
                "Get flash-loan operation history.",
                "/api/v1/flashloan/history",
                [],
            ),
            (
                "flashloan_getChainConfig",
                "Get flash-loan config for a chain.",
                "/api/v1/flashloan/config/{chain}",
                [("chain", "path")],
            ),
            (
                "flashloan_getHealth",
                "Get flash-loan module health.",
                "/api/v1/flashloan/health",
                [],
            ),
        ],
    },
    "onboarding": {
        "desc": "Bank/Nation onboarding observability (unified onboarding + nation provisioning/playbooks)",
        "baseEnv": "ONBOARDING_API_URL",
        "baseDefault": "http://korenet-api.default.svc.cluster.local:8080",
        "errorTopic": "korenet-infrastructure-errors",
        "category": "infrastructure",
        "tools": [
            (
                "onboarding_getCaseStatus",
                "Get an onboarding case status.",
                "/api/onboarding/{caseId}/status",
                [("caseId", "path")],
            ),
            (
                "onboarding_getPipelineKpis",
                "Get onboarding pipeline KPIs.",
                "/api/onboarding/pipeline/kpis",
                [],
            ),
            (
                "onboarding_getIntegrationHealth",
                "Get onboarding case integration health.",
                "/api/onboarding/{caseId}/integration-health",
                [("caseId", "path")],
            ),
            (
                "onboarding_getGoLiveReadiness",
                "Get onboarding case go-live readiness.",
                "/api/onboarding/{caseId}/go-live-readiness",
                [("caseId", "path")],
            ),
            (
                "onboarding_getMetrics",
                "Get onboarding metrics.",
                "/api/onboarding/metrics",
                [],
            ),
            (
                "onboarding_getPendingReview",
                "List onboarding cases pending review.",
                "/api/onboarding/pending-review",
                [],
            ),
            (
                "onboarding_getNationStatus",
                "Get nation onboarding status by tracking token.",
                "/api/nation/status/{trackingToken}",
                [("trackingToken", "path")],
            ),
            (
                "onboarding_getNationWorkflow",
                "Get nation onboarding workflow by application id.",
                "/api/nation/workflow/{applicationId}",
                [("applicationId", "path")],
            ),
            (
                "onboarding_getNationMetrics",
                "Get nation onboarding metrics.",
                "/api/nation/metrics",
                [],
            ),
            (
                "onboarding_listTenants",
                "List provisioned nation tenants.",
                "/api/nation/provisioning/tenants",
                [],
            ),
            (
                "onboarding_getTenant",
                "Get a provisioned nation tenant by id.",
                "/api/nation/provisioning/tenant/{tenantId}",
                [("tenantId", "path")],
            ),
            (
                "onboarding_getProvisioningDirectory",
                "Get the nation provisioning directory.",
                "/api/nation/provisioning/directory",
                [],
            ),
            (
                "onboarding_getPlaybook",
                "Get a nation onboarding playbook by id.",
                "/api/nation/playbooks/{playbookId}",
                [("playbookId", "path")],
            ),
        ],
    },
    "reconciliation": {
        "desc": "Credit reconciliation observability (credit-sync status/verify, uncredited transactions)",
        "baseEnv": "RECONCILIATION_API_URL",
        "baseDefault": "http://korevault-credit-reconciliation.default.svc.cluster.local:80",
        "errorTopic": "korenet-settlement-errors",
        "category": "settlement",
        "tools": [
            (
                "reconciliation_getCreditSyncStatus",
                "Get credit-sync reconciliation status.",
                "/api/CreditSync/status",
                [],
            ),
            (
                "reconciliation_verifyCreditSync",
                "Verify credit-sync for a transaction.",
                "/api/CreditSync/verify/{transactionId}",
                [("transactionId", "path")],
            ),
            (
                "reconciliation_getUncreditedTransactions",
                "List uncredited transactions.",
                "/api/EmergencyOverride/uncredited-transactions",
                [],
            ),
        ],
    },
    "fundstracker": {
        "desc": "Funds tracking & sight (SWIFT gpi trackers, account balance/statement, nostro) — read-only; reflects real feeds where connected, never fabricated",
        "baseEnv": "KORENET_API_URL",
        "baseDefault": "http://korenet-api.default.svc.cluster.local:8080",
        "errorTopic": "korenet-settlement-errors",
        "category": "settlement",
        "tools": [
            (
                "fundstracker_listSwiftTrackers",
                "List SWIFT gpi trackers (KoreNet SettlementTransactions view).",
                "/api/v1/swift/trackers",
                [],
            ),
            (
                "fundstracker_getSwiftTracker",
                "Get the SWIFT gpi tracker for a UETR.",
                "/api/v1/swift/trackers/{uetr}",
                [("uetr", "path")],
            ),
            (
                "fundstracker_getAccount",
                "Get an account by id.",
                "/api/Account/{accountId}",
                [("accountId", "path")],
            ),
            (
                "fundstracker_getAccountBalance",
                "Get an account balance.",
                "/api/Account/{accountId}/balance",
                [("accountId", "path")],
            ),
            (
                "fundstracker_getAccountTransactions",
                "Get account transactions.",
                "/api/Account/{accountId}/transactions",
                [("accountId", "path")],
            ),
            (
                "fundstracker_getAccountStatement",
                "Get an account statement.",
                "/api/Account/{accountId}/statement",
                [("accountId", "path")],
            ),
            (
                "fundstracker_listBanks",
                "List banks known to the account service.",
                "/api/Account/banks",
                [],
            ),
            (
                "fundstracker_listNostroAccounts",
                "List nostro accounts.",
                "/api/Nostro/accounts",
                [],
            ),
            (
                "fundstracker_getNostroBalance",
                "Get a nostro account balance.",
                "/api/Nostro/{nostroId}/balance",
                [("nostroId", "path")],
            ),
            (
                "fundstracker_getNostroStatement",
                "Get a nostro account statement.",
                "/api/Nostro/{nostroId}/statement",
                [("nostroId", "path")],
            ),
            (
                "fundstracker_getVaultNostroStatus",
                "Get institutional vault nostro status.",
                "/api/institutional/vaults/{vaultId}/nostro/status",
                [("vaultId", "path")],
            ),
            (
                "fundstracker_getStatementVariants",
                "List open-banking statement variants.",
                "/api/open-banking/statement/variants",
                [],
            ),
            (
                "fundstracker_listStatementBanks",
                "List open-banking statement banks.",
                "/api/open-banking/statement/banks",
                [],
            ),
        ],
    },
    "corebanking": {
        "desc": "Core-banking connector gateway observability (balance/transactions/status/nostro via bank connectors) — read-only; real only when a bank gateway is connected",
        "baseEnv": "COREBANKING_API_URL",
        "baseDefault": "http://corebanking-connectors.default.svc.cluster.local:8080",
        "errorTopic": "korenet-infrastructure-errors",
        "category": "infrastructure",
        "tools": [
            (
                "corebanking_getConnectorHealth",
                "Get a core-banking connector's health.",
                "/api/v1/gateway/core-banking/{connectorId}/health",
                [("connectorId", "path")],
            ),
            (
                "corebanking_discoverAccounts",
                "Discover accounts via a connector.",
                "/api/v1/gateway/core-banking/{connectorId}/api/v1/accounts/discover",
                [("connectorId", "path")],
            ),
            (
                "corebanking_getAccountBalance",
                "Get an account balance via a connector.",
                "/api/v1/gateway/core-banking/{connectorId}/api/v1/accounts/{accountId}/balance",
                [("connectorId", "path"), ("accountId", "path")],
            ),
            (
                "corebanking_getAccountTransactions",
                "Get account transactions via a connector.",
                "/api/v1/gateway/core-banking/{connectorId}/api/v1/accounts/{accountId}/transactions",
                [("connectorId", "path"), ("accountId", "path")],
            ),
            (
                "corebanking_getTransactionStatus",
                "Get a transaction status via a connector.",
                "/api/v1/gateway/core-banking/{connectorId}/api/v1/transactions/{transactionId}/status",
                [("connectorId", "path"), ("transactionId", "path")],
            ),
            (
                "corebanking_getTransactionArtifacts",
                "Get transaction artifacts (statements/confirmations) via a connector.",
                "/api/v1/gateway/core-banking/{connectorId}/api/v1/transactions/{transactionId}/artifacts",
                [("connectorId", "path"), ("transactionId", "path")],
            ),
            (
                "corebanking_getNostro",
                "Get a nostro account via a connector.",
                "/api/v1/gateway/core-banking/{connectorId}/api/v1/nostro/{nostroAccountId}",
                [("connectorId", "path"), ("nostroAccountId", "path")],
            ),
        ],
    },
    "railsync": {
        "desc": "RailSync observability incl. LIVE SWIFT gpi tracker, UETR status/orphans, ledger reconciliation, breaks, rail health",
        "baseEnv": "RAILSYNC_API_URL",
        "baseDefault": "http://railsync.default.svc.cluster.local:8080",
        "errorTopic": "korenet-settlement-errors",
        "category": "settlement",
        "tools": [
            (
                "railsync_getUetrTracker",
                "Get the live SWIFT gpi tracker for a UETR (external SWIFT network; "
                "fail-closed NOT_CONFIGURED when no gpi API key).",
                "/api/v1/railsync/uetr/{uetr}/tracker",
                [("uetr", "path")],
            ),
            (
                "railsync_getUetrStatus",
                "Get RailSync UETR status.",
                "/api/v1/railsync/uetr/{uetr}/status",
                [("uetr", "path")],
            ),
            (
                "railsync_getUetrOrphans",
                "List orphan UETRs (seen on rail, no internal match).",
                "/api/v1/railsync/uetr/orphans",
                [],
            ),
            (
                "railsync_getLedgerState",
                "Get ledger state for a KoreID.",
                "/api/v1/railsync/ledger/{koreId}/state",
                [("koreId", "path")],
            ),
            (
                "railsync_getLedgerReconciliation",
                "Get ledger reconciliation for a KoreID.",
                "/api/v1/railsync/ledger/{koreId}/reconciliation",
                [("koreId", "path")],
            ),
            (
                "railsync_getLedgerDivergent",
                "List divergent ledger records.",
                "/api/v1/railsync/ledger/divergent",
                [],
            ),
            (
                "railsync_getLedgerPending",
                "List pending ledger records.",
                "/api/v1/railsync/ledger/pending",
                [],
            ),
            (
                "railsync_getRestrictions",
                "Get restrictions for an entity.",
                "/api/v1/railsync/restrictions/{entityId}",
                [("entityId", "path")],
            ),
            (
                "railsync_getGbccRestrictions",
                "Get GBCC restrictions for a bank code.",
                "/api/v1/railsync/restrictions/gbcc/{bankCode}",
                [("bankCode", "path")],
            ),
            (
                "railsync_getPaymentRailSync",
                "Get rail-sync state for a payment id.",
                "/api/payments/{id}/rail-sync",
                [("id", "path")],
            ),
            ("railsync_listBreaks", "List reconciliation breaks.", "/api/breaks", []),
            (
                "railsync_getBreak",
                "Get a reconciliation break by id.",
                "/api/breaks/{id}",
                [("id", "path")],
            ),
            (
                "railsync_getObservabilityMetrics",
                "Get RailSync observability metrics.",
                "/api/rail-sync/observability/metrics",
                [],
            ),
            (
                "railsync_getRailHealth",
                "Get the rail-health dashboard.",
                "/api/rail-sync/observability/dashboard/rail-health",
                [],
            ),
            (
                "railsync_getBreaksAging",
                "Get the breaks-aging dashboard.",
                "/api/rail-sync/observability/dashboard/breaks-aging",
                [],
            ),
        ],
    },
    "stablecoin": {
        "desc": "Stablecoin & tokenization observability (coins, collateral, tokenized assets, money supply, DeFi stats)",
        "baseEnv": "FASTAPI_URL",
        "baseDefault": "http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000",
        "errorTopic": "korenet-infrastructure-errors",
        "category": "infrastructure",
        "tools": [
            (
                "stablecoin_getStatus",
                "Get stablecoin module status.",
                "/api/stablecoin/status",
                [],
            ),
            (
                "stablecoin_getOverview",
                "Get stablecoin overview.",
                "/api/stablecoin/overview",
                [],
            ),
            (
                "stablecoin_getMetrics",
                "Get stablecoin metrics.",
                "/api/stablecoin/metrics",
                [],
            ),
            ("stablecoin_listCoins", "List stablecoins.", "/api/stablecoin/coins", []),
            (
                "stablecoin_getCoin",
                "Get a stablecoin by symbol.",
                "/api/stablecoin/coins/{symbol}",
                [("symbol", "path")],
            ),
            (
                "stablecoin_getCollateralStatus",
                "Get stablecoin collateral status.",
                "/api/stablecoin/collateral/status",
                [],
            ),
            (
                "stablecoin_listTokenizationAssets",
                "List tokenized assets.",
                "/api/stablecoin/tokenization/assets",
                [],
            ),
            (
                "stablecoin_getTokenizationAsset",
                "Get a tokenized asset by token id.",
                "/api/stablecoin/tokenization/assets/{token_id}",
                [("token_id", "path")],
            ),
            (
                "stablecoin_getMoneySupplyStatus",
                "Get money-supply status.",
                "/api/stablecoin/moneysupply/status",
                [],
            ),
            (
                "stablecoin_getDefiStats",
                "Get DeFi stats.",
                "/api/stablecoin/defi/stats",
                [],
            ),
        ],
    },
    "onekore": {
        "desc": "OneKore / One-KoreNet observability (networks, sovereign layers, global corridors, participants, bridges)",
        "baseEnv": "FASTAPI_URL",
        "baseDefault": "http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000",
        "errorTopic": "korenet-infrastructure-errors",
        "category": "infrastructure",
        "tools": [
            ("onekore_getStatus", "Get OneKore status.", "/api/onekore/status", []),
            (
                "onekore_getOverview",
                "Get OneKore overview.",
                "/api/onekore/overview",
                [],
            ),
            ("onekore_getMetrics", "Get OneKore metrics.", "/api/onekore/metrics", []),
            (
                "onekore_listNetworks",
                "List OneKore networks.",
                "/api/onekore/networks",
                [],
            ),
            (
                "onekore_getNetwork",
                "Get a OneKore network by id.",
                "/api/onekore/networks/{network_id}",
                [("network_id", "path")],
            ),
            (
                "onekore_getSovereignLayers",
                "Get OneKore sovereign layers.",
                "/api/onekore/sovereign/layers",
                [],
            ),
            (
                "onekore_getGlobalCorridors",
                "Get OneKore global corridors.",
                "/api/onekore/corridors/global",
                [],
            ),
            (
                "onekore_getParticipants",
                "List OneKore participants.",
                "/api/onekore/participants",
                [],
            ),
            (
                "onekore_getOneDashboardStatus",
                "Get OneKore one-dashboard status.",
                "/api/onekore/one-dashboard/status",
                [],
            ),
            (
                "onekore_getUniversalBridges",
                "Get OneKore universal bridges.",
                "/api/onekore/universal/bridges",
                [],
            ),
        ],
    },
    "governance": {
        "desc": "Governance dashboard observability (proposals, votes, validators, DAO status, policies, compliance rules)",
        "baseEnv": "FASTAPI_URL",
        "baseDefault": "http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000",
        "errorTopic": "korenet-compliance-errors",
        "category": "compliance",
        "tools": [
            (
                "governance_getStatus",
                "Get governance status.",
                "/api/governance-dashboard/status",
                [],
            ),
            (
                "governance_getOverview",
                "Get governance overview.",
                "/api/governance-dashboard/overview",
                [],
            ),
            (
                "governance_getMetrics",
                "Get governance metrics.",
                "/api/governance-dashboard/metrics",
                [],
            ),
            (
                "governance_listProposals",
                "List governance proposals.",
                "/api/governance-dashboard/proposals",
                [],
            ),
            (
                "governance_getProposal",
                "Get a governance proposal by id.",
                "/api/governance-dashboard/proposals/{proposal_id}",
                [("proposal_id", "path")],
            ),
            (
                "governance_getVotes",
                "Get governance votes.",
                "/api/governance-dashboard/votes",
                [],
            ),
            (
                "governance_getValidators",
                "Get governance validators.",
                "/api/governance-dashboard/validators",
                [],
            ),
            (
                "governance_getDaoStatus",
                "Get DAO status.",
                "/api/governance-dashboard/dao/status",
                [],
            ),
            (
                "governance_getPolicies",
                "Get governance policies.",
                "/api/governance-dashboard/policies",
                [],
            ),
            (
                "governance_getComplianceRules",
                "Get governance compliance rules.",
                "/api/governance-dashboard/compliance/rules",
                [],
            ),
            (
                "governance_getReportingSummary",
                "Get governance reporting summary.",
                "/api/governance-dashboard/reporting/summary",
                [],
            ),
        ],
    },
    "ledger": {
        "desc": "Ledger dashboard observability (layers, recent entries, finality, truth state, BALKC, audit log)",
        "baseEnv": "FASTAPI_URL",
        "baseDefault": "http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000",
        "errorTopic": "korenet-settlement-errors",
        "category": "settlement",
        "tools": [
            (
                "ledger_getStatus",
                "Get ledger status.",
                "/api/ledger-dashboard/status",
                [],
            ),
            (
                "ledger_getOverview",
                "Get ledger overview.",
                "/api/ledger-dashboard/overview",
                [],
            ),
            (
                "ledger_getMetrics",
                "Get ledger metrics.",
                "/api/ledger-dashboard/metrics",
                [],
            ),
            (
                "ledger_getLayers",
                "List ledger layers.",
                "/api/ledger-dashboard/layers",
                [],
            ),
            (
                "ledger_getLayer",
                "Get a ledger layer by id.",
                "/api/ledger-dashboard/layers/{layer_id}",
                [("layer_id", "path")],
            ),
            (
                "ledger_getRecentEntries",
                "Get recent ledger entries.",
                "/api/ledger-dashboard/entries/recent",
                [],
            ),
            (
                "ledger_getFinalityStatus",
                "Get ledger finality status.",
                "/api/ledger-dashboard/finality/status",
                [],
            ),
            (
                "ledger_getTruthState",
                "Get ledger truth state.",
                "/api/ledger-dashboard/truth/state",
                [],
            ),
            (
                "ledger_getBalkcStatus",
                "Get BALKC ledger status.",
                "/api/ledger-dashboard/balkc/status",
                [],
            ),
            (
                "ledger_getCoreHealth",
                "Get ledger core health.",
                "/api/ledger-dashboard/core/health",
                [],
            ),
            (
                "ledger_getAuditLog",
                "Get ledger audit log.",
                "/api/ledger-dashboard/audit/log",
                [],
            ),
            (
                "ledger_getReportingSnapshot",
                "Get ledger reporting snapshot.",
                "/api/ledger-dashboard/reporting/snapshot",
                [],
            ),
        ],
    },
    "bank": {
        "desc": "Bank dashboard observability (banks, correspondents, nostro coverage, connectivity, onboarding queue)",
        "baseEnv": "FASTAPI_URL",
        "baseDefault": "http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000",
        "errorTopic": "korenet-settlement-errors",
        "category": "settlement",
        "tools": [
            (
                "bank_getStatus",
                "Get bank dashboard status.",
                "/api/bank-dashboard/status",
                [],
            ),
            (
                "bank_getOverview",
                "Get bank dashboard overview.",
                "/api/bank-dashboard/overview",
                [],
            ),
            (
                "bank_getMetrics",
                "Get bank dashboard metrics.",
                "/api/bank-dashboard/metrics",
                [],
            ),
            ("bank_listBanks", "List banks.", "/api/bank-dashboard/banks", []),
            (
                "bank_getBank",
                "Get a bank by code.",
                "/api/bank-dashboard/banks/{bank_code}",
                [("bank_code", "path")],
            ),
            (
                "bank_listCorrespondents",
                "List correspondent banks.",
                "/api/bank-dashboard/correspondents",
                [],
            ),
            (
                "bank_getOnboardingQueue",
                "Get bank onboarding queue.",
                "/api/bank-dashboard/onboarding/queue",
                [],
            ),
            (
                "bank_getConnectivityStatus",
                "Get bank connectivity status.",
                "/api/bank-dashboard/connectivity/status",
                [],
            ),
            (
                "bank_getNostroCoverage",
                "Get nostro coverage.",
                "/api/bank-dashboard/nostro/coverage",
                [],
            ),
            (
                "bank_getRecentTransactions",
                "Get recent bank transactions.",
                "/api/bank-dashboard/transactions/recent",
                [],
            ),
        ],
    },
    "blockchainmonitor": {
        "desc": "Blockchain monitor observability (chains, blocks, pending tx, alerts, node/bridge status, contract monitor)",
        "baseEnv": "FASTAPI_URL",
        "baseDefault": "http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000",
        "errorTopic": "korenet-infrastructure-errors",
        "category": "infrastructure",
        "tools": [
            (
                "blockchainmonitor_getStatus",
                "Get blockchain monitor status.",
                "/api/blockchain-monitor/status",
                [],
            ),
            (
                "blockchainmonitor_getOverview",
                "Get blockchain monitor overview.",
                "/api/blockchain-monitor/overview",
                [],
            ),
            (
                "blockchainmonitor_getMetrics",
                "Get blockchain monitor metrics.",
                "/api/blockchain-monitor/metrics",
                [],
            ),
            (
                "blockchainmonitor_listChains",
                "List monitored chains.",
                "/api/blockchain-monitor/chains",
                [],
            ),
            (
                "blockchainmonitor_getChain",
                "Get a chain by id.",
                "/api/blockchain-monitor/chains/{chain_id}",
                [("chain_id", "path")],
            ),
            (
                "blockchainmonitor_getChainBlocks",
                "Get recent blocks for a chain.",
                "/api/blockchain-monitor/chains/{chain_id}/blocks",
                [("chain_id", "path")],
            ),
            (
                "blockchainmonitor_getPendingTransactions",
                "List pending transactions.",
                "/api/blockchain-monitor/transactions/pending",
                [],
            ),
            (
                "blockchainmonitor_getTransaction",
                "Get a transaction by hash.",
                "/api/blockchain-monitor/transactions/{tx_hash}",
                [("tx_hash", "path")],
            ),
            (
                "blockchainmonitor_getAlerts",
                "Get blockchain alerts.",
                "/api/blockchain-monitor/alerts",
                [],
            ),
            (
                "blockchainmonitor_getNodesStatus",
                "Get node status.",
                "/api/blockchain-monitor/nodes/status",
                [],
            ),
            (
                "blockchainmonitor_getBridgesStatus",
                "Get bridge status.",
                "/api/blockchain-monitor/bridges/status",
                [],
            ),
            (
                "blockchainmonitor_getContractMonitor",
                "Get smart-contract monitor.",
                "/api/blockchain-monitor/smart-contracts/monitor",
                [],
            ),
        ],
    },
    "compliance": {
        "desc": "Compliance dashboard observability (cases, AML alerts, KYC, sanctions screening, regulatory filings, audit trail, risk)",
        "baseEnv": "FASTAPI_URL",
        "baseDefault": "http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000",
        "errorTopic": "korenet-compliance-errors",
        "category": "compliance",
        "tools": [
            (
                "compliance_getStatus",
                "Get compliance status.",
                "/api/compliance-dashboard/status",
                [],
            ),
            (
                "compliance_getOverview",
                "Get compliance overview.",
                "/api/compliance-dashboard/overview",
                [],
            ),
            (
                "compliance_getMetrics",
                "Get compliance metrics.",
                "/api/compliance-dashboard/metrics",
                [],
            ),
            (
                "compliance_listCases",
                "List compliance cases.",
                "/api/compliance-dashboard/cases",
                [],
            ),
            (
                "compliance_getCase",
                "Get a compliance case by id.",
                "/api/compliance-dashboard/cases/{case_id}",
                [("case_id", "path")],
            ),
            (
                "compliance_getAmlAlerts",
                "Get AML alerts.",
                "/api/compliance-dashboard/aml/alerts",
                [],
            ),
            (
                "compliance_getKycStatus",
                "Get KYC status.",
                "/api/compliance-dashboard/kyc/status",
                [],
            ),
            (
                "compliance_getSanctionsScreening",
                "Get sanctions screening.",
                "/api/compliance-dashboard/sanctions/screening",
                [],
            ),
            (
                "compliance_getRegulatoryFilings",
                "Get regulatory filings.",
                "/api/compliance-dashboard/regulatory/filings",
                [],
            ),
            (
                "compliance_getAuditTrail",
                "Get compliance audit trail.",
                "/api/compliance-dashboard/audit/trail",
                [],
            ),
            (
                "compliance_getRiskOverview",
                "Get compliance risk overview.",
                "/api/compliance-dashboard/risk/overview",
                [],
            ),
        ],
    },
    "forex": {
        "desc": "FX dashboard observability (rates, pairs, history, corridors, open orders)",
        "baseEnv": "FASTAPI_URL",
        "baseDefault": "http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000",
        "errorTopic": "korenet-settlement-errors",
        "category": "settlement",
        "tools": [
            ("forex_getStatus", "Get FX dashboard status.", "/api/forex/status", []),
            ("forex_getOverview", "Get FX overview.", "/api/forex/overview", []),
            ("forex_getMetrics", "Get FX metrics.", "/api/forex/metrics", []),
            ("forex_getRates", "Get FX rates.", "/api/forex/rates", []),
            (
                "forex_getRatesForBase",
                "Get FX rates for a base currency.",
                "/api/forex/rates/{base}",
                [("base", "path")],
            ),
            ("forex_listPairs", "List FX pairs.", "/api/forex/pairs", []),
            (
                "forex_getPair",
                "Get an FX pair.",
                "/api/forex/pairs/{pair}",
                [("pair", "path")],
            ),
            (
                "forex_getPairHistory",
                "Get FX pair history.",
                "/api/forex/pairs/{pair}/history",
                [("pair", "path")],
            ),
            ("forex_getCorridors", "Get FX corridors.", "/api/forex/corridors", []),
            (
                "forex_getCorridorRates",
                "Get rates for an FX corridor.",
                "/api/forex/corridors/{corridor_id}/rates",
                [("corridor_id", "path")],
            ),
            (
                "forex_getOpenOrders",
                "Get open FX orders.",
                "/api/forex/orders/open",
                [],
            ),
        ],
    },
    "koreaudit": {
        "desc": "KoreAudit observability (audit trail, alerts, reports, merkle verify, scribe status)",
        "baseEnv": "FASTAPI_URL",
        "baseDefault": "http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000",
        "errorTopic": "korenet-compliance-errors",
        "category": "compliance",
        "tools": [
            (
                "koreaudit_getStatus",
                "Get KoreAudit status.",
                "/api/koreaudit/status",
                [],
            ),
            (
                "koreaudit_getOverview",
                "Get KoreAudit overview.",
                "/api/koreaudit/overview",
                [],
            ),
            (
                "koreaudit_getMetrics",
                "Get KoreAudit metrics.",
                "/api/koreaudit/metrics",
                [],
            ),
            ("koreaudit_getTrail", "Get the audit trail.", "/api/koreaudit/trail", []),
            (
                "koreaudit_getTrailEvent",
                "Get an audit trail event by id.",
                "/api/koreaudit/trail/{event_id}",
                [("event_id", "path")],
            ),
            ("koreaudit_getAlerts", "Get audit alerts.", "/api/koreaudit/alerts", []),
            (
                "koreaudit_getAlert",
                "Get an audit alert by id.",
                "/api/koreaudit/alerts/{alert_id}",
                [("alert_id", "path")],
            ),
            (
                "koreaudit_getReports",
                "List audit reports.",
                "/api/koreaudit/reports",
                [],
            ),
            (
                "koreaudit_getReport",
                "Get an audit report by id.",
                "/api/koreaudit/reports/{report_id}",
                [("report_id", "path")],
            ),
            (
                "koreaudit_verifyMerkle",
                "Verify the audit merkle root.",
                "/api/koreaudit/merkle/verify",
                [],
            ),
            (
                "koreaudit_getScribeStatus",
                "Get the Scribe status.",
                "/api/koreaudit/scribe/status",
                [],
            ),
        ],
    },
    "korehq": {
        "desc": "KoreHQ observability (mission status, agent fleet, sovereign stack, global corridors)",
        "baseEnv": "FASTAPI_URL",
        "baseDefault": "http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000",
        "errorTopic": "korenet-infrastructure-errors",
        "category": "infrastructure",
        "tools": [
            ("korehq_getStatus", "Get KoreHQ status.", "/api/korehq/status", []),
            ("korehq_getOverview", "Get KoreHQ overview.", "/api/korehq/overview", []),
            ("korehq_getMetrics", "Get KoreHQ metrics.", "/api/korehq/metrics", []),
            (
                "korehq_getMissionStatus",
                "Get mission status.",
                "/api/korehq/mission/status",
                [],
            ),
            (
                "korehq_getAgentsFleet",
                "Get the agent fleet.",
                "/api/korehq/agents/fleet",
                [],
            ),
            (
                "korehq_getAgentStatus",
                "Get an agent status by id.",
                "/api/korehq/agents/{agent_id}/status",
                [("agent_id", "path")],
            ),
            (
                "korehq_getSovereignStack",
                "Get the sovereign stack view.",
                "/api/korehq/sovereign/stack",
                [],
            ),
            (
                "korehq_getGlobalCorridors",
                "Get global corridors.",
                "/api/korehq/global/corridors",
                [],
            ),
        ],
    },
    "korenation": {
        "desc": "KoreNation observability (jurisdictions, citizens, services, global passport, sovereignty score)",
        "baseEnv": "FASTAPI_URL",
        "baseDefault": "http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000",
        "errorTopic": "korenet-infrastructure-errors",
        "category": "infrastructure",
        "tools": [
            (
                "korenation_getStatus",
                "Get KoreNation status.",
                "/api/korenation/status",
                [],
            ),
            (
                "korenation_getOverview",
                "Get KoreNation overview.",
                "/api/korenation/overview",
                [],
            ),
            (
                "korenation_getMetrics",
                "Get KoreNation metrics.",
                "/api/korenation/metrics",
                [],
            ),
            (
                "korenation_listJurisdictions",
                "List jurisdictions.",
                "/api/korenation/jurisdictions",
                [],
            ),
            (
                "korenation_getJurisdiction",
                "Get a jurisdiction by code.",
                "/api/korenation/jurisdictions/{code}",
                [("code", "path")],
            ),
            (
                "korenation_listCitizens",
                "List citizens.",
                "/api/korenation/citizens",
                [],
            ),
            (
                "korenation_getCitizen",
                "Get a citizen by id.",
                "/api/korenation/citizens/{citizen_id}",
                [("citizen_id", "path")],
            ),
            (
                "korenation_listServices",
                "List services.",
                "/api/korenation/services",
                [],
            ),
            (
                "korenation_getGlobalPassportStatus",
                "Get global passport status.",
                "/api/korenation/global-passport/status",
                [],
            ),
            (
                "korenation_getSovereigntyScore",
                "Get sovereignty score.",
                "/api/korenation/sovereignty/score",
                [],
            ),
        ],
    },
    "lickdashboard": {
        "desc": "LICK ledger dashboard observability (signatures, registries, entities, chain status, manifest)",
        "baseEnv": "FASTAPI_URL",
        "baseDefault": "http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000",
        "errorTopic": "korenet-vault-errors",
        "category": "vault",
        "tools": [
            (
                "lickdashboard_getStatus",
                "Get LICK dashboard status.",
                "/api/lick-dashboard/status",
                [],
            ),
            (
                "lickdashboard_getOverview",
                "Get LICK overview.",
                "/api/lick-dashboard/overview",
                [],
            ),
            (
                "lickdashboard_getMetrics",
                "Get LICK metrics.",
                "/api/lick-dashboard/metrics",
                [],
            ),
            (
                "lickdashboard_getRecentSignatures",
                "Get recent LICK signatures.",
                "/api/lick-dashboard/signatures/recent",
                [],
            ),
            (
                "lickdashboard_getSignature",
                "Get a LICK signature by id.",
                "/api/lick-dashboard/signatures/{sig_id}",
                [("sig_id", "path")],
            ),
            (
                "lickdashboard_listRegistries",
                "List LICK registries.",
                "/api/lick-dashboard/registries",
                [],
            ),
            (
                "lickdashboard_getRegistry",
                "Get a LICK registry by id.",
                "/api/lick-dashboard/registries/{registry_id}",
                [("registry_id", "path")],
            ),
            (
                "lickdashboard_getEntities",
                "List LICK entities.",
                "/api/lick-dashboard/entities",
                [],
            ),
            (
                "lickdashboard_getChainStatus",
                "Get LICK chain status.",
                "/api/lick-dashboard/chain/status",
                [],
            ),
            (
                "lickdashboard_getSovereignManifest",
                "Get the LICK sovereign manifest.",
                "/api/lick-dashboard/sovereign/manifest",
                [],
            ),
        ],
    },
    "omniview": {
        "desc": "OmniView unified observability (fleet/payments/settlement/corridors panoramas, live alerts, incidents, SLA, sentinel)",
        "baseEnv": "FASTAPI_URL",
        "baseDefault": "http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000",
        "errorTopic": "korenet-infrastructure-errors",
        "category": "infrastructure",
        "tools": [
            ("omniview_getStatus", "Get OmniView status.", "/api/omniview/status", []),
            (
                "omniview_getOverview",
                "Get OmniView overview.",
                "/api/omniview/overview",
                [],
            ),
            (
                "omniview_getMetrics",
                "Get OmniView metrics.",
                "/api/omniview/metrics",
                [],
            ),
            (
                "omniview_getFleetPanorama",
                "Get the fleet panorama.",
                "/api/omniview/fleet/panorama",
                [],
            ),
            (
                "omniview_getFleetPods",
                "Get fleet pods.",
                "/api/omniview/fleet/pods",
                [],
            ),
            (
                "omniview_getFleetNodes",
                "Get fleet nodes.",
                "/api/omniview/fleet/nodes",
                [],
            ),
            (
                "omniview_getPaymentsPanorama",
                "Get the payments panorama.",
                "/api/omniview/payments/panorama",
                [],
            ),
            (
                "omniview_getSettlementPanorama",
                "Get the settlement panorama.",
                "/api/omniview/settlement/panorama",
                [],
            ),
            (
                "omniview_getCorridorsPanorama",
                "Get the corridors panorama.",
                "/api/omniview/corridors/panorama",
                [],
            ),
            (
                "omniview_getLiveAlerts",
                "Get live alerts.",
                "/api/omniview/alerts/live",
                [],
            ),
            (
                "omniview_getActiveIncidents",
                "Get active incidents.",
                "/api/omniview/incidents/active",
                [],
            ),
            (
                "omniview_getSlaPanorama",
                "Get the SLA panorama.",
                "/api/omniview/sla/panorama",
                [],
            ),
            (
                "omniview_getSentinelOverview",
                "Get the Sentinel overview.",
                "/api/omniview/sentinel/overview",
                [],
            ),
        ],
    },
}

# ---------------------------------------------------------------------------
# Shared file bodies
# ---------------------------------------------------------------------------
PKG = """{{
  "name": "mcp-{name}-server",
  "version": "1.0.0",
  "description": "KoreNet MCP server \\u2014 {desc}",
  "main": "dist/index.js",
  "scripts": {{
    "build": "tsc",
    "start": "node dist/index.js",
    "lint": "eslint src --ext .ts",
    "test": "jest --passWithNoTests",
    "typecheck": "tsc --noEmit"
  }},
  "dependencies": {{
    "@azure/identity": "^4.4.1",
    "@azure/service-bus": "^7.9.5",
    "@modelcontextprotocol/sdk": "^1.10.2",
    "express": "^4.19.2",
    "uuid": "^10.0.0",
    "zod": "^3.23.8"
  }},
  "devDependencies": {{
    "@types/express": "^4.17.21",
    "@types/node": "^20.14.10",
    "@types/uuid": "^10.0.0",
    "@typescript-eslint/eslint-plugin": "^7.16.0",
    "@typescript-eslint/parser": "^7.16.0",
    "eslint": "^8.57.0",
    "jest": "^29.7.0",
    "ts-jest": "^29.2.3",
    "ts-node": "^10.9.2",
    "typescript": "^5.5.3"
  }},
  "engines": {{ "node": ">=20" }}
}}
"""

TSCONFIG = """{
  "compilerOptions": {
    "target": "ES2022",
    "module": "commonjs",
    "lib": ["ES2022"],
    "outDir": "./dist",
    "rootDir": "./src",
    "strict": true,
    "esModuleInterop": true,
    "skipLibCheck": true,
    "forceConsistentCasingInFileNames": true,
    "resolveJsonModule": true,
    "declaration": true,
    "declarationMap": true,
    "sourceMap": true
  },
  "include": ["src/**/*"],
  "exclude": ["node_modules", "dist", "**/*.test.ts"]
}
"""

ESLINT = """{
  "root": true,
  "parser": "@typescript-eslint/parser",
  "plugins": ["@typescript-eslint"],
  "extends": ["eslint:recommended", "plugin:@typescript-eslint/recommended"],
  "parserOptions": { "ecmaVersion": 2022, "sourceType": "module", "project": "./tsconfig.json" },
  "env": { "es2022": true, "node": true, "jest": true }
}
"""

DOCKERIGNORE = "node_modules\n*.map\ndist/*.d.ts\n"

DOCKERFILE = """FROM node:20-alpine AS builder
WORKDIR /app
ENV NODE_OPTIONS=--max-old-space-size=4096
COPY package*.json ./
RUN npm install --ignore-scripts
COPY tsconfig.json ./
COPY src/ ./src/
RUN npm run build

FROM node:20-alpine AS runtime
LABEL org.opencontainers.image.description="KoreNet MCP {name} server (read-only)"
RUN addgroup -S mcpgroup && adduser -S mcpuser -G mcpgroup
WORKDIR /app
COPY package*.json ./
RUN npm install --omit=dev --ignore-scripts && npm cache clean --force
COPY --from=builder /app/dist ./dist
USER mcpuser
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \\
  CMD wget -qO- http://localhost:8080/health || exit 1
CMD ["node", "dist/index.js"]
"""

TOOL_FAILURE = (
    "type ErrorWithDetails = Error & { cause?: unknown; code?: unknown; status?: unknown; statusCode?: unknown };\n"
    "export type SerializedToolError = { name: string; message: string; code?: unknown; status?: unknown; statusCode?: unknown };\n"
    "export function serializeToolErrorChain(error: unknown): SerializedToolError[] { const chain: SerializedToolError[] = []; const seen = new Set<unknown>(); let current: unknown = error; for (let depth = 0; depth < 12; depth += 1) { if (current == null || seen.has(current)) break; seen.add(current); if (!(current instanceof Error)) { chain.push({ name: typeof current, message: String(current) }); break; } const item = current as ErrorWithDetails; chain.push({ name: current.name || 'Error', message: current.message || current.name || 'Unknown tool error', ...(item.code !== undefined ? { code: item.code } : {}), ...(item.status !== undefined ? { status: item.status } : {}), ...(item.statusCode !== undefined ? { statusCode: item.statusCode } : {}) }); current = item.cause; } return chain; }\n"
    "export function createToolFailureResult(operation: string, correlationId: string, context: Record<string, unknown>, error: unknown) { const chain = serializeToolErrorChain(error); const primary = chain[0] ?? { name: 'Error', message: 'Unknown tool error' }; return { isError: true as const, content: [{ type: 'text' as const, text: JSON.stringify({ success: false, status: 'ERROR', operation, correlationId, ...context, message: primary.message, error: primary, innerError: chain[1] ?? null, innerExceptionChain: chain.slice(1) }) }] }; }\n"
)

INDEX_TS = r"""/**
 * KoreNet config-driven read-only MCP server.
 *
 * Loads its tool set from ./tools.json. Every tool is a READ-ONLY HTTP GET
 * against a real backend route. There is NO write/execute surface: the server
 * can only issue HTTP GET (fail-closed). Errors route to Service Bus.
 */
import { DefaultAzureCredential } from '@azure/identity';
import { ServiceBusClient } from '@azure/service-bus';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import express from 'express';
import type { Request, Response } from 'express';
import { v4 as uuidv4 } from 'uuid';
import { z } from 'zod';
import { createToolFailureResult } from './toolFailureResult.js';
import cfg from './tools.json';

type ToolParam = { name: string; in: 'path' | 'query'; required?: boolean };
type ToolDef = { name: string; description: string; path: string; params?: ToolParam[] };
type ServiceConfig = {
  service: string; baseEnv: string; baseDefault: string; errorTopic: string; category: string; tools: ToolDef[];
};
type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

const CFG = cfg as ServiceConfig;
const SERVICE_NAME = `mcp-${CFG.service}-server`;
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = CFG.errorTopic;
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);
const API_BASE = (process.env[CFG.baseEnv] ?? CFG.baseDefault).replace(/\/+$/, '');
const HTTP_TIMEOUT_MS = parseInt(process.env['HTTP_TIMEOUT_MS'] ?? '15000', 10);
const API_TOKEN = process.env['API_TOKEN'] ?? process.env['JWT_BEARER'] ?? process.env['KORENET_PROD_TOKEN'] ?? '';

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;
const SAFE = /^[A-Za-z0-9_.:-]{1,128}$/;

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(JSON.stringify({ timestamp: new Date().toISOString(), source: SERVICE_NAME, correlationId, severity, message, ...(data !== undefined ? { data } : {}) }) + '\n');
}

async function routeError(correlationId: string, errorCode: string, message: string, context?: unknown): Promise<void> {
  log(correlationId, 'HIGH', message, { errorCode, topic: ERROR_TOPIC, context });
  if (!serviceBusClient) return;
  const sender = serviceBusClient.createSender(ERROR_TOPIC);
  try {
    await sender.sendMessages({
      body: { correlationId, severity: 'HIGH', source: SERVICE_NAME, timestamp: new Date().toISOString(), error: { code: errorCode, message, category: CFG.category }, context },
      contentType: 'application/json', correlationId,
      applicationProperties: { severity: 'HIGH', source: SERVICE_NAME, errorCode },
    });
  } catch (err: unknown) {
    log(correlationId, 'HIGH', 'Error routing publish failed', { errorCode, message: err instanceof Error ? err.message : String(err) });
  } finally {
    await sender.close();
  }
}

async function httpGet(path: string, correlationId: string): Promise<{ status: number; body: unknown }> {
  const url = `${API_BASE}${path}`;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), HTTP_TIMEOUT_MS);
  try {
    const headers: Record<string, string> = { Accept: 'application/json', 'x-correlation-id': correlationId };
    if (API_TOKEN) headers['Authorization'] = `Bearer ${API_TOKEN}`;
    const res = await fetch(url, { method: 'GET', headers, signal: controller.signal });
    const text = await res.text();
    let body: unknown = text;
    try { body = text ? JSON.parse(text) : null; } catch { /* keep raw */ }
    if (res.status >= 400) throw new Error(`GET ${path} -> HTTP ${res.status}${typeof body === 'string' ? `: ${body.slice(0, 300)}` : ''}`);
    return { status: res.status, body };
  } finally {
    clearTimeout(timer);
  }
}

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const tool = (mcpServer.tool as any).bind(mcpServer);
  for (const t of CFG.tools) {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const shape: Record<string, any> = { correlationId: z.string().uuid().optional() };
    for (const p of t.params ?? []) shape[p.name] = p.required === false ? z.string().optional() : z.string().min(1);
    tool(t.name, `${t.description} READ-ONLY.`, shape, async (args: Record<string, string | undefined>) => {
      const corr = args.correlationId ?? uuidv4();
      try {
        let path = t.path;
        const query = new URLSearchParams();
        for (const p of t.params ?? []) {
          const v = args[p.name];
          if (p.in === 'path') {
            if (!v || !SAFE.test(v)) throw new Error(`Invalid path param '${p.name}': must match ${SAFE.source}`);
            path = path.replace(`{${p.name}}`, encodeURIComponent(v));
          } else if (v !== undefined && v !== '') {
            query.append(p.name, v);
          }
        }
        const qs = query.toString();
        const r = await httpGet(`${path}${qs ? `?${qs}` : ''}`, corr);
        log(corr, 'LOW', t.name);
        return { content: [{ type: 'text' as const, text: JSON.stringify({ correlationId: corr, status: r.status, data: r.body }) }] };
      } catch (err: unknown) {
        const message = err instanceof Error ? err.message : String(err);
        await routeError(corr, `${t.name.toUpperCase()}_FAILED`, `${t.name} failed: ${message}`);
        return createToolFailureResult(t.name, corr, {}, err);
      }
    });
  }
  return mcpServer;
}

function isInitializeRequestBody(body: unknown): boolean {
  if (Array.isArray(body)) return body.some(isInitializeRequestBody);
  if (body === null || typeof body !== 'object') return false;
  return (body as { method?: unknown }).method === 'initialize';
}

async function handleMcpHttpRequest(sessions: Map<string, StatefulMcpSession>, req: Request, res: Response): Promise<void> {
  const sessionId = req.header('mcp-session-id');
  let session: StatefulMcpSession | undefined;
  if (sessionId) {
    session = sessions.get(sessionId);
    if (!session) { res.status(404).json({ jsonrpc: '2.0', error: { code: -32001, message: 'Session not found' }, id: null }); return; }
  } else if (req.method === 'POST' && isInitializeRequestBody(req.body)) {
    const server = createMcpServer();
    const transport = new StreamableHTTPServerTransport({
      sessionIdGenerator: () => uuidv4(),
      onsessioninitialized: (id) => { sessions.set(id, { server, transport }); },
      onsessionclosed: (id) => { sessions.delete(id); },
    });
    transport.onclose = () => { if (transport.sessionId) sessions.delete(transport.sessionId); };
    session = { server, transport };
    try { await server.connect(transport); }
    catch { sessions.delete(transport.sessionId ?? ''); await transport.close().catch(() => undefined); res.status(500).json({ jsonrpc: '2.0', error: { code: -32603, message: 'Internal error' }, id: null }); return; }
  } else {
    res.status(400).json({ jsonrpc: '2.0', error: { code: -32000, message: 'Bad Request: Mcp-Session-Id header is required' }, id: null });
    return;
  }
  await session.transport.handleRequest(req, res, req.body);
}

const app = express();
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, apiBase: API_BASE, timestamp: new Date().toISOString() }));
app.get('/readyz', (_req, res) => res.status(200).json({ status: 'ready', service: SERVICE_NAME }));

async function main(): Promise<void> {
  const httpEnabled = process.env['MCP_HTTP_ENABLED'] === 'true';
  if (httpEnabled) {
    app.use(express.json());
    const sessions = new Map<string, StatefulMcpSession>();
    app.all('/mcp', async (req, res, next) => { try { await handleMcpHttpRequest(sessions, req, res); } catch (err: unknown) { next(err); } });
  } else {
    const server = createMcpServer();
    await server.connect(new StdioServerTransport());
  }
  app.listen(PORT, () => log('startup', 'LOW', `Health server listening on :${PORT}${httpEnabled ? ' (MCP HTTP at /mcp)' : ''}`));
  log('startup', 'LOW', `${SERVICE_NAME} started (apiBase=${API_BASE}, tools=${CFG.tools.length})`);
}

main().catch((err: unknown) => {
  log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`);
  process.exit(1);
});
"""


def write(path: str, content: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(content)


# ---------------------------------------------------------------------------
# Kubernetes deploy manifest emitter (deploy-readiness for the gated pipeline)
# ---------------------------------------------------------------------------
K8S_NAMESPACE = "korenet-copilot"
K8S_TENANT_ID = "c44685be-fd01-4433-a3b6-c46d3e11b82c"
K8S_IMAGE_TAG = "7.7.7"


def _k8s_manifest() -> str:
    head = f"""# =============================================================================
# KoreNet read-only MCP fleet - Kubernetes manifests (GENERATED)
#
# Generated by Scripts/scaffold_readonly_mcp_servers.py - DO NOT EDIT BY HAND.
# {len(SERVICES)} read-only MCP servers. All run non-root, read-only root FS, drop ALL
# caps, resource-limited, expose /healthz (liveness) + /readyz (readiness), and are
# reached on per-server korenet.cloud subdomains via nginx + wildcard TLS.
#
# Prerequisites (operator, one-time, out-of-band):
#   1. UAMI with "Azure Service Bus Data Sender" on the fleet bus, federated to
#      serviceaccount {K8S_NAMESPACE}:mcp-readonly-sa; set its client-id below.
#   2. Build + push images: korenetsacr.azurecr.io/mcp/<name>:{K8S_IMAGE_TAG}
#      (the gated pipeline Scripts/deploy/deploy-mcp-fleet.sh set-images these).
#   3. For railsync live SWIFT gpi, set SWIFT_GPI_API_KEY (Key Vault) - fail-closed without it.
#
# Governance: every server is READ-ONLY (HTTP GET only), fail-closed, no execution.
# =============================================================================
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: mcp-readonly-sa
  namespace: {K8S_NAMESPACE}
  labels: {{ app.kubernetes.io/name: mcp-readonly, app.kubernetes.io/part-of: korenet-mcp }}
  annotations:
    azure.workload.identity/client-id: "REPLACE_WITH_MCP_READONLY_CLIENT_ID"
    azure.workload.identity/tenant-id: "{K8S_TENANT_ID}"
automountServiceAccountToken: false
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: mcp-readonly-config
  namespace: {K8S_NAMESPACE}
  labels: {{ app.kubernetes.io/name: mcp-readonly, app.kubernetes.io/part-of: korenet-mcp }}
data:
  MCP_HTTP_ENABLED: "true"
  HEALTH_PORT: "8080"
  SERVICE_BUS_NAMESPACE_FQDN: "korenet-bus.servicebus.windows.net"
"""
    blocks = [head]
    for name, svc in SERVICES.items():
        dep = f"mcp-{name}"
        host = f"mcp-{name}.korenet.cloud"
        base_env = svc["baseEnv"]
        base_default = svc["baseDefault"]
        blocks.append(
            f"""
# ---- {name} ----
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {dep}
  namespace: {K8S_NAMESPACE}
  labels: {{ app.kubernetes.io/name: {dep}, app.kubernetes.io/part-of: korenet-mcp }}
spec:
  replicas: 2
  selector: {{ matchLabels: {{ app: {dep} }} }}
  template:
    metadata:
      labels: {{ app: {dep}, app.kubernetes.io/name: {dep}, azure.workload.identity/use: "true" }}
    spec:
      serviceAccountName: mcp-readonly-sa
      securityContext: {{ runAsNonRoot: true, runAsUser: 1000, fsGroup: 1000, seccompProfile: {{ type: RuntimeDefault }} }}
      containers:
        - name: {dep}
          image: "korenetsacr.azurecr.io/mcp/{name}:{K8S_IMAGE_TAG}"
          imagePullPolicy: Always
          ports: [{{ name: health, containerPort: 8080, protocol: TCP }}]
          envFrom: [{{ configMapRef: {{ name: mcp-readonly-config }} }}]
          env:
            - {{ name: {base_env}, value: "{base_default}" }}
          securityContext: {{ allowPrivilegeEscalation: false, readOnlyRootFilesystem: true, capabilities: {{ drop: [ALL] }} }}
          resources: {{ requests: {{ cpu: "50m", memory: "96Mi" }}, limits: {{ cpu: "300m", memory: "256Mi" }} }}
          livenessProbe: {{ httpGet: {{ path: /healthz, port: health }}, initialDelaySeconds: 15, periodSeconds: 20, failureThreshold: 3 }}
          readinessProbe: {{ httpGet: {{ path: /readyz, port: health }}, initialDelaySeconds: 10, periodSeconds: 10, failureThreshold: 3 }}
          volumeMounts: [{{ name: tmp, mountPath: /tmp }}]
      volumes: [{{ name: tmp, emptyDir: {{}} }}]
---
apiVersion: v1
kind: Service
metadata: {{ name: {dep}, namespace: {K8S_NAMESPACE}, labels: {{ app.kubernetes.io/name: {dep}, app.kubernetes.io/part-of: korenet-mcp }} }}
spec: {{ selector: {{ app: {dep} }}, type: ClusterIP, ports: [{{ name: health, port: 8080, targetPort: health, protocol: TCP }}] }}
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: {dep}
  namespace: {K8S_NAMESPACE}
  labels: {{ app.kubernetes.io/name: {dep}, app.kubernetes.io/part-of: korenet-mcp }}
  annotations:
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
    nginx.ingress.kubernetes.io/force-ssl-redirect: "true"
    nginx.ingress.kubernetes.io/backend-protocol: HTTP
    nginx.ingress.kubernetes.io/auth-tls-secret: "korenet-copilot/korenet-client-mtls"
    nginx.ingress.kubernetes.io/auth-tls-verify-client: "on"
    nginx.ingress.kubernetes.io/auth-tls-verify-depth: "2"
    nginx.ingress.kubernetes.io/auth-tls-pass-certificate-to-upstream: "true"
    korenet.cloud/integration-boundary: "machine-to-machine"
spec:
  ingressClassName: nginx
  tls: [{{ hosts: [{host}], secretName: wildcardcloudcert-fullchain }}]
  rules:
    - host: {host}
      http: {{ paths: [{{ path: /, pathType: Prefix, backend: {{ service: {{ name: {dep}, port: {{ number: 8080 }} }} }} }}] }}
"""
        )
    return "".join(blocks)


def write_k8s() -> str:
    path = os.path.join(ROOT, "deploy", "k8s", "mcp-readonly-fleet.yaml")
    write(path, _k8s_manifest())
    return path


def main() -> None:
    made = []
    for name, svc in SERVICES.items():
        d = os.path.join(TOOLS_DIR, f"mcp-{name}-server")
        write(os.path.join(d, "package.json"), PKG.format(name=name, desc=svc["desc"]))
        write(os.path.join(d, "tsconfig.json"), TSCONFIG)
        write(os.path.join(d, ".eslintrc.json"), ESLINT)
        write(os.path.join(d, ".dockerignore"), DOCKERIGNORE)
        write(os.path.join(d, "Dockerfile"), DOCKERFILE.format(name=name))
        write(os.path.join(d, "src", "toolFailureResult.ts"), TOOL_FAILURE)
        write(os.path.join(d, "src", "index.ts"), INDEX_TS)
        tools_json = {
            "service": name,
            "baseEnv": svc["baseEnv"],
            "baseDefault": svc["baseDefault"],
            "errorTopic": svc["errorTopic"],
            "category": svc["category"],
            "tools": [
                {
                    "name": t[0],
                    "description": t[1],
                    "path": t[2],
                    "params": [{"name": p[0], "in": p[1]} for p in t[3]],
                }
                for t in svc["tools"]
            ],
        }
        write(
            os.path.join(d, "src", "tools.json"),
            json.dumps(tools_json, indent=2) + "\n",
        )
        made.append((name, len(svc["tools"])))
        print(f"  scaffolded mcp-{name}-server ({len(svc['tools'])} tools)")
    k8s_path = write_k8s()
    print(f"  wrote k8s deploy manifest: {os.path.relpath(k8s_path, ROOT)}")
    print(f"Done: {len(made)} servers.")
    print("ALL_SERVERS slugs: " + " ".join(sorted(SERVICES.keys())))


if __name__ == "__main__":
    main()
