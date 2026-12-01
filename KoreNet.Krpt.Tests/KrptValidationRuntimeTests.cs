using System.Reflection;
using System.Security.Claims;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using KoreNet.API.Controllers;
using KoreNet.API.Messaging;
using KoreNet.Common.Krpt;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;
using MSTeamsNotification.Module.Services;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptValidationRuntimeTests
{
    private sealed class ThrowingAuditLogger : ILogger<KrptValidationAuditSink>
    {
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel logLevel) => true;
        public void Log<TState>(LogLevel logLevel, EventId eventId, TState state,
            Exception? exception, Func<TState, Exception?, string> formatter) =>
            throw new IOException("private-logger-secret");
    }

    [Theory]
    [InlineData(false, true)]
    [InlineData(true, true)]
    [InlineData(false, false)]
    public async Task Logger_failure_cannot_suppress_bus_or_Teams_attempts(bool failBus, bool deliverTeams)
    {
        var publisher = new Publisher { Fail = failBus };
        var teams = DispatchProxy.Create<ITeamsNotificationService, KrptHealthRuntimeTests.TeamsProxy>();
        var proxy = (KrptHealthRuntimeTests.TeamsProxy)(object)teams;
        proxy.Delivered = deliverTeams;
        var config = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Krpt:Validation:TeamsChannelId"] = "ops",
        }).Build();
        var sink = new KrptValidationAuditSink(publisher, teams, config, new ThrowingAuditLogger());
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => sink.PublishAsync(
            "krpt.retention.started", "correlation-fixture", "cause-fixture", KrptRetentionHandler.Id, "VALIDATING_SUPPLIED_EVIDENCE", default));
        Assert.Null(error.InnerException);
        Assert.DoesNotContain("private", error.ToString());
        Assert.Equal(2, publisher.Events.Count);
        Assert.All(publisher.Events, entry =>
        {
            Assert.Equal("korenet-infrastructure-errors", entry.Topic);
            Assert.DoesNotContain("private", entry.Payload);
        });
        Assert.Contains("LOGGING_FAILED", publisher.Events[0].Payload);
        var alert = Assert.Single(proxy.Alerts);
        Assert.Equal(failBus ? "AUDIT_PUBLICATION_FAILED" : "LOGGING_FAILED", alert.Description);
        using var delivery = JsonDocument.Parse(publisher.Events[^1].Payload);
        Assert.True(delivery.RootElement.GetProperty("loggingFailed").GetBoolean());
        Assert.Equal(failBus, delivery.RootElement.GetProperty("busFailed").GetBoolean());
        Assert.Equal(!deliverTeams, delivery.RootElement.GetProperty("teamsFailed").GetBoolean());
    }

    private sealed class Publisher : IEventPublisher
    {
        public bool Fail { get; set; }
        public Func<CancellationToken, Task>? OnPublish { get; set; }
        public List<(string Topic, string Payload)> Events { get; } = [];
        public Task PublishAsync(string topic, object payload,
            System.Collections.Generic.IReadOnlyDictionary<string, object> applicationProperties,
            CancellationToken ct = default) => PublishAsync(topic, payload, ct);
        public Task PublishAsync(string topic, object payload, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            Events.Add((topic, JsonSerializer.Serialize(payload)));
            if (Fail) throw new IOException("private transport details");
            return OnPublish?.Invoke(ct) ?? Task.CompletedTask;
        }
        public Task<bool> HealthAsync(CancellationToken ct = default) => Task.FromResult(!Fail);
    }

    public class PendingTeamsProxy : DispatchProxy
    {
        public TaskCompletionSource<bool> Pending { get; } = new(TaskCreationOptions.RunContinuationsAsynchronously);
        public Action? OnSend { get; set; }
        protected override object? Invoke(MethodInfo? targetMethod, object?[]? args)
        {
            if (targetMethod?.Name != nameof(ITeamsNotificationService.SendAlertAsync))
                throw new NotSupportedException();
            OnSend?.Invoke();
            return Pending.Task;
        }
    }

    [Theory]
    [InlineData("bus")]
    [InlineData("teams")]
    [InlineData("missing-channel")]
    [InlineData("completed-bus")]
    public async Task Shared_sink_cancellation_bounds_uncooperative_transport_waits(string phase)
    {
        using var caller = new CancellationTokenSource();
        var pendingBus = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var publisher = new Publisher { OnPublish = _ =>
        {
            if (phase == "teams") return Task.CompletedTask;
            caller.Cancel();
            return phase == "completed-bus" ? Task.CompletedTask : pendingBus.Task;
        } };
        var teams = DispatchProxy.Create<ITeamsNotificationService, PendingTeamsProxy>();
        var proxy = (PendingTeamsProxy)(object)teams;
        proxy.OnSend = caller.Cancel;
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Krpt:Validation:TeamsChannelId"] = phase == "missing-channel" ? null : "ops",
        }).Build();
        var sink = new KrptValidationAuditSink(publisher, teams, configuration, NullLogger<KrptValidationAuditSink>.Instance);
        try
        {
            var error = await Assert.ThrowsAnyAsync<OperationCanceledException>(() => sink.PublishAsync(
                "krpt.validation.failed", "correlation-a", "cause-a", KrptDuplicateEventHandler.Id, "DUPLICATE_SUPPORTED", caller.Token)
                .WaitAsync(KrptTestTimeouts.HarnessGuard));
            Assert.Equal(caller.Token, error.CancellationToken);
            Assert.Single(publisher.Events);
        }
        finally
        {
            pendingBus.TrySetResult();
            proxy.Pending.TrySetResult(true);
        }
    }

    private static (KrptValidationController Controller, Publisher Publisher, KrptHealthRuntimeTests.TeamsProxy Teams) Runtime(
        string[]? tenants = null, bool failPublisher = false, bool deliverTeams = true, string? channel = "ops",
        ILoggerFactory? loggerFactory = null)
    {
        var publisher = new Publisher { Fail = failPublisher };
        var teams = DispatchProxy.Create<ITeamsNotificationService, KrptHealthRuntimeTests.TeamsProxy>();
        var proxy = (KrptHealthRuntimeTests.TeamsProxy)(object)teams;
        proxy.Delivered = deliverTeams;
        var config = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Krpt:Validation:TeamsChannelId"] = channel,
        }).Build();
        var audit = new KrptValidationAuditSink(publisher, teams, config,
            loggerFactory?.CreateLogger<KrptValidationAuditSink>() ?? NullLogger<KrptValidationAuditSink>.Instance);
        var controller = new KrptValidationController(KrptConformanceTests.LoadRegistry(), audit, loggerFactory ?? NullLoggerFactory.Instance)
        {
            ControllerContext = new ControllerContext
            {
                HttpContext = new DefaultHttpContext
                {
                    User = new ClaimsPrincipal(new ClaimsIdentity((tenants ?? ["tenant-a"]).Select(value => new Claim("tenant", value)), "fixture")),
                },
            },
        };
        return (controller, publisher, proxy);
    }

    private static KrptDispatchResult Result(ActionResult<KrptDispatchResult> response, int expectedCode)
    {
        var result = Assert.IsAssignableFrom<ObjectResult>(response.Result);
        Assert.Equal(expectedCode, result.StatusCode);
        return Assert.IsType<KrptDispatchResult>(result.Value);
    }

    private static KrptDuplicateEventEvidence DuplicateEvidence(bool duplicate = true) => new(
        "tenant-a", "entity-a", "source-a", "private-evidence", DateTimeOffset.UtcNow.AddMinutes(-1),
        [new("tenant-a", "source-a", "private-event", new string('a', 64)),
         new("tenant-a", "source-a", duplicate ? "private-event" : "private-other", new string('a', 64))]);

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task Duplicate_event_route_computes_assertion_and_alerts_with_server_trace(bool duplicate)
    {
        var runtime = Runtime();
        runtime.Controller.Request.Headers["X-Correlation-ID"] = "caller-id";
        var result = Result(await runtime.Controller.DuplicateEvent(DuplicateEvidence(duplicate), default), duplicate ? 200 : 422);
        Assert.Equal(KrptDuplicateEventHandler.Id, result.TriggerId);
        Assert.Equal(duplicate, result.Executed);
        Assert.True(Guid.TryParse(result.CorrelationId, out _));
        Assert.DoesNotContain("private", result.Detail!);
        Assert.All(runtime.Publisher.Events, entry => Assert.DoesNotContain("private", entry.Payload));
        Assert.Equal("korenet-infrastructure-errors", runtime.Publisher.Events[^1].Topic);
        Assert.Equal(duplicate ? "DUPLICATE_SUPPORTED" : "ASSERTION_NOT_SUPPORTED", Assert.Single(runtime.Teams.Alerts).Description);
    }

    [Theory]
    [InlineData("tenant")]
    [InlineData("observation-tenant")]
    [InlineData("source")]
    public async Task Duplicate_event_route_refuses_unbound_context(string mutation)
    {
        var runtime = Runtime();
        var evidence = DuplicateEvidence();
        evidence = mutation switch
        {
            "tenant" => evidence with { TenantId = "other" },
            "observation-tenant" => evidence with { Observations = [evidence.Observations[0] with { TenantId = "other" }] },
            _ => evidence with { Observations = [evidence.Observations[0] with { SourceId = "other" }] },
        };
        var response = await runtime.Controller.DuplicateEvent(evidence, default);
        if (mutation == "tenant") Assert.IsType<ForbidResult>(response.Result);
        else Assert.False(Result(response, 422).Executed);
        Assert.Single(runtime.Teams.Alerts);
    }

    [Theory]
    [InlineData(true, true, "ops")]
    [InlineData(false, false, "ops")]
    [InlineData(false, true, null)]
    public async Task Duplicate_event_route_refuses_delivery_failure(bool failBus, bool deliverTeams, string? channel)
    {
        var runtime = Runtime(failPublisher: failBus, deliverTeams: deliverTeams, channel: channel);
        await Assert.ThrowsAsync<InvalidOperationException>(() => runtime.Controller.DuplicateEvent(DuplicateEvidence(), default));
    }

    private static KrptRetentionEvidence RetentionEvidence(bool? hold = false)
    {
        var evaluated = DateTimeOffset.UtcNow.AddMinutes(-1);
        return new(new("tenant-a", "entity-a", "private-policy", evaluated.AddDays(-2), evaluated,
            86400, hold, false), "private-evidence", "private-source");
    }

    private static KrptRecoveryEvidence RecoveryEvidence(bool divergent = false)
    {
        var captured = DateTimeOffset.UtcNow.AddMinutes(-1);
        return new("caller-krpt", "source-a", captured.AddMinutes(-1), captured,
            new("caller-correlation", "caller-cause", captured, "tenant-a", "entity-a",
                new(new("source-a", "tenant-a", "entity-a", "before-ref"), true,
                    [new("private/file.dat", 42, new string('a', 64))]),
                new(new("source-a", "tenant-a", "entity-a", "after-ref"), true,
                    [new("private/file.dat", divergent ? 43 : 42, new string('a', 64))])));
    }

    [Theory]
    [InlineData(false, 200, true)]
    [InlineData(true, 200, false)]
    [InlineData(null, 422, false)]
    public async Task Retention_route_assesses_supplied_hold_without_authorizing_deletion(bool? hold, int code, bool eligible)
    {
        var runtime = Runtime();
        var result = Result(await runtime.Controller.Retention(RetentionEvidence(hold), default), code);
        Assert.Equal(KrptRetentionHandler.Id, result.TriggerId);
        Assert.Equal(code == 200, result.Executed);
        using var details = JsonDocument.Parse(result.Detail!);
        Assert.Equal(eligible, details.RootElement.GetProperty("eligibleUnderSuppliedInputs").GetBoolean());
        Assert.False(details.RootElement.GetProperty("deletionAuthorized").GetBoolean());
        Assert.False(details.RootElement.GetProperty("deletionPerformed").GetBoolean());
        Assert.DoesNotContain("private", result.Detail!);
        Assert.All(runtime.Publisher.Events, entry => Assert.DoesNotContain("private", entry.Payload));
        if (code == 422) Assert.Single(runtime.Teams.Alerts);
    }

    [Theory]
    [InlineData(false, false)]
    [InlineData(false, true)]
    [InlineData(true, false)]
    [InlineData(true, true)]
    public async Task Recovery_routes_compare_manifests_with_server_context_and_alert_on_divergence(bool reconcile, bool divergent)
    {
        var runtime = Runtime();
        var evidence = RecoveryEvidence(divergent);
        var response = reconcile
            ? await runtime.Controller.RecoveryReconcile(evidence, default)
            : await runtime.Controller.RecoveryVerify(evidence, default);
        var result = Result(response, divergent && !reconcile ? 422 : 200);
        Assert.Equal(reconcile ? KrptRecoveryReconcileHandler.Id : KrptRecoveryVerifyHandler.Id, result.TriggerId);
        Assert.NotEqual(evidence.Comparison.CorrelationId, result.CorrelationId);
        Assert.True(Guid.TryParse(result.CorrelationId, out _));
        using var details = JsonDocument.Parse(result.Detail!);
        Assert.Equal(!divergent, details.RootElement.GetProperty("suppliedManifestsEqual").GetBoolean());
        Assert.Equal(divergent ? 1 : 0, details.RootElement.GetProperty("changedCount").GetInt32());
        Assert.False(details.RootElement.GetProperty("restorationVerified").GetBoolean());
        Assert.False(details.RootElement.GetProperty("sourceAuthenticityVerified").GetBoolean());
        Assert.All(runtime.Publisher.Events, entry =>
        {
            Assert.DoesNotContain("private", entry.Payload);
            Assert.DoesNotContain("caller-", entry.Payload);
        });
        if (divergent)
        {
            Assert.Equal("korenet-infrastructure-errors", runtime.Publisher.Events[^1].Topic);
            Assert.Single(runtime.Teams.Alerts);
        }
        else Assert.Empty(runtime.Teams.Alerts);
    }

    [Theory]
    [InlineData(false, true, "tenant")]
    [InlineData(false, false, "tenant")]
    [InlineData(true, true, "tenant")]
    [InlineData(true, false, "tenant")]
    [InlineData(false, true, "source")]
    [InlineData(false, false, "source")]
    [InlineData(true, true, "source")]
    [InlineData(true, false, "source")]
    [InlineData(false, true, "complete")]
    [InlineData(true, false, "complete")]
    public async Task Recovery_routes_refuse_unbound_or_incomplete_manifests(bool reconcile, bool before, string mutation)
    {
        var runtime = Runtime();
        var evidence = RecoveryEvidence();
        var manifest = before ? evidence.Comparison.Before : evidence.Comparison.After;
        manifest = mutation switch
        {
            "tenant" => manifest with { Source = manifest.Source with { TenantId = "other" } },
            "source" => manifest with { Source = manifest.Source with { SourceSystem = "other" } },
            _ => manifest with { Complete = false },
        };
        evidence = evidence with { Comparison = before
            ? evidence.Comparison with { Before = manifest }
            : evidence.Comparison with { After = manifest } };
        var response = reconcile
            ? await runtime.Controller.RecoveryReconcile(evidence, default)
            : await runtime.Controller.RecoveryVerify(evidence, default);
        if (mutation == "tenant") Assert.IsType<ForbidResult>(response.Result);
        else Assert.False(Result(response, 422).Executed);
        Assert.Equal("korenet-infrastructure-errors", runtime.Publisher.Events[^1].Topic);
        Assert.Single(runtime.Teams.Alerts);
    }

    [Theory]
    [InlineData(true, true, "ops")]
    [InlineData(false, false, "ops")]
    [InlineData(false, true, null)]
    public async Task Retention_and_recovery_routes_fail_closed_on_delivery_failure(bool failBus, bool deliverTeams, string? channel)
    {
        var retention = Runtime(failPublisher: failBus, deliverTeams: deliverTeams, channel: channel);
        await Assert.ThrowsAsync<InvalidOperationException>(() => retention.Controller.Retention(RetentionEvidence(null), default));
        var verify = Runtime(failPublisher: failBus, deliverTeams: deliverTeams, channel: channel);
        await Assert.ThrowsAsync<InvalidOperationException>(() => verify.Controller.RecoveryVerify(RecoveryEvidence(true), default));
        var reconcile = Runtime(failPublisher: failBus, deliverTeams: deliverTeams, channel: channel);
        await Assert.ThrowsAsync<InvalidOperationException>(() => reconcile.Controller.RecoveryReconcile(RecoveryEvidence(true), default));
    }

    [Fact]
    public async Task Retention_route_rejects_cross_tenant_evidence()
    {
        var runtime = Runtime(["other"]);
        Assert.IsType<ForbidResult>((await runtime.Controller.Retention(RetentionEvidence(), default)).Result);
        Assert.Contains("TENANT_BINDING_REJECTED", Assert.Single(runtime.Publisher.Events).Payload);
        Assert.Single(runtime.Teams.Alerts);
    }

    private static string CatalogJson() => """
        {"schemaVersion":"1.0.0","domains":[{"id":"SYSTEM","defaults":{"kind":"EVENT","risk":"LOW","authorization":"SERVICE","mode":"OBSERVE"},"triggers":[{"id":"KRPT.SYSTEM.HEALTHCHECK"}]}]}
        """;

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task Catalog_endpoint_runs_real_registry_parser(bool valid)
    {
        var runtime = Runtime();
        var result = Result(await runtime.Controller.Catalog(new(valid ? CatalogJson() : "{invalid"), default), valid ? 200 : 422);
        Assert.Equal(KrptSchemaValidationHandler.Id, result.TriggerId);
        Assert.Equal(valid, result.Executed);
        Assert.True(Guid.TryParse(result.CorrelationId, out _));
        Assert.Equal(result.CorrelationId, runtime.Controller.Response.Headers["X-Correlation-ID"]);
        Assert.Equal(valid ? "sentinel-events" : "korenet-infrastructure-errors", runtime.Publisher.Events[^1].Topic);
    }

    [Fact]
    public async Task Config_endpoint_binds_server_context_and_redacts_supplied_data()
    {
        var runtime = Runtime();
        var now = DateTimeOffset.UtcNow.AddMinutes(-1);
        var input = new KrptConfigDriftEvidence("caller-correlation", "caller-krpt", "caller-cause",
            new("{\"secret-name\":\"secret-before\"}", "baseline", "source", "tenant-a", "entity-a", now.AddMinutes(-1)),
            new("{\"secret-name\":\"secret-after\"}", "observed", "source", "tenant-a", "entity-a", now));
        var result = Result(await runtime.Controller.ConfigDrift(input, default), 200);
        Assert.Equal(KrptConfigDriftHandler.Id, result.TriggerId);
        Assert.NotEqual(input.CorrelationId, result.CorrelationId);
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.True(detail.RootElement.GetProperty("divergent").GetBoolean());
        Assert.Equal(1, detail.RootElement.GetProperty("changed").GetInt32());
        Assert.DoesNotContain("secret", result.Detail!);
        Assert.All(runtime.Publisher.Events, item => Assert.DoesNotContain("secret", item.Payload));
        Assert.Single(runtime.Teams.Alerts);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task Crypto_endpoint_performs_real_signature_verification(bool valid)
    {
        var runtime = Runtime();
        using var key = RSA.Create(2048);
        var bytes = Encoding.UTF8.GetBytes("synthetic offline signature fixture");
        var signature = key.SignData(bytes, HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);
        if (!valid) signature[0] ^= 1;
        var input = new KrptCryptoVerificationEvidence("caller-id", "caller-message", "caller-correlation", null,
            "tenant-a", "entity-a", "record-a", "RS256", Convert.ToBase64String(bytes),
            Convert.ToBase64String(key.ExportSubjectPublicKeyInfo()), Convert.ToBase64String(signature));
        var result = Result(await runtime.Controller.RsaSignature(input, default), valid ? 200 : 422);
        Assert.Equal(KrptCryptoVerifyHandler.Id, result.TriggerId);
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.Equal(valid, detail.RootElement.GetProperty("signatureValid").GetBoolean());
        Assert.False(detail.RootElement.GetProperty("keyTrusted").GetBoolean());
        Assert.All(runtime.Publisher.Events, item => Assert.DoesNotContain(input.PayloadBase64, item.Payload));
    }

    [Theory]
    [InlineData(1, false)]
    [InlineData(2, true)]
    public async Task Slo_endpoint_uses_exact_budget_threshold_without_raw_evidence(int badEvents, bool breached)
    {
        var runtime = Runtime();
        var end = DateTimeOffset.UtcNow.AddHours(-1);
        var input = new KrptSloBreachEvidence(
            new("policy-private-reference", "private-source", "tenant-a", "entity-a", "private-slo", "availability", 0.99m, end.AddHours(-1), end),
            new("observation-private-reference", "private-source", "tenant-a", "entity-a", "private-slo", "availability", 100, badEvents,
                end.AddHours(-1), end, end.AddMinutes(1), true));
        var result = Result(await runtime.Controller.SloBreach(input, default), breached ? 200 : 422);
        Assert.Equal(KrptSloBreachHandler.Id, result.TriggerId);
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.Equal(breached, detail.RootElement.GetProperty("breached").GetBoolean());
        Assert.DoesNotContain("private", result.Detail!);
        Assert.All(runtime.Publisher.Events, item => Assert.DoesNotContain("private", item.Payload));
        Assert.Single(runtime.Teams.Alerts);
    }

    [Theory]
    [InlineData("")]
    [InlineData("tenant-a,tenant-a")]
    [InlineData("tenant-a,tenant-b")]
    public async Task Invalid_tenant_claims_never_reach_validation(string claims)
    {
        var runtime = Runtime(claims.Split(','));
        Assert.IsType<ForbidResult>((await runtime.Controller.Catalog(new(CatalogJson()), default)).Result);
        Assert.Single(runtime.Publisher.Events);
        Assert.Contains("TENANT_BINDING_REJECTED", runtime.Publisher.Events[0].Payload);
    }

    [Theory]
    [InlineData("tenant-a")]
    [InlineData("tenant-b")]
    public async Task Duplicate_tenants_across_authenticated_identities_are_rejected_before_parsing(string secondTenant)
    {
        var runtime = Runtime();
        runtime.Controller.HttpContext.User.AddIdentity(new ClaimsIdentity([new Claim("tenant", secondTenant)], "second-fixture"));

        Assert.IsType<ForbidResult>((await runtime.Controller.Catalog(new("{invalid"), default)).Result);

        var publication = Assert.Single(runtime.Publisher.Events);
        Assert.Equal("korenet-infrastructure-errors", publication.Topic);
        using var payload = JsonDocument.Parse(publication.Payload);
        Assert.Equal("krpt.validation.refused", payload.RootElement.GetProperty("eventType").GetString());
        Assert.Equal("TENANT_BINDING_REJECTED", payload.RootElement.GetProperty("status").GetString());
        var correlationId = runtime.Controller.Response.Headers["X-Correlation-ID"].ToString();
        Assert.True(Guid.TryParse(correlationId, out _));
        Assert.Equal(correlationId, payload.RootElement.GetProperty("correlationId").GetString());
        Assert.Equal(correlationId, Assert.Single(runtime.Teams.Alerts).AdditionalInfo!["correlationId"]);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task Unauthenticated_tenant_cannot_supply_binding_even_with_authenticated_tenantless_identity(bool authenticatedIdentity)
    {
        var runtime = Runtime();
        var principal = new ClaimsPrincipal(new ClaimsIdentity([new Claim("tenant", "tenant-a")]));
        if (authenticatedIdentity) principal.AddIdentity(new ClaimsIdentity([], "fixture"));
        runtime.Controller.HttpContext.User = principal;

        Assert.IsType<ForbidResult>((await runtime.Controller.Catalog(new(CatalogJson()), default)).Result);

        var publication = Assert.Single(runtime.Publisher.Events);
        Assert.Equal("korenet-infrastructure-errors", publication.Topic);
        Assert.Contains("TENANT_BINDING_REJECTED", publication.Payload);
        Assert.Equal("TENANT_BINDING_REJECTED", Assert.Single(runtime.Teams.Alerts).Description);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task Unauthenticated_conflicting_claims_do_not_override_authenticated_tenant_regardless_of_order(bool unauthenticatedFirst)
    {
        var runtime = Runtime();
        var authenticated = new ClaimsIdentity([new Claim("tenant", "tenant-a")], "fixture");
        var unauthenticated = new ClaimsIdentity([new Claim("tenant", "tenant-b"), new Claim("tenant", "tenant-a")]);
        runtime.Controller.HttpContext.User = new ClaimsPrincipal(unauthenticatedFirst
            ? new[] { unauthenticated, authenticated }
            : new[] { authenticated, unauthenticated });

        var result = Result(await runtime.Controller.ErrorRate(Errors(2), default), 200);

        Assert.True(result.Executed);
        Assert.All(runtime.Publisher.Events, publication => Assert.DoesNotContain("TENANT_BINDING_REJECTED", publication.Payload));
        Assert.Equal(result.CorrelationId, Assert.Single(runtime.Teams.Alerts).AdditionalInfo!["correlationId"]);
    }

    [Fact]
    public async Task Cross_tenant_evidence_is_forbidden()
    {
        var runtime = Runtime(["tenant-b"]);
        var input = new KrptCryptoVerificationEvidence("", "", "", null, "tenant-a", "entity", "record", "RS256", "", "", "");
        Assert.IsType<ForbidResult>((await runtime.Controller.RsaSignature(input, default)).Result);
        Assert.Single(runtime.Teams.Alerts);
    }

    [Theory]
    [InlineData(true, true, "ops")]
    [InlineData(false, false, "ops")]
    [InlineData(false, true, null)]
    public async Task Delivery_or_configuration_failure_prevents_success(bool failBus, bool deliverTeams, string? channel)
    {
        var runtime = Runtime(failPublisher: failBus, deliverTeams: deliverTeams, channel: channel);
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => runtime.Controller.Catalog(new("invalid"), default));
        Assert.DoesNotContain("private", error.ToString());
        Assert.Contains(runtime.Publisher.Events, item => item.Topic == "korenet-infrastructure-errors");
    }

    [Fact]
    public void Only_fixed_validation_routes_are_exposed_under_existing_policy()
    {
        var type = typeof(KrptValidationController);
        Assert.Equal("ZeroTrust", type.GetCustomAttribute<AuthorizeAttribute>()!.Policy);
        Assert.Null(type.GetCustomAttribute<AllowAnonymousAttribute>());
        var routes = type.GetMethods().Select(method => method.GetCustomAttribute<HttpPostAttribute>()?.Template)
            .Where(route => route is not null).OrderBy(route => route).ToArray();
        Assert.Equal(new[] { "catalog", "config-drift", "duplicate-event", "error-rate", "latency-breach", "metric", "recovery-reconcile", "recovery-verify", "retention", "rsa-signature", "slo-breach" }, routes);
        Assert.NotNull(type.GetCustomAttribute<RequestSizeLimitAttribute>());
    }

    private sealed class MetricLogCapture : ILoggerProvider
    {
        public List<string> Messages { get; } = [];
        public ILogger CreateLogger(string categoryName) => new CaptureLogger(Messages);
        public void Dispose() { }

        private sealed class CaptureLogger(List<string> messages) : ILogger
        {
            public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
            public bool IsEnabled(LogLevel logLevel) => true;
            public void Log<TState>(LogLevel logLevel, EventId eventId, TState state,
                Exception? exception, Func<TState, Exception?, string> formatter) =>
                messages.Add(formatter(state, exception) + exception?.ToString());
        }
    }

    private static KrptMetricEvidence MetricEvidence(int count = 2)
    {
        var start = DateTimeOffset.UtcNow.AddHours(-1);
        return new("tenant-a", "entity-a", "private-source", "private-evidence", "private.queue.depth", "private-items",
            Enumerable.Range(0, count).Select(index => new KrptMetricSample(start.AddMilliseconds(index), index - 1L)).ToArray());
    }

    private static IEnumerable<JsonElement> MetricSampleBatches(JsonElement element)
    {
        if (element.ValueKind == JsonValueKind.Object)
        {
            foreach (var property in element.EnumerateObject())
            {
                if (string.Equals(property.Name, "samples", StringComparison.OrdinalIgnoreCase) &&
                    property.Value.ValueKind == JsonValueKind.Array)
                    yield return property.Value.Clone();
                else
                    foreach (var batch in MetricSampleBatches(property.Value)) yield return batch;
            }
        }
        else if (element.ValueKind == JsonValueKind.Array)
            foreach (var item in element.EnumerateArray())
                foreach (var batch in MetricSampleBatches(item)) yield return batch;
    }

    private static JsonElement[] MetricSampleBatches(Publisher publisher) => publisher.Events.SelectMany(publication =>
    {
        using var payload = JsonDocument.Parse(publication.Payload);
        return MetricSampleBatches(payload.RootElement).ToArray();
    }).ToArray();

    private static KrptMetricSample[] PublishedMetricSamples(Publisher publisher) => MetricSampleBatches(publisher)
        .SelectMany(batch => batch.Deserialize<KrptMetricSample[]>(new JsonSerializerOptions
        {
            PropertyNameCaseInsensitive = true,
        })!).ToArray();

    [Fact]
    public async Task R01_Metric_happy_path_publishes_actual_samples_to_bus()
    {
        var runtime = Runtime();
        var evidence = MetricEvidence();
        var result = Result(await runtime.Controller.Metric(evidence, default), 200);

        Assert.True(result.Executed);
        Assert.Equal(KrptMetricHandler.Id, result.TriggerId);
        Assert.Equal(evidence.Samples.ToArray(), PublishedMetricSamples(runtime.Publisher));
        Assert.All(runtime.Publisher.Events, publication => Assert.Equal("sentinel-events", publication.Topic));
        Assert.Empty(runtime.Teams.Alerts);
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.Equal(2, detail.RootElement.GetProperty("count").GetInt32());
        Assert.Equal("-1", detail.RootElement.GetProperty("total").GetString());
        Assert.False(detail.RootElement.GetProperty("sourceAuthenticityVerified").GetBoolean());
    }

    [Theory]
    [InlineData("")]
    [InlineData("tenant-b")]
    [InlineData("tenant-a,tenant-a")]
    [InlineData("tenant-a,tenant-b")]
    public async Task R02_Metric_rejects_unbound_tenant_before_sample_publication(string tenants)
    {
        var runtime = Runtime(tenants.Split(','));
        Assert.IsType<ForbidResult>((await runtime.Controller.Metric(MetricEvidence(), default)).Result);

        Assert.Empty(MetricSampleBatches(runtime.Publisher));
        Assert.Contains("TENANT_BINDING_REJECTED", Assert.Single(runtime.Publisher.Events).Payload);
        Assert.Equal("TENANT_BINDING_REJECTED", Assert.Single(runtime.Teams.Alerts).Description);
    }

    [Fact]
    public async Task R03_Metric_uses_server_trace_for_response_and_bus()
    {
        var runtime = Runtime();
        const string caller = "12345678-1234-4567-89ab-123456789abc";
        runtime.Controller.Request.Headers["X-Correlation-ID"] = caller;
        runtime.Controller.Request.Headers["X-Causation-ID"] = caller;
        var result = Result(await runtime.Controller.Metric(MetricEvidence(), default), 200);

        Assert.True(Guid.TryParse(result.CorrelationId, out var correlation));
        Assert.NotEqual(Guid.Empty, correlation);
        Assert.NotEqual(caller, result.CorrelationId);
        Assert.Equal(result.CorrelationId, runtime.Controller.Response.Headers["X-Correlation-ID"].ToString());
        var causes = new List<string>();
        Assert.All(runtime.Publisher.Events, publication =>
        {
            using var payload = JsonDocument.Parse(publication.Payload);
            Assert.Equal(result.CorrelationId, payload.RootElement.GetProperty("correlationId").GetString());
            var cause = payload.RootElement.GetProperty("causationId").GetString();
            Assert.True(Guid.TryParse(cause, out var causation));
            Assert.NotEqual(Guid.Empty, causation);
            Assert.NotEqual(caller, cause);
            Assert.NotEqual(result.CorrelationId, cause);
            causes.Add(cause!);
        });
        Assert.Single(causes.Distinct());
    }

    [Theory]
    [InlineData("")]
    [InlineData(" ")]
    [InlineData("invalid/source")]
    public async Task R04_Metric_rejects_invalid_source(string source)
    {
        var runtime = Runtime();
        var result = Result(await runtime.Controller.Metric(MetricEvidence() with { SourceSystem = source }, default), 422);

        Assert.False(result.Executed);
        Assert.Empty(MetricSampleBatches(runtime.Publisher));
        Assert.Contains("INVALID_EVIDENCE", runtime.Publisher.Events[^1].Payload);
        Assert.Equal("INVALID_EVIDENCE", Assert.Single(runtime.Teams.Alerts).Description);
    }

    [Fact]
    public async Task R05_Metric_rejects_future_sample_timestamp()
    {
        var runtime = Runtime();
        var evidence = MetricEvidence() with { Samples = [new(DateTimeOffset.UtcNow.AddDays(1), 1)] };
        Assert.False(Result(await runtime.Controller.Metric(evidence, default), 422).Executed);
        Assert.Empty(MetricSampleBatches(runtime.Publisher));
        Assert.Equal("INVALID_EVIDENCE", Assert.Single(runtime.Teams.Alerts).Description);
    }

    [Theory]
    [InlineData("duplicate")]
    [InlineData("descending")]
    [InlineData("empty")]
    [InlineData("default-time")]
    [InlineData("non-utc")]
    [InlineData("null-sample")]
    public async Task R06_Metric_rejects_malformed_samples_and_order(string mutation)
    {
        var runtime = Runtime();
        var evidence = MetricEvidence();
        evidence = evidence with { Samples = mutation switch
        {
            "duplicate" => [evidence.Samples[0], evidence.Samples[0]],
            "descending" => evidence.Samples.Reverse().ToArray(),
            "empty" => [],
            "default-time" => [new(default, 1)],
            "non-utc" => [evidence.Samples[0] with { TimestampUtc = evidence.Samples[0].TimestampUtc.ToOffset(TimeSpan.FromHours(1)) }],
            _ => [null!],
        } };
        Assert.False(Result(await runtime.Controller.Metric(evidence, default), 422).Executed);
        Assert.Empty(MetricSampleBatches(runtime.Publisher));
        Assert.Equal("INVALID_EVIDENCE", Assert.Single(runtime.Teams.Alerts).Description);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task R07_Metric_publisher_failure_prevents_success_and_attempts_Teams(bool failSamples)
    {
        var runtime = Runtime(failPublisher: !failSamples);
        if (failSamples)
            runtime.Publisher.OnPublish = _ =>
            {
                using var payload = JsonDocument.Parse(runtime.Publisher.Events[^1].Payload);
                return MetricSampleBatches(payload.RootElement).Any()
                    ? Task.FromException(new IOException("private transport details")) : Task.CompletedTask;
            };
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => runtime.Controller.Metric(MetricEvidence(), default));

        Assert.Null(error.InnerException);
        Assert.DoesNotContain("private transport details", error.ToString());
        if (!failSamples) Assert.Empty(MetricSampleBatches(runtime.Publisher));
        else Assert.Single(MetricSampleBatches(runtime.Publisher));
        Assert.DoesNotContain(runtime.Publisher.Events, publication => publication.Payload.Contains("SUPPLIED_METRIC_RECORDED", StringComparison.Ordinal));
        Assert.Contains(runtime.Publisher.Events, publication => publication.Topic == "korenet-infrastructure-errors");
        Assert.NotEmpty(runtime.Teams.Alerts);
        Assert.All(runtime.Teams.Alerts, alert => Assert.Equal(
            failSamples ? "METRIC_PUBLICATION_FAILED" : "AUDIT_PUBLICATION_FAILED", alert.Description));
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData(" ")]
    public async Task R08_Metric_missing_Teams_configuration_prevents_sample_publication(string? channel)
    {
        var runtime = Runtime(channel: channel);
        await Assert.ThrowsAsync<InvalidOperationException>(() => runtime.Controller.Metric(MetricEvidence(), default));

        Assert.Empty(MetricSampleBatches(runtime.Publisher));
        Assert.Empty(runtime.Teams.Alerts);
        Assert.NotEmpty(runtime.Publisher.Events);
        Assert.All(runtime.Publisher.Events, publication =>
        {
            Assert.Equal("korenet-infrastructure-errors", publication.Topic);
            Assert.Contains("TEAMS_CHANNEL_UNCONFIGURED", publication.Payload);
        });
    }

    [Fact]
    public async Task R09_Metric_large_batch_rejects_10001_and_preserves_201_in_three_chunks()
    {
        var rejected = Runtime();
        Assert.False(Result(await rejected.Controller.Metric(MetricEvidence(10001), default), 422).Executed);
        Assert.Empty(MetricSampleBatches(rejected.Publisher));
        Assert.Equal("INVALID_EVIDENCE", Assert.Single(rejected.Teams.Alerts).Description);

        var accepted = Runtime();
        var evidence = MetricEvidence(201);
        Assert.True(Result(await accepted.Controller.Metric(evidence, default), 200).Executed);
        Assert.Equal(new[] { 100, 100, 1 }, MetricSampleBatches(accepted.Publisher).Select(batch => batch.GetArrayLength()).ToArray());
        Assert.Equal(evidence.Samples.ToArray(), PublishedMetricSamples(accepted.Publisher));
        Assert.Empty(accepted.Teams.Alerts);
    }

    [Fact]
    public async Task R10_Metric_summary_and_logs_redact_arbitrary_names_but_bus_preserves_samples()
    {
        using var logs = new MetricLogCapture();
        using var loggerFactory = LoggerFactory.Create(builder => builder.AddProvider(logs));
        var runtime = Runtime(loggerFactory: loggerFactory);
        var evidence = MetricEvidence() with
        {
            EntityId = "private-entity", Name = "private.arbitrary.metric", Unit = "private-unit",
        };
        var result = Result(await runtime.Controller.Metric(evidence, default), 200);

        Assert.DoesNotContain("private", JsonSerializer.Serialize(result));
        Assert.NotEmpty(logs.Messages);
        Assert.All(logs.Messages, message => Assert.DoesNotContain("private", message));
        Assert.Equal(evidence.Samples.ToArray(), PublishedMetricSamples(runtime.Publisher));
        Assert.Contains(runtime.Publisher.Events, publication => publication.Payload.Contains(evidence.Name, StringComparison.Ordinal));
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.Equal(2, detail.RootElement.GetProperty("count").GetInt32());
    }

    private static KrptLatencyBreachEvidence Latency(long threshold)
    {
        var end = DateTimeOffset.UtcNow.AddHours(-1);
        return new(new("policy-private", "private-source", "tenant-a", "entity", "latency", 95, threshold, end.AddHours(-1), end),
            new("observation-private", "private-source", "tenant-a", "entity", "latency", new long[] { 10, 20, 100 },
                end.AddHours(-1), end, end.AddMinutes(1), true));
    }

    private static KrptErrorRateEvidence Errors(long count)
    {
        var end = DateTimeOffset.UtcNow.AddHours(-1);
        return new(new("policy-private", "policy-source", "tenant-a", "entity", "observation-source", "http-5xx", .01m, end.AddHours(-1), end),
            new("observation-private", "observation-source", "tenant-a", "entity", "http-5xx", 100, count,
                end.AddHours(-1), end, end.AddMinutes(1), true));
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task New_observability_routes_compare_real_inputs_and_alert_without_raw_evidence(bool breached)
    {
        var latency = Runtime();
        var latencyResult = Result(await latency.Controller.LatencyBreach(Latency(breached ? 99 : 100), default), breached ? 200 : 422);
        Assert.Equal(KrptLatencyBreachHandler.Id, latencyResult.TriggerId);
        var errors = Runtime();
        var errorResult = Result(await errors.Controller.ErrorRate(Errors(breached ? 2 : 1), default), breached ? 200 : 422);
        Assert.Equal(KrptErrorRateHandler.Id, errorResult.TriggerId);
        foreach (var result in new[] { latencyResult, errorResult })
        {
            Assert.True(Guid.TryParse(result.CorrelationId, out _));
            Assert.DoesNotContain("private", result.Detail!);
            using var details = JsonDocument.Parse(result.Detail!);
            Assert.Equal(breached, details.RootElement.GetProperty("assertionSupported").GetBoolean());
            Assert.False(details.RootElement.GetProperty("sourceAuthenticityVerified").GetBoolean());
        }
        foreach (var runtime in new[] { latency, errors })
        {
            Assert.All(runtime.Publisher.Events, item => Assert.DoesNotContain("private", item.Payload));
            Assert.Equal("korenet-infrastructure-errors", runtime.Publisher.Events[^1].Topic);
            Assert.Single(runtime.Teams.Alerts);
        }
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task Observability_routes_ignore_caller_correlation_header_and_return_generated_uuid(bool latency)
    {
        var runtime = Runtime();
        const string callerCorrelationId = "12345678-1234-4567-89ab-123456789abc";
        runtime.Controller.Request.Headers["X-Correlation-ID"] = callerCorrelationId;

        var response = await (latency
            ? runtime.Controller.LatencyBreach(Latency(99), default)
            : runtime.Controller.ErrorRate(Errors(2), default)).WaitAsync(KrptTestTimeouts.HarnessGuard);
        var result = Result(response, 200);

        Assert.True(Guid.TryParse(result.CorrelationId, out var generatedCorrelationId));
        Assert.NotEqual(Guid.Empty, generatedCorrelationId);
        Assert.NotEqual(Guid.Parse(callerCorrelationId), generatedCorrelationId);
        Assert.Equal(result.CorrelationId, runtime.Controller.Response.Headers["X-Correlation-ID"].ToString());
    }

    [Fact]
    public async Task New_routes_reject_cross_tenant_and_incomplete_observations()
    {
        Assert.IsType<ForbidResult>((await Runtime(["other"]).Controller.LatencyBreach(Latency(99), default)).Result);
        Assert.IsType<ForbidResult>((await Runtime(["other"]).Controller.ErrorRate(Errors(2), default)).Result);
        var latency = Latency(99);
        Assert.False(Result(await Runtime().Controller.LatencyBreach(latency with { Observation = latency.Observation with { CompleteWindow = false } }, default), 422).Executed);
        var errors = Errors(2);
        Assert.False(Result(await Runtime().Controller.ErrorRate(errors with { Observation = errors.Observation with { OrganizationId = "other" } }, default), 422).Executed);
    }

    [Theory]
    [InlineData(true, true, "ops")]
    [InlineData(false, false, "ops")]
    [InlineData(false, true, null)]
    public async Task New_routes_refuse_when_audit_or_alert_delivery_fails(bool failBus, bool deliverTeams, string? channel)
    {
        var latency = Runtime(failPublisher: failBus, deliverTeams: deliverTeams, channel: channel);
        await Assert.ThrowsAsync<InvalidOperationException>(() => latency.Controller.LatencyBreach(Latency(99), default));
        var errors = Runtime(failPublisher: failBus, deliverTeams: deliverTeams, channel: channel);
        await Assert.ThrowsAsync<InvalidOperationException>(() => errors.Controller.ErrorRate(Errors(2), default));
    }

    [Theory]
    [InlineData(true, "")]
    [InlineData(true, "   ")]
    [InlineData(false, "")]
    [InlineData(false, "   ")]
    public async Task Observability_routes_reject_blank_observation_sources_and_route_correlated_errors(bool latency, string source)
    {
        var runtime = Runtime();
        var latencyEvidence = Latency(99);
        var errorEvidence = Errors(2);
        var response = latency
            ? await runtime.Controller.LatencyBreach(latencyEvidence with
                { Observation = latencyEvidence.Observation with { SourceSystem = source } }, default)
            : await runtime.Controller.ErrorRate(errorEvidence with
                { Observation = errorEvidence.Observation with { SourceSystem = source } }, default);
        var result = Result(response, 422);

        Assert.False(result.Executed);
        var publication = runtime.Publisher.Events[^1];
        Assert.Equal("korenet-infrastructure-errors", publication.Topic);
        using var payload = JsonDocument.Parse(publication.Payload);
        Assert.Equal("INVALID_EVIDENCE", payload.RootElement.GetProperty("status").GetString());
        Assert.Equal(result.CorrelationId, payload.RootElement.GetProperty("correlationId").GetString());
        Assert.Equal("HIGH", payload.RootElement.GetProperty("severity").GetString());
        var alert = Assert.Single(runtime.Teams.Alerts);
        Assert.Equal("INVALID_EVIDENCE", alert.Description);
        Assert.Equal(result.CorrelationId, alert.AdditionalInfo!["correlationId"]);
        Assert.All(runtime.Publisher.Events, item => Assert.DoesNotContain("private", item.Payload));
    }

    [Theory]
    [InlineData(true, true)]
    [InlineData(false, false)]
    [InlineData(true, false)]
    public async Task Sink_delivery_failure_preserves_causation_and_reports_exact_failed_transports(bool failBus, bool deliverTeams)
    {
        var publisher = new Publisher { Fail = failBus };
        var teams = DispatchProxy.Create<ITeamsNotificationService, KrptHealthRuntimeTests.TeamsProxy>();
        var proxy = (KrptHealthRuntimeTests.TeamsProxy)(object)teams;
        proxy.Delivered = deliverTeams;
        var config = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Krpt:Validation:TeamsChannelId"] = "ops",
        }).Build();
        var sink = new KrptValidationAuditSink(publisher, teams, config, NullLogger<KrptValidationAuditSink>.Instance);

        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => sink.PublishAsync(
            "krpt.validation.refused", "correlation-fixture", "cause-fixture", KrptErrorRateHandler.Id, "INVALID_EVIDENCE", default));

        Assert.Equal("KRPT validation audit or alert delivery failed.", error.Message);
        Assert.Null(error.InnerException);
        Assert.Equal(2, publisher.Events.Count);
        Assert.All(publisher.Events, publication =>
        {
            Assert.Equal("korenet-infrastructure-errors", publication.Topic);
            Assert.DoesNotContain("private transport details", publication.Payload);
            using var payload = JsonDocument.Parse(publication.Payload);
            Assert.Equal("correlation-fixture", payload.RootElement.GetProperty("correlationId").GetString());
            Assert.Equal("cause-fixture", payload.RootElement.GetProperty("causationId").GetString());
            Assert.Equal(KrptErrorRateHandler.Id, payload.RootElement.GetProperty("triggerId").GetString());
        });
        using var delivery = JsonDocument.Parse(publisher.Events[^1].Payload);
        Assert.Equal("krpt.validation.delivery.failed", delivery.RootElement.GetProperty("eventType").GetString());
        Assert.Equal(failBus, delivery.RootElement.GetProperty("busFailed").GetBoolean());
        Assert.Equal(!deliverTeams, delivery.RootElement.GetProperty("teamsFailed").GetBoolean());
        var alert = Assert.Single(proxy.Alerts);
        Assert.Equal(failBus ? "AUDIT_PUBLICATION_FAILED" : "INVALID_EVIDENCE", alert.Description);
        Assert.Equal("correlation-fixture", alert.AdditionalInfo!["correlationId"]);
        Assert.Equal(KrptErrorRateHandler.Id, alert.AdditionalInfo["triggerId"]);
    }

    [Fact]
    public async Task Observability_routes_reject_mismatched_sources_and_error_classification()
    {
        var latency = Latency(99);
        var latencyRuntime = Runtime();
        Assert.False(Result(await latencyRuntime.Controller.LatencyBreach(latency with
            { Observation = latency.Observation with { SourceSystem = "other-source" } }, default), 422).Executed);
        Assert.Contains("INVALID_EVIDENCE", latencyRuntime.Publisher.Events[^1].Payload);
        foreach (var sourceMismatch in new[] { true, false })
        {
            var errors = Errors(2);
            errors = errors with { Observation = sourceMismatch
                ? errors.Observation with { SourceSystem = "other-source" }
                : errors.Observation with { ErrorClassification = "other-classification" } };
            var runtime = Runtime();
            Assert.False(Result(await runtime.Controller.ErrorRate(errors, default), 422).Executed);
            Assert.Contains("INVALID_EVIDENCE", runtime.Publisher.Events[^1].Payload);
        }
    }
}