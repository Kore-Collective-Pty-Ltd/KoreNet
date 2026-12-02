// Derived from reviewed repository registers; declarations are not runtime receipts.
export const GATEWAY_BRIDGE_COMPONENTS = [
  {
    "id": "KC-0022",
    "name": "chat-gateway",
    "path": "services/chat-gateway"
  },
  {
    "id": "KC-0047",
    "name": "EternalGateway.Module",
    "path": "EternalGateway.Module"
  },
  {
    "id": "KC-0084",
    "name": "KoreCardGateway.Module",
    "path": "KoreCardGateway.Module"
  },
  {
    "id": "KC-0402",
    "name": "bridge-bsc-polygon",
    "path": "charts/bridge-bsc-polygon"
  },
  {
    "id": "KC-0403",
    "name": "bridge-eth-btc",
    "path": "charts/bridge-eth-btc"
  },
  {
    "id": "KC-0404",
    "name": "bridge-tron-eth",
    "path": "charts/bridge-tron-eth"
  },
  {
    "id": "KC-0405",
    "name": "BridgeDeployment.Module",
    "path": "BridgeDeployment.Module"
  },
  {
    "id": "KC-0406",
    "name": "korebridge-federation-signer",
    "path": "Tools/korebridge-federation-signer"
  },
  {
    "id": "KC-0407",
    "name": "korebridge-relayer",
    "path": "Tools/korebridge-relayer"
  },
  {
    "id": "KC-0408",
    "name": "KoreBridge.Module",
    "path": "KoreBridge.Module"
  },
  {
    "id": "KC-0410",
    "name": "mcp-korebridge-server",
    "path": "Tools/mcp-korebridge-server"
  },
  {
    "id": "KC-0411",
    "name": "sovereignbridge",
    "path": "services/sovereignbridge"
  },
  {
    "id": "KC-0412",
    "name": "UniversalBridges.Module",
    "path": "UniversalBridges.Module"
  },
  {
    "id": "KC-0414",
    "name": "UniversalBridges.Service",
    "path": "UniversalBridges.Service"
  },
  {
    "id": "KC-0471",
    "name": "SwiftGateway.Module",
    "path": "SwiftGateway.Module"
  },
  {
    "id": "KC-0571",
    "name": "RegulatoryGateway.Module",
    "path": "RegulatoryGateway.Module"
  },
  {
    "id": "KC-0664",
    "name": "api-gateway",
    "path": "charts/api-gateway"
  },
  {
    "id": "KC-0667",
    "name": "Explorer.ApiGateway",
    "path": "src/Explorer.ApiGateway"
  }
] as const;
export const HUB_REGISTRY = [
  {
    "key": "benjii-controlplane",
    "kind": "ControlPlane",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "mcp-control-plane",
    "kind": "ControlPlane",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "korenet-platform",
    "kind": "ControlPlane",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "apex-elite",
    "kind": "ControlPlane",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "pnr",
    "kind": "ControlPlane",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "sentinel",
    "kind": "ControlPlane",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "koreoracle",
    "kind": "ControlPlane",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "korenet",
    "kind": "Mcp",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "eventbus",
    "kind": "Mcp",
    "tier": "WriteGated",
    "declaredDeployed": true
  },
  {
    "key": "graph",
    "kind": "Mcp",
    "tier": "WriteGated",
    "declaredDeployed": true
  },
  {
    "key": "runbook",
    "kind": "Mcp",
    "tier": "WriteGated",
    "declaredDeployed": true
  },
  {
    "key": "payments",
    "kind": "Mcp",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "bank",
    "kind": "Mcp",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "settlement",
    "kind": "Mcp",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "ull",
    "kind": "Mcp",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "koreoracle-mcp",
    "kind": "Mcp",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "atomic-settlement",
    "kind": "Mcp",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "escrow-smart-contracts",
    "kind": "Mcp",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "control-plane",
    "kind": "Mcp",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "github",
    "kind": "Mcp",
    "tier": "WriteGated",
    "declaredDeployed": true
  },
  {
    "key": "fabric-proxy",
    "kind": "Mcp",
    "tier": "WriteGated",
    "declaredDeployed": true
  },
  {
    "key": "postgres",
    "kind": "Mcp",
    "tier": "Read",
    "declaredDeployed": false
  },
  {
    "key": "sql",
    "kind": "Mcp",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "devin",
    "kind": "Mcp",
    "tier": "WriteGated",
    "declaredDeployed": true
  },
  {
    "key": "logicapps",
    "kind": "Mcp",
    "tier": "WriteGated",
    "declaredDeployed": true
  },
  {
    "key": "verification",
    "kind": "Mcp",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "skills",
    "kind": "Mcp",
    "tier": "WriteGated",
    "declaredDeployed": true
  },
  {
    "key": "testing",
    "kind": "Mcp",
    "tier": "WriteGated",
    "declaredDeployed": true
  },
  {
    "key": "fleet-topology",
    "kind": "Mesh",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "vectormesh",
    "kind": "Memory",
    "tier": "WriteGated",
    "declaredDeployed": true
  },
  {
    "key": "eternal-gateway",
    "kind": "ControlPlane",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "fastpass",
    "kind": "ControlPlane",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "swiftnet",
    "kind": "ControlPlane",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "koreops",
    "kind": "ControlPlane",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "gbcc",
    "kind": "ControlPlane",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "watchdog",
    "kind": "ControlPlane",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "kors",
    "kind": "ControlPlane",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "memory",
    "kind": "Memory",
    "tier": "WriteGated",
    "declaredDeployed": true
  },
  {
    "key": "presence",
    "kind": "Mesh",
    "tier": "WriteGated",
    "declaredDeployed": true
  },
  {
    "key": "knowledge-graph",
    "kind": "Memory",
    "tier": "WriteGated",
    "declaredDeployed": true
  },
  {
    "key": "intent",
    "kind": "Mesh",
    "tier": "WriteGated",
    "declaredDeployed": true
  },
  {
    "key": "coordinator",
    "kind": "Mesh",
    "tier": "WriteGated",
    "declaredDeployed": true
  },
  {
    "key": "dream",
    "kind": "Memory",
    "tier": "WriteGated",
    "declaredDeployed": true
  },
  {
    "key": "genesis",
    "kind": "ControlPlane",
    "tier": "WriteGated",
    "declaredDeployed": true
  },
  {
    "key": "economic-brain",
    "kind": "Mcp",
    "tier": "WriteGated",
    "declaredDeployed": true
  },
  {
    "key": "simulation",
    "kind": "Mcp",
    "tier": "WriteGated",
    "declaredDeployed": true
  },
  {
    "key": "kore-library",
    "kind": "LibraryControlPlane",
    "tier": "Read",
    "declaredDeployed": false
  },
  {
    "key": "kalef",
    "kind": "Mcp",
    "tier": "WriteGated",
    "declaredDeployed": true
  },
  {
    "key": "mqsga",
    "kind": "Mcp",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "sovereign-gateway",
    "kind": "Mcp",
    "tier": "WriteGated",
    "declaredDeployed": true
  },
  {
    "key": "korepay",
    "kind": "Mcp",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "ledger",
    "kind": "Mcp",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "korevaults",
    "kind": "Mcp",
    "tier": "Read",
    "declaredDeployed": true
  },
  {
    "key": "flashloan",
    "kind": "Mcp",
    "tier": "Read",
    "declaredDeployed": true
  }
] as const;
export const MANAGEMENT_READS = {
  'atomic.metrics': {server:'atomic-settlement', tool:'atomicSettlement_getMetrics', args:{}},
  'atomic.health': {server:'atomic-settlement', tool:'atomicSettlement_getAtomicModuleHealth', args:{}},
  'payments.metrics': {server:'payments', tool:'payments_getPaymentMetrics', args:{includePortfolio:false}},
  'payments.overview': {server:'korepay', tool:'korepay_getPaymentOverview', args:{timePeriod:'30d'}},
  'vaults.overview': {server:'korevaults', tool:'korevaults_getOverview', args:{}},
  'vaults.status': {server:'korevaults', tool:'korevaults_getStatus', args:{}},
  'liquidity.metrics': {server:'ull', tool:'ull_getMetrics', args:{}},
  'liquidity.status': {server:'ull', tool:'ull_getSystemStatus', args:{}},
  'bank.management_status': {server:'bank', tool:'bank_getStatus', args:{}},
  'bank.metrics': {server:'bank', tool:'bank_getMetrics', args:{}},
  'ledger.reporting': {server:'ledger', tool:'ledger_getReportingSnapshot', args:{}},
  'ledger.finality': {server:'ledger', tool:'ledger_getFinalityStatus', args:{}},
  'bridges.health': {server:'korebridge', tool:'korebridge_getCrossChainHealth', args:{}},
  'bridges.sovereign_stack': {server:'korebridge', tool:'korebridge_getSovereignStackStatus', args:{}},
} as const;
export type ManagementRead = keyof typeof MANAGEMENT_READS;
