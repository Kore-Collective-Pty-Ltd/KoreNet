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
using Microsoft.Extensions.Logging;
using KoreReconcile.Core.Validation;
using MSTeamsNotification.Module.Services;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptReconRuntimeTests
{
    private sealed class Publisher : IEventPublisher
    {
        public bool Fail { get; init; }
        public List<(string Topic, string Payload)> Events { get; } = [];
        public Task PublishAsync(string topic, object payload,
            System.Collections.Generic.IReadOnlyDictionary<string, object> applicationProperties,
            CancellationToken ct = default) => PublishAsync(topic, payload, ct);
        public Task PublishAsync(string topic, object payload, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            Events.Add((topic, JsonSerializer.Serialize(payload)));
            if (Fail) throw new IOException("private transport detail");
            return Task.CompletedTask;
        }
        public Task<bool> HealthAsync(CancellationToken ct = default) => Task.FromResult(!Fail);
    }

    private static (KrptReconController Controller, Publisher Bus, KrptHealthRuntimeTests.TeamsProxy Teams) Runtime(
        string[]? tenants = null, bool authenticated = true, bool busFails = false, string? channel = "ops", bool teamsDeliver = true)
    {
        var publisher = new Publisher { Fail = busFails };
        var teams = DispatchProxy.Create<ITeamsNotificationService, KrptHealthRuntimeTests.TeamsProxy>();
        var proxy = (KrptHealthRuntimeTests.TeamsProxy)(object)teams;
        proxy.Delivered = teamsDeliver;
        var config = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
            { ["Krpt:Validation:TeamsChannelId"] = channel }).Build();
        var audit = new KrptValidationAuditSink(publisher, teams, config, NullLogger<KrptValidationAuditSink>.Instance);
        var controller = new KrptReconController(KrptConformanceTests.LoadRegistry(), audit)
        {
            ControllerContext = new ControllerContext { HttpContext = new DefaultHttpContext
            {
                TraceIdentifier = "server-trace",
                User = new ClaimsPrincipal(new ClaimsIdentity((tenants ?? ["tenant"]).Select(tenant => new Claim("tenant", tenant)),
                    authenticated ? "test-authentication" : null)),
            } },
        };
        return (controller, publisher, proxy);
    }

    private static KrptReconEvidence Evidence(string amount = "10.00")
    {
        var request = KrptReconHandlerTests.Request(amount);
        return new(request.EntityId, request.Currency, request.Tolerance, request.TolerancePolicyReference,
            request.Internal, request.External);
    }

    private sealed class ThrowingHandlerLogger : ILogger<KrptReconMatchHandler>
    {
        public int Calls { get; private set; }
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel level) => true;
        public void Log<TState>(LogLevel level, EventId id, TState state, Exception? error,
            Func<TState, Exception?, string> formatter)
        {
            Calls++;
            throw new IOException("private logger failure");
        }
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task Controller_passes_host_logger_to_both_handlers(bool match)
    {
        var runtime = Runtime();
        var audit = new KrptReconHandlerTests.AuditSink();
        var logger = new ThrowingHandlerLogger();
        var controller = new KrptReconController(KrptConformanceTests.LoadRegistry(), audit, logger)
        {
            ControllerContext = runtime.Controller.ControllerContext,
        };
        var error = await Assert.ThrowsAsync<IOException>(() => match
            ? controller.Match(Evidence(), default) : controller.Mismatch(Evidence("11"), default));
        Assert.True(logger.Calls > 0);
        Assert.Single(audit.Events);
        Assert.DoesNotContain("private", error.ToString());
    }

    [Theory]
    [InlineData(true, "10.00", 200)]
    [InlineData(true, "10.02", 422)]
    [InlineData(false, "10.00", 422)]
    [InlineData(false, "10.02", 200)]
    public async Task Routes_run_real_comparison_and_emit_redacted_audit(bool match, string amount, int status)
    {
        var runtime = Runtime();
        var response = match ? await runtime.Controller.Match(Evidence(amount), default)
            : await runtime.Controller.Mismatch(Evidence(amount), default);
        var body = Assert.IsAssignableFrom<ObjectResult>(response.Result);
        Assert.Equal(status, body.StatusCode);
        var result = Assert.IsType<KrptDispatchResult>(body.Value);
        Assert.Equal(status == 200, result.Executed);
        Assert.Equal("server-trace", result.CorrelationId);
        Assert.DoesNotContain("private", result.Detail!);
        Assert.All(runtime.Bus.Events, entry => Assert.DoesNotContain("private", entry.Payload));
        Assert.Equal(match && status == 200 ? "sentinel-events" : "korenet-infrastructure-errors", runtime.Bus.Events[^1].Topic);
        Assert.Equal(match && status == 200 ? 0 : 1, runtime.Teams.Alerts.Count);
    }

    [Theory]
    [InlineData(false, "tenant")]
    [InlineData(true, "other")]
    [InlineData(true, "")]
    public async Task Missing_authenticated_or_matching_tenant_is_forbidden(bool authenticated, string tenant)
    {
        var runtime = Runtime([tenant], authenticated);
        Assert.IsType<ForbidResult>((await runtime.Controller.Match(Evidence(), default)).Result);
        Assert.Contains("TENANT_BINDING_REJECTED", Assert.Single(runtime.Bus.Events).Payload);
    }

    [Fact]
    public async Task Duplicate_tenant_claims_and_invalid_evidence_are_rejected()
    {
        var duplicate = Runtime(["tenant", "tenant"]);
        Assert.IsType<ForbidResult>((await duplicate.Controller.Match(Evidence(), default)).Result);
        var runtime = Runtime();
        var evidence = Evidence();
        var incomplete = evidence with { Internal = evidence.Internal with { Complete = false } };
        Assert.IsType<UnprocessableEntityObjectResult>((await runtime.Controller.Match(incomplete, default)).Result);
        var missingRecords = evidence with { Internal = evidence.Internal with { Records = null! } };
        Assert.IsType<UnprocessableEntityObjectResult>((await runtime.Controller.Match(missingRecords, default)).Result);
    }

    [Theory]
    [InlineData(true, true)]
    [InlineData(true, false)]
    [InlineData(false, true)]
    [InlineData(false, false)]
    public async Task Either_snapshot_tenant_mismatch_is_forbidden(bool match, bool internalSide)
    {
        var runtime = Runtime();
        var evidence = Evidence("11");
        evidence = internalSide
            ? evidence with { Internal = evidence.Internal with { OrganizationId = "other" } }
            : evidence with { External = evidence.External with { OrganizationId = "other" } };
        var response = match ? await runtime.Controller.Match(evidence, default)
            : await runtime.Controller.Mismatch(evidence, default);
        Assert.IsType<ForbidResult>(response.Result);
        Assert.Contains("TENANT_BINDING_REJECTED", Assert.Single(runtime.Bus.Events).Payload);
    }

    [Fact]
    public async Task Duplicate_tenants_across_two_authenticated_identities_are_forbidden()
    {
        foreach (var match in new[] { true, false })
        {
            var runtime = Runtime();
            runtime.Controller.HttpContext.User.AddIdentity(new ClaimsIdentity(
                [new Claim("tenant", "tenant")], "second-test-authentication"));

            var response = match ? await runtime.Controller.Match(Evidence(), default)
                : await runtime.Controller.Mismatch(Evidence("10.02"), default);

            Assert.IsType<ForbidResult>(response.Result);
            var audit = Assert.Single(runtime.Bus.Events);
            Assert.Equal("korenet-infrastructure-errors", audit.Topic);
            Assert.Contains("TENANT_BINDING_REJECTED", audit.Payload);
            Assert.Single(runtime.Teams.Alerts);
        }
    }

    [Theory]
    [InlineData(true, "ops", true)]
    [InlineData(false, null, true)]
    [InlineData(false, "ops", false)]
    public async Task Audit_configuration_or_delivery_failure_prevents_success(bool busFails, string? channel, bool teamsDeliver)
    {
        var runtime = Runtime(busFails: busFails, channel: channel, teamsDeliver: teamsDeliver);
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => runtime.Controller.Mismatch(Evidence("11"), default));
        Assert.DoesNotContain("private", error.ToString());
    }

    [Fact]
    public void Endpoints_have_fixed_protection_and_request_size_limits()
    {
        Assert.Equal("ZeroTrust", typeof(KrptReconController).GetCustomAttribute<AuthorizeAttribute>()!.Policy);
        Assert.Null(typeof(KrptReconController).GetCustomAttribute<AllowAnonymousAttribute>());
        foreach (var name in new[] { "Match", "Mismatch" })
        {
            var method = typeof(KrptReconController).GetMethod(name)!;
            Assert.NotNull(method.GetCustomAttribute<HttpPostAttribute>());
            var limit = Assert.Single(method.CustomAttributes.Where(attribute => attribute.AttributeType == typeof(RequestSizeLimitAttribute)));
            Assert.Equal(2097152L, Assert.IsType<long>(Assert.Single(limit.ConstructorArguments).Value));
            Assert.Null(method.GetCustomAttribute<AllowAnonymousAttribute>());
        }
    }
}