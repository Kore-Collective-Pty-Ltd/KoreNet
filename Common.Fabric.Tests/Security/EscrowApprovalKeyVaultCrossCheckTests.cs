using System;
using System.IO;
using System.Text.Json;
using Common.Fabric.Security;
using Xunit;

namespace Common.Fabric.Tests.Security;

/// <summary>
/// Checks a real Key Vault-produced approval (from Scripts/sign-escrow-approval.ps1) against
/// the committed registry. Runs only when KORE_ESCROW_SELFTEST_APPROVAL points at one.
/// </summary>
public sealed class EscrowApprovalKeyVaultCrossCheckTests
{
    [Fact]
    public void KeyVaultSignedApprovalVerifiesButOneSignerIsNotEnough()
    {
        var approvalPath = Environment.GetEnvironmentVariable("KORE_ESCROW_SELFTEST_APPROVAL");
        var registryPath = Environment.GetEnvironmentVariable("KORE_ESCROW_SELFTEST_REGISTRY");
        var escrowId = Environment.GetEnvironmentVariable("KORE_ESCROW_SELFTEST_ESCROW_ID");
        if (string.IsNullOrEmpty(approvalPath) || string.IsNullOrEmpty(registryPath) || string.IsNullOrEmpty(escrowId))
            return;

        var approval = JsonSerializer.Deserialize<EscrowSignerApproval>(
            File.ReadAllText(approvalPath),
            new JsonSerializerOptions { PropertyNameCaseInsensitive = true })!;
        var registry = EscrowSignerRegistry.Parse(File.ReadAllText(registryPath));
        var verifier = new EscrowApprovalVerifier(() => registry, new InMemoryEscrowApprovalNonceStore(), TimeProvider.System);

        var decision = verifier.Verify(escrowId, approval.Action, new[] { approval });

        Assert.Equal(new[] { approval.SignerId }, decision.VerifiedSigners);
        Assert.False(decision.Authorized);
    }
}
