using Common.Fabric.SettlementTruth;
using Xunit;

namespace Common.Fabric.Tests.SettlementTruth;

public sealed class OmegaMasterStateMachineTests
{
    private static readonly DateTimeOffset Now = new(2026, 8, 18, 12, 0, 0, TimeSpan.Zero);

    [Fact]
    public async Task InternalLedgerCannotPromoteExternalSettlement()
    {
        var fixture = new Fixture();
        await fixture.Store.AppendAsync(fixture.Evidence("ledger", EvidenceType.LEDGER_RECORD, EvidenceSourceClass.INTERNAL));

        var result = await fixture.Engine.PromoteAsync(fixture.Request("idem-1", "nonce-1", 1, "ledger"));

        Assert.False(result.Promoted);
        Assert.Equal("FALSE_EXTERNAL_SETTLEMENT", result.Code);
    }

    [Fact]
    public async Task SimulationCannotPromoteProductionState()
    {
        var fixture = new Fixture();
        await fixture.Store.AppendAsync(fixture.Evidence(
            "bank", EvidenceType.BANK_CONFIRMATION, EvidenceSourceClass.EXTERNAL, EvidenceEnvironment.SIMULATION));

        var result = await fixture.Engine.PromoteAsync(fixture.Request("idem-2", "nonce-2", 1, "bank"));

        Assert.False(result.Promoted);
        Assert.Equal("SIMULATION_EVIDENCE", result.Code);
    }

    [Fact]
    public async Task DuplicateCommandReturnsOriginalOperation()
    {
        var fixture = new Fixture();
        await fixture.Store.AppendAsync(fixture.Evidence("bank", EvidenceType.BANK_CONFIRMATION, EvidenceSourceClass.EXTERNAL));
        var request = fixture.Request("idem-3", "nonce-3", 1, "bank");

        var first = await fixture.Engine.PromoteAsync(request);
        var duplicate = await fixture.Engine.PromoteAsync(request);

        Assert.True(first.Promoted);
        Assert.Equal(first.OperationId, duplicate.OperationId);
    }

    [Fact]
    public async Task ReusedNonceIsRejected()
    {
        var fixture = new Fixture();
        await fixture.Store.AppendAsync(fixture.Evidence("bank", EvidenceType.BANK_CONFIRMATION, EvidenceSourceClass.EXTERNAL));
        Assert.True((await fixture.Engine.PromoteAsync(fixture.Request("idem-4", "nonce-4", 1, "bank"))).Promoted);

        var replay = await fixture.Engine.PromoteAsync(fixture.Request(
            "idem-5", "nonce-4", 2, "bank", SettlementState.VISIBLE, SettlementState.DEPENDABLE));

        Assert.False(replay.Promoted);
        Assert.Equal("NONCE_REUSED", replay.Code);
    }

    [Fact]
    public async Task AvailabilityRequiresIndependentReconciliation()
    {
        var fixture = new Fixture();
        await fixture.Store.AppendAsync(fixture.Evidence("bank", EvidenceType.BANK_CONFIRMATION, EvidenceSourceClass.EXTERNAL));
        Assert.True((await fixture.Engine.PromoteAsync(fixture.Request("idem-6", "nonce-6", 1, "bank"))).Promoted);
        Assert.True((await fixture.Engine.PromoteAsync(fixture.Request(
            "idem-7", "nonce-7", 2, "bank", SettlementState.VISIBLE, SettlementState.DEPENDABLE))).Promoted);

        var result = await fixture.Engine.PromoteAsync(fixture.Request(
            "idem-8", "nonce-8", 3, "bank", SettlementState.DEPENDABLE, SettlementState.AVAILABLE));

        Assert.False(result.Promoted);
        Assert.Equal("INDEPENDENT_RECONCILIATION_REQUIRED", result.Code);
    }

    [Fact]
    public async Task EvidenceChainDetectsTampering()
    {
        var fixture = new Fixture();
        await fixture.Store.AppendAsync(fixture.Evidence("bank", EvidenceType.BANK_CONFIRMATION, EvidenceSourceClass.EXTERNAL));
        var chain = await fixture.Store.GetChainAsync();
        var tampered = chain.Select(record => record with { ChainHash = new string('0', 64) }).ToArray();

        Assert.True(fixture.Chain.Verify(chain));
        Assert.False(fixture.Chain.Verify(tampered));
    }

    [Fact]
    public async Task InvalidSignatureIsRejected()
    {
        var fixture = new Fixture(new ConfigurableSignatureVerifier(verify: false));
        await fixture.Store.AppendAsync(fixture.Evidence("bank", EvidenceType.BANK_CONFIRMATION, EvidenceSourceClass.EXTERNAL));

        var result = await fixture.Engine.PromoteAsync(fixture.Request("idem-9", "nonce-9", 1, "bank"));

        Assert.False(result.Promoted);
        Assert.Equal("SIGNATURE_INVALID", result.Code);
    }

    [Fact]
    public async Task RevokedCredentialIsRejected()
    {
        var fixture = new Fixture(new ConfigurableSignatureVerifier(revoked: true));
        await fixture.Store.AppendAsync(fixture.Evidence("bank", EvidenceType.BANK_CONFIRMATION, EvidenceSourceClass.EXTERNAL));

        var result = await fixture.Engine.PromoteAsync(fixture.Request("idem-10", "nonce-10", 1, "bank"));

        Assert.False(result.Promoted);
        Assert.Equal("CREDENTIAL_REVOKED", result.Code);
    }

    [Fact]
    public async Task ExpiredCommandIsRejected()
    {
        var fixture = new Fixture();
        await fixture.Store.AppendAsync(fixture.Evidence("bank", EvidenceType.BANK_CONFIRMATION, EvidenceSourceClass.EXTERNAL));
        var request = fixture.Request("idem-11", "nonce-11", 1, "bank") with
        {
            Command = fixture.Request("idem-11", "nonce-11", 1, "bank").Command with { Expiration = Now }
        };

        var result = await fixture.Engine.PromoteAsync(request);

        Assert.False(result.Promoted);
        Assert.Equal("REQUEST_EXPIRED", result.Code);
    }

    [Fact]
    public async Task NonIncreasingSequenceIsRejected()
    {
        var fixture = new Fixture();
        await fixture.Store.AppendAsync(fixture.Evidence("bank", EvidenceType.BANK_CONFIRMATION, EvidenceSourceClass.EXTERNAL));
        Assert.True((await fixture.Engine.PromoteAsync(fixture.Request("idem-12", "nonce-12", 2, "bank"))).Promoted);

        var result = await fixture.Engine.PromoteAsync(fixture.Request(
            "idem-13", "nonce-13", 1, "bank", SettlementState.VISIBLE, SettlementState.DEPENDABLE));

        Assert.False(result.Promoted);
        Assert.Equal("SEQUENCE_INVALID", result.Code);
    }

    private sealed class Fixture
    {
        public EvidenceChain Chain { get; } = new();
        public InMemoryEvidenceStore Store { get; }
        public IOmegaMasterStateMachine Engine { get; }

        public Fixture(ICommandSignatureVerifier? signatureVerifier = null)
        {
            Store = new InMemoryEvidenceStore(Chain);
            Engine = new OmegaMasterStateMachine(
                Store, new EvidenceVerifier(), new EvidencePolicy(), new TruthGuard(),
            signatureVerifier ?? new ConfigurableSignatureVerifier(),
            new InMemoryOmegaStateStore(), new FixedTimeProvider(Now));
        }

        public EvidenceSubmission Evidence(
            string id,
            EvidenceType type,
            EvidenceSourceClass sourceClass,
            EvidenceEnvironment environment = EvidenceEnvironment.PRODUCTION) =>
            new(id, type, sourceClass, environment, "issuer", "subject-1", new string('a', 64),
                Now.AddMinutes(-1), Now.AddMinutes(10), true, false, "corr-1");

        public StatePromotionRequest Request(
            string idempotencyKey,
            string nonce,
            long sequence,
            string evidenceId,
            SettlementState from = SettlementState.NOT_VISIBLE,
            SettlementState to = SettlementState.VISIBLE) =>
            new("subject-1", OmegaStateDomain.SETTLEMENT, from.ToString(), to.ToString(),
                new ConsequentialCommand(idempotencyKey, $"request-{idempotencyKey}", nonce, Now.AddMinutes(-1),
                    Now.AddMinutes(5), "credential-1", sequence, $"signature-{idempotencyKey}"),
                [evidenceId], "corr-1", "cause-1");
    }

    private sealed class ConfigurableSignatureVerifier(bool verify = true, bool revoked = false) : ICommandSignatureVerifier
    {
        public bool Verify(ConsequentialCommand command, StatePromotionRequest request) => verify;
        public bool IsCredentialRevoked(string credentialId) => revoked;
    }

    private sealed class FixedTimeProvider(DateTimeOffset now) : TimeProvider
    {
        public override DateTimeOffset GetUtcNow() => now;
    }
}