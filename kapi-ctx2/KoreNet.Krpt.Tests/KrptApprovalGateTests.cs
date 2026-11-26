using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

/// <summary>
/// The tier rules decide how many people must approve. These decide whether the approval is real
/// at all - correct shape and a forged signature is still a forged approval.
/// </summary>
public class KrptApprovalGateTests
{
    [Theory]
    [InlineData("c", "c", "APPROVAL-1", true)]
    [InlineData("other", "c", "APPROVAL-1", false)]
    [InlineData("c", "other", "APPROVAL-1", false)]
    [InlineData("c", "c", "", false)]
    public async Task Verified_approval_and_grant_must_bind_to_dispatch(
        string grantCorrelation, string approvalCorrelation, string reference, bool expected)
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var spec = registry.All.First(trigger => trigger.Authorization == KrptAuthorization.HumanApproval && trigger.RbacRoles.Count == 0);
        var handler = new BindingHandler(spec.Id);
        var dispatcher = new KrptDispatcher(registry, [handler], approvalGate: Gate());
        var grant = new KrptAuthorizationGrant
        {
            TriggerId = spec.Id, CorrelationId = grantCorrelation, ApprovalReference = reference,
            Approvers = [new KrptApprover { Identity = "reviewer" }],
        };
        var envelope = KrptConformanceTests.EnvelopeFor(spec, KrptExecutionMode.LiveExecution) with { CorrelationId = "c" };
        var approval = EnvelopeFor(spec) with { CorrelationId = approvalCorrelation };
        var result = await dispatcher.DispatchAsync(envelope, grant, approval, "{}");
        Assert.Equal(expected, result.Executed);
        Assert.Equal(expected, handler.Called);
        if (!expected) Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
    }

    private sealed class BindingHandler(string triggerId) : IKrptTriggerHandler
    {
        public string TriggerId => triggerId;
        public bool Called { get; private set; }
        public Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
        {
            Called = true;
            return Task.FromResult(KrptDispatchResult.Ran(TriggerId, envelope.CorrelationId));
        }
    }

    [Fact]
    public async Task Correlation_rejection_does_not_consume_nonce_but_success_does()
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var spec = registry.All.First(trigger => trigger.Authorization == KrptAuthorization.HumanApproval && trigger.RbacRoles.Count == 0);
        var dispatcher = new KrptDispatcher(registry, [new BindingHandler(spec.Id)], approvalGate: Gate());
        var grant = new KrptAuthorizationGrant
        {
            TriggerId = spec.Id, CorrelationId = "other", ApprovalReference = "APPROVAL-1",
            Approvers = [new KrptApprover { Identity = "reviewer" }],
        };
        var envelope = KrptConformanceTests.EnvelopeFor(spec, KrptExecutionMode.LiveExecution) with { CorrelationId = "c" };
        var approval = EnvelopeFor(spec);
        Assert.False((await dispatcher.DispatchAsync(envelope, grant, approval, "{}")).Executed);
        grant = grant with { CorrelationId = "c" };
        Assert.True((await dispatcher.DispatchAsync(envelope, grant, approval, "{}")).Executed);
        var replay = await dispatcher.DispatchAsync(envelope, grant, approval, "{}");
        Assert.False(replay.Executed);
        Assert.Contains("replay", replay.Detail);
    }

    private static KrptTriggerSpec GatedSpec()
    {
        var registry = KrptConformanceTests.LoadRegistry();
        return registry.All.First(t => t.IsGated && t.RbacRoles.Count == 0);
    }

    [Theory]
    [InlineData("observe")]
    [InlineData("missing-handler")]
    [InlineData("missing-grant")]
    [InlineData("invalid-tier")]
    public async Task Nonexecuting_dispatch_does_not_burn_approval(string condition)
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var spec = registry.All.First(trigger => trigger.Authorization == KrptAuthorization.HumanApproval && trigger.RbacRoles.Count == 0);
        var handler = new BindingHandler(spec.Id);
        var dispatcher = new KrptDispatcher(registry, approvalGate: Gate());
        if (condition != "missing-handler") dispatcher.Register(handler);
        var grant = new KrptAuthorizationGrant
        {
            TriggerId = spec.Id, CorrelationId = "c", ApprovalReference = "approval-1",
            Approvers = [new KrptApprover { Identity = "reviewer" }],
        };
        var envelope = KrptConformanceTests.EnvelopeFor(spec, KrptExecutionMode.LiveExecution) with { CorrelationId = "c" };
        var approval = EnvelopeFor(spec);
        var first = await dispatcher.DispatchAsync(
            condition == "observe" ? envelope with { ExecutionMode = KrptExecutionMode.Observe } : envelope,
            condition == "missing-grant" ? null : condition == "invalid-tier" ? grant with { Approvers = [] } : grant,
            approval, "{}");
        Assert.False(first.Executed);
        Assert.False(handler.Called);
        if (condition == "missing-handler") dispatcher.Register(handler);
        var second = await dispatcher.DispatchAsync(envelope, grant, approval, "{}");
        Assert.True(second.Executed, second.Detail);
        var replay = await dispatcher.DispatchAsync(envelope, grant, approval, "{}");
        Assert.False(replay.Executed);
        Assert.Contains("replay", replay.Detail);
    }

    [Fact]
    public async Task Concurrent_dispatches_consume_one_approval_once()
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var spec = registry.All.First(trigger => trigger.Authorization == KrptAuthorization.HumanApproval && trigger.RbacRoles.Count == 0);
        var dispatcher = new KrptDispatcher(registry, [new BindingHandler(spec.Id)], approvalGate: Gate());
        var grant = new KrptAuthorizationGrant
        {
            TriggerId = spec.Id, CorrelationId = "c", ApprovalReference = "approval-1",
            Approvers = [new KrptApprover { Identity = "reviewer" }],
        };
        var envelope = KrptConformanceTests.EnvelopeFor(spec, KrptExecutionMode.LiveExecution) with { CorrelationId = "c" };
        var approval = EnvelopeFor(spec);
        var attempts = Enumerable.Range(0, 16).Select(attempt => Task.Run(() =>
            dispatcher.DispatchAsync(envelope, grant, approval, "{}")));
        var results = await Task.WhenAll(attempts);
        Assert.Single(results.Where(result => result.Executed));
        Assert.All(results.Where(result => !result.Executed), result => Assert.Contains("replay", result.Detail));
    }

    private static KrptTrustedAuthority Authority(bool enabled = true) => new()
    {
        AuthorityId = "bryan-maiden",
        Enabled = enabled,
        Roles = ["sovereign-signer"],
        SourceChannels = ["sovereign-quorum-approvals"],
        Algorithms = ["RS256"],
        PublicKeyPem = "-----BEGIN PUBLIC KEY-----\nnot-used-by-the-stub-verifier\n-----END PUBLIC KEY-----",
    };

    private static KrptApprovalEnvelope EnvelopeFor(
        KrptTriggerSpec spec,
        string parametersJson = "{}",
        DateTimeOffset? issuedAt = null,
        TimeSpan? lifetime = null,
        string nonce = "nonce-1")
    {
        var issued = issuedAt ?? DateTimeOffset.UtcNow;

        return new KrptApprovalEnvelope
        {
            Version = KrptApprovalEnvelope.CurrentVersion,
            Algorithm = "RS256",
            AuthorityId = "bryan-maiden",
            AuthorityRole = "sovereign-signer",
            SourceChannel = "sovereign-quorum-approvals",
            TriggerId = spec.Id,
            CorrelationId = "c",
            ParametersSha256 = KrptApprovalGate.HashParameters(parametersJson),
            Nonce = nonce,
            IssuedAt = issued,
            ExpiresAt = issued + (lifetime ?? TimeSpan.FromMinutes(4)),
            Signature = "signature-bytes",
        };
    }

    private sealed class AcceptingVerifier : IKrptApprovalVerifier
    {
        public bool Verify(KrptApprovalEnvelope envelope, KrptTrustedAuthority authority) => true;
    }

    private sealed class RejectingVerifier : IKrptApprovalVerifier
    {
        public bool Verify(KrptApprovalEnvelope envelope, KrptTrustedAuthority authority) => false;
    }

    private static KrptApprovalGate Gate(
        IKrptApprovalVerifier? verifier = null,
        bool authorityEnabled = true,
        IKrptNonceStore? nonces = null)
        => new([Authority(authorityEnabled)], verifier ?? new AcceptingVerifier(), nonces);

    /// <summary>
    /// The single most important case. A missing verifier must refuse, never fall through to
    /// trusting the caller - that is a forged approval that always passes.
    /// </summary>
    [Fact]
    public void No_verifier_configured_refuses_rather_than_trusting_the_caller()
    {
        var spec = GatedSpec();
        var gate = new KrptApprovalGate([Authority()], verifier: null);

        var reason = gate.Validate(EnvelopeFor(spec), spec, "{}");

        Assert.NotNull(reason);
        Assert.Contains("No approval verifier", reason);
    }

    [Fact]
    public void A_valid_envelope_is_accepted()
    {
        var spec = GatedSpec();

        Assert.Null(Gate().Validate(EnvelopeFor(spec), spec, "{}"));
    }

    [Fact]
    public void A_missing_envelope_is_refused()
    {
        var spec = GatedSpec();

        Assert.NotNull(Gate().Validate(null, spec, "{}"));
    }

    [Fact]
    public void An_invalid_signature_is_refused()
    {
        var spec = GatedSpec();

        var reason = Gate(new RejectingVerifier()).Validate(EnvelopeFor(spec), spec, "{}");

        Assert.NotNull(reason);
        Assert.Contains("signature is not valid", reason);
    }

    /// <summary>Binding to the payload is what stops an approval for one amount authorizing another.</summary>
    [Fact]
    public void An_approval_signed_for_different_parameters_is_refused()
    {
        var spec = GatedSpec();
        var envelope = EnvelopeFor(spec, parametersJson: "{\"amount\":1}");

        var reason = Gate().Validate(envelope, spec, "{\"amount\":1000000}");

        Assert.NotNull(reason);
        Assert.Contains("different payload", reason);
    }

    [Fact]
    public void An_expired_approval_is_refused()
    {
        var spec = GatedSpec();
        var envelope = EnvelopeFor(spec, issuedAt: DateTimeOffset.UtcNow.AddMinutes(-10), lifetime: TimeSpan.FromMinutes(1));

        var reason = Gate().Validate(envelope, spec, "{}");

        Assert.NotNull(reason);
        Assert.Contains("expired", reason);
    }

    [Fact]
    public void An_approval_expiring_exactly_now_is_refused()
    {
        var now = new DateTimeOffset(2026, 9, 12, 12, 0, 0, TimeSpan.Zero);
        var spec = GatedSpec();
        var envelope = EnvelopeFor(spec, issuedAt: now.AddMinutes(-1), lifetime: TimeSpan.FromMinutes(1));
        var gate = new KrptApprovalGate([Authority()], new AcceptingVerifier(), timeProvider: new FixedTimeProvider(now));

        var reason = gate.Validate(envelope, spec, "{}");

        Assert.Equal(now, envelope.ExpiresAt);
        Assert.NotNull(reason);
        Assert.Contains("expired", reason);
    }

    private sealed class FixedTimeProvider(DateTimeOffset now) : TimeProvider
    {
        public override DateTimeOffset GetUtcNow() => now;
    }

    [Theory]
    [InlineData(-1, false)]
    [InlineData(0, false)]
    [InlineData(1, true)]
    public void Expiry_boundary_has_no_post_expiration_grace(int expiryTicks, bool allowed)
    {
        var now = new DateTimeOffset(2026, 9, 12, 12, 0, 0, TimeSpan.Zero);
        var spec = GatedSpec();
        var envelope = EnvelopeFor(spec, issuedAt: now.AddMinutes(-1)) with { ExpiresAt = now.AddTicks(expiryTicks) };
        var gate = new KrptApprovalGate([Authority()], new AcceptingVerifier(), timeProvider: new FixedTimeProvider(now));
        Assert.Equal(allowed, gate.Validate(envelope, spec, "{}") is null);
    }

    [Theory]
    [InlineData(0)]
    [InlineData(-1)]
    public void Nonpositive_lifetimes_are_refused_even_with_future_issuance_skew(int lifetimeSeconds)
    {
        var now = new DateTimeOffset(2026, 9, 12, 12, 0, 0, TimeSpan.Zero);
        var spec = GatedSpec();
        var envelope = EnvelopeFor(spec, issuedAt: now.AddSeconds(10), lifetime: TimeSpan.FromSeconds(lifetimeSeconds));
        var gate = new KrptApprovalGate([Authority()], new AcceptingVerifier(), timeProvider: new FixedTimeProvider(now));
        Assert.Contains("positive", gate.Validate(envelope, spec, "{}"));
    }

    [Fact]
    public void An_over_long_lifetime_is_refused()
    {
        var spec = GatedSpec();
        var envelope = EnvelopeFor(spec, lifetime: TimeSpan.FromHours(8));

        var reason = Gate().Validate(envelope, spec, "{}");

        Assert.NotNull(reason);
        Assert.Contains("lifetime exceeds", reason);
    }

    [Fact]
    public void A_replayed_nonce_is_refused()
    {
        var spec = GatedSpec();
        var gate = Gate();

        Assert.Null(gate.Validate(EnvelopeFor(spec, nonce: "n-1"), spec, "{}"));

        var second = gate.Validate(EnvelopeFor(spec, nonce: "n-1"), spec, "{}");

        Assert.NotNull(second);
        Assert.Contains("replay", second);
    }

    /// <summary>
    /// A rejected envelope must not burn its nonce, or a malformed approval could be used to
    /// block the correct one from ever being presented.
    /// </summary>
    [Fact]
    public void A_rejected_envelope_does_not_consume_its_nonce()
    {
        var spec = GatedSpec();
        var nonces = new InMemoryKrptNonceStore();

        var rejecting = new KrptApprovalGate([Authority()], new RejectingVerifier(), nonces);
        Assert.NotNull(rejecting.Validate(EnvelopeFor(spec, nonce: "n-2"), spec, "{}"));

        var accepting = new KrptApprovalGate([Authority()], new AcceptingVerifier(), nonces);
        Assert.Null(accepting.Validate(EnvelopeFor(spec, nonce: "n-2"), spec, "{}"));
    }

    [Fact]
    public void An_unknown_or_disabled_authority_is_refused()
    {
        var spec = GatedSpec();

        var unknown = Gate().Validate(EnvelopeFor(spec) with { AuthorityId = "somebody-else" }, spec, "{}");
        Assert.NotNull(unknown);
        Assert.Contains("trusted authority register", unknown);

        var disabled = Gate(authorityEnabled: false).Validate(EnvelopeFor(spec), spec, "{}");
        Assert.NotNull(disabled);
        Assert.Contains("disabled", disabled);
    }

    [Fact]
    public void A_wrong_role_or_channel_is_refused()
    {
        var spec = GatedSpec();

        var role = Gate().Validate(EnvelopeFor(spec) with { AuthorityRole = "intern" }, spec, "{}");
        Assert.NotNull(role);
        Assert.Contains("does not hold role", role);

        var channel = Gate().Validate(EnvelopeFor(spec) with { SourceChannel = "dm" }, spec, "{}");
        Assert.NotNull(channel);
        Assert.Contains("not an approved source", channel);
    }

    [Fact]
    public void A_downgraded_algorithm_or_version_is_refused()
    {
        var spec = GatedSpec();

        var alg = Gate().Validate(EnvelopeFor(spec) with { Algorithm = "none" }, spec, "{}");
        Assert.NotNull(alg);
        Assert.Contains("not accepted", alg);

        var ver = Gate().Validate(EnvelopeFor(spec) with { Version = 99 }, spec, "{}");
        Assert.NotNull(ver);
        Assert.Contains("not supported", ver);
    }

    [Fact]
    public void An_approval_for_another_trigger_is_refused()
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var spec = GatedSpec();
        var other = registry.All.First(t => t.IsGated && t.Id != spec.Id);

        var reason = Gate().Validate(EnvelopeFor(spec) with { TriggerId = other.Id }, spec, "{}");

        Assert.NotNull(reason);
        Assert.Contains("cannot authorize", reason);
    }

    /// <summary>
    /// End to end through the dispatcher: a gated trigger with a handler, correct tier approval
    /// and an unsigned envelope must still refuse.
    /// </summary>
    [Fact]
    public async Task The_dispatcher_refuses_a_gated_trigger_whose_envelope_fails_verification()
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var spec = registry.All.First(t =>
            t.Authorization == KrptAuthorization.HumanApproval && t.RbacRoles.Count == 0);

        var handler = new CountingHandler(spec.Id);
        var dispatcher = new KrptDispatcher(
            registry, [handler], null, new KrptApprovalGate([Authority()], new RejectingVerifier()));

        var grant = new KrptAuthorizationGrant
        {
            TriggerId = spec.Id,
            CorrelationId = "c",
            ApprovalReference = "APPROVAL-1",
            Approvers = [new KrptApprover { Identity = "alice" }],
        };

        var result = await dispatcher.DispatchAsync(
            KrptConformanceTests.EnvelopeFor(spec, KrptExecutionMode.LiveExecution),
            grant,
            EnvelopeFor(spec),
            "{}");

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
        Assert.False(handler.WasCalled);
    }

    private sealed class CountingHandler(string triggerId) : IKrptTriggerHandler
    {
        public string TriggerId { get; } = triggerId;

        public bool WasCalled { get; private set; }

        public Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
        {
            WasCalled = true;
            return Task.FromResult(KrptDispatchResult.Ran(envelope.TriggerId, envelope.CorrelationId));
        }
    }
}
