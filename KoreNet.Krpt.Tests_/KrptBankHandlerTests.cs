using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

/// <summary>
/// BANK is the domain where a fabricated statement becomes a bank confirmation. The governing
/// rule in this repository is literally "NO FAKE BANK CONFIRMATIONS", and KoreNet has carried
/// seeded placeholder nostro balances that were presented as real holdings. These tests pin the
/// non-assertion rather than any banking behaviour: no handler confirms, credits, debits,
/// acknowledges, onboards or promotes anything, none republishes a figure it cannot substantiate,
/// and none emits a raw account identifier.
/// </summary>
public sealed class KrptBankHandlerTests
{
    private const string Domain = "BANK";
    private const string Tenant = "b0b4e6d2-5f3a-4a8e-9c1e-2d7f6a0b3c55";
    private const string Source = "korebank-participant-register-0";

    /// <summary>
    /// IBAN-shaped and obviously synthetic: the point is that even a subject that looks exactly
    /// like an account identifier never reaches a payload.
    /// </summary>
    private const string Subject = "ZZ00KRPTTESTSUBJECT0001";

    private sealed class Sink : IKrptBankAuditSink
    {
        public List<KrptBankAudit> Events { get; } = [];
        public Func<KrptBankAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptBankAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryBankTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain(Domain))
        {
            if (spec.Enabled) data.Add(spec.Id);
        }

        return data;
    }

    private static KrptBankHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptBankHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptBankHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-bank-0001",
        CausationId = "cause-bank-0001",
        IdempotencyKey = "idem-bank-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = Subject,
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    /// <summary>
    /// Structural, not textual: any JSON number anywhere in the tree is a figure this handler
    /// cannot substantiate. A regex over the serialized text would miss one nested in an array.
    /// </summary>
    private static void AssertNoNumericValue(string json, string what)
    {
        using var document = JsonDocument.Parse(json);
        Assert.False(ContainsNumber(document.RootElement), $"{what} carries a numeric value: {json}");
    }

    private static bool ContainsNumber(JsonElement element) => element.ValueKind switch
    {
        JsonValueKind.Number => true,
        JsonValueKind.Object => element.EnumerateObject().Any(p => ContainsNumber(p.Value)),
        JsonValueKind.Array => element.EnumerateArray().Any(ContainsNumber),
        _ => false,
    };

    [Fact]
    public void Every_catalog_bank_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain(Domain).Where(s => s.Enabled).Select(s => s.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => !t.IsAbstract && typeof(KrptBankHandlerBase).IsAssignableFrom(t))
            .Select(t => (string?)t.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.NotEmpty(declared);
        Assert.Equal(declared, implemented);
    }

    [Fact]
    public void The_shared_base_declares_no_canonical_identity_of_its_own()
    {
        Assert.True(typeof(KrptBankHandlerBase).IsAbstract);
        Assert.Null(typeof(KrptBankHandlerBase).GetField("Id"));
    }

    [Theory]
    [MemberData(nameof(EveryBankTrigger))]
    public async Task A_well_formed_participant_report_is_recorded_and_audited(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        Assert.True(result.Executed);
        Assert.Equal(KrptRefusalReason.None, result.Refusal);
        var audit = Assert.Single(sink.Events);
        Assert.Equal("BANK_PARTICIPANT_EVENT_RECORDED", audit.Status);
        Assert.StartsWith("krpt.bank.", audit.EventType, StringComparison.Ordinal);
        Assert.EndsWith(".completed", audit.EventType, StringComparison.Ordinal);
        Assert.Equal(triggerId, audit.TriggerId);
        Assert.Equal(Tenant, audit.OrganizationId);
        Assert.Equal(Source, audit.SourceSystem);
        Assert.Equal("iban-shaped-unverified", audit.ReferenceShape);
        Assert.Equal(KrptPii.Reference(Subject), audit.SubjectReference);
    }

    /// <summary>
    /// The critical rule. A handler with no bank connector, no statement feed and no core-banking
    /// client may report only that something was said, and by whom. Asserting that a bank
    /// confirmed, credited or acknowledged anything is the failure this domain exists to prevent.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryBankTrigger))]
    public async Task No_handler_claims_a_bank_confirmed_credited_or_verified_anything(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        foreach (var claim in new[]
                 {
                     "bankConfirmationVerified", "balanceVerifiedByHandler", "accountVerifiedByHandler",
                     "fundsMovedByHandler", "financialStateChanged", "externalAuthorityVerified",
                     "participantStateChangedByHandler", "onboardingEvidenceVerifiedByHandler",
                     "liveParticipationVerifiedByHandler",
                 })
        {
            Assert.Contains($"\"{claim}\":false", result.Detail);
            Assert.DoesNotContain($"\"{claim}\":true", result.Detail);
        }

        Assert.Contains($"\"reportedBy\":\"{Source}\"", result.Detail);
    }

    /// <summary>
    /// No figure and no confirmation vocabulary reaches the result or the bus. The number itself
    /// is the caller's claim, not KoreNet's; republishing it is how a seeded balance became a
    /// reported holding in this repository.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryBankTrigger))]
    public async Task No_balance_amount_or_confirmation_field_is_emitted(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));
        var audited = JsonSerializer.Serialize(sink.Events);

        AssertNoNumericValue(result.Detail!, "detail");
        AssertNoNumericValue(audited, "audit");
        foreach (var banned in new[]
                 {
                     "confirmed", "confirmation", "bankConfirmation", "acknowledged", "credited",
                     "debited", "settled", "cleared", "posted", "accountNumber", "iban", "sortCode",
                     "routingNumber", "balance", "accountBalance", "availableBalance", "ledgerBalance",
                     "amount", "settledAmount", "mt103", "mt940", "proofOfPayment", "statementLine",
                 })
        {
            Assert.DoesNotContain($"\"{banned}\"", result.Detail, StringComparison.OrdinalIgnoreCase);
            Assert.DoesNotContain($"\"{banned}\"", audited, StringComparison.OrdinalIgnoreCase);
        }
    }

    /// <summary>
    /// The domain is RESTRICTED-classified and its subject is an account, IBAN or BIC. Only the
    /// pseudonym may be published, and the guard must hold on both payloads.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryBankTrigger))]
    public async Task No_raw_account_identifier_reaches_the_result_or_the_bus(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        Assert.DoesNotContain(Subject, result.Detail, StringComparison.Ordinal);
        Assert.DoesNotContain(Subject, JsonSerializer.Serialize(sink.Events), StringComparison.Ordinal);
        Assert.Contains(KrptPii.Reference(Subject), result.Detail, StringComparison.Ordinal);
    }

    [Fact]
    public void A_bank_claiming_payload_is_refused_before_it_is_published()
    {
        var named = Assert.Throws<InvalidOperationException>(() =>
            KrptBankEvidence.AssertMakesNoBankClaim(
                """{"bankConfirmation":"unknown"}""", KrptBankLiveHandler.Id));
        Assert.Contains("bankconfirmation", named.Message, StringComparison.OrdinalIgnoreCase);
        Assert.Contains(KrptBankLiveHandler.Id, named.Message, StringComparison.Ordinal);

        var numeric = Assert.Throws<InvalidOperationException>(() =>
            KrptBankEvidence.AssertMakesNoBankClaim(
                """{"reportedFigure":29900000}""", KrptBankPilotHandler.Id));
        Assert.Contains("numeric value", numeric.Message, StringComparison.Ordinal);

        // Nested in an array, which a textual scan of the top level would miss.
        var nested = Assert.Throws<InvalidOperationException>(() =>
            KrptBankEvidence.AssertMakesNoBankClaim(
                """{"lines":[{"reportedFigure":1}]}""", KrptBankPilotHandler.Id));
        Assert.Contains("numeric value", nested.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void A_raw_subject_in_a_payload_is_refused()
    {
        var spec = Registry().Get(KrptBankLiveHandler.Id);

        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptBankEvidence.AssertNoRawSubject($$"""{"subjectReference":"{{Subject}}"}""", Envelope(spec)));

        Assert.Contains("EntityId", error.Message, StringComparison.Ordinal);
        Assert.Contains("KrptPii.Reference", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void Shape_is_described_without_being_treated_as_proof()
    {
        Assert.Equal("absent", KrptBankEvidence.DescribeShape(null));
        Assert.Equal("absent", KrptBankEvidence.DescribeShape(string.Empty));
        Assert.Equal("iban-shaped-unverified", KrptBankEvidence.DescribeShape(Subject));
        Assert.Equal("bic-shaped-unverified", KrptBankEvidence.DescribeShape("FIRNZAJJ"));
        Assert.Equal("account-number-shaped-unverified", KrptBankEvidence.DescribeShape("62001234567"));
        Assert.Equal("other", KrptBankEvidence.DescribeShape("participant-42"));
    }

    [Theory]
    [InlineData(null, Tenant, Source, "BANK_PARTICIPANT_MISSING")]
    [InlineData(Subject, null, Source, "TENANT_MISSING")]
    [InlineData(Subject, Tenant, null, "SOURCE_SYSTEM_MISSING")]
    public async Task An_unsourced_participant_report_is_refused_and_still_audited(
        string? subject, string? tenant, string? source, string expected)
    {
        var registry = Registry();
        var spec = registry.Get(KrptBankLiveHandler.Id);
        var sink = new Sink();

        var result = await Handler(spec.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = subject, OrganizationId = tenant, SourceSystem = source });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.Equal(expected, result.Detail);
        var audit = Assert.Single(sink.Events);
        Assert.EndsWith(".refused", audit.EventType, StringComparison.Ordinal);
        Assert.Equal(expected, audit.Status);
    }

    [Theory]
    [MemberData(nameof(EveryBankTrigger))]
    public async Task Declared_policy_metadata_cannot_be_contradicted_by_the_caller(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(
            Envelope(registry.Get(triggerId)) with { AuditClassification = "OPERATIONAL" });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Theory]
    [MemberData(nameof(EveryBankTrigger))]
    public async Task Observe_mode_resolves_the_handler_but_does_not_run_it(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(
            Envelope(registry.Get(triggerId)) with { ExecutionMode = KrptExecutionMode.Observe });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.ObserveMode, result.Refusal);
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        Assert.Empty(sink.Events);
    }

    /// <summary>
    /// No handler in this domain actuates, so the trigger's own declared mode is refused too:
    /// KRPT.BANK.LIVE is LIVE_EXECUTION in the catalog and still onboards nothing here, and
    /// KRPT.BANK.SUSPENDED is EMERGENCY_STOP and still suspends nothing.
    /// </summary>
    [Theory]
    [InlineData(KrptExecutionMode.LiveExecution)]
    [InlineData(KrptExecutionMode.ControlledExecution)]
    [InlineData(KrptExecutionMode.ApprovalRequired)]
    [InlineData(KrptExecutionMode.EmergencyStop)]
    [InlineData(KrptExecutionMode.Mirror)]
    [InlineData(KrptExecutionMode.Propose)]
    [InlineData(KrptExecutionMode.Reconcile)]
    public async Task An_actuating_mode_is_never_authorized(KrptExecutionMode mode)
    {
        var registry = Registry();
        var spec = registry.Get(KrptBankLiveHandler.Id);
        var sink = new Sink();

        var result = await Handler(spec.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { ExecutionMode = mode });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task A_failing_audit_transport_refuses_rather_than_reporting_success()
    {
        var registry = Registry();
        var spec = registry.Get(KrptBankLiveHandler.Id);
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        var error = await Assert.ThrowsAsync<InvalidOperationException>(
            () => Handler(spec.Id, registry, sink).HandleAsync(Envelope(spec)));

        Assert.Equal("Bank audit delivery unconfirmed.", error.Message);
    }

    /// <summary>
    /// A cancelled caller is cancellation, not an audit outage: reporting it as a delivery
    /// failure would let ordinary shutdown forge evidence that the bus had failed.
    /// </summary>
    [Fact]
    public async Task A_cancelled_caller_is_reported_as_cancellation_not_a_delivery_failure()
    {
        var registry = Registry();
        var spec = registry.Get(KrptBankLiveHandler.Id);
        using var caller = new CancellationTokenSource();
        var sink = new Sink
        {
            OnPublish = async (_, token) =>
            {
                await caller.CancelAsync();
                await Task.Delay(Timeout.Infinite, token);
            },
        };

        var handling = Handler(spec.Id, registry, sink).HandleAsync(Envelope(spec), caller.Token);

        var error = await Assert.ThrowsAnyAsync<OperationCanceledException>(
            () => handling.WaitAsync(KrptTestTimeouts.HarnessGuard));
        Assert.Equal("Bank participant record cancelled.", error.Message);
        Assert.Equal(caller.Token, error.CancellationToken);
    }

    [Fact]
    public async Task Ungated_bank_triggers_are_reachable_through_the_dispatcher()
    {
        var registry = Registry();
        var sink = new Sink();
        var dispatcher = new KrptDispatcher(registry);
        foreach (var spec in registry.InDomain(Domain).Where(s => s.Enabled))
        {
            dispatcher.Register(Handler(spec.Id, registry, sink));
        }

        var ungated = registry.InDomain(Domain).Where(s => s.Enabled && !s.IsGated).ToArray();
        // Asserted so this cannot pass by iterating nothing if the catalog gates the whole domain.
        Assert.NotEmpty(ungated);
        foreach (var spec in ungated)
        {
            var result = await dispatcher.DispatchAsync(Envelope(spec));

            Assert.True(result.Executed, spec.Id);
            Assert.NotEqual(KrptRefusalReason.NotImplemented, result.Refusal);
        }
    }

    /// <summary>
    /// The gated triggers are the ones that would admit a bank to the network or move it toward
    /// LIVE. They must stay unreachable without an approval gate even though every handler is
    /// registered - NotAuthorized, never NotImplemented, so the refusal names the real reason.
    /// </summary>
    [Fact]
    public async Task Gated_bank_triggers_are_refused_without_an_approval_gate()
    {
        var registry = Registry();
        var sink = new Sink();
        var dispatcher = new KrptDispatcher(registry);
        foreach (var spec in registry.InDomain(Domain).Where(s => s.Enabled))
        {
            dispatcher.Register(Handler(spec.Id, registry, sink));
        }

        var gated = registry.InDomain(Domain).Where(s => s.Enabled && s.IsGated).ToArray();
        Assert.NotEmpty(gated);
        foreach (var spec in gated)
        {
            var result = await dispatcher.DispatchAsync(Envelope(spec));

            Assert.False(result.Executed, spec.Id);
            Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
        }

        Assert.Empty(sink.Events);
    }

    /// <summary>
    /// The domain invariant: only independently verified onboarding evidence permits LIVE, and a
    /// database record is never sufficient. Nothing here verifies evidence, so LIVE must stay
    /// behind a legal authority. A drift to SERVICE would make the invariant unenforceable
    /// without changing any code.
    /// </summary>
    private sealed class DisabledReservationProbe : IKrptTriggerHandler
    {
        public string TriggerId => "KRPT.BANK.RESERVATION.CREATE";

        public Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
            => Task.FromResult(KrptDispatchResult.Ran(TriggerId, envelope.CorrelationId));
    }

    [Fact]
    public async Task Create_reservation_is_unconditionally_disabled_even_with_a_registered_handler()
    {
        var registry = Registry();
        var spec = registry.Get("KRPT.BANK.RESERVATION.CREATE");
        Assert.False(spec.Enabled);
        Assert.Equal("DECLARED_NOT_EXECUTABLE", spec.ProductionStatus);
        var dispatcher = new KrptDispatcher(registry, new IKrptTriggerHandler[] { new DisabledReservationProbe() });
        var response = await dispatcher.DispatchAsync(Envelope(spec));
        Assert.False(response.Executed);
        Assert.Equal(KrptRefusalReason.NotAuthorized, response.Refusal);
        Assert.Equal("TRIGGER_DISABLED_BY_CATALOG", response.Detail);
    }

    [Fact]
    public void Promotion_to_live_remains_legal_authority_gated()
    {
        var spec = Registry().Get(KrptBankLiveHandler.Id);

        Assert.Equal(KrptAuthorization.LegalAuthority, spec.Authorization);
        Assert.Equal(KrptExecutionMode.LiveExecution, spec.Mode);
        Assert.True(spec.IsGated);
    }
}
