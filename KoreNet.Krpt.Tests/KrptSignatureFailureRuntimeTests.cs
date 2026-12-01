using System.Reflection;
using System.Security.Claims;
using System.Security.Cryptography;
using System.Text.Json;
using System.Text.Json.Nodes;
using KoreNet.API.Controllers;
using KoreNet.API.Messaging;
using KoreNet.Common.Krpt;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;
using MSTeamsNotification.Module.Services;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptSignatureFailureRuntimeTests
{
    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task Real_verifier_only_wires_invalid_signature(bool valid)
    {
        var (controller, publisher, teams) = Runtime();
        var response = await controller.RsaSignature(Evidence(valid), default);
        var http = Assert.IsAssignableFrom<ObjectResult>(response.Result);
        Assert.Equal(valid ? 200 : 422, http.StatusCode);
        var result = Assert.IsType<KrptDispatchResult>(http.Value);
        Assert.Equal(KrptCryptoVerifyHandler.Id, result.TriggerId);
        Assert.Equal(valid, result.Executed);
        var classifications = publisher.Events.Where(entry => entry.Payload.GetProperty("triggerId").GetString() ==
            KrptCryptoSignatureFailureHandler.Id).ToArray();
        if (valid)
        {
            Assert.Empty(classifications);
            Assert.Empty(teams.Alerts);
        }
        else
        {
            var classification = Assert.Single(classifications);
            Assert.Equal("korenet-infrastructure-errors", classification.Topic);
            Assert.Equal("VERIFIER_SIGNATURE_FAILURE_RECORDED", classification.Payload.GetProperty("status").GetString());
            Assert.Equal(result.CorrelationId, classification.Payload.GetProperty("correlationId").GetString());
            Assert.Contains(teams.Alerts, alert => alert.Description == "VERIFIER_SIGNATURE_FAILURE_RECORDED");
            var terminal = Assert.Single(publisher.Events.Where(entry =>
                entry.Payload.GetProperty("status").GetString() == "INVALID_SIGNATURE")).Payload;
            var producer = terminal.GetProperty("crypto");
            var target = classification.Payload.GetProperty("crypto");
            Assert.Equal(producer.GetProperty("krptId").GetString(), classification.Payload.GetProperty("causationId").GetString());
            Assert.Equal(producer.GetProperty("krptId").GetString(), target.GetProperty("sourceEventId").GetString());
            Assert.NotEqual(producer.GetProperty("krptId").GetString(), target.GetProperty("krptId").GetString());
            Assert.NotEqual(producer.GetProperty("idempotencyKey").GetString(), target.GetProperty("idempotencyKey").GetString());
            Assert.Equal("tenant-a", target.GetProperty("organizationId").GetString());
            Assert.Equal("entity-a", target.GetProperty("entityId").GetString());
            Assert.Equal("evidence-a", Assert.Single(target.GetProperty("evidenceReferences").EnumerateArray()).GetString());
            Assert.Equal(terminal.GetProperty("timestampUtc").GetDateTimeOffset(), target.GetProperty("createdAt").GetDateTimeOffset());
            Assert.True(target.GetProperty("createdAt").GetDateTimeOffset() >= producer.GetProperty("createdAt").GetDateTimeOffset());
            Assert.Equal("HIGH", classification.Payload.GetProperty("severity").GetString());
            Assert.Equal(result.CorrelationId, controller.Response.Headers["X-Correlation-ID"].ToString());
            Assert.NotEqual("caller-correlation", result.CorrelationId);
            Assert.DoesNotContain("caller-krpt", JsonSerializer.Serialize(publisher.Events.Select(entry => entry.Payload)));
        }
    }

    [Theory]
    [InlineData("algorithm", "UNSUPPORTED_ALGORITHM")]
    [InlineData("base64", "INVALID_INPUT")]
    [InlineData("key", "INVALID_CRYPTOGRAPHIC_INPUT")]
    [InlineData("size", "INVALID_KEY_OR_SIGNATURE_SIZE")]
    [InlineData("entity", "CONTEXT_MISMATCH")]
    [InlineData("evidence", "CONTEXT_MISMATCH")]
    public async Task Other_verifier_refusals_never_dispatch_signature_failure(string mutation, string expected)
    {
        var (controller, publisher, _) = Runtime();
        var evidence = Evidence();
        evidence = mutation switch
        {
            "algorithm" => evidence with { Algorithm = "ES256" },
            "base64" => evidence with { SignatureBase64 = "!" },
            "key" => evidence with { SubjectPublicKeyInfoBase64 = "AQID" },
            "size" => evidence with { SignatureBase64 = "AQID" },
            "entity" => evidence with { EntityId = "" },
            _ => evidence with { EvidenceReference = "" },
        };
        var http = Assert.IsType<UnprocessableEntityObjectResult>((await controller.RsaSignature(evidence, default)).Result);
        var result = Assert.IsType<KrptDispatchResult>(http.Value);
        Assert.False(result.Executed);
        Assert.Contains(expected, result.Detail!);
        Assert.DoesNotContain(publisher.Events, entry => IsClassification(entry.Payload));
    }

    [Theory]
    [InlineData("missing")]
    [InlineData("duplicate")]
    [InlineData("conflict")]
    [InlineData("unauthenticated")]
    [InlineData("supplied-tenant")]
    public async Task Tenant_refusal_precedes_verifier_and_classification(string mutation)
    {
        var (controller, publisher, _) = Runtime();
        var claims = mutation switch
        {
            "missing" => Array.Empty<Claim>(),
            "duplicate" => new[] { new Claim("tenant", "tenant-a"), new Claim("tenant", "tenant-a") },
            "conflict" => new[] { new Claim("tenant", "tenant-a"), new Claim("tenant", "tenant-b") },
            _ => new[] { new Claim("tenant", "tenant-a") },
        };
        controller.HttpContext.User = new ClaimsPrincipal(new ClaimsIdentity(claims,
            mutation == "unauthenticated" ? null : "fixture"));
        var evidence = Evidence() with { OrganizationId = mutation == "supplied-tenant" ? "tenant-b" : "tenant-a" };
        Assert.IsType<ForbidResult>((await controller.RsaSignature(evidence, default)).Result);
        Assert.Equal("TENANT_BINDING_REJECTED", Assert.Single(publisher.Events).Payload.GetProperty("status").GetString());
    }

    [Theory]
    [InlineData("missing")]
    [InlineData("kind")]
    [InlineData("risk")]
    [InlineData("mode")]
    [InlineData("authorization")]
    [InlineData("boundary")]
    [InlineData("auditClassification")]
    [InlineData("dataClassification")]
    [InlineData("runbookId")]
    [InlineData("approvalPolicyKey")]
    [InlineData("rbacRoles")]
    [InlineData("external")]
    [InlineData("schema")]
    public async Task Changed_target_contract_is_refused_without_enabling_privileged_operations(string mutation)
    {
        var registry = ChangedRegistry(KrptCryptoSignatureFailureHandler.Id, mutation);
        var (controller, publisher, _) = Runtime(registry);
        var response = await controller.RsaSignature(Evidence(), default);
        var http = Assert.IsAssignableFrom<ObjectResult>(response.Result);
        Assert.Equal(mutation is "external" or "schema" ? 503 : 422, http.StatusCode);
        Assert.Contains(publisher.Events, entry => entry.Payload.GetProperty("status").GetString() == "CATALOG_CONTRACT_CHANGED");
        Assert.DoesNotContain(publisher.Events, entry => entry.Payload.GetProperty("eventType").GetString() ==
            "krpt.crypto.signature_failure.completed");
    }

    [Theory]
    [InlineData("mode")]
    [InlineData("authorization")]
    [InlineData("kind")]
    [InlineData("risk")]
    [InlineData("runbookId")]
    public async Task Changed_verifier_contract_never_reaches_crypto(string mutation)
    {
        var (controller, publisher, _) = Runtime(ChangedRegistry(KrptCryptoVerifyHandler.Id, mutation));
        var response = await controller.RsaSignature(Evidence(), default);
        Assert.Equal(503, Assert.IsAssignableFrom<ObjectResult>(response.Result).StatusCode);
        Assert.Equal("CATALOG_CONTRACT_CHANGED", Assert.Single(publisher.Events).Payload.GetProperty("status").GetString());
    }

    [Theory]
    [InlineData("producer-bus")]
    [InlineData("target-bus")]
    [InlineData("producer-teams")]
    [InlineData("target-teams")]
    [InlineData("target-teams-throw")]
    [InlineData("channel")]
    public async Task Delivery_failure_is_visible_and_never_returns_success(string phase)
    {
        var (controller, publisher, teams) = Runtime(channel: phase == "channel" ? null : "isolated-ops");
        publisher.OnPublish = (record, _) =>
        {
            if ((phase == "producer-bus" && Status(record) == "INVALID_SIGNATURE") ||
                (phase == "target-bus" && IsClassification(record))) throw new IOException("private-transport-secret");
            return Task.CompletedTask;
        };
        teams.OnSend = alert =>
        {
            if (phase == "target-teams-throw" && alert.Description == "VERIFIER_SIGNATURE_FAILURE_RECORDED")
                throw new IOException("private-teams-secret");
            return Task.FromResult(!((phase == "producer-teams" && alert.Description == "INVALID_SIGNATURE") ||
                (phase == "target-teams" && alert.Description == "VERIFIER_SIGNATURE_FAILURE_RECORDED")));
        };
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => controller.RsaSignature(Evidence(), default));
        Assert.DoesNotContain("private", error.ToString());
        Assert.Contains(publisher.Events, entry => entry.Payload.GetProperty("eventType").GetString() == "krpt.validation.delivery.failed");
        if (phase.StartsWith("producer", StringComparison.Ordinal) || phase == "channel")
            Assert.DoesNotContain(publisher.Events, entry => IsClassification(entry.Payload));
        else
        {
            Assert.Single(publisher.Events.Where(entry => IsClassification(entry.Payload) &&
                entry.Payload.GetProperty("eventType").GetString() == "krpt.crypto.signature_failure.completed"));
            Assert.Contains(teams.Alerts, alert => alert.AdditionalInfo!["triggerId"] == KrptCryptoSignatureFailureHandler.Id);
        }
    }

    [Theory]
    [InlineData("pre-cancelled")]
    [InlineData("producer-bus")]
    [InlineData("target-bus")]
    [InlineData("target-teams")]
    public async Task Cancellation_bounds_pending_delivery_and_does_not_complete_classification(string phase)
    {
        var (controller, publisher, teams) = Runtime();
        using var caller = new CancellationTokenSource();
        var pendingBus = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var pendingTeams = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        publisher.OnPublish = (record, _) =>
        {
            if ((phase == "producer-bus" && Status(record) == "INVALID_SIGNATURE") ||
                (phase == "target-bus" && Status(record) == "VERIFIER_SIGNATURE_FAILURE_RECORDED"))
            {
                caller.Cancel();
                return pendingBus.Task;
            }
            return Task.CompletedTask;
        };
        teams.OnSend = alert =>
        {
            if (phase == "target-teams" && alert.Description == "VERIFIER_SIGNATURE_FAILURE_RECORDED")
            {
                caller.Cancel();
                return pendingTeams.Task;
            }
            return Task.FromResult(true);
        };
        if (phase == "pre-cancelled") caller.Cancel();
        try
        {
            var error = await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
                controller.RsaSignature(Evidence(), caller.Token).WaitAsync(KrptTestTimeouts.HarnessGuard));
            Assert.Equal(caller.Token, error.CancellationToken);
            if (phase == "pre-cancelled") Assert.Empty(publisher.Events);
            if (phase == "producer-bus")
            {
                Assert.DoesNotContain(publisher.Events, entry => IsClassification(entry.Payload));
                Assert.Contains(publisher.Events, entry => Status(entry.Payload) == "CANCELLED");
            }
            if (phase.StartsWith("target", StringComparison.Ordinal))
                Assert.Contains(publisher.Events, entry => IsClassification(entry.Payload) && Status(entry.Payload) == "CANCELLED");
        }
        finally
        {
            pendingBus.TrySetResult();
            pendingTeams.TrySetResult(true);
        }
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Logging_errors_are_not_signature_failure_evidence_or_success(bool target)
    {
        using var factory = LoggerFactory.Create(builder => builder.AddProvider(new FailureLoggerProvider(
            target ? typeof(KrptCryptoSignatureFailureHandler).FullName! : typeof(KrptCryptoVerifyHandler).FullName!)));
        var (controller, publisher, teams) = Runtime(loggerFactory: factory);
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => controller.RsaSignature(Evidence(), default));
        Assert.DoesNotContain("private", error.ToString());
        Assert.Contains(publisher.Events, entry => Status(entry.Payload) == "LOGGING_FAILED");
        Assert.Contains(teams.Alerts, alert => alert.Description == "LOGGING_FAILED");
        Assert.DoesNotContain(publisher.Events, entry => Status(entry.Payload) == "VERIFIER_SIGNATURE_FAILURE_RECORDED");
        if (!target) Assert.DoesNotContain(publisher.Events, entry => IsClassification(entry.Payload));
    }

    [Fact]
    public async Task Concurrent_requests_keep_each_terminal_result_and_tenant_binding_local()
    {
        var first = Runtime();
        var second = Runtime(publisher: first.Publisher);
        second.Controller.HttpContext.User = new ClaimsPrincipal(new ClaimsIdentity([new Claim("tenant", "tenant-b")], "fixture"));
        var bothStarted = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var started = 0;
        first.Publisher.OnPublish = async (record, ct) =>
        {
            if (Status(record) != "VERIFYING_SUPPLIED_BYTES") return;
            if (Interlocked.Increment(ref started) == 2) bothStarted.TrySetResult();
            await bothStarted.Task.WaitAsync(ct);
        };
        var secondEvidence = Evidence() with { OrganizationId = "tenant-b", EntityId = "entity-b", EvidenceReference = "evidence-b" };
        using var deadline = new CancellationTokenSource(KrptTestTimeouts.HarnessGuard);
        await Task.WhenAll(first.Controller.RsaSignature(Evidence(), deadline.Token),
            second.Controller.RsaSignature(secondEvidence, deadline.Token));
        var classifications = first.Publisher.Events.Where(entry => IsClassification(entry.Payload)).ToArray();
        Assert.Equal(2, classifications.Length);
        Assert.Equal(2, classifications.Select(entry => entry.Payload.GetProperty("correlationId").GetString()).Distinct().Count());
        foreach (var classification in classifications)
        {
            var record = classification.Payload;
            var correlation = record.GetProperty("correlationId").GetString();
            var terminal = Assert.Single(first.Publisher.Events.Where(entry => Status(entry.Payload) == "INVALID_SIGNATURE" &&
                entry.Payload.GetProperty("correlationId").GetString() == correlation)).Payload;
            Assert.Equal(terminal.GetProperty("crypto").GetProperty("krptId").GetString(), record.GetProperty("causationId").GetString());
            foreach (var field in new[] { "organizationId", "entityId", "evidenceReferences" })
                Assert.Equal(terminal.GetProperty("crypto").GetProperty(field).GetRawText(), record.GetProperty("crypto").GetProperty(field).GetRawText());
        }
    }

    private sealed class FailureLoggerProvider(string targetCategory) : ILoggerProvider
    {
        public ILogger CreateLogger(string categoryName) => categoryName == targetCategory ? new FailureLogger() : NullLogger.Instance;
        public void Dispose() { }
        private sealed class FailureLogger : ILogger
        {
            public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
            public bool IsEnabled(LogLevel logLevel) => true;
            public void Log<TState>(LogLevel logLevel, EventId eventId, TState state,
                Exception? exception, Func<TState, Exception?, string> formatter) => throw new IOException("private-logger-secret");
        }
    }

    private static string? Status(JsonElement record) => record.TryGetProperty("status", out var status) ? status.GetString() : null;
    private static bool IsClassification(JsonElement record) =>
        record.GetProperty("triggerId").GetString() == KrptCryptoSignatureFailureHandler.Id;

    private static KrptTriggerRegistry ChangedRegistry(string triggerId, string mutation)
    {
        var root = JsonNode.Parse(File.ReadAllText(CatalogPath()))!;
        var domain = root["domains"]!.AsArray().Single(node => node!["id"]!.GetValue<string>() == "CRYPTO")!;
        var triggers = domain["triggers"]!.AsArray();
        var target = triggers.Single(node => node!["id"]!.GetValue<string>() == triggerId)!;
        if (mutation == "missing") triggers.Remove(target);
        else if (mutation == "external") domain["requiresExternalAuthority"] = true;
        else if (mutation == "schema") root["schemaVersion"] = "2.0.0";
        else if (mutation == "rbacRoles") target[mutation] = new JsonArray("privileged");
        else target[mutation] = mutation switch
        {
            "kind" => "COMMAND", "risk" => "LOW", "mode" => "LIVE_EXECUTION",
            "authorization" => "OPERATOR", "boundary" => "EXTERNAL_VERIFIED_FACT",
            "runbookId" => "RB-NOT-AUTHORIZED", "approvalPolicyKey" => "not-authorized", _ => "CHANGED",
        };
        return KrptTriggerRegistry.Load(root.ToJsonString());
    }

    private static string CatalogPath()
    {
        for (var directory = new DirectoryInfo(AppContext.BaseDirectory); directory is not null; directory = directory.Parent)
        {
            var path = Path.Combine(directory.FullName, "config", "krpt", "canonical-trigger-catalog.json");
            if (File.Exists(path)) return path;
        }
        throw new FileNotFoundException("Canonical KRPT catalog was not found.");
    }

    private static KrptCryptoVerificationEvidence Evidence(bool valid = false)
    {
        using var rsa = RSA.Create(2048);
        byte[] payload = [1, 2, 3];
        var signature = rsa.SignData(payload, HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);
        if (!valid) signature[0] ^= 1;
        return new("caller-trigger", "caller-krpt", "caller-correlation", "caller-cause",
            "tenant-a", "entity-a", "evidence-a", "RS256", Convert.ToBase64String(payload),
            Convert.ToBase64String(rsa.ExportSubjectPublicKeyInfo()), Convert.ToBase64String(signature));
    }

    private static (KrptValidationController Controller, Publisher Publisher, TeamsProxy Teams) Runtime(
        KrptTriggerRegistry? registry = null, string? channel = "isolated-ops", ILoggerFactory? loggerFactory = null,
        Publisher? publisher = null)
    {
        publisher ??= new Publisher();
        var teams = DispatchProxy.Create<ITeamsNotificationService, TeamsProxy>();
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Krpt:Validation:TeamsChannelId"] = channel,
        }).Build();
        var sink = new KrptValidationAuditSink(publisher, teams, configuration, NullLogger<KrptValidationAuditSink>.Instance);
        var controller = new KrptValidationController(registry ?? KrptConformanceTests.LoadRegistry(), sink, loggerFactory ?? NullLoggerFactory.Instance)
        {
            ControllerContext = new ControllerContext
            {
                HttpContext = new DefaultHttpContext
                {
                    User = new ClaimsPrincipal(new ClaimsIdentity([new Claim("tenant", "tenant-a")], "fixture")),
                },
            },
        };
        return (controller, publisher, (TeamsProxy)(object)teams);
    }

    private sealed class Publisher : IEventPublisher
    {
        public List<(string Topic, JsonElement Payload)> Events { get; } = [];
        public Func<JsonElement, CancellationToken, Task>? OnPublish { get; set; }
        public Task PublishAsync(string topic, object payload,
            System.Collections.Generic.IReadOnlyDictionary<string, object> applicationProperties,
            CancellationToken ct = default) => PublishAsync(topic, payload, ct);
        public Task PublishAsync(string topic, object payload, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            var record = JsonSerializer.SerializeToElement(payload);
            lock (Events) Events.Add((topic, record));
            return OnPublish?.Invoke(record, ct) ?? Task.CompletedTask;
        }
        public Task<bool> HealthAsync(CancellationToken ct = default) => Task.FromResult(true);
    }

    public class TeamsProxy : DispatchProxy
    {
        public List<TeamsAlert> Alerts { get; } = [];
        public Func<TeamsAlert, Task<bool>>? OnSend { get; set; }
        protected override object? Invoke(MethodInfo? targetMethod, object?[]? args)
        {
            if (targetMethod?.Name != nameof(ITeamsNotificationService.SendAlertAsync)) throw new NotSupportedException();
            Alerts.Add((TeamsAlert)args![0]!);
            return OnSend?.Invoke(Alerts[^1]) ?? Task.FromResult(true);
        }
    }
}