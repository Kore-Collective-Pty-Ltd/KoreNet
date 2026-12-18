using Rtn.Module.Topology;

namespace Rtn.Module.Estate
{
    /// <summary>Component class of an estate deployment.</summary>
    public enum ComponentKind
    {
        Bridge, Ledger, Chain, Rpc, Router, Oracle, BankAgent, EdgeAgent,
        Gateway, Card, Pipeline, Corridor, Toggle, Vault, ControlPlane, Mesh,
        Sentinel, Monitor, Identity,
    }

    /// <summary>
    /// One deployed KoreNet component as a first-class RTN terminal.
    /// Inventory source: live k8s workload fleet + OMEGAFINAL component
    /// graph. Carrying components (ledgers, vaults, chains, bank/edge
    /// agents, gateways, pipelines, mesh) may appear on settlement hops;
    /// control/observe components (oracles, corridors, toggles, control
    /// plane, sentinel, monitoring, identity) are registered but carry
    /// nothing — a hop naming them can never validate.
    /// </summary>
    public sealed record EstateComponent(
        string Name,            // canonical deployment/component name
        ComponentKind Kind,
        string Terminal,        // terminal id on rails
        string Namespace,       // observed k8s namespace (or "azure"/"core")
        IReadOnlySet<string> Carries,
        string Evidence,        // "rest:<env>" | "grpc:<svc>" | "bus:<topic>" | "rpc:<env>" | "chain:<id>" | "none"
        string Svc = ""         // verified k8s service "<name>.<ns>:<port>"
                              // (2026-10 live sweep) — empty = derive
    );

    public static class EstateRegistry
    {
        private static readonly HashSet<string> All = new(
            StringComparer.OrdinalIgnoreCase)
        {
            "USD", "EUR", "ZAR", "GBP", "JPY", "AUD", "CAD", "CNY", "UGX",
            "USDT", "USDC", "BTC", "ETH", "SOL", "ALGO", "KORE", "AVAX",
            "BNB", "MATIC", "TRX", "LIFE", "BONDS", "VOUCHERS", "GOLD",
        };

        private static readonly HashSet<string> Fiat = new(
            StringComparer.OrdinalIgnoreCase)
        {
            "USD", "EUR", "ZAR", "GBP", "AUD", "CAD", "CNY", "UGX", "JPY",
            "USDT", "USDC",
        };

        private static readonly HashSet<string> ChainAssets = new(
            StringComparer.OrdinalIgnoreCase)
        {
            "BTC", "ETH", "SOL", "ALGO", "KORE", "USDT", "USDC", "AVAX",
            "BNB", "MATIC", "TRX",
        };

        private static readonly HashSet<string> Nothing = new(
            StringComparer.OrdinalIgnoreCase);

        private static EstateComponent C(string name, ComponentKind kind,
            string terminal, string ns, IReadOnlySet<string> carries,
            string evidence = "none", string svc = "") =>
            new(name, kind, terminal, ns, carries, evidence, svc);

        /// <summary>Endpoints verified by the 2026-10-06 live in-cluster
        /// sweep where naive "name.namespace:80" derivation is wrong.</summary>
        private static readonly IReadOnlyDictionary<string, string> VerifiedSvc =
            new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
            {
                ["atomic-settlement"] = "atomic-settlement.default:80",
                ["bank-dashboard"] = "bank-dashboard.default:80",
                ["bank-node"] = "bank-node.korenet:8080",
                ["bank-onboarding"] = "bank-onboarding.korenet:8080",
                ["banking-portal"] = "banking-portal.default:8080",
                ["emirates-islamic-bank-module"] = "emirates-islamic-bank-module.default:80",
                ["fnb-edge"] = "fnb-edge.korenet:8080",
                ["globalmesh"] = "globalmesh.korenet:5023",
                ["kore-jpm-gateway-v2"] = "kore-jpm-gateway-v2.korenet:8080",
                ["kore-jpm-ledger-oracle"] = "kore-jpm-ledger-oracle.korenet:8080",
                ["kore-reconcile"] = "korenet-kore-reconcile.default:8080",
                ["korecardgateway"] = "korecardgateway.default:8080",
                ["korechain-api"] = "korechain-api.korenet:8080",
                ["korechain-orchestration"] = "korenet-korechain-orchestration.default:80",
                ["koreid-bank-settlement-control"] = "koreid-bank-settlement-control.default:8080",
                ["korenet-togglemanagement"] = "korenet-togglemanagement.default:80",
                ["koreoracle"] = "koreoracle.korenet:8080",
                ["korepulse"] = "korepulse.korenet:8080",
                ["koresettlement"] = "koresettlement.default:80",
                ["korevault"] = "korevault.default:8080",
                ["korevault-master"] = "korevault-master.default:80",
                ["ledger-core"] = "ledger-core.default:80",
                ["lick-controller"] = "lick-controller.kip-system:8080",
                ["morrisonbank"] = "morrisonbank.default:8080",
                ["regulatory-gateway"] = "korenet-regulatory-gateway.default:80",
                ["sentinel"] = "sentinel.default:8080",
                ["sentinel-enforce"] = "korenet-sentinel-enforce.default:80",
                ["sentinel-ledger-finality"] = "sentinel-ledger-finality.korenet:8080",
                ["sentinel-persona"] = "sentinel-persona.default:80",
                ["settlement-clearing"] = "korenet-settlement-clearing.default:80",
                ["sre-monitoring"] = "sre-monitoring.korenet:8080",
                ["swift-gateway"] = "swift-gateway.default:8080",
                ["universal-settlement"] = "universal-settlement.korenet:8080",
                // explicit overrides (service name differs / broken default)
                ["korechain-blockscout"] = "korenet-akskoreneet-korechain-blockscout-backend.korenet:4000",
                ["standardbank-h2h"] = "standardbank-agent-node.korenet:8080",
                ["kip-system-vault"] = "vault.kip-system:8200",
                ["argocd"] = "argocd-server.argocd:443",
                ["ledger-layers"] = "korenet-akskoreneet-ledger-layers.korenet:80",
                ["korevault-ledger"] = "korenet-akskoreneet-korevault-ledger.korenet:80",
                ["bankserv-sa"] = "korenet-akskoreneet-bankserv-sa.korenet:8080",
                ["reconciliation-cron"] = "korenet-akskoreneet-reconciliation-cron.korenet:80",
                ["korenet-corridor-management"] = "korenet-akskoreneet-corridor-management.korenet:80",
                ["globalmesh-dashboard"] = "korenet-akskoreneet-globalmesh-dashboard.korenet:80",
                ["sentinel-worker"] = "korenet-akskoreneet-sentinel-worker.korenet:8080",
                ["paylockx-monitor"] = "korenet-akskoreneet-paylockx-monitor.korenet:80",
                ["monitoring"] = "korenet-akskoreneet-monitoring.korenet:5029",
                ["koreid"] = "koreid.default:80",
                ["btc-rpc"] = "btc-rpc.default:80",
                // 2026-10 repairs: stub deployments replaced with real images /
                // broken Service port mappings fixed / phantom mapped to real svc
                ["ledger-truth"] = "korenet-akskoreneet-ledger-truth.korenet:80",
                ["edge-graph"] = "mcp-knowledge-graph.korenet-copilot:8080",
                ["autoheal-monitoring"] = "korenet-akskoreneet-autoheal-monitoring.korenet:80",
                // korecard fleet — live-verified 2026-10 card sweep
                ["korecard"] = "korecard.korenet:80",
                ["cardprocessor"] = "cardprocessor.default:80",
                ["card-processor"] = "card-processor.default:8080",
                ["korecard-issuing"] = "korecard-issuing.default:80",
                ["korecardorchestrator"] = "korecardorchestrator.korenet:80",
                ["cardorchestrator"] = "cardorchestrator.default:80",
                ["korevirtualcardmanager"] = "korevirtualcardmanager.default:8080",
                ["liquiditycard"] = "liquiditycard.korenet:80",
                ["koreone-card-issuance"] = "korenet-akskoreneet-koreone-card-issuance.korenet:80",
                ["cardportal"] = "cardportal.korenet:80",
                ["cards-portal"] = "cards-portal.korenet:80",
                ["card-pairing-portal"] = "card-pairing-portal.korenet:80",
                ["cardcorrespondence"] = "korenet-akskoreneet-cardcorrespondence.korenet:80",
                ["korecard-grpc"] = "korecard-grpc.korenet:50051",
                ["card-token-vault"] = "card-token-vault.default:8080",
            };

        /// <summary>Every edge-*-bank-* deployment in the fleet inventory.</summary>
        private static readonly string[] EdgeDeployments =
        {
            "edge-abn-amro-westeurope", "edge-absa-southafricanorth",
            "edge-absa-uganda-eastafrica", "edge-african-bank-southafricanorth",
            "edge-anz-australiaeast", "edge-bank-of-america-eastus",
            "edge-bank-of-china-chinaeast2", "edge-bank-of-uganda-eastafrica",
            "edge-barclays-westeurope", "edge-bdo-southeastasia",
            "edge-bidvest-southafricanorth", "edge-bny-mellon-eastus",
            "edge-canada-canadacentral", "edge-capitec-southafricanorth",
            "edge-citibank-ny-eastus", "edge-citibank-uganda-eastafrica",
            "edge-commonwealth-bank-australiaeast",
            "edge-deutsche-bank-westeurope", "edge-dfcu-uganda-eastafrica",
            "edge-discovery-southafricanorth", "edge-emirates-nbd-uaenorth",
            "edge-eml-mutual-southafricanorth", "edge-equity-uganda-eastafrica",
            "edge-fnb-southafricanorth", "edge-grindrod-southafricanorth",
            "edge-hsbc-hong-kong-eastasia", "edge-hsbc-uk-westeurope",
            "edge-ing-westeurope", "edge-investec-southafricanorth",
            "edge-ithala-southafricanorth", "edge-jpmorgan-eastus",
            "edge-lloyds-westeurope", "edge-mercantile-southafricanorth",
            "edge-metrobank-southeastasia", "edge-mizuho-japaneast",
            "edge-mufg-japaneast", "edge-nedbank-southafricanorth",
            "edge-rabobank-westeurope", "edge-rbc-canadacentral",
            "edge-rmb-southafricanorth", "edge-sarb-southafricanorth",
            "edge-sasfin-southafricanorth", "edge-smbc-japaneast",
            "edge-stanbic-uganda-eastafrica",
            "edge-standardbank-southafricanorth",
            "edge-stanlib-southafricanorth", "edge-td-bank-canadacentral",
            "edge-truist-eastus", "edge-tymebank-southafricanorth",
            "edge-uae-uaenorth", "edge-ubank-southafricanorth",
            "edge-ubs-switzerlandnorth", "edge-usa-eastus",
            "edge-wells-fargo-eastus", "edge-westpac-australiaeast",
            "edge-zkb-switzerlandnorth",
        };

        public static readonly IReadOnlyList<EstateComponent> Components =
            BuildComponents();

        private static List<EstateComponent> BuildComponents()
        {
            var list = new List<EstateComponent>
            {
                // ---- ledgers ------------------------------------------------
                C("ledger-core", ComponentKind.Ledger, "LEDGER-CORE", "korenet",
                  All, "rest:LEDGERBRIDGE"),
                C("ledger-truth", ComponentKind.Ledger, "LEDGER-TRUTH", "korenet",
                  All, "rest:LEDGERTRUTH"),  // repaired: real korenet-ledgertruth image
                C("ledger-dashboard", ComponentKind.Ledger, "LEDGER-DASHBOARD",
                  "korenet", Nothing, "rest:LEDGERBRIDGE"),
                C("ledger-layers", ComponentKind.Ledger, "LEDGER-LAYERS", "korenet",
                  All, "rest:LEDGERBRIDGE"),
                C("koreledger", ComponentKind.Ledger, "KORELEDGER-EP", "default",
                  All, "rest:LEDGERBRIDGE"),
                C("korebank-ledger", ComponentKind.Ledger, "KOREBANK-LEDGER",
                  "default", Fiat, "rest:LEDGERBRIDGE"),
                C("korevault-ledger", ComponentKind.Ledger, "KOREVAULT-LEDGER",
                  "korenet", All, "rest:LEDGERBRIDGE"),
                C("balkc-ledger", ComponentKind.Ledger, "BALKC-LEDGER", "default",
                  Fiat, "rest:LEDGERBRIDGE"),
                C("kore-jpm-ledger-oracle", ComponentKind.Ledger, "JPM-LEDGER",
                  "korenet", Fiat, "rest:LEDGERBRIDGE"),
                C("sentinel-ledger-finality", ComponentKind.Ledger,
                  "SENTINEL-FINALITY", "korenet", All, "rest:SENTINEL"),

                // ---- korechain ------------------------------------------------
                C("korechain-besu", ComponentKind.Chain, "KORECHAIN-EP", "korenet",
                  ChainAssets, "chain:korechain"),
                C("korechain-validator", ComponentKind.Chain,
                  "KORECHAIN-VALIDATOR", "korechain-mainnet", ChainAssets,
                  "chain:korechain"),
                C("korechain-api", ComponentKind.Chain, "KORECHAIN-API", "korenet",
                  Nothing, "rest:KORECHAIN_API"),
                C("korechain-listener", ComponentKind.Chain, "KORECHAIN-LISTENER",
                  "korenet", Nothing, "bus:chain.tx.indexed"),
                C("korechain-broadcaster", ComponentKind.Chain,
                  "KORECHAIN-BROADCASTER", "default", Nothing, "rest:KORECHAIN_API"),
                C("korechain-settlement", ComponentKind.Chain,
                  "KORECHAIN-SETTLEMENT", "default", ChainAssets,
                  "rest:KORECHAIN_API"),
                C("korechain-orchestration", ComponentKind.Chain, "KORECHAIN-ORCH",
                  "korenet", Nothing, "rest:KORECHAIN_API"),
                C("korechain-blockscout", ComponentKind.Chain, "BLOCKSCOUT",
                  "korenet", Nothing, "rest:BLOCKSCOUT"),
                C("universal-validator", ComponentKind.Chain,
                  "UNIVERSAL-VALIDATOR", "validators", ChainAssets,
                  "chain:validators"),

                // ---- rpc servers -------------------------------------------------
                C("korechain-rpc", ComponentKind.Rpc, "KORECHAIN-RPC", "default",
                  Nothing, "rest:KORECHAIN_RPC"),
                C("btc-rpc", ComponentKind.Rpc, "BTC-RPC", "default", Nothing,
                  "rpc:BTC_RPC"),
                C("blockchain-monitor-grpc", ComponentKind.Rpc,
                  "CHAIN-MONITOR-GRPC", "default", Nothing, "grpc:chain-monitor"),

                // ---- routers ------------------------------------------------------
                C("korerouter", ComponentKind.Router, "KOREROUTER-EP", "korenet",
                  Nothing, "rest:KOREROUTER"),

                // ---- oracles --------------------------------------------------------
                C("koreoracle", ComponentKind.Oracle, "KOREORACLE-EP", "korenet",
                  Nothing, "rest:KOREORACLE"),

                // ---- bank agents ----------------------------------------------------
                C("bank-node", ComponentKind.BankAgent, "BANK-NODE", "korenet",
                  Fiat, "rest:BANK_NODE"),
                C("banking-module", ComponentKind.BankAgent, "BANKING-MODULE",
                  "korenet", Fiat, "rest:BANKING"),
                C("banking-portal", ComponentKind.BankAgent, "BANKING-PORTAL",
                  "korenet", Nothing, "rest:BANKING"),
                C("bank-dashboard", ComponentKind.BankAgent, "BANK-DASHBOARD",
                  "korenet", Nothing, "rest:BANKING"),
                C("bank-onboarding", ComponentKind.BankAgent, "BANK-ONBOARDING",
                  "korenet", Nothing, "rest:BANKING"),
                C("elite-bank", ComponentKind.BankAgent, "ELITE-BANK", "korenet",
                  Fiat, "rest:BANKING"),
                C("emirates-islamic-bank-module", ComponentKind.BankAgent,
                  "EMIRATES-BANK", "korenetprod", Fiat, "rest:BANKING"),
                C("morrisonbank", ComponentKind.BankAgent, "MORRISON-BANK",
                  "default", Fiat, "rest:BANKING"),
                C("korenet-banks", ComponentKind.BankAgent, "KORENET-BANKS",
                  "default", Fiat, "rest:BANKING"),
                C("bankserv-sa", ComponentKind.BankAgent, "BANKSERV-SA", "korenet",
                  Fiat, "rest:BANKING"),
                C("fnb-edge", ComponentKind.BankAgent, "FNB-EDGE", "korenet",
                  Fiat, "rest:BANKING"),
                C("kore-bank-artifacts", ComponentKind.BankAgent, "BANK-ARTIFACTS",
                  "kore-system", Nothing, "none"),  // batch writer, no listener
                C("standardbank-h2h", ComponentKind.BankAgent, "STANDARDBANK-H2H",
                  "korenet", Fiat, "rest:BANKING"),
                C("koreid-bank-settlement-control", ComponentKind.BankAgent,
                  "BANK-SETTLE-CONTROL", "default", Nothing, "rest:KOREID"),

                // ---- gateways --------------------------------------------------------
                C("korecardgateway", ComponentKind.Gateway, "CARD-GATEWAY",
                  "default", Fiat, "rest:CARDGW"),
                C("kore-jpm-gateway-v2", ComponentKind.Gateway, "JPM-GATEWAY",
                  "korenet", Fiat, "rest:JPMGW"),
                C("eternal-gateway", ComponentKind.Gateway, "ETERNAL-GATEWAY",
                  "kore-gateway", All, "rest:ETERNALGW"),
                C("swift-gateway", ComponentKind.Gateway, "SWIFT-GATEWAY",
                  "default", Fiat, "rest:SWIFTGW"),
                C("regulatory-gateway", ComponentKind.Gateway, "REG-GATEWAY",
                  "korenet", Nothing, "rest:REGGW"),

                // ---- cards (korecard fleet — endpoints live-verified 2026-10) ---
                C("korecard", ComponentKind.Card, "KORECARD", "korenet",
                  Fiat, "rest:CARDS"),
                C("cardprocessor", ComponentKind.Card, "CARD-PROCESSOR",
                  "default", Fiat, "rest:CARDS"),
                C("card-processor", ComponentKind.Card, "CARD-PROCESSOR-2",
                  "default", Fiat, "rest:CARDS"),
                C("korecard-issuing", ComponentKind.Card, "KORECARD-ISSUING",
                  "default", Fiat, "rest:CARDS"),
                C("korecardorchestrator", ComponentKind.Card, "KORECARD-ORCH",
                  "korenet", Fiat, "rest:CARDS"),
                C("cardorchestrator", ComponentKind.Card, "CARD-ORCH",
                  "default", Fiat, "rest:CARDS"),
                C("korevirtualcardmanager", ComponentKind.Card,
                  "VIRTUAL-CARD-MGR", "default", Fiat, "rest:CARDS"),
                C("liquiditycard", ComponentKind.Card, "LIQUIDITY-CARD",
                  "korenet", Fiat, "rest:CARDS"),
                C("koreone-card-issuance", ComponentKind.Card,
                  "KOREONE-ISSUANCE", "korenet", Fiat, "rest:CARDS"),
                C("cardportal", ComponentKind.Card, "CARD-PORTAL", "korenet",
                  Nothing, "rest:CARDS"),
                C("cards-portal", ComponentKind.Card, "CARDS-PORTAL",
                  "korenet", Nothing, "rest:CARDS"),
                C("card-pairing-portal", ComponentKind.Card, "CARD-PAIRING",
                  "korenet", Nothing, "rest:CARDS"),
                C("cardcorrespondence", ComponentKind.Card,
                  "CARD-CORRESPONDENCE", "korenet", Nothing, "rest:CARDS"),
                C("korecard-grpc", ComponentKind.Card, "KORECARD-GRPC",
                  "korenet", Nothing, "grpc:KORECARDGRPC"),

                // ---- pipelines --------------------------------------------------------
                C("korepipeline", ComponentKind.Pipeline, "KOREPIPELINE",
                  "default", All, "rest:KOREPIPELINE"),
                C("korepulse", ComponentKind.Pipeline, "KOREPULSE", "korenet",
                  All, "rest:KOREPULSE"),
                C("koresettlement", ComponentKind.Pipeline, "KORESETTLEMENT",
                  "korenet", All, "rest:KORESETTLEMENT"),
                C("atomic-settlement", ComponentKind.Pipeline, "ATOMIC-SETTLEMENT",
                  "korenet", All, "rest:ATOMIC"),
                C("universal-settlement", ComponentKind.Pipeline,
                  "UNIVERSAL-SETTLEMENT", "korenet", All, "rest:UNISETTLE"),
                C("settlement-authority", ComponentKind.Pipeline,
                  "SETTLE-AUTHORITY", "korenet", All, "rest:SETTLEAUTH"),
                C("settlement-clearing", ComponentKind.Pipeline, "SETTLE-CLEARING",
                  "korenet", All, "rest:SETTLECLEAR"),
                C("paymentreconciliation", ComponentKind.Pipeline, "PAY-RECON",
                  "korenet", Fiat, "rest:PAYRECON"),
                C("reconciliation-cron", ComponentKind.Pipeline, "RECON-CRON",
                  "korenet", Nothing, "rest:RECON"),
                C("genesis-reconcile", ComponentKind.Pipeline, "GENESIS-RECON",
                  "korenet", Nothing, "rest:RECON"),
                C("kore-reconcile", ComponentKind.Pipeline, "KORE-RECON",
                  "korenet", Nothing, "rest:RECON"),
                C("korevault-credit-reconciliation", ComponentKind.Pipeline,
                  "VAULT-CREDIT-RECON", "korenet", Nothing, "rest:RECON"),

                // ---- corridors ---------------------------------------------------------
                C("korenet-corridor-management", ComponentKind.Corridor,
                  "CORRIDOR-MGMT", "korenet", Nothing, "rest:CORRIDOR"),
                C("mcp-corridor-intelligence", ComponentKind.Corridor,
                  "CORRIDOR-INTEL", "default", Nothing, "rest:CORRIDOR"),
                C("omega40-corridor-intelligence", ComponentKind.Corridor,
                  "CORRIDOR-INTEL-40", "default", Nothing, "rest:CORRIDOR"),

                // ---- toggles ------------------------------------------------------------
                C("togglemanagement", ComponentKind.Toggle, "TOGGLE-MGMT",
                  "default", Nothing, "rest:TOGGLES"),
                C("korenet-togglemanagement", ComponentKind.Toggle,
                  "KORENET-TOGGLES", "korenet", Nothing, "rest:TOGGLES"),

                // ---- vaults ---------------------------------------------------------------
                C("korevault", ComponentKind.Vault, "KOREVAULT", "default",
                  All, "rest:KOREVAULT"),
                C("korevault-master", ComponentKind.Vault, "KOREVAULT-MASTER",
                  "korenet", All, "rest:KOREVAULT"),
                C("korevaultdao", ComponentKind.Vault, "KOREVAULTDAO", "korenet",
                  All, "rest:KOREVAULT"),
                C("vault-dashboard", ComponentKind.Vault, "VAULT-DASHBOARD",
                  "default", Nothing, "rest:KOREVAULT"),
                C("cardtokenvault", ComponentKind.Vault, "CARDTOKEN-VAULT",
                  "default", Fiat, "rest:CARDVAULT"),
                C("card-token-vault", ComponentKind.Vault, "CARD-TOKEN-VAULT",
                  "default", Fiat, "rest:CARDVAULT"),
                C("kip-system-vault", ComponentKind.Vault, "KIP-VAULT",
                  "kip-system", All, "rest:KIPVAULT"),
                C("korenet-genesis-hsm", ComponentKind.Vault, "GENESIS-HSM",
                  "azure", All, "rest:AZVAULT"),
                C("kore-sovereign-seal", ComponentKind.Vault, "SOVEREIGN-SEAL",
                  "azure", All, "rest:AZVAULT"),
                C("korenet-kv", ComponentKind.Vault, "KORENET-KV", "azure",
                  All, "rest:AZVAULT"),
                C("kip-vault-seal", ComponentKind.Vault, "KIP-SEAL", "azure",
                  All, "rest:AZVAULT"),

                // ---- control plane ---------------------------------------------------------
                C("benjii-controlplane", ComponentKind.ControlPlane, "BENJII-CTRL",
                  "default", Nothing, "rest:CTRLPLANE"),
                C("controlcenter", ComponentKind.ControlPlane, "CONTROL-CENTER",
                  "default", Nothing, "none"),  // worker; frontend serves HTTP
                C("controlcenter-frontend", ComponentKind.ControlPlane,
                  "CONTROL-CENTER-FE", "default", Nothing, "rest:CTRLPLANE"),
                C("argocd", ComponentKind.ControlPlane, "ARGOCD", "argocd",
                  Nothing, "rest:ARGOCD"),

                // ---- mesh --------------------------------------------------------------------
                C("koremesh", ComponentKind.Mesh, "KOREMESH", "korenet",
                  All, "rest:KOREMESH"),
                C("apikoremesh", ComponentKind.Mesh, "API-KOREMESH", "default",
                  All, "rest:KOREMESH"),
                C("globalmesh", ComponentKind.Mesh, "GLOBALMESH", "korenet",
                  All, "rest:GLOBALMESH"),
                C("globalmesh-dashboard", ComponentKind.Mesh, "GLOBALMESH-DASH",
                  "korenet", Nothing, "rest:GLOBALMESH"),
                C("mesh", ComponentKind.Mesh, "MESH-CORE", "default",
                  All, "rest:KOREMESH"),
                C("satellitemesh", ComponentKind.Mesh, "SATELLITE-MESH", "default",
                  All, "rest:SATMESH"),
                C("mcp-compliance-mesh", ComponentKind.Mesh, "COMPLIANCE-MESH",
                  "default", Nothing, "rest:COMPMESH"),
                C("omega10-compliance-mesh", ComponentKind.Mesh,
                  "COMPLIANCE-MESH-10", "default", Nothing, "rest:COMPMESH"),
                C("omega10-enterprise-knowledge-graph", ComponentKind.Mesh,
                  "KNOWLEDGE-GRAPH", "default", Nothing, "rest:KG"),
                C("edge-graph", ComponentKind.Mesh, "EDGE-GRAPH", "korenet",
                  Nothing, "rest:EDGEGRAPH"),  // backed by mcp-knowledge-graph

                // ---- sentinel ------------------------------------------------------------------
                C("sentinel", ComponentKind.Sentinel, "SENTINEL", "korenet",
                  Nothing, "rest:SENTINEL"),
                C("sentinel-enforce", ComponentKind.Sentinel, "SENTINEL-ENFORCE",
                  "korenet", Nothing, "rest:SENTINEL"),
                C("sentinel-forceclear-engine", ComponentKind.Sentinel,
                  "SENTINEL-FORCECLEAR", "sentinel", Nothing,
                  "bus:sentinel.forceclear"),  // worker, no listener
                C("sentinel-inbound-worker", ComponentKind.Sentinel,
                  "SENTINEL-INBOUND", "korenet", Nothing,
                  "bus:sentinel.inbound"),  // worker, no svc
                C("sentinel-worker", ComponentKind.Sentinel, "SENTINEL-WORKER",
                  "korenet", Nothing, "rest:SENTINEL"),
                C("sentinel-persona", ComponentKind.Sentinel, "SENTINEL-PERSONA",
                  "korenet", Nothing, "rest:SENTINEL"),
                C("sentinelcli", ComponentKind.Sentinel, "SENTINEL-CLI", "korenet",
                  Nothing, "rest:SENTINEL"),

                // ---- monitoring -------------------------------------------------------------------
                C("monitoring", ComponentKind.Monitor, "MONITORING", "korenet",
                  Nothing, "rest:MONITORING"),
                C("sre-monitoring", ComponentKind.Monitor, "SRE-MONITORING",
                  "korenet", Nothing, "rest:MONITORING"),
                C("autoheal-monitoring", ComponentKind.Monitor, "AUTOHEAL",
                  "korenet", Nothing, "rest:AUTOHEAL"),  // svc targetPort→8088
                C("paylockx-monitor", ComponentKind.Monitor, "PAYLOCKX-MON",
                  "korenet", Nothing, "rest:MONITORING"),
                C("blockchainmonitor", ComponentKind.Monitor, "CHAIN-MONITOR",
                  "korenet", Nothing, "rest:MONITORING"),

                // ---- identity -----------------------------------------------------------------------
                C("koreid", ComponentKind.Identity, "KOREID", "korenet",
                  Nothing, "rest:KOREID"),
                C("lick-controller", ComponentKind.Identity, "LICK-CTRL",
                  "kip-system", Nothing, "rest:LICK"),
            };
            foreach (var name in EdgeDeployments)
                list.Add(C(name, ComponentKind.EdgeAgent, name.ToUpperInvariant(),
                           "korenet", Fiat, "rest:EDGE"));
            for (var i = 0; i < list.Count; i++)
            {
                var c = list[i];
                if (c.Svc.Length == 0 &&
                    VerifiedSvc.TryGetValue(c.Name, out var v))
                    list[i] = c with { Svc = v };
            }
            return list;
        }

        /// <summary>In-cluster endpoint "name.ns:port" — the verified
        /// svc override, else derived from the component name+namespace.</summary>
        public static string ServiceFqdn(EstateComponent c,
            string defaultPort = "80") =>
            c.Svc.Length > 0 ? c.Svc : $"{c.Name}.{c.Namespace}:{defaultPort}";

        /// <summary>Rail name per component class.</summary>
        public static readonly IReadOnlyDictionary<ComponentKind, string> RailNames =
            new Dictionary<ComponentKind, string>
            {
                [ComponentKind.Ledger] = "LEDGERS",
                [ComponentKind.Chain] = "KORECHAIN",
                [ComponentKind.Rpc] = "RPC-SERVERS",
                [ComponentKind.Router] = "ROUTERS",
                [ComponentKind.Oracle] = "ORACLES",
                [ComponentKind.BankAgent] = "BANK-AGENTS",
                [ComponentKind.EdgeAgent] = "EDGE-AGENTS",
                [ComponentKind.Gateway] = "GATEWAYS",
                [ComponentKind.Card] = "CARDS",
                [ComponentKind.Pipeline] = "PIPELINES",
                [ComponentKind.Corridor] = "CORRIDORS",
                [ComponentKind.Toggle] = "TOGGLES",
                [ComponentKind.Vault] = "VAULTS",
                [ComponentKind.ControlPlane] = "CONTROL-PLANE",
                [ComponentKind.Mesh] = "MESH",
                [ComponentKind.Sentinel] = "SENTINELS",
                [ComponentKind.Monitor] = "MONITORING",
                [ComponentKind.Identity] = "IDENTITY",
            };

        public static IEnumerable<EstateComponent> ByKind(ComponentKind kind) =>
            Components.Where(c => c.Kind == kind);

        /// <summary>
        /// Register every estate component-class rail into the topology.
        /// Carrying kinds produce live rails; control/observe kinds produce
        /// rails with empty asset sets — their terminals are registered but
        /// can never appear on a valid settlement path.
        /// </summary>
        public static void RegisterIntoTopology(RailTopology topology)
        {
            foreach (var (kind, railName) in RailNames)
            {
                var comps = ByKind(kind).ToList();
                var carrying = comps.Where(c => c.Carries.Count > 0)
                                    .Select(c => c.Terminal).ToArray();
                var observers = comps.Where(c => c.Carries.Count == 0)
                                     .Select(c => c.Terminal).ToArray();
                if (carrying.Length > 0)
                {
                    var carries = comps.SelectMany(c => c.Carries)
                                       .Distinct(StringComparer.OrdinalIgnoreCase)
                                       .ToArray();
                    topology.RegisterRail(railName, carries, carrying);
                }
                if (observers.Length > 0)
                {
                    // registered but carrying nothing — a hop naming them
                    // fails "shares no rail carrying X", never "unregistered"
                    topology.RegisterRail(
                        carrying.Length > 0 ? railName + "-OBSERVE" : railName,
                        Array.Empty<string>(), observers);
                }
            }
        }

        /// <summary>Rail a component lands on (observe variant if it carries
        /// nothing and its class rail has carrying members).</summary>
        public static string RailOf(EstateComponent c)
        {
            var rail = RailNames[c.Kind];
            var hasCarriers = ByKind(c.Kind).Any(x => x.Carries.Count > 0);
            return c.Carries.Count > 0 || !hasCarriers
                ? rail : rail + "-OBSERVE";
        }

        /// <summary>Self-check: every component terminal on its class rail.</summary>
        public static (int Components, int Unregistered) SelfTest()
        {
            var topo = new RailTopology();
            RegisterIntoTopology(topo);
            var missing = Components.Count(
                c => !topo.RailsOf(c.Terminal).Contains(RailOf(c)));
            return (Components.Count, missing);
        }
    }
}
