using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace Common.Fabric.Tests.Services;

/// <summary>
/// Escrow authorisation used to accept caller-supplied signer identifiers, first against a
/// hardcoded roster and then against a configured allowlist. Identifiers prove nothing, so
/// the identifier-only path now rejects everything; signed approvals go through
/// <see cref="Common.Fabric.Security.IEscrowApprovalVerifier"/>.
/// </summary>
public class UniversalLickEscrowAuthorizationTests
{
    private const string LegacyAllowlistEnvVar = "KORE_ESCROW_AUTHORIZED_SIGNERS";

    private static UniversalLickService BuildService()
    {
        var keyService = new Mock<ILickKeyService>();
        keyService
            .Setup(k => k.GetLickKeyAsync(It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(Convert.ToBase64String("escrow-test-key"u8.ToArray()));

        var audit = new Mock<IAuditTrail>();
        audit.Setup(a => a.LogAsync(It.IsAny<string>(), It.IsAny<object>()))
            .Returns(Task.CompletedTask);

        return new UniversalLickService(
            NullLogger<UniversalLickService>.Instance,
            keyService.Object,
            audit.Object,
            Mock.Of<IEncryptionService>());
    }

    [Fact]
    public async Task IdentifierOnlyEscrowAuthenticationAlwaysRejects()
    {
        var original = Environment.GetEnvironmentVariable(LegacyAllowlistEnvVar);
        try
        {
            var service = BuildService();

            foreach (var configured in new string?[] { null, "alice,bob,carol" })
            {
                Environment.SetEnvironmentVariable(LegacyAllowlistEnvVar, configured);

                Assert.False(await service.ValidateEscrowAuthenticationAsync(
                    "ESC-1", new List<string> { "alice", "bob" }),
                    "typed names must not authorise an escrow, allowlisted or not");
                Assert.False(await service.ValidateEscrowAuthenticationAsync(
                    "ESC-2", new List<string> { "bryan-maiden", "general-benjii" }));
                Assert.False(await service.ValidateEscrowAuthenticationAsync(
                    "ESC-3", new List<string> { "CAROL", "alice", "bob" }));
                Assert.False(await service.ValidateEscrowAuthenticationAsync(
                    "ESC-4", new List<string>()));
            }
        }
        finally
        {
            Environment.SetEnvironmentVariable(LegacyAllowlistEnvVar, original);
        }
    }
}
