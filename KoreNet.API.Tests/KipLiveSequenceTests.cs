using Fabric.Data.Data.Models;
using Fabric.Data.Repositories;
using global::Common.Fabric.Audit;
using KoreNet.API.Controllers;
using KoreNet.API.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// Regression tests for the KIP live-sequence hardening (GAP-006/009):
/// the HANDSHAKE phase must gate on a real, bank-accepted pairing record —
/// never on a non-empty vaultId or a caller-supplied default.
/// </summary>
public sealed class KipLiveSequenceTests
{
    private sealed class RecordingAuditTrail : IAuditTrail
    {
        public List<(string action, object data)> Entries { get; } = new();
        public Task LogAsync(string action, object data) { Entries.Add((action, data)); return Task.CompletedTask; }
        public Task LogAsync(AuditEntry entry) => Task.CompletedTask;
        public Task LogSecurityEventAsync(string eventType, string userId, object details) => Task.CompletedTask;
        public Task LogVaultOperationAsync(string vaultId, string operation, object details) => Task.CompletedTask;
        public Task LogComplianceEventAsync(string complianceType, object data) => Task.CompletedTask;
    }

    private sealed class StubPairingVerifier : IKipPairingVerifier
    {
        private readonly (bool ok, string detail) _result;
        public int Calls;
        public StubPairingVerifier(bool ok, string detail = "stub") => _result = (ok, detail);
        public Task<(bool verified, string detail)> VerifyVaultPairingAsync(string vaultId, string bic, CancellationToken ct)
        { Calls++; return Task.FromResult(_result); }
    }

    private static KipLivePhaseRequest Req(bool? failGate = null) => new()
    {
        Bic = "SBZAZAJJ",
        VaultId = "TEST_VAULT",
        KipSessionId = "KIP-TEST",
        CorrelationId = "corr-1",
        Uetr = "UETR-1",
        SsiRef = "SSI-1",
        LedgerBalanceZar = 100m,
        FailGate = failGate,
    };

    // ---------- KipPairingVerifier (repository-backed) ----------

    private static Mock<IBankAccountPairingRepository> RepoReturning(BankAccountPairing? pairing)
    {
        var repo = new Mock<IBankAccountPairingRepository>();
        repo.Setup(r => r.GetByVaultIdAsync(It.IsAny<string>())).ReturnsAsync(pairing!);
        return repo;
    }

    [Fact]
    public async Task Verifier_NoPairing_Fails()
    {
        var v = new KipPairingVerifier(RepoReturning(null).Object);
        var (ok, _) = await v.VerifyVaultPairingAsync("V1", "BICX", default);
        Assert.False(ok);
    }

    [Fact]
    public async Task Verifier_InactivePairing_Fails()
    {
        var v = new KipPairingVerifier(RepoReturning(new BankAccountPairing { Id = "P1", IsActive = false, BankAccepted = true }).Object);
        var (ok, _) = await v.VerifyVaultPairingAsync("V1", "BICX", default);
        Assert.False(ok);
    }

    [Fact]
    public async Task Verifier_ActiveButNotBankAccepted_Fails()
    {
        // The GAP-009 case: internal record exists and is "active" — still not
        // external trust.
        var v = new KipPairingVerifier(RepoReturning(new BankAccountPairing { Id = "P1", IsActive = true, BankAccepted = false }).Object);
        var (ok, detail) = await v.VerifyVaultPairingAsync("V1", "BICX", default);
        Assert.False(ok);
        Assert.Contains("bank-acceptance", detail);
    }

    [Fact]
    public async Task Verifier_ActiveAndBankAccepted_Passes()
    {
        var v = new KipPairingVerifier(RepoReturning(new BankAccountPairing { Id = "P1", IsActive = true, BankAccepted = true, BankAcceptedAt = DateTime.UtcNow }).Object);
        var (ok, _) = await v.VerifyVaultPairingAsync("V1", "BICX", default);
        Assert.True(ok);
    }

    // ---------- KipLiveSequenceRunner.RunAsync ----------

    [Fact]
    public async Task Run_HandshakeRejected_FailGate_HaltsAtHandshake()
    {
        var result = await KipLiveSequenceRunner.RunAsync(
            new RecordingAuditTrail(), NullLogger.Instance, Req(failGate: true),
            overrideActive: false,
            pairingVerifier: new StubPairingVerifier(false, "no bank acceptance"));

        Assert.False(result.Success);
        Assert.Equal("HANDSHAKE", result.HaltedAt);
        Assert.Single(result.Phases); // never reached later phases
    }

    [Fact]
    public async Task Run_HandshakeRejected_NoFailGate_Continues()
    {
        var result = await KipLiveSequenceRunner.RunAsync(
            new RecordingAuditTrail(), NullLogger.Instance, Req(failGate: false),
            overrideActive: false,
            pairingVerifier: new StubPairingVerifier(false));

        Assert.Equal(5, result.Phases.Count); // ran to the end, flagged per-phase
        Assert.False((bool)result.Phases[0]["success"]!);
    }

    [Fact]
    public async Task Run_VerifiedPairing_CompletesSequence()
    {
        var verifier = new StubPairingVerifier(true, "bank-accepted");
        var result = await KipLiveSequenceRunner.RunAsync(
            new RecordingAuditTrail(), NullLogger.Instance, Req(failGate: true),
            overrideActive: false,
            pairingVerifier: verifier);

        Assert.True(result.Success);
        Assert.Null(result.HaltedAt);
        Assert.Equal(5, result.Phases.Count);
        Assert.Equal(1, verifier.Calls); // verified exactly once, at HANDSHAKE
    }

    [Fact]
    public async Task Run_NoVerifier_Configured_Fails()
    {
        var result = await KipLiveSequenceRunner.RunAsync(
            new RecordingAuditTrail(), NullLogger.Instance, Req(failGate: true),
            overrideActive: false,
            pairingVerifier: null);

        Assert.False(result.Success);
        Assert.Equal("HANDSHAKE", result.HaltedAt);
    }

    [Fact]
    public async Task Run_SkipEnvVar_NotHonoured_WithoutHostOptIn()
    {
        // KIP_SKIP_LIVE_HANDSHAKE must be ignored unless allowSkipEnv is true.
        Environment.SetEnvironmentVariable("KIP_SKIP_LIVE_HANDSHAKE", "true");
        try
        {
            var result = await KipLiveSequenceRunner.RunAsync(
                new RecordingAuditTrail(), NullLogger.Instance, Req(failGate: true),
                overrideActive: false,
                pairingVerifier: new StubPairingVerifier(false),
                allowSkipEnv: false);
            Assert.False(result.Success);
        }
        finally
        {
            Environment.SetEnvironmentVariable("KIP_SKIP_LIVE_HANDSHAKE", null);
        }
    }

    [Fact]
    public async Task Run_SkipEnvVar_Honoured_WithHostOptIn()
    {
        Environment.SetEnvironmentVariable("KIP_SKIP_LIVE_HANDSHAKE", "true");
        try
        {
            var result = await KipLiveSequenceRunner.RunAsync(
                new RecordingAuditTrail(), NullLogger.Instance, Req(failGate: true),
                overrideActive: false,
                pairingVerifier: new StubPairingVerifier(false),
                allowSkipEnv: true);
            Assert.True(result.Success);
        }
        finally
        {
            Environment.SetEnvironmentVariable("KIP_SKIP_LIVE_HANDSHAKE", null);
        }
    }

    [Fact]
    public async Task Run_SovereignOverride_SoftPasses()
    {
        var result = await KipLiveSequenceRunner.RunAsync(
            new RecordingAuditTrail(), NullLogger.Instance, Req(failGate: true),
            overrideActive: true,
            pairingVerifier: new StubPairingVerifier(false));

        Assert.True(result.Success);
        Assert.True(result.OverrideSoftPass);
    }
}
