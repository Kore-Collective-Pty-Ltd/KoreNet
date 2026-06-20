using System.Text.Json;
using System.Text.Json.Serialization;

namespace Sentinel.Core.Models;

public class KrptBlock
{
    public string AnchorId { get; set; } = string.Empty;
    public string Type { get; set; } = string.Empty;
    public string Edition { get; set; } = "TOTALITY";
    public string Version { get; set; } = "1.0";
    public KrptIssuer Issuer { get; set; } = new();
    public KrptSubject Subject { get; set; } = new();
    public string Status { get; set; } = "ACTIVE";
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public List<string> Propagation { get; set; } = new();
    public JsonElement? AdditionalData { get; set; }
}

public class KrptIssuer
{
    public string Authority { get; set; } = string.Empty;
    public string Role { get; set; } = string.Empty;
}

public class KrptSubject
{
    public string Entity { get; set; } = string.Empty;
    public string Role { get; set; } = string.Empty;
}

public class SentinelActivationBlock : KrptBlock
{
    public SentinelDirectives SentinelDirectives { get; set; } = new();

    public SentinelActivationBlock()
    {
        Type = "Sentinel.Activation";
    }
}

public class SentinelDirectives
{
    public string RequiredSignature { get; set; } = string.Empty;
    public string RequiredRole { get; set; } = string.Empty;
    public bool BlockUnverifiedActions { get; set; } = true;
    public FinalityEnforce FinalityEnforce { get; set; } = new();
    public KrptEvents KrptEvents { get; set; } = new();
}

public class FinalityEnforce
{
    public bool MayInitiate { get; set; } = false;
    public bool MayExecuteIfSovAuthorized { get; set; } = true;
}

public class KrptEvents
{
    public bool AllowIfSovSigned { get; set; } = true;
    public bool RejectRoleEscalation { get; set; } = true;
    public bool LogAll { get; set; } = true;
}

public class FabricOpsProfileBlock : KrptBlock
{
    public FabricPermissions FabricPermissions { get; set; } = new();
    public EnforcementConfig Enforcement { get; set; } = new();

    public FabricOpsProfileBlock()
    {
        Type = "Fabric.OpsProfile";
    }
}

public class FabricPermissions
{
    public Dictionary<string, string> Jobs { get; set; } = new();
    public Dictionary<string, string> Endpoints { get; set; } = new();
    public FabricLimits Limits { get; set; } = new();
}

public class FabricLimits
{
    public int MaxParallelJobs { get; set; } = 3;
    public bool RequireDryRunBeforeFirstLive { get; set; } = false;
}

public class EnforcementConfig
{
    public string CheckDelegationAnchor { get; set; } = string.Empty;
    public string CheckSentinelActivation { get; set; } = string.Empty;
}

public enum KrptBlockStatus
{
    Active,
    Inactive,
    Suspended,
    Revoked,
    Pending
}

public enum EntityRole
{
    SovereignController,
    Tier1Administrator,
    Tier2OperationalExecutor,
    Tier3Operator,
    Tier4Viewer,
    Tier5Auditor
}

public static class KrptBlockTypes
{
    public const string SentinelActivation = "Sentinel.Activation";
    public const string FabricOpsProfile = "Fabric.OpsProfile";
    public const string DelegationAnchor = "Delegation.Anchor";
    public const string ComplianceDirective = "Compliance.Directive";
    public const string LiquidityGrant = "Liquidity.Grant";
    public const string VaultAccess = "Vault.Access";
}

public static class KrptAuthorities
{
    public const string BryanWMaiden = "LICK.V3[BRYAN_W_MAIDEN]";
    public const string GeneralBenjii = "LICK.V3[GENERAL_BENJII]";
    public const string KoreSocietyDAO = "LICK.V3[KORE_SOCIETY_DAO]";
    public const string NotaryPublic = "LICK.V3[NOTARY_PUBLIC]";
}

public static class KrptRoles
{
    public const string SovereignController = "Sovereign.Controller";
    public const string Tier1Administrator = "Tier1.Administrator";
    public const string Tier2OperationalExecutor = "Tier2.OperationalExecutor";
    public const string Tier3Operator = "Tier3.Operator";
    public const string Tier4Viewer = "Tier4.Viewer";
}

public static class KrptPropagationTargets
{
    public static readonly string[] SentinelCore = new[]
    {
        "Sentinel.Core",
        "KRPT.Matrix",
        "KoreFabric.Operations",
        "KoreLedger.FinalityEngine"
    };

    public static readonly string[] FabricOperations = new[]
    {
        "Fabric.Data",
        "Fabric.Settlement",
        "Fabric.Compliance",
        "Fabric.Visibility"
    };
}
