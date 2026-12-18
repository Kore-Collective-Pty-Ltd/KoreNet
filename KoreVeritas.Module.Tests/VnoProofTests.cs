using ControlPlaneEvents.Publisher;
using FluentAssertions;
using KoreVeritas.Module.Models;
using KoreVeritas.Module.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreVeritas.Module.Tests;

public sealed class VnoProofTests
{
    private static VeritasService BuildService(bool omniviewDriftActive = false)
    {
        var cpEvents = new Mock<IControlPlaneEventPublisher>();
        cpEvents
            .Setup(p => p.PublishAsync(
                It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string>(),
                It.IsAny<string>(), It.IsAny<object?>(),
                It.IsAny<IEnumerable<string>?>(), It.IsAny<CancellationToken>()))
            .Returns(Task.CompletedTask);

        var svc = new VeritasService(null!, cpEvents.Object, null!, NullLogger<VeritasService>.Instance);
        if (omniviewDriftActive) svc.SetOmniViewDrift(true);
        return svc;
    }

    [Fact]
    public async Task PII_claims_are_stripped_from_vno_proof()
    {
        var svc = BuildService();
        var request = new EmitProofRequest
        {
            CorrelationId = "corr-pii-001",
            ProofType = VnoProofType.SettlementNarrative,
            SubjectHash = "sha256:abc123",
            Source = "test",
            Claims = new Dictionary<string, string>
            {
                ["step"] = "completed",         // safe
                ["amount"] = "100000",           // PII — must be stripped
                ["account"] = "ACC-0001",        // PII — must be stripped
                ["iban"] = "ZA12345600000001",   // PII — must be stripped
                ["name"] = "Test User",          // PII — must be stripped
                ["corridor"] = "ZA-USD"          // safe
            }
        };

        var proof = await svc.EmitProofAsync(request);

        proof.Claims.Should().ContainKey("step");
        proof.Claims.Should().ContainKey("corridor");
        proof.Claims.Should().NotContainKey("amount");
        proof.Claims.Should().NotContainKey("account");
        proof.Claims.Should().NotContainKey("iban");
        proof.Claims.Should().NotContainKey("name");
    }

    [Fact]
    public async Task OmniView_drift_blocks_settlement_narrative_emission()
    {
        var svc = BuildService(omniviewDriftActive: true);
        var request = new EmitProofRequest
        {
            CorrelationId = "corr-drift-001",
            ProofType = VnoProofType.SettlementNarrative,
            SubjectHash = "sha256:abc",
            Source = "orchestrator"
        };

        var act = async () => await svc.EmitProofAsync(request);
        await act.Should().ThrowAsync<InvalidOperationException>()
            .WithMessage("*OmniView*");
    }

    [Fact]
    public async Task OmniView_drift_active_allows_divergence_proof_emission()
    {
        var svc = BuildService(omniviewDriftActive: true);
        var request = new EmitProofRequest
        {
            CorrelationId = "corr-div-001",
            ProofType = VnoProofType.DivergenceProof,  // specifically allowed during drift
            SubjectHash = "sha256:diverged",
            Source = "sentinel"
        };

        var proof = await svc.EmitProofAsync(request);
        proof.Should().NotBeNull();
        proof.ProofType.Should().Be(VnoProofType.DivergenceProof);
    }

    [Fact]
    public async Task Valid_proof_has_non_empty_proof_id_and_timestamp()
    {
        var svc = BuildService();
        var proof = await svc.EmitProofAsync(new EmitProofRequest
        {
            CorrelationId = "corr-valid-001",
            ProofType = VnoProofType.AuthorityAttestation,
            SubjectHash = "sha256:valid",
            Source = "praetor"
        });

        proof.ProofId.Should().NotBeNullOrWhiteSpace();
        proof.EmittedAt.Should().BeCloseTo(DateTimeOffset.UtcNow, TimeSpan.FromSeconds(5));
    }

    [Fact]
    public async Task Halt_proof_emitted_without_drift_succeeds()
    {
        var svc = BuildService(omniviewDriftActive: false);
        var proof = await svc.EmitProofAsync(new EmitProofRequest
        {
            CorrelationId = "corr-halt-001",
            ProofType = VnoProofType.HaltProof,
            SubjectHash = "sha256:halt",
            Source = "praetor"
        });

        proof.ProofType.Should().Be(VnoProofType.HaltProof);
    }
}
