using System.Reflection;
using System.Security.Claims;
using System.Text.Json;
using KoreNet.API.Controllers;
using KoreNet.API.Messaging;
using KoreNet.Common.Krpt;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using MSTeamsNotification.Module.Services;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptConfigDriftWorker14Tests
{
    [Theory]
    [InlineData(null, "INTERNAL")]
    [InlineData("SECURITY", "INTERNAL")]
    [InlineData("OPERATIONAL", null)]
    [InlineData("OPERATIONAL", "PUBLIC")]
    public async Task Classification_mismatch_is_refused_before_comparison(string? auditClassification, string? dataClassification)
    {
        var envelope = Envelope() with
        {
            AuditClassification = auditClassification,
            DataClassification = dataClassification,
        };
        var sink = new RecordingSink();
        var result = await new KrptConfigDriftHandler(Evidence(envelope), sink).HandleAsync(envelope);

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.Equal("INVALID_CONTEXT", Assert.Single(sink.Events).Status);
    }

    [Fact]
    public async Task Canonical_classifications_preserve_successful_divergence_evaluation()
    {
        var envelope = Envelope();
        var sink = new RecordingSink();
        var result = await new KrptDispatcher(KrptConformanceTests.LoadRegistry(),
            [new KrptConfigDriftHandler(Evidence(envelope), sink)]).DispatchAsync(envelope);

        Assert.True(result.Executed);
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.True(detail.RootElement.GetProperty("divergent").GetBoolean());
        Assert.Equal(1, detail.RootElement.GetProperty("changed").GetInt32());
        Assert.False(detail.RootElement.GetProperty("trustedProductionDriftVerified").GetBoolean());
        Assert.Equal("SUPPLIED_DIVERGENCE", sink.Events[^1].Status);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task Controller_dispatches_comparison_and_routes_only_divergence_to_alerts(bool divergent)
    {
        var (controller, publisher, teams) = Runtime();
        var evidence = Evidence(Envelope());
        if (!divergent) evidence = evidence with { Observed = evidence.Observed with { Json = evidence.Baseline.Json } };
        var response = await controller.ConfigDrift(evidence, default);
        var result = Assert.IsType<KrptDispatchResult>(Assert.IsType<OkObjectResult>(response.Result).Value);

        Assert.True(result.Executed);
        Assert.NotEqual(evidence.CorrelationId, result.CorrelationId);
        Assert.Equal(result.CorrelationId, controller.Response.Headers["X-Correlation-ID"].ToString());
        Assert.Equal(2, publisher.Events.Count);
        var terminal = publisher.Events[^1];
        Assert.Equal(divergent ? "korenet-infrastructure-errors" : "sentinel-events", terminal.Topic);
        Assert.Equal(divergent ? "SUPPLIED_DIVERGENCE" : "SUPPLIED_EQUAL", terminal.Payload.GetProperty("status").GetString());
        Assert.All(publisher.Events, entry => Assert.Equal(result.CorrelationId, entry.Payload.GetProperty("correlationId").GetString()));
        Assert.NotEqual(evidence.CausationId, terminal.Payload.GetProperty("causationId").GetString());
        Assert.Equal(divergent ? 1 : 0, teams.Alerts.Count);
        Assert.DoesNotContain("enabled", JsonSerializer.Serialize(publisher.Events.Select(entry => entry.Payload)));
    }

    [Theory]
    [InlineData("unauthenticated")]
    [InlineData("missing")]
    [InlineData("conflicting")]
    [InlineData("other-tenant")]
    public async Task Controller_rejects_unbound_tenant_before_comparison(string mutation)
    {
        var (controller, publisher, _) = Runtime();
        var claims = mutation switch
        {
            "missing" => Array.Empty<Claim>(),
            "conflicting" => new[] { new Claim("tenant", "worker14-tenant"), new Claim("tenant", "other-tenant") },
            "other-tenant" => new[] { new Claim("tenant", "other-tenant") },
            _ => new[] { new Claim("tenant", "worker14-tenant") },
        };
        controller.HttpContext.User = new ClaimsPrincipal(new ClaimsIdentity(claims,
            mutation == "unauthenticated" ? null : "isolated-fixture"));

        Assert.IsType<ForbidResult>((await controller.ConfigDrift(Evidence(Envelope()), default)).Result);
        Assert.Equal("TENANT_BINDING_REJECTED", Assert.Single(publisher.Events).Payload.GetProperty("status").GetString());
    }

    [Theory]
    [InlineData("tenant")]
    [InlineData("entity")]
    [InlineData("future")]
    [InlineData("malformed")]
    public async Task Controller_refuses_mismatched_or_invalid_observation(string mutation)
    {
        var (controller, publisher, _) = Runtime();
        var evidence = Evidence(Envelope());
        var observed = evidence.Observed;
        evidence = evidence with { Observed = mutation switch
        {
            "tenant" => observed with { OrganizationId = "other-tenant" },
            "entity" => observed with { EntityId = "other-config" },
            "future" => observed with { ObservedAtUtc = DateTimeOffset.UtcNow.AddDays(1) },
            _ => observed with { Json = "{" },
        } };

        var result = Assert.IsType<KrptDispatchResult>(Assert.IsType<UnprocessableEntityObjectResult>(
            (await controller.ConfigDrift(evidence, default)).Result).Value);
        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.DoesNotContain(publisher.Events, entry => entry.Payload.GetProperty("eventType").GetString() == "krpt.config.drift.completed");
    }

    [Theory]
    [InlineData("bus")]
    [InlineData("teams")]
    public async Task Controller_never_returns_success_after_audit_or_alert_delivery_failure(string failure)
    {
        var (controller, publisher, teams) = Runtime();
        publisher.FailDelivery = failure == "bus";
        teams.Acknowledge = failure != "teams";

        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => controller.ConfigDrift(Evidence(Envelope()), default));
        Assert.DoesNotContain("private-test-transport-detail", error.ToString());
        Assert.Contains(publisher.Events, entry => entry.Payload.GetProperty("eventType").GetString() == "krpt.validation.delivery.failed");
        Assert.NotEmpty(teams.Alerts);
    }

    [Fact]
    public void Controller_declares_existing_authentication_and_request_size_contract()
    {
        Assert.Equal("ZeroTrust", typeof(KrptValidationController).GetCustomAttribute<AuthorizeAttribute>()!.Policy);
        var sizeLimit = typeof(KrptValidationController).GetCustomAttributesData()
            .Single(attribute => attribute.AttributeType == typeof(RequestSizeLimitAttribute));
        Assert.Equal(2097152L, Assert.IsType<long>(Assert.Single(sizeLimit.ConstructorArguments).Value));
        var method = typeof(KrptValidationController).GetMethod(nameof(KrptValidationController.ConfigDrift))!;
        Assert.Equal("config-drift", method.GetCustomAttribute<HttpPostAttribute>()!.Template);
        Assert.Null(method.GetCustomAttribute<AllowAnonymousAttribute>());
    }

    private static (KrptValidationController Controller, Publisher Publisher, TeamsProxy Teams) Runtime()
    {
        var publisher = new Publisher();
        var teams = DispatchProxy.Create<ITeamsNotificationService, TeamsProxy>();
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Krpt:Validation:TeamsChannelId"] = "worker14-isolated-ops",
        }).Build();
        var sink = new KrptValidationAuditSink(publisher, teams, configuration, NullLogger<KrptValidationAuditSink>.Instance);
        var controller = new KrptValidationController(KrptConformanceTests.LoadRegistry(), sink, NullLoggerFactory.Instance)
        {
            ControllerContext = new ControllerContext
            {
                HttpContext = new DefaultHttpContext
                {
                    User = new ClaimsPrincipal(new ClaimsIdentity([new Claim("tenant", "worker14-tenant")], "isolated-fixture")),
                },
            },
        };
        return (controller, publisher, (TeamsProxy)(object)teams);
    }

    private sealed class Publisher : IEventPublisher
    {
        public List<(string Topic, JsonElement Payload)> Events { get; } = [];
        public bool FailDelivery { get; set; }

        public Task PublishAsync(string topic, object payload,
            System.Collections.Generic.IReadOnlyDictionary<string, object> applicationProperties,
            CancellationToken ct = default) => PublishAsync(topic, payload, ct);
        public Task PublishAsync(string topic, object payload, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            Events.Add((topic, JsonSerializer.SerializeToElement(payload)));
            if (FailDelivery) throw new IOException("private-test-transport-detail");
            return Task.CompletedTask;
        }

        public Task<bool> HealthAsync(CancellationToken ct = default) => Task.FromResult(true);
    }

    public class TeamsProxy : DispatchProxy
    {
        public List<TeamsAlert> Alerts { get; } = [];
        public bool Acknowledge { get; set; } = true;

        protected override object? Invoke(MethodInfo? targetMethod, object?[]? args)
        {
            if (targetMethod?.Name != nameof(ITeamsNotificationService.SendAlertAsync)) throw new NotSupportedException();
            Alerts.Add((TeamsAlert)args![0]!);
            return Task.FromResult(Acknowledge);
        }
    }

    private static KrptEnvelope Envelope() => KrptConformanceTests.EnvelopeFor(
        KrptConformanceTests.LoadRegistry().Get(KrptConfigDriftHandler.Id), KrptExecutionMode.Validate) with
    {
        OrganizationId = "worker14-tenant",
        EntityId = "worker14-config",
        CausationId = "0fa8bf57-34a1-4bb4-988d-7ac4c7c54ef4",
        EvidenceReferences = ["worker14-baseline", "worker14-observed"],
    };

    private static KrptConfigDriftEvidence Evidence(KrptEnvelope envelope) => new(
        envelope.CorrelationId, envelope.KrptId, envelope.CausationId,
        new("{\"enabled\":false}", "worker14-baseline", "baseline-source",
            envelope.OrganizationId!, envelope.EntityId!, envelope.CreatedAt.AddMinutes(-2)),
        new("{\"enabled\":true}", "worker14-observed", "observed-source",
            envelope.OrganizationId!, envelope.EntityId!, envelope.CreatedAt.AddMinutes(-1)));

    private sealed class RecordingSink : IKrptConfigDriftAuditSink
    {
        public List<KrptConfigDriftAudit> Events { get; } = [];

        public Task PublishAsync(KrptConfigDriftAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            Events.Add(audit);
            return Task.CompletedTask;
        }
    }
}