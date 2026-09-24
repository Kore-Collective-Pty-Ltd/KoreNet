using System;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using KoreVault.Master.Models;
using KoreVault.Master.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreVault.Master.Tests;

/// <summary>
/// Verifies the quantum key rotation service does real Key Vault-backed work and fails
/// closed: an empty generated key aborts the rotation instead of reporting success.
/// </summary>
public class QuantumKeyRotationTests
{
    private static KeyRotationRequest RootRequest() => new()
    {
        KeyType = "root_keys",
        Algorithm = "CRYSTALS-Dilithium3",
        RotationReason = "unit-test"
    };

    private static Mock<IAuditTrail> Audit()
    {
        var audit = new Mock<IAuditTrail>();
        audit.Setup(a => a.LogAsync(It.IsAny<string>(), It.IsAny<object>())).Returns(Task.CompletedTask);
        audit.Setup(a => a.LogSecurityEventAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<object>()))
            .Returns(Task.CompletedTask);
        return audit;
    }

    [Fact]
    public async Task ExecuteKeyRotation_FailsClosed_WhenKeyGenerationReturnsEmpty()
    {
        var keys = new Mock<ILickKeyService>();
        keys.Setup(k => k.GenerateKeyAsync(It.IsAny<int>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(string.Empty); // generation failure => must abort

        var svc = new QuantumKeyRotationService(
            NullLogger<QuantumKeyRotationService>.Instance, Audit().Object, keys.Object);

        await Assert.ThrowsAsync<InvalidOperationException>(() => svc.ExecuteKeyRotationAsync(RootRequest()));
    }

    [Fact]
    public async Task ExecuteKeyRotation_Completes_WhenBackendHealthy()
    {
        var keys = new Mock<ILickKeyService>();
        keys.Setup(k => k.GenerateKeyAsync(It.IsAny<int>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(Convert.ToBase64String(new byte[32]));
        keys.Setup(k => k.StoreLickKeyAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .Returns(Task.CompletedTask);
        keys.Setup(k => k.SetActiveKeyAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .Returns(Task.CompletedTask);
        keys.Setup(k => k.GetCurrentKeyIdAsync(It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync("v1"); // read-back proves presence
        keys.Setup(k => k.SignAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync("signature");
        keys.Setup(k => k.ValidateLickSignatureAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(true);

        var svc = new QuantumKeyRotationService(
            NullLogger<QuantumKeyRotationService>.Instance, Audit().Object, keys.Object);

        var result = await svc.ExecuteKeyRotationAsync(RootRequest());

        Assert.Equal("COMPLETED", result.Status);
        Assert.NotEmpty(result.NewKeyIds);
    }

    [Fact]
    public async Task ExecuteKeyRotation_FailsClosed_WhenNewKeyNotRetrievable()
    {
        var keys = new Mock<ILickKeyService>();
        keys.Setup(k => k.GenerateKeyAsync(It.IsAny<int>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(Convert.ToBase64String(new byte[32]));
        keys.Setup(k => k.StoreLickKeyAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .Returns(Task.CompletedTask);
        keys.Setup(k => k.SetActiveKeyAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .Returns(Task.CompletedTask);
        keys.Setup(k => k.GetCurrentKeyIdAsync(It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(string.Empty); // key not present after store => must abort

        var svc = new QuantumKeyRotationService(
            NullLogger<QuantumKeyRotationService>.Instance, Audit().Object, keys.Object);

        await Assert.ThrowsAsync<InvalidOperationException>(() => svc.ExecuteKeyRotationAsync(RootRequest()));
    }
}
