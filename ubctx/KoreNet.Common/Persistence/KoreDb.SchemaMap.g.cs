namespace KoreNet.Common.Persistence;

/// <summary>Source-DB to target-schema map generated from db/migration-specs/consolidated.spec.json.</summary>
public static partial class KoreDb
{
    private static readonly IReadOnlyDictionary<string, IReadOnlyDictionary<string, string>> SourceSchemaMap =
        new Dictionary<string, IReadOnlyDictionary<string, string>>(StringComparer.OrdinalIgnoreCase)
        {
            ["korenet"] = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase) { ["public"] = "korenet" },
            ["korenet_arming"] = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase) { ["public"] = "arming" },
            ["korenet_auth"] = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase) { ["public"] = "auth" },
            ["korenet_brain"] = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase) { ["genesis_block"] = "brain_genesis_block", ["knowledge_graph"] = "brain_knowledge_graph", ["memory_fabric"] = "brain_memory_fabric", ["presence_mesh"] = "brain_presence_mesh" },
            ["korenet_crm"] = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase) { ["public"] = "crm" },
            ["korenet_entities"] = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase) { ["public"] = "entities" },
            ["korenet_fabric"] = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase) { ["card_issuance"] = "card_issuance", ["executor_persistence"] = "executor_persistence", ["fabric_migration"] = "fabric_migration", ["finality"] = "finality", ["genesis_audit"] = "genesis_audit", ["genesis_core"] = "genesis_core", ["genesis_finalization"] = "genesis_finalization", ["genesis_ledger"] = "genesis_ledger", ["genesis_remediation"] = "genesis_remediation", ["genesis_reports"] = "genesis_reports", ["genesis_topology"] = "genesis_topology", ["globalpipelines"] = "globalpipelines", ["kore_control"] = "kore_control", ["ledger"] = "ledger", ["ledger_finality"] = "ledger_finality", ["ops"] = "ops", ["payments_sa"] = "payments_sa", ["public"] = "fabric", ["railsync"] = "railsync", ["reconcile"] = "reconcile", ["settlement"] = "settlement", ["settlement_authority"] = "settlement_authority", ["teams"] = "teams", ["verification_core"] = "verification_core" },
            ["korenet_gssc"] = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase) { ["gssc"] = "gssc" },
            ["korenet_onboarding"] = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase) { ["public"] = "onboarding" },
            ["korenet_payments"] = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase) { ["public"] = "payments" },
            ["korenet_persistence"] = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase) { ["public"] = "persistence" },
            ["korenet_reconcile"] = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase) { ["reconcile"] = "reconcile" },
            ["korenet_topology"] = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase) { ["public"] = "topology" },
            ["koreops"] = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase) { ["public"] = "koreops" },
            ["mlg_anomaly_hunt"] = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase) { ["public"] = "mlg_anomaly_hunt" },
        };
}
