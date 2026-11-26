using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

/// <summary>
/// The catalog asserts a trigger SHOULD exist; it does not assert anything is implemented.
/// These tests pin the gap so it cannot become invisible: every declared trigger must resolve
/// to a real outcome, and an unimplemented one must produce an explicit refusal rather than
/// silence. Silence is what lets a catalog drift into claiming capability it does not have.
/// </summary>
public class KrptConformanceTests(Xunit.Abstractions.ITestOutputHelper output)
{
    [Fact]
    public void Compiled_handler_inventory_has_unique_canonical_identifiers()
    {
        var registry = Registry();
        var assemblies = new[] { typeof(KrptDispatcher).Assembly, typeof(KoreReconcile.Core.Validation.KrptUetrMatchedHandler).Assembly };
        var implementations = assemblies.SelectMany(assembly => assembly.GetTypes())
            .Where(type => !type.IsAbstract && typeof(IKrptTriggerHandler).IsAssignableFrom(type))
            .Select(type => new
            {
                type,
                handler = type.FullName,
                triggerId = type.GetField("Id", System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.Static)?.GetValue(null) as string,
            }).ToArray();

        // A type without its own static Id declares no canonical identity. That is legitimate only
        // for a non-public composition wrapper delegating to a handler that does declare one; a
        // public handler missing its Id would otherwise vanish from this inventory unnoticed.
        Assert.All(implementations.Where(implementation => implementation.triggerId is null),
            wrapper => Assert.False(wrapper.type.IsVisible, wrapper.handler));

        var handlers = implementations.Where(implementation => implementation.triggerId is not null)
            .Select(implementation => new { implementation.handler, implementation.triggerId })
            .OrderBy(handler => handler.triggerId, StringComparer.Ordinal).ToArray();
        Assert.True(handlers.Length >= 18);
        Assert.All(handlers, handler => Assert.True(handler.triggerId is not null && registry.TryGet(handler.triggerId, out _), handler.handler));
        Assert.Equal(handlers.Length, handlers.Select(handler => handler.triggerId).Distinct(StringComparer.Ordinal).Count());
        output.WriteLine(System.Text.Json.JsonSerializer.Serialize(new
        {
            source = "compiled Common and Reconcile assemblies", catalogCount = registry.Count,
            concreteHandlerCount = handlers.Length, handlers, deploymentVerified = false,
        }));
    }

    private static string CatalogPath()
    {
        var dir = AppContext.BaseDirectory;

        while (dir is not null)
        {
            var candidate = Path.Combine(dir, "config", "krpt", "canonical-trigger-catalog.json");
            if (File.Exists(candidate))
            {
                return candidate;
            }

            dir = Directory.GetParent(dir)?.FullName;
        }

        throw new FileNotFoundException("Could not locate config/krpt/canonical-trigger-catalog.json.");
    }

    private static KrptTriggerRegistry Registry() => KrptTriggerRegistry.LoadFromFile(CatalogPath());

    internal static KrptTriggerRegistry LoadRegistry() => Registry();

    [Fact]
    public async Task Dispatcher_emits_bounded_identity_metrics_for_unknown_trigger_refusal()
    {
        var measurements = new System.Collections.Concurrent.ConcurrentBag<(string Name, string? Trigger)>();
        using var listener = new System.Diagnostics.Metrics.MeterListener();
        listener.InstrumentPublished = (instrument, current) =>
        {
            if (instrument.Meter.Name == KrptDispatcher.MeterName) current.EnableMeasurementEvents(instrument);
        };
        listener.SetMeasurementEventCallback<long>((instrument, value, tags, state) =>
        {
            foreach (var tag in tags)
                if (tag.Key == "trigger.id") measurements.Add((instrument.Name, tag.Value as string));
        });
        listener.SetMeasurementEventCallback<double>((instrument, value, tags, state) =>
        {
            foreach (var tag in tags)
                if (tag.Key == "trigger.id") measurements.Add((instrument.Name, tag.Value as string));
        });
        listener.Start();
        var registry = Registry();
        var envelope = EnvelopeFor(registry.All.First(), KrptExecutionMode.Validate) with
        {
            TriggerId = "untrusted-cardinality-value",
        };
        var result = await new KrptDispatcher(registry).DispatchAsync(envelope);
        Assert.False(result.Executed);
        Assert.Contains(("krpt.trigger.count", "unknown"), measurements);
        Assert.Contains(("krpt.blocked.count", "unknown"), measurements);
        Assert.Contains(("krpt.duration", "unknown"), measurements);
        Assert.DoesNotContain(measurements, measurement => measurement.Trigger == envelope.TriggerId);
    }

    [Theory]
    [InlineData("authorization", "999")]
    [InlineData("authorization", "0")]
    [InlineData("risk", "-1")]
    [InlineData("kind", "999")]
    [InlineData("mode", "7")]
    [InlineData("boundary", "999")]
    public void Catalog_rejects_numeric_policy_values(string field, string value)
    {
        var catalog = System.Text.Json.Nodes.JsonNode.Parse(File.ReadAllText(CatalogPath()))!;
        catalog["domains"]![0]!["triggers"]![0]![field] = value;

        Assert.Throws<KrptRegistryException>(() => KrptTriggerRegistry.Load(catalog.ToJsonString()));
    }

    private static readonly Lazy<KrptTriggerRegistry> CatalogWideRegistry = new(Registry);

    [Theory]
    [InlineData("authorization", "123")]
    [InlineData("authorization", "null")]
    [InlineData("risk", "false")]
    [InlineData("mode", "[]")]
    [InlineData("boundary", "{}")]
    [InlineData("id", "\" \"")]
    [InlineData("rbacRoles", "\"operator\"")]
    [InlineData("rbacRoles", "[\"operator\",123]")]
    [InlineData("rbacRoles", "[\"operator\",\"OPERATOR\"]")]
    [InlineData("rbacRoles", "[null]")]
    public void Malformed_trigger_fields_cannot_silently_inherit_defaults(string field, string json)
    {
        var catalog = System.Text.Json.Nodes.JsonNode.Parse(File.ReadAllText(CatalogPath()))!;
        catalog["domains"]![0]!["triggers"]![0]![field] = System.Text.Json.Nodes.JsonNode.Parse(json);
        Assert.Throws<KrptRegistryException>(() => KrptTriggerRegistry.Load(catalog.ToJsonString()));
    }

    [Theory]
    [InlineData("defaults", "null")]
    [InlineData("defaults", "[]")]
    [InlineData("requiresExternalAuthority", "\"true\"")]
    [InlineData("requiresExternalAuthority", "null")]
    public void Malformed_domain_policy_is_not_a_default(string field, string json)
    {
        var catalog = System.Text.Json.Nodes.JsonNode.Parse(File.ReadAllText(CatalogPath()))!;
        catalog["domains"]![0]![field] = System.Text.Json.Nodes.JsonNode.Parse(json);
        Assert.Throws<KrptRegistryException>(() => KrptTriggerRegistry.Load(catalog.ToJsonString()));
    }

    public static IEnumerable<object[]> EveryTriggerChecks()
    {
        foreach (var spec in CatalogWideRegistry.Value.All.OrderBy(spec => spec.Id, StringComparer.Ordinal))
        foreach (var check in new[]
        {
            "lookup", "domain", "metadata", "unregistered-validate", "unregistered-live",
            "unregistered-observe", "registered-observe", "duplicate-registration", "unknown-id", "mismatched-grant",
        })
            yield return [spec.Id, check];
    }

    [Theory]
    [MemberData(nameof(EveryTriggerChecks))]
    public async Task Every_trigger_has_explicit_registration_and_refusal_contract(string triggerId, string check)
    {
        var registry = CatalogWideRegistry.Value;
        var spec = registry.Get(triggerId);
        var handler = new RecordingHandler(triggerId);
        var dispatcher = new KrptDispatcher(registry);
        var envelope = EnvelopeFor(spec, KrptExecutionMode.Validate);
        if (check == "lookup")
        {
            Assert.True(registry.TryGet(triggerId, out var found));
            Assert.Same(spec, found);
            Assert.False(registry.TryGet(triggerId.ToLowerInvariant(), out _));
            return;
        }
        if (check == "domain")
        {
            using var document = System.Text.Json.JsonDocument.Parse(File.ReadAllText(CatalogPath()));
            var declaredDomain = Assert.Single(document.RootElement.GetProperty("domains").EnumerateArray()
                .Where(domain => domain.GetProperty("triggers").EnumerateArray()
                    .Any(trigger => trigger.GetProperty("id").GetString() == triggerId)));
            Assert.Equal(declaredDomain.GetProperty("id").GetString(), spec.Domain);
            Assert.Single(registry.InDomain(spec.Domain).Where(member => member.Id == triggerId));
            return;
        }
        if (check == "metadata")
        {
            Assert.True(Enum.IsDefined(spec.Kind));
            Assert.True(Enum.IsDefined(spec.Risk));
            Assert.True(Enum.IsDefined(spec.Authorization));
            Assert.True(Enum.IsDefined(spec.Mode));
            Assert.True(Enum.IsDefined(spec.Boundary));
            Assert.False(string.IsNullOrWhiteSpace(spec.AuditClassification));
            Assert.False(string.IsNullOrWhiteSpace(spec.DataClassification));
            return;
        }
        if (check == "duplicate-registration")
        {
            dispatcher.Register(handler);
            Assert.Throws<KrptRegistryException>(() => dispatcher.Register(new RecordingHandler(triggerId)));
            Assert.Equal(triggerId, Assert.Single(dispatcher.ImplementedTriggerIds));
            Assert.DoesNotContain(triggerId, dispatcher.UnimplementedTriggerIds);
            Assert.False(handler.WasCalled);
            return;
        }

        var expected = spec.IsGated ? KrptRefusalReason.NotAuthorized : KrptRefusalReason.NotImplemented;
        KrptAuthorizationGrant? grant = null;
        switch (check)
        {
            case "unregistered-validate":
                break;
            case "unregistered-live":
                envelope = envelope with { ExecutionMode = KrptExecutionMode.LiveExecution };
                break;
            case "unregistered-observe":
                envelope = envelope with { ExecutionMode = KrptExecutionMode.Observe };
                break;
            case "registered-observe":
                dispatcher.Register(handler);
                envelope = envelope with { ExecutionMode = KrptExecutionMode.Observe };
                expected = spec.IsGated ? KrptRefusalReason.NotAuthorized : KrptRefusalReason.ObserveMode;
                break;
            case "unknown-id":
                envelope = envelope with { TriggerId = triggerId + ".UNKNOWN_TEST_ONLY" };
                Assert.False(registry.TryGet(envelope.TriggerId, out _));
                expected = KrptRefusalReason.UnknownTrigger;
                break;
            case "mismatched-grant":
                dispatcher.Register(handler);
                grant = GrantFor(spec, ["fixture-reviewer"]) with { TriggerId = triggerId + ".WRONG" };
                expected = KrptRefusalReason.NotAuthorized;
                break;
            default:
                throw new InvalidOperationException("Unknown catalog conformance check.");
        }
        var result = await dispatcher.DispatchAsync(envelope, grant);
        Assert.False(result.Executed);
        Assert.False(handler.WasCalled);
        Assert.Equal(expected, result.Refusal);
        Assert.Equal(envelope.TriggerId, result.TriggerId);
        Assert.Equal(envelope.CorrelationId, result.CorrelationId);
        Assert.False(string.IsNullOrWhiteSpace(result.Detail));
    }

    internal static KrptEnvelope EnvelopeFor(KrptTriggerSpec spec, KrptExecutionMode mode) => new()
    {
        TriggerId = spec.Id,
        KrptId = Guid.NewGuid().ToString(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = Guid.NewGuid().ToString(),
        IdempotencyKey = Guid.NewGuid().ToString(),
        ExecutionMode = mode,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        CreatedAt = DateTimeOffset.UtcNow,
    };

    [Fact]
    public void Catalog_loads_and_declares_every_trigger_uniquely()
    {
        var registry = Registry();

        Assert.True(registry.Count > 0);
        Assert.Equal(registry.Count, registry.All.Select(t => t.Id).Distinct(StringComparer.Ordinal).Count());
    }

    /// <summary>
    /// Guards against the harness passing vacuously: every loop below iterates registry.All, so
    /// an empty or partly-parsed registry would look like success. This pins the count against
    /// the raw JSON rather than against the loader that is under test.
    /// </summary>
    [Fact]
    public void Registry_count_matches_the_raw_catalog()
    {
        using var doc = System.Text.Json.JsonDocument.Parse(File.ReadAllText(CatalogPath()));

        var declared = doc.RootElement.GetProperty("domains")
            .EnumerateArray()
            .Sum(d => d.TryGetProperty("triggers", out var t) ? t.GetArrayLength() : 0);

        Assert.True(declared > 500, $"Catalog declares only {declared} triggers; expected the full set.");
        Assert.Equal(declared, Registry().Count);
    }

    /// <summary>
    /// The whole point of the harness. With no handlers registered, all 515 must still resolve -
    /// to NotImplemented or NotAuthorized. None may silently succeed.
    /// </summary>
    [Fact]
    public async Task Every_declared_trigger_resolves_to_an_explicit_outcome()
    {
        var registry = Registry();
        var dispatcher = new KrptDispatcher(registry);

        var executed = new List<string>();
        var unexplained = new List<string>();

        foreach (var spec in registry.All)
        {
            var result = await dispatcher.DispatchAsync(EnvelopeFor(spec, KrptExecutionMode.Observe));

            if (result.Executed)
            {
                executed.Add(spec.Id);
            }
            else if (result.Refusal == KrptRefusalReason.None || string.IsNullOrWhiteSpace(result.Detail))
            {
                unexplained.Add(spec.Id);
            }
        }

        Assert.True(executed.Count == 0,
            $"{executed.Count} trigger(s) executed with no handler registered: {string.Join(", ", executed.Take(5))}");

        Assert.True(unexplained.Count == 0,
            $"{unexplained.Count} trigger(s) refused without a reason: {string.Join(", ", unexplained.Take(5))}");
    }

    [Fact]
    public async Task Gated_triggers_are_refused_without_an_approval()
    {
        var registry = Registry();
        var dispatcher = new KrptDispatcher(registry);
        var gated = registry.All.Where(t => t.IsGated).ToArray();

        Assert.NotEmpty(gated);

        foreach (var spec in gated)
        {
            var result = await dispatcher.DispatchAsync(EnvelopeFor(spec, KrptExecutionMode.LiveExecution));

            Assert.False(result.Executed);
            Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
        }
    }

    /// <summary>
    /// A gated trigger must report NotAuthorized even where a handler exists, so that writing a
    /// handler can never be mistaken for permission to run it.
    /// </summary>
    [Fact]
    public async Task An_implemented_gated_trigger_still_refuses_without_approval()
    {
        var registry = Registry();
        var gated = registry.All.First(t => t.IsGated);
        var handler = new RecordingHandler(gated.Id);
        var dispatcher = new KrptDispatcher(registry, [handler]);

        var result = await dispatcher.DispatchAsync(EnvelopeFor(gated, KrptExecutionMode.LiveExecution));

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
        Assert.False(handler.WasCalled);
    }

    [Fact]
    public async Task An_approval_for_a_different_trigger_does_not_authorize_this_one()
    {
        var registry = Registry();
        var gated = registry.All.Where(t => t.IsGated).Take(2).ToArray();
        var handler = new RecordingHandler(gated[0].Id);
        var dispatcher = new KrptDispatcher(registry, [handler]);

        var wrongGrant = new KrptAuthorizationGrant
        {
            TriggerId = gated[1].Id,
            CorrelationId = "c",
            ApprovalReference = "APPROVAL-1",
            Approvers = [new KrptApprover { Identity = "alice" }],
        };

        var result = await dispatcher.DispatchAsync(
            EnvelopeFor(gated[0], KrptExecutionMode.LiveExecution), wrongGrant);

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
        Assert.False(handler.WasCalled);
    }

    /// <summary>
    /// The tier decides how many signatures are enough. One is sufficient for HUMAN_APPROVAL and
    /// must never be sufficient for MAKER_CHECKER or QUORUM.
    /// </summary>
    [Fact]
    public async Task One_approval_does_not_satisfy_maker_checker()
    {
        var registry = Registry();
        var spec = registry.All.First(t => t.Authorization == KrptAuthorization.MakerChecker);
        var handler = new RecordingHandler(spec.Id);
        var dispatcher = new KrptDispatcher(registry, [handler]);

        // A checker but no recorded maker: nobody for the checker to be distinct from.
        var result = await dispatcher.DispatchAsync(
            EnvelopeFor(spec, KrptExecutionMode.LiveExecution),
            GrantFor(spec, ["alice"]));

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
        Assert.Contains("MAKER_CHECKER", result.Detail);
        Assert.False(handler.WasCalled);
    }

    [Fact]
    public async Task The_maker_cannot_also_be_the_checker()
    {
        var registry = Registry();
        var spec = registry.All.First(t => t.Authorization == KrptAuthorization.MakerChecker);
        var handler = new RecordingHandler(spec.Id);
        var dispatcher = new KrptDispatcher(registry, [handler]);

        var grant = GrantFor(spec, ["alice"]) with { RequestedBy = "alice" };

        var result = await dispatcher.DispatchAsync(
            EnvelopeFor(spec, KrptExecutionMode.LiveExecution), grant);

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
        Assert.Contains("cannot also approve", result.Detail);
    }

    [Fact]
    public async Task Distinct_checker_still_requires_a_configured_approval_gate()
    {
        var registry = Registry();
        var spec = registry.All.First(t =>
            t.Authorization == KrptAuthorization.MakerChecker && t.RbacRoles.Count == 0);
        var handler = new RecordingHandler(spec.Id);
        var dispatcher = new KrptDispatcher(registry, [handler]);

        var grant = GrantFor(spec, ["bob"]) with { RequestedBy = "alice" };

        var result = await dispatcher.DispatchAsync(
            EnvelopeFor(spec, KrptExecutionMode.LiveExecution), grant);

        Assert.False(result.Executed);
        Assert.Contains("No approval gate", result.Detail);
        Assert.False(handler.WasCalled);
    }

    /// <summary>
    /// Counting signatures rather than people is how one person approving twice clears a
    /// two-signature control. Deliberately uses maker-checker with a duplicate checker: the
    /// distinct count still satisfies the tier, so only the duplicate rule can refuse this.
    /// </summary>
    [Fact]
    public async Task The_same_person_signing_twice_is_not_two_approvals()
    {
        var registry = Registry();
        var spec = registry.All.First(t =>
            t.Authorization == KrptAuthorization.MakerChecker && t.RbacRoles.Count == 0);
        var handler = new RecordingHandler(spec.Id);
        var dispatcher = new KrptDispatcher(registry, [handler]);

        var grant = GrantFor(spec, ["bob", "BOB"]) with { RequestedBy = "alice" };

        var result = await dispatcher.DispatchAsync(
            EnvelopeFor(spec, KrptExecutionMode.LiveExecution), grant);

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
        Assert.Contains("duplicate signatures", result.Detail);
        Assert.False(handler.WasCalled);
    }

    [Fact]
    public async Task Quorum_requires_the_configured_number_of_distinct_approvers()
    {
        var registry = Registry();
        var spec = registry.All.First(t => t.Authorization == KrptAuthorization.Quorum);
        var handler = new RecordingHandler(spec.Id);
        var policy = new KrptApprovalPolicy { QuorumSize = 3 };
        var dispatcher = new KrptDispatcher(registry, [handler], policy);

        var short_ = await dispatcher.DispatchAsync(
            EnvelopeFor(spec, KrptExecutionMode.LiveExecution),
            GrantFor(spec, ["alice", "bob"]));

        Assert.False(short_.Executed);
        Assert.Contains("QUORUM requires 3", short_.Detail);

        var full = await dispatcher.DispatchAsync(
            EnvelopeFor(spec, KrptExecutionMode.LiveExecution),
            GrantFor(spec, ["alice", "bob", "carol"]));

        Assert.False(full.Executed);
        Assert.Contains("No approval gate", full.Detail);
    }

    [Fact]
    public async Task Legal_authority_requires_an_approver_holding_a_legal_role()
    {
        var registry = Registry();
        var spec = registry.All.First(t => t.Authorization == KrptAuthorization.LegalAuthority);
        var handler = new RecordingHandler(spec.Id);
        var dispatcher = new KrptDispatcher(registry, [handler]);

        var withoutLegal = await dispatcher.DispatchAsync(
            EnvelopeFor(spec, KrptExecutionMode.LiveExecution),
            GrantFor(spec, ["alice"]));

        Assert.False(withoutLegal.Executed);
        Assert.Contains("LEGAL_AUTHORITY", withoutLegal.Detail);

        var grant = new KrptAuthorizationGrant
        {
            TriggerId = spec.Id,
            CorrelationId = "c",
            ApprovalReference = "APPROVAL-1",
            Approvers = [new KrptApprover { Identity = "dana", Roles = ["legal"] }],
        };

        var withLegal = await dispatcher.DispatchAsync(
            EnvelopeFor(spec, KrptExecutionMode.LiveExecution), grant);

        Assert.False(withLegal.Executed);
        Assert.Contains("No approval gate", withLegal.Detail);
    }

    /// <summary>An rbacRoles list on a trigger is a requirement, not documentation.</summary>
    [Fact]
    public async Task A_declared_rbac_role_list_is_enforced()
    {
        var registry = Registry();
        var spec = registry.All.FirstOrDefault(t => t.Enabled && t.IsGated && t.RbacRoles.Count > 0);

        Assert.NotNull(spec);

        var handler = new RecordingHandler(spec!.Id);
        var dispatcher = new KrptDispatcher(registry, [handler]);

        var wrongRole = await dispatcher.DispatchAsync(
            EnvelopeFor(spec, KrptExecutionMode.LiveExecution),
            GrantFor(spec, ["alice"], ["unrelated-role"]));

        Assert.False(wrongRole.Executed);
        Assert.Contains("requires one of", wrongRole.Detail);

        var rightRole = await dispatcher.DispatchAsync(
            EnvelopeFor(spec, KrptExecutionMode.LiveExecution),
            GrantFor(spec, ["alice"], [spec.RbacRoles[0]]));

        Assert.False(rightRole.Executed);
        Assert.Contains("No approval gate", rightRole.Detail);
    }

    private static KrptAuthorizationGrant GrantFor(
        KrptTriggerSpec spec, string[] identities, string[]? roles = null) => new()
    {
        TriggerId = spec.Id,
        CorrelationId = "c",
        ApprovalReference = "APPROVAL-1",
        Approvers = identities
            .Select(i => new KrptApprover { Identity = i, Roles = roles ?? [] })
            .ToArray(),
    };

    [Fact]
    public async Task Observe_mode_resolves_the_handler_but_does_not_run_it()
    {
        var registry = Registry();
        var ungated = registry.All.First(t => !t.IsGated);
        var handler = new RecordingHandler(ungated.Id);
        var dispatcher = new KrptDispatcher(registry, [handler]);

        var result = await dispatcher.DispatchAsync(EnvelopeFor(ungated, KrptExecutionMode.Observe));

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.ObserveMode, result.Refusal);
        Assert.False(handler.WasCalled);
    }

    [Fact]
    public async Task An_ungated_trigger_runs_when_implemented_and_live()
    {
        var registry = Registry();
        var ungated = registry.All.First(t => !t.IsGated && t.Mode != KrptExecutionMode.Observe);
        var handler = new RecordingHandler(ungated.Id);
        var dispatcher = new KrptDispatcher(registry, [handler]);

        var result = await dispatcher.DispatchAsync(EnvelopeFor(ungated, ungated.Mode));

        Assert.True(result.Executed);
        Assert.True(handler.WasCalled);
    }

    [Fact]
    public async Task An_unknown_trigger_is_refused_rather_than_ignored()
    {
        var registry = Registry();
        var dispatcher = new KrptDispatcher(registry);
        var known = registry.All.First();

        var envelope = EnvelopeFor(known, KrptExecutionMode.LiveExecution) with
        {
            TriggerId = "KRPT.DOES.NOT.EXIST",
        };

        var result = await dispatcher.DispatchAsync(envelope);

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.UnknownTrigger, result.Refusal);
    }

    [Fact]
    public void Registering_a_handler_for_an_undeclared_trigger_is_rejected()
    {
        var dispatcher = new KrptDispatcher(Registry());

        Assert.Throws<KrptRegistryException>(
            () => dispatcher.Register(new RecordingHandler("KRPT.NOT.IN.CATALOG")));
    }

    [Fact]
    public async Task Duplicate_handler_registration_throws_and_preserves_the_first_handler()
    {
        var registry = Registry();
        var spec = registry.All.First(t => !t.IsGated && t.Mode != KrptExecutionMode.Observe);
        var first = new RecordingHandler(spec.Id);
        var duplicate = new RecordingHandler(spec.Id);
        var dispatcher = new KrptDispatcher(registry, [first]);

        var exception = Assert.Throws<KrptRegistryException>(() => dispatcher.Register(duplicate));

        Assert.Contains("Duplicate handler", exception.Message);
        Assert.Equal(spec.Id, Assert.Single(dispatcher.ImplementedTriggerIds));

        var result = await dispatcher.DispatchAsync(EnvelopeFor(spec, spec.Mode))
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.True(result.Executed, result.Detail);
        Assert.True(first.WasCalled);
        Assert.False(duplicate.WasCalled);
    }

    /// <summary>
    /// Coverage is reported, not asserted at a threshold: a number that must go up is useful,
    /// a number that fails the build the moment someone adds a catalog entry is not.
    /// </summary>
    [Fact]
    public void Implementation_coverage_is_reportable()
    {
        var registry = Registry();
        var dispatcher = new KrptDispatcher(registry);

        Assert.Equal(registry.Count, dispatcher.UnimplementedTriggerIds.Count);
        Assert.Empty(dispatcher.ImplementedTriggerIds);
    }

    private sealed class RecordingHandler(string triggerId) : IKrptTriggerHandler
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
