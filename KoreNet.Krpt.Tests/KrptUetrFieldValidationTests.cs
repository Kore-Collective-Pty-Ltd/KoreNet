using System.Text.Json;
using System.Security.Claims;
using KoreNet.API.Controllers;
using KoreNet.Common.Krpt;
using KoreReconcile.Core.Validation;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptUetrFieldValidationTests
{
    private const string ValidUetr = "123e4567-e89b-42d3-a456-426614174000";
    private static readonly DateTimeOffset Timestamp = new(2026, 9, 10, 0, 0, 0, TimeSpan.Zero);
    private sealed class Sink : IKrptUetrAuditSink
    {
        public List<KrptUetrAudit> Events { get; } = [];
        public bool Fail { get; init; }
        public Task PublishAsync(KrptUetrAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            Events.Add(audit);
            return Fail ? Task.FromException(new IOException("sensitive-provider-error")) : Task.CompletedTask;
        }
    }

    private static KrptUetrObservation Evidence(string? value) =>
        new(value, "evidence-1", "source-1", "tenant-1", "entity-1", Timestamp);

    [Fact]
    public void Missing_value_reaches_validation_without_implicit_required_rejection()
    {
        var property = typeof(KrptUetrObservation).GetProperty(nameof(KrptUetrObservation.Value))!;
        var metadata = new System.Reflection.NullabilityInfoContext().Create(property);
        Assert.Equal(System.Reflection.NullabilityState.Nullable, metadata.ReadState);
    }

    private static KrptEnvelope Envelope(bool missing) => KrptConformanceTests.EnvelopeFor(
        KrptConformanceTests.LoadRegistry().Get(missing ? KrptUetrMissingHandler.Id : KrptUetrInvalidHandler.Id),
        KrptExecutionMode.Validate) with
    {
        OrganizationId = "tenant-1", EntityId = "entity-1", SourceSystem = "source-1",
        SourceEventId = "request-1", CausationId = "request-1", CreatedAt = Timestamp,
        EvidenceReferences = ["evidence-1"],
    };

    private static IKrptTriggerHandler Handler(bool missing, KrptUetrObservation evidence, Sink sink) => missing
        ? new KrptUetrMissingHandler(evidence, sink, NullLogger<KrptUetrMatchedHandler>.Instance)
        : new KrptUetrInvalidHandler(evidence, sink, NullLogger<KrptUetrMatchedHandler>.Instance);

    [Theory]
    [InlineData(true, null, true)]
    [InlineData(true, "", true)]
    [InlineData(true, "  ", true)]
    [InlineData(true, "broken", false)]
    [InlineData(true, ValidUetr, false)]
    [InlineData(false, null, false)]
    [InlineData(false, "", false)]
    [InlineData(false, "  ", false)]
    [InlineData(false, "broken", true)]
    [InlineData(false, "123e4567-e89b-42d3-a456-42661417400", true)]
    [InlineData(false, ValidUetr, false)]
    [InlineData(false, "  " + ValidUetr + "  ", false)]
    public async Task Distinct_assertions_use_the_existing_validator(bool missing, string? value, bool supported)
    {
        var sink = new Sink();
        var evidence = Evidence(value);
        var envelope = Envelope(missing);
        var dispatcher = new KrptDispatcher(KrptConformanceTests.LoadRegistry(), [Handler(missing, evidence, sink)]);
        var result = await dispatcher.DispatchAsync(envelope);
        Assert.Equal(supported, result.Executed);
        Assert.Equal(supported ? KrptRefusalReason.None : KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.Equal(value, evidence.Value);
        Assert.Equal(2, sink.Events.Count);
        Assert.Equal(supported ? "krpt.uetr.failed" : "krpt.uetr.refused", sink.Events[^1].EventType);
        Assert.All(sink.Events, audit => Assert.Equal(envelope.CausationId, audit.CausationId));
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.False(detail.RootElement.GetProperty("settlementVerified").GetBoolean());
        Assert.False(detail.RootElement.GetProperty("financialStateChanged").GetBoolean());
        Assert.DoesNotContain(ValidUetr, JsonSerializer.Serialize(sink.Events));
    }

    [Theory]
    [InlineData("tenant")]
    [InlineData("entity")]
    [InlineData("source")]
    [InlineData("reference")]
    [InlineData("causation")]
    [InlineData("future")]
    [InlineData("offset")]
    [InlineData("oversize")]
    [InlineData("null")]
    public async Task Unbound_or_invalid_evidence_is_refused(string defect)
    {
        foreach (var missing in new[] { true, false })
        {
            var sink = new Sink();
            var evidence = Evidence(missing ? "" : "broken");
            var envelope = Envelope(missing);
            evidence = defect switch
            {
                "tenant" => evidence with { OrganizationId = "other" },
                "entity" => evidence with { EntityId = "other" },
                "source" => evidence with { SourceSystem = "other" },
                "reference" => evidence with { EvidenceReference = "other" },
                "future" => evidence with { ObservedAtUtc = Timestamp.AddTicks(1) },
                "offset" => evidence with { ObservedAtUtc = Timestamp.ToOffset(TimeSpan.FromHours(1)) },
                "oversize" => evidence with { Value = new string('x', 129) },
                "null" => null!,
                _ => evidence,
            };
            if (defect == "causation") envelope = envelope with { SourceEventId = "other" };
            var result = await Handler(missing, evidence, sink).HandleAsync(envelope);
            Assert.False(result.Executed);
            Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
            Assert.Single(sink.Events);
        }
    }

    [Fact]
    public async Task Unsupported_modes_never_execute()
    {
        foreach (var missing in new[] { true, false })
        foreach (var mode in Enum.GetValues<KrptExecutionMode>().Where(mode => mode != KrptExecutionMode.Validate))
        {
            var sink = new Sink();
            var result = await Handler(missing, Evidence(missing ? "" : "broken"), sink)
                .HandleAsync(Envelope(missing) with { ExecutionMode = mode });
            Assert.False(result.Executed);
            Assert.Single(sink.Events);
        }
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task Audit_failure_never_returns_success(bool missing)
    {
        var sink = new Sink { Fail = true };
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Handler(missing, Evidence(missing ? "" : "broken"), sink).HandleAsync(Envelope(missing)));
        Assert.DoesNotContain("sensitive-provider-error", error.ToString());
        Assert.NotEmpty(sink.Events);
    }

    [Theory]
    [InlineData(true, "tenant-1", true)]
    [InlineData(false, "tenant-1", true)]
    [InlineData(true, "tenant-2", false)]
    [InlineData(false, "tenant-2", false)]
    public async Task Fixed_routes_dispatch_only_tenant_bound_observations(bool missing, string tenant, bool accepted)
    {
        var sink = new Sink();
        var controller = new KrptUetrController(KrptConformanceTests.LoadRegistry(), sink,
            NullLogger<KrptUetrMatchedHandler>.Instance)
        {
            ControllerContext = new ControllerContext
            {
                HttpContext = new DefaultHttpContext
                {
                    TraceIdentifier = "server-trace",
                    User = new ClaimsPrincipal(new ClaimsIdentity([new Claim("tenant", tenant)], "test")),
                },
            },
        };
        var observation = Evidence(missing ? "" : "malformed");
        var response = missing ? await controller.Missing(observation, default) : await controller.Invalid(observation, default);
        if (accepted)
        {
            var result = Assert.IsType<KrptDispatchResult>(Assert.IsType<OkObjectResult>(response.Result).Value);
            Assert.True(result.Executed);
            Assert.Equal("server-trace", result.CorrelationId);
        }
        else Assert.IsType<ForbidResult>(response.Result);
        Assert.All(sink.Events, audit => Assert.Equal("server-trace", audit.CorrelationId));
    }

    [Theory]
    [InlineData("Missing", "/api/krpt/uetr/missing")]
    [InlineData("Invalid", "/api/krpt/uetr/invalid")]
    public void Routes_retain_authentication_and_request_limits(string method, string route)
    {
        var controller = typeof(KrptUetrController);
        Assert.Equal("ZeroTrust", Assert.Single(controller.GetCustomAttributes(typeof(AuthorizeAttribute), true)
            .Cast<AuthorizeAttribute>()).Policy);
        var action = controller.GetMethod(method)!;
        Assert.Equal(route, Assert.Single(action.GetCustomAttributes(typeof(HttpPostAttribute), true)
            .Cast<HttpPostAttribute>()).Template);
        var limit = Assert.Single(action.GetCustomAttributes(typeof(RequestSizeLimitAttribute), true)
            .Cast<Microsoft.AspNetCore.Http.Metadata.IRequestSizeLimitMetadata>());
        Assert.Equal(16384L, limit.MaxRequestBodySize);
    }
}