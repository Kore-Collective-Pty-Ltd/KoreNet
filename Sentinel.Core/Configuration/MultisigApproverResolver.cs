using Microsoft.Extensions.Configuration;

namespace Sentinel.Core.Configuration;

/// <summary>
/// Resolves the LICK signer id for a named multisig approver.
/// Canonical Key Vault (koreconfigsa) name: MULTISIG-SIGNER-ID-{APPROVER}, e.g.
/// MULTISIG-SIGNER-ID-BRYAN. Configuration key Multisig:Approvers:{Approver} and the
/// MULTISIG_SIGNER_ID_{APPROVER} environment variable are accepted for local and CI use.
/// Returns null when an approver has no configured signer id. There is deliberately no
/// default: an approver the platform cannot identify must not be able to approve, and a
/// shared fallback id would let one person satisfy a multi-party quorum alone.
/// </summary>
public static class MultisigApproverResolver
{
    public static Guid? ResolveSignerId(IConfiguration configuration, string approver)
    {
        if (configuration is null || string.IsNullOrWhiteSpace(approver))
        {
            return null;
        }

        var name = approver.Trim();
        var upper = name.ToUpperInvariant();

        var candidate = FirstNonEmpty(
            configuration[$"Multisig:Approvers:{name}"],
            configuration[$"MULTISIG-SIGNER-ID-{upper}"],
            Environment.GetEnvironmentVariable($"MULTISIG_SIGNER_ID_{upper}"));

        return Guid.TryParse(candidate, out var signerId) && signerId != Guid.Empty
            ? signerId
            : null;
    }

    public static string SecretName(string approver) =>
        $"MULTISIG-SIGNER-ID-{approver.Trim().ToUpperInvariant()}";

    private static string? FirstNonEmpty(params string?[] values) =>
        values.FirstOrDefault(v => !string.IsNullOrWhiteSpace(v));
}
