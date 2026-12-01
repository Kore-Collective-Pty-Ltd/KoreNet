using System.Reflection;
using System.Security.Claims;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using KoreNet.API.Controllers;
using KoreNet.API.Messaging;
using KoreNet.Common.Krpt;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using MSTeamsNotification.Module.Services;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptWorker19SchemaValidationRegressionTests
{
    private const string Catalog = """
        {"schemaVersion":"1.0.0","domains":[{"id":"SYSTEM","defaults":{"kind":"EVENT","risk":"LOW","authorization":"SERVICE","mode":"OBSERVE","auditClassification":"OPERATIONAL","dataClassification":"INTERNAL"},"triggers":[{"id":"KRPT.SCHEMA.VALIDATION","kind":"POLICY"}]}]}
        """;

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData(" \t\r\n")]
    public async Task Descriptive_notes_remain_optional_and_preserve_empty_or_whitespace_values(string? notes)
    {
        var json = WithNotes(notes is null ? null : JsonSerializer.Serialize(notes));
        var registry = KrptTriggerRegistry.Load(json);
        var spec = registry.Get(KrptSchemaValidationHandler.Id);
        Assert.Equal(notes, spec.Notes);
        Assert.Equal(KrptExecutionMode.Observe, spec.Mode);
        Assert.Equal(KrptRisk.Low, spec.Risk);
        Assert.Equal(KrptAuthorization.Service, spec.Authorization);
        var sink = new RecordingSink();
        var envelope = Envelope();
        var result = await new KrptDispatcher(registry, [Handler(json, sink)]).DispatchAsync(envelope);

        Assert.True(result.Executed);
        Assert.Equal(new[] { "VALIDATING", "PARSER_ACCEPTED" }, sink.Events.Select(audit => audit.Status));
        Assert.All(sink.Events, audit =>
        {
            Assert.Equal(envelope.CorrelationId, audit.CorrelationId);
            Assert.Equal(envelope.CausationId, audit.CausationId);
        });
        AssertDetail(result, true, "PARSER_ACCEPTED");
    }

    [Theory]
    [InlineData("null")]
    [InlineData("false")]
    [InlineData("42")]
    [InlineData("[]")]
    [InlineData("{}")]
    public async Task Empty_notes_exception_does_not_accept_nonstring_notes(string notesJson)
    {
        var sink = new RecordingSink();
        var result = await Handler(WithNotes(notesJson), sink).HandleAsync(Envelope());

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.Equal(new[] { "VALIDATING", "PARSER_REJECTED" }, sink.Events.Select(audit => audit.Status));
        AssertDetail(result, false, "PARSER_REJECTED");
    }

    [Theory]
    [InlineData(0, true)]
    [InlineData(1, false)]
    public async Task Utf8_boundary_is_inclusive_and_does_not_count_characters_as_bytes(int excessBytes, bool accepted)
    {
        var template = WithNotes("\"\"");
        var remainingBytes = KrptSchemaValidationHandler.MaxCatalogUtf8Bytes - Encoding.UTF8.GetByteCount(template);
        var notes = new string('\u0800', remainingBytes / 3) + new string('a', remainingBytes % 3 + excessBytes);
        var json = WithNotes("\"" + notes + "\"");
        Assert.Equal(KrptSchemaValidationHandler.MaxCatalogUtf8Bytes + excessBytes, Encoding.UTF8.GetByteCount(json));
        Assert.True(json.Length < KrptSchemaValidationHandler.MaxCatalogUtf8Bytes);
        var sink = new RecordingSink();

        var result = await Handler(json, sink).HandleAsync(Envelope());

        Assert.Equal(accepted, result.Executed);
        AssertDetail(result, accepted, accepted ? "PARSER_ACCEPTED" : "INVALID_INPUT");
        Assert.DoesNotContain(notes, result.Detail!);
        Assert.DoesNotContain(notes, JsonSerializer.Serialize(sink.Events));
    }

    [Fact]
    public async Task Escaped_duplicate_notes_are_rejected_even_when_both_are_empty()
    {
        var json = WithNotes("\"\",\"no\\u0074es\":\"\"");
        var sink = new RecordingSink();

        var result = await Handler(json, sink).HandleAsync(Envelope());

        Assert.False(result.Executed);
        AssertDetail(result, false, "PARSER_REJECTED");
    }

    private static string WithNotes(string? notesJson) => notesJson is null ? Catalog :
        Catalog.Replace("\"kind\":\"POLICY\"", "\"kind\":\"POLICY\",\"notes\":" + notesJson, StringComparison.Ordinal);

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task Catalog_producer_routes_empty_notes_or_parser_failure_with_host_correlation(bool valid)
    {
        var publisher = new RecordingPublisher();
        var controller = Controller(publisher, true);
        controller.Request.Headers["X-Correlation-ID"] = "untrusted-caller-correlation";

        var response = await controller.Catalog(new(valid ? WithNotes("\"\"") : WithNotes("null")), default);

        var http = Assert.IsAssignableFrom<ObjectResult>(response.Result);
        Assert.Equal(valid ? 200 : 422, http.StatusCode);
        var result = Assert.IsType<KrptDispatchResult>(http.Value);
        AssertDetail(result, valid, valid ? "PARSER_ACCEPTED" : "PARSER_REJECTED");
        Assert.NotEqual("untrusted-caller-correlation", result.CorrelationId);
        Assert.Equal(result.CorrelationId, controller.Response.Headers["X-Correlation-ID"].ToString());
        Assert.Equal(2, publisher.Events.Count);
        Assert.Equal(valid ? "sentinel-events" : "korenet-infrastructure-errors", publisher.Events[^1].Topic);
        Assert.All(publisher.Events, entry =>
        {
            using var payload = JsonDocument.Parse(entry.Payload);
            Assert.Equal(result.CorrelationId, payload.RootElement.GetProperty("correlationId").GetString());
            Assert.True(Guid.TryParse(payload.RootElement.GetProperty("causationId").GetString(), out _));
            Assert.DoesNotContain("untrusted-caller-correlation", entry.Payload);
        });
    }

    [Fact]
    public async Task Catalog_producer_rejects_unauthenticated_tenant_before_parser_starts()
    {
        var publisher = new RecordingPublisher();
        var controller = Controller(publisher, false);

        var response = await controller.Catalog(new(WithNotes("\"\"")), default);

        Assert.IsType<ForbidResult>(response.Result);
        var entry = Assert.Single(publisher.Events);
        Assert.Equal("korenet-infrastructure-errors", entry.Topic);
        Assert.Contains("TENANT_BINDING_REJECTED", entry.Payload);
        Assert.DoesNotContain("PARSER_ACCEPTED", entry.Payload);
    }

    [Theory]
    [InlineData("schemaVersion", "2.0.0")]
    [InlineData("kind", "EVENT")]
    [InlineData("risk", "HIGH")]
    [InlineData("mode", "VALIDATE")]
    [InlineData("auditClassification", "SECURITY")]
    [InlineData("dataClassification", "RESTRICTED")]
    [InlineData("runbookId", "RB-WORKER19-ISOLATED")]
    [InlineData("approvalPolicyKey", "worker19-policy")]
    [InlineData("rbacRoles", "worker19-role")]
    [Trait("Category", "IntegrationPending")]
    public async Task Catalog_producer_rejects_host_contract_drift_before_parsing(string field, string value)
    {
        var catalog = JsonNode.Parse(Catalog)!;
        var trigger = catalog["domains"]![0]!["triggers"]![0]!;
        if (field == "schemaVersion") catalog[field] = value;
        else if (field == "rbacRoles") trigger[field] = new JsonArray(JsonValue.Create(value));
        else trigger[field] = value;
        var publisher = new RecordingPublisher();
        var controller = Controller(publisher, true, KrptTriggerRegistry.Load(catalog.ToJsonString()));

        var response = await controller.Catalog(new(Catalog), default);

        var http = Assert.IsAssignableFrom<ObjectResult>(response.Result);
        Assert.Equal(503, http.StatusCode);
        var entry = Assert.Single(publisher.Events);
        Assert.Equal("korenet-infrastructure-errors", entry.Topic);
        Assert.Contains("CATALOG_CONTRACT_CHANGED", entry.Payload);
        Assert.DoesNotContain("PARSER_ACCEPTED", entry.Payload);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    [Trait("Category", "IntegrationPending")]
    public async Task Catalog_lifecycle_audit_preserves_authenticated_tenant_and_server_event_identity(bool valid)
    {
        var publisher = new RecordingPublisher();
        var controller = Controller(publisher, true);

        var response = await controller.Catalog(new(valid ? Catalog : "{"), default);

        var http = Assert.IsAssignableFrom<ObjectResult>(response.Result);
        Assert.Equal(valid ? 200 : 422, http.StatusCode);
        Assert.Equal(2, publisher.Events.Count);
        string? eventId = null;
        string? idempotencyKey = null;
        Assert.All(publisher.Events, entry =>
        {
            using var payload = JsonDocument.Parse(entry.Payload);
            Assert.True(payload.RootElement.TryGetProperty("schema", out var schema),
                "Schema lifecycle audit must retain the bound request envelope.");
            Assert.Equal("worker19-tenant", schema.GetProperty("organizationId").GetString());
            Assert.Equal("canonical-catalog", schema.GetProperty("entityId").GetString());
            var currentEventId = schema.GetProperty("krptId").GetString();
            var currentKey = schema.GetProperty("idempotencyKey").GetString();
            Assert.True(Guid.TryParse(currentEventId, out _));
            Assert.True(Guid.TryParse(currentKey, out _));
            eventId ??= currentEventId;
            idempotencyKey ??= currentKey;
            Assert.Equal(eventId, currentEventId);
            Assert.Equal(idempotencyKey, currentKey);
            Assert.Equal("OPERATIONAL", schema.GetProperty("auditClassification").GetString());
            Assert.Equal("INTERNAL", schema.GetProperty("dataClassification").GetString());
            Assert.Equal(TimeSpan.Zero, schema.GetProperty("createdAt").GetDateTimeOffset().Offset);
            Assert.DoesNotContain("CatalogJson", entry.Payload);
        });
    }

    [Theory]
    [InlineData()]
    [InlineData("")]
    [InlineData(" ")]
    [InlineData("worker19-tenant", "worker19-other-tenant")]
    [InlineData("worker19-tenant", "worker19-tenant")]
    public async Task Catalog_producer_rejects_missing_blank_or_ambiguous_authenticated_tenant(params string[] tenants)
    {
        var publisher = new RecordingPublisher();
        var controller = Controller(publisher, true);
        controller.HttpContext.User = new ClaimsPrincipal(new ClaimsIdentity(
            tenants.Select(tenant => new Claim("tenant", tenant)), "isolated-fixture"));

        var response = await controller.Catalog(new(Catalog), default);

        Assert.IsType<ForbidResult>(response.Result);
        var entry = Assert.Single(publisher.Events);
        Assert.Contains("TENANT_BINDING_REJECTED", entry.Payload);
        Assert.DoesNotContain("PARSER_ACCEPTED", entry.Payload);
    }

    private static KrptValidationController Controller(
        RecordingPublisher publisher, bool authenticated, KrptTriggerRegistry? registry = null)
    {
        var teams = DispatchProxy.Create<ITeamsNotificationService, KrptHealthRuntimeTests.TeamsProxy>();
        ((KrptHealthRuntimeTests.TeamsProxy)(object)teams).Delivered = true;
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Krpt:Validation:TeamsChannelId"] = "worker19-isolated-ops",
        }).Build();
        var sink = new KrptValidationAuditSink(publisher, teams, configuration,
            NullLogger<KrptValidationAuditSink>.Instance);
        return new(registry ?? KrptConformanceTests.LoadRegistry(), sink, NullLoggerFactory.Instance)
        {
            ControllerContext = new ControllerContext
            {
                HttpContext = new DefaultHttpContext
                {
                    User = new ClaimsPrincipal(new ClaimsIdentity([new Claim("tenant", "worker19-tenant")],
                        authenticated ? "isolated-fixture" : null)),
                },
            },
        };
    }

    private sealed class RecordingPublisher : IEventPublisher
    {
        public List<(string Topic, string Payload)> Events { get; } = [];

        public Task PublishAsync(string topic, object payload,
            System.Collections.Generic.IReadOnlyDictionary<string, object> applicationProperties,
            CancellationToken ct = default) => PublishAsync(topic, payload, ct);
        public Task PublishAsync(string topic, object payload, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            Events.Add((topic, JsonSerializer.Serialize(payload)));
            return Task.CompletedTask;
        }

        public Task<bool> HealthAsync(CancellationToken ct = default) => Task.FromResult(true);
    }

    private static KrptEnvelope Envelope() => KrptConformanceTests.EnvelopeFor(
        KrptConformanceTests.LoadRegistry().Get(KrptSchemaValidationHandler.Id), KrptExecutionMode.Validate) with
        {
            CausationId = "worker19-schema-validation",
        };

    private static KrptSchemaValidationHandler Handler(string json, RecordingSink sink) =>
        new(new(json), sink, NullLogger<KrptSchemaValidationHandler>.Instance);

    private static void AssertDetail(KrptDispatchResult result, bool accepted, string status)
    {
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.Equal(status, detail.RootElement.GetProperty("status").GetString());
        Assert.Equal(accepted, detail.RootElement.GetProperty("parserAccepted").GetBoolean());
        Assert.False(detail.RootElement.GetProperty("authenticityVerified").GetBoolean());
        Assert.False(detail.RootElement.GetProperty("fullJsonSchemaValidated").GetBoolean());
        Assert.False(detail.RootElement.GetProperty("implementationVerified").GetBoolean());
        Assert.Equal("caller-supplied-unverified", detail.RootElement.GetProperty("provenance").GetString());
        if (accepted) Assert.Equal(1, detail.RootElement.GetProperty("triggerCount").GetInt32());
        else Assert.Equal(JsonValueKind.Null, detail.RootElement.GetProperty("triggerCount").ValueKind);
    }

    private sealed class RecordingSink : IKrptSchemaValidationAuditSink
    {
        public List<KrptSchemaValidationAudit> Events { get; } = [];

        public Task PublishAsync(KrptSchemaValidationAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            Events.Add(audit);
            return Task.CompletedTask;
        }
    }
}