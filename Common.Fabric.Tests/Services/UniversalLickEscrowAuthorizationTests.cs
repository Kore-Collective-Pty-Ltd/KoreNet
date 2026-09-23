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
/// Escrow authorisation previously compared signer identifiers against a hardcoded
/// roster of five names, and counted OCCURRENCES rather than distinct signers - so
/// the same signer repeated twice satisfied the "2-of-N multi-sig" threshold alone.
/// </summary>
/// <remarks>
/// Every case lives in one sequential test with try/finally restore, matching
/// UniversalLickRs256Tests: the allowlist is a process-global environment variable,
/// so splitting these across parallel xUnit classes would race.
/// </remarks>
public class UniversalLickEscrowAuthorizationTests
{
    private const string AllowlistEnvVar = "KORE_ESCROW_AUTHORIZED_SIGNERS";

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
    public async Task EscrowAuthorizationRequiresDistinctConfiguredSigners()
    {
        var original = Environment.GetEnvironmentVariable(AllowlistEnvVar);
        try
        {
            var service = BuildService();

            // Nothing configured: authorises nobody rather than falling back to a roster.
            Environment.SetEnvironmentVariable(AllowlistEnvVar, null);
            Assert.False(
                await service.ValidateEscrowAuthenticationAsync(
                    "ESC-1", new List<string> { "alice", "bob" }),
                "an unconfigured allowlist must authorise no one");

            // The retired hardcoded roster must no longer be honoured.
            Assert.False(
                await service.ValidateEscrowAuthenticationAsync(
                    "ESC-2", new List<string> { "bryan-maiden", "general-benjii" }),
                "the hardcoded roster must not survive as an implicit default");

            Environment.SetEnvironmentVariable(AllowlistEnvVar, "alice,bob,carol");

            // Two distinct configured signers.
            Assert.True(
                await service.ValidateEscrowAuthenticationAsync(
                    "ESC-3", new List<string> { "alice", "bob" }));

            // The defect: one signer repeated previously met the 2-of-N threshold.
            Assert.False(
                await service.ValidateEscrowAuthenticationAsync(
                    "ESC-4", new List<string> { "alice", "alice" }),
                "one signer repeated must not satisfy a 2-of-N threshold");

            // Same, with casing and whitespace used to disguise the repeat.
            Assert.False(
                await service.ValidateEscrowAuthenticationAsync(
                    "ESC-5", new List<string> { "alice", " ALICE " }),
                "case and whitespace must not manufacture a second signer");

            // A configured signer plus an unknown one is still only one signer.
            Assert.False(
                await service.ValidateEscrowAuthenticationAsync(
                    "ESC-6", new List<string> { "alice", "mallory" }));

            // Unknown signers alone.
            Assert.False(
                await service.ValidateEscrowAuthenticationAsync(
                    "ESC-7", new List<string> { "mallory", "trudy" }));

            // Empty and whitespace entries cannot pad the count.
            Assert.False(
                await service.ValidateEscrowAuthenticationAsync(
                    "ESC-8", new List<string> { "alice", "", "   " }));

            // Genuine two-of-three, presented out of order and oddly cased.
            Assert.True(
                await service.ValidateEscrowAuthenticationAsync(
                    "ESC-9", new List<string> { "CAROL", "alice" }));

            // An empty list authorises nothing.
            Assert.False(
                await service.ValidateEscrowAuthenticationAsync(
                    "ESC-10", new List<string>()));
        }
        finally
        {
            Environment.SetEnvironmentVariable(AllowlistEnvVar, original);
        }
    }
}
