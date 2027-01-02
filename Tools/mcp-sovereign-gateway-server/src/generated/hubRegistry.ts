// GENERATED from config/fleet/mcp-hub.json by scripts/generateHubRegistry.cjs. Do not edit.
export interface HubEntry {
  readonly key: string;
  readonly kind: string;
  readonly tier: 'Read' | 'WriteGated';
  readonly declaredDeployed: boolean;
  readonly retired?: boolean;
  readonly replacedBy?: string;
  readonly clusterUrl?: string;
}
export const HUB_REGISTRY_VERSION = "2.0.0";
export const HUB_REGISTRY_DIGEST = '838656b26c9ce40c38efb4548eb9e5fb693e5411f541f9863a4df55b5f6c6b20';
export const HUB_REGISTRY: readonly HubEntry[] = [
  {"key":"benjii-controlplane","kind":"ControlPlane","tier":"Read","declaredDeployed":true},
  {"key":"mcp-control-plane","kind":"ControlPlane","tier":"Read","declaredDeployed":true},
  {"key":"korenet-platform","kind":"ControlPlane","tier":"Read","declaredDeployed":true},
  {"key":"apex-elite","kind":"ControlPlane","tier":"Read","declaredDeployed":true},
  {"key":"pnr","kind":"ControlPlane","tier":"Read","declaredDeployed":true},
  {"key":"sentinel","kind":"ControlPlane","tier":"Read","declaredDeployed":true},
  {"key":"koreoracle","kind":"ControlPlane","tier":"Read","declaredDeployed":true},
  {"key":"korenet","kind":"Mcp","tier":"Read","declaredDeployed":true},
  {"key":"eventbus","kind":"Mcp","tier":"WriteGated","declaredDeployed":true},
  {"key":"graph","kind":"Mcp","tier":"WriteGated","declaredDeployed":true},
  {"key":"runbook","kind":"Mcp","tier":"WriteGated","declaredDeployed":true},
  {"key":"payments","kind":"Mcp","tier":"Read","declaredDeployed":true},
  {"key":"bank","kind":"Mcp","tier":"Read","declaredDeployed":true},
  {"key":"settlement","kind":"Mcp","tier":"Read","declaredDeployed":true},
  {"key":"ull","kind":"Mcp","tier":"Read","declaredDeployed":true},
  {"key":"koreoracle-mcp","kind":"Mcp","tier":"Read","declaredDeployed":true},
  {"key":"atomic-settlement","kind":"Mcp","tier":"Read","declaredDeployed":true},
  {"key":"escrow-smart-contracts","kind":"Mcp","tier":"Read","declaredDeployed":true},
  {"key":"control-plane","kind":"Mcp","tier":"Read","declaredDeployed":true},
  {"key":"github","kind":"Mcp","tier":"WriteGated","declaredDeployed":true},
  {"key":"fabric-proxy","kind":"Mcp","tier":"WriteGated","declaredDeployed":true},
  {"key":"postgres","kind":"Mcp","tier":"Read","declaredDeployed":false,"retired":true,"replacedBy":"sql"},
  {"key":"sql","kind":"Mcp","tier":"Read","declaredDeployed":true},
  {"key":"devin","kind":"Mcp","tier":"WriteGated","declaredDeployed":true},
  {"key":"logicapps","kind":"Mcp","tier":"WriteGated","declaredDeployed":true},
  {"key":"verification","kind":"Mcp","tier":"Read","declaredDeployed":true,"clusterUrl":"http://mcp-verification.korenet-copilot.svc.cluster.local/mcp"},
  {"key":"skills","kind":"Mcp","tier":"WriteGated","declaredDeployed":true,"clusterUrl":"http://mcp-skills.korenet-copilot.svc.cluster.local/mcp"},
  {"key":"testing","kind":"Mcp","tier":"WriteGated","declaredDeployed":true,"clusterUrl":"http://mcp-testing.korenet-copilot.svc.cluster.local/mcp"},
  {"key":"fleet-topology","kind":"Mesh","tier":"Read","declaredDeployed":true},
  {"key":"vectormesh","kind":"Memory","tier":"WriteGated","declaredDeployed":true},
  {"key":"eternal-gateway","kind":"ControlPlane","tier":"Read","declaredDeployed":true},
  {"key":"fastpass","kind":"ControlPlane","tier":"Read","declaredDeployed":true},
  {"key":"swiftnet","kind":"ControlPlane","tier":"Read","declaredDeployed":true},
  {"key":"koreops","kind":"ControlPlane","tier":"Read","declaredDeployed":true},
  {"key":"gbcc","kind":"ControlPlane","tier":"Read","declaredDeployed":true},
  {"key":"watchdog","kind":"ControlPlane","tier":"Read","declaredDeployed":true},
  {"key":"kors","kind":"ControlPlane","tier":"Read","declaredDeployed":true},
  {"key":"signing-portal","kind":"ControlPlane","tier":"Read","declaredDeployed":true},
  {"key":"memory","kind":"Memory","tier":"WriteGated","declaredDeployed":true},
  {"key":"presence","kind":"Mesh","tier":"WriteGated","declaredDeployed":true},
  {"key":"knowledge-graph","kind":"Memory","tier":"WriteGated","declaredDeployed":true},
  {"key":"intent","kind":"Mesh","tier":"WriteGated","declaredDeployed":true},
  {"key":"coordinator","kind":"Mesh","tier":"WriteGated","declaredDeployed":true},
  {"key":"dream","kind":"Memory","tier":"WriteGated","declaredDeployed":true},
  {"key":"genesis","kind":"ControlPlane","tier":"WriteGated","declaredDeployed":true},
  {"key":"economic-brain","kind":"Mcp","tier":"WriteGated","declaredDeployed":true},
  {"key":"simulation","kind":"Mcp","tier":"WriteGated","declaredDeployed":true},
  {"key":"kore-library","kind":"LibraryControlPlane","tier":"Read","declaredDeployed":false},
  {"key":"kalef","kind":"Mcp","tier":"WriteGated","declaredDeployed":true},
  {"key":"mqsga","kind":"Mcp","tier":"Read","declaredDeployed":true},
  {"key":"sovereign-gateway","kind":"Mcp","tier":"WriteGated","declaredDeployed":true,"clusterUrl":"http://mcp-sovereign-gateway.korenet-copilot.svc.cluster.local:8080/mcp"},
  {"key":"korepay","kind":"Mcp","tier":"Read","declaredDeployed":true},
  {"key":"ledger","kind":"Mcp","tier":"Read","declaredDeployed":true},
  {"key":"korevaults","kind":"Mcp","tier":"Read","declaredDeployed":true},
  {"key":"flashloan","kind":"Mcp","tier":"Read","declaredDeployed":true},
];
