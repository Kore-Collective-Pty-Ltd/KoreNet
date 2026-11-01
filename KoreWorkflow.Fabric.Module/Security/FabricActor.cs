using System.Security.Claims;
using KoreWorkflow.Fabric.Actions;

namespace KoreWorkflow.Fabric.Security;

public sealed record FabricActor(string Id, string Name, string TenantId, IReadOnlySet<string> Roles)
{
    public const string PlatformTenant = "platform";

    public bool Has(string role) => Roles.Contains(role) || Roles.Contains(FabricRoles.Admin);

    public static FabricActor From(ClaimsPrincipal principal)
    {
        var id = principal.FindFirstValue("preferred_username")
            ?? principal.FindFirstValue(ClaimTypes.Email)
            ?? principal.FindFirstValue("email")
            ?? principal.FindFirstValue(ClaimTypes.NameIdentifier)
            ?? principal.FindFirstValue("sub")
            ?? throw new InvalidOperationException("authenticated principal has no subject");
        var name = principal.FindFirstValue("name") ?? id;
        var tenant = principal.FindFirstValue("tid") ?? principal.FindFirstValue("tenant") ?? PlatformTenant;
        var raw = principal.FindAll(ClaimTypes.Role).Select(c => c.Value)
            .Concat(principal.FindAll("roles").Select(c => c.Value));
        return new FabricActor(id.ToLowerInvariant(), name, tenant, MapRoles(raw));
    }

    /// <summary>Maps portal / Entra app roles onto fabric roles. Unknown roles grant nothing.</summary>
    public static IReadOnlySet<string> MapRoles(IEnumerable<string> roles)
    {
        var mapped = new HashSet<string>(StringComparer.Ordinal);
        foreach (var role in roles.Select(r => r.Trim().ToLowerInvariant()))
        {
            switch (role)
            {
                case "superadmin":
                case "admin":
                case FabricRoles.Admin:
                    mapped.UnionWith([FabricRoles.Admin, FabricRoles.Operator, FabricRoles.Approver, FabricRoles.Signer]);
                    break;
                case "portal_admin":
                case "ops":
                case FabricRoles.Operator:
                    mapped.Add(FabricRoles.Operator);
                    break;
                case "approver":
                case FabricRoles.Approver:
                    mapped.Add(FabricRoles.Approver);
                    break;
                case "signer":
                case FabricRoles.Signer:
                    mapped.Add(FabricRoles.Signer);
                    break;
            }
        }
        return mapped;
    }
}
