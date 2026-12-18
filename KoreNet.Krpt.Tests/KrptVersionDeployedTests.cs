using System.Text.Json;
using System.Security.Claims;
using System.Security.Cryptography;
using System.Text;
using KoreNet.Common.Krpt;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptVersionDeployedTests
{
    private const string Correlation = "56e0d332-786c-49d5-950f-d82659e7f7a3";
    private static readonly string Target = "korenetsacr.azurecr.io/korenet-api@sha256:" + new string('a', 64);
    private static readonly string Rollback = "korenetsacr.azurecr.io/korenet-api@sha256:" + new string('b', 64);

    [Fact]
    public void Applied_receipt_preserves_digest_without_inferring_runtime_version()
    {
        var observed = KrptVersionDeployedReceiptAdapter.Observe(Receipt(), Correlation);
        Assert.NotNull(observed);
        Assert.Equal(Target, observed.TargetImage);
        Assert.Equal("korenet-api:previous", observed.ReplacedSpecImage);
    }

    [Fact]
    public void Windows_receipt_line_endings_preserve_deployment_digest()
    {
        var receipt = Receipt();
        Assert.Equal(Target, KrptVersionDeployedReceiptAdapter.Observe(receipt with
        {
            StdoutTail = receipt.StdoutTail.Replace("\n", "\r\n"),
        }, Correlation)?.TargetImage);
    }

    [Fact]
    public void Health_alone_cannot_establish_a_deployment()
    {
        Assert.Null(KrptVersionDeployedReceiptAdapter.Observe(
            new("COMPLETED", 0, "{\"status\":\"Healthy\",\"version\":\"777\"}", ""), Correlation));
    }

    [Fact]
    public void Completed_dry_run_is_not_a_deployment()
    {
        var receipt = Receipt() with { StdoutTail = JsonSerializer.Serialize(new
        {
            mode = "DRY_RUN", runbookId = KrptVersionDeployedReceiptAdapter.RunbookId,
            correlationId = Correlation, targetImage = Target,
        }) };
        Assert.Null(KrptVersionDeployedReceiptAdapter.Observe(receipt, Correlation));
    }

    [Theory]
    [InlineData("FAILED", 0)]
    [InlineData("COMPLETED", 1)]
    [InlineData("COMPLETED", null)]
    [InlineData("UNKNOWN", 0)]
    public void Non_success_receipt_is_not_a_deployment(string status, int? exitCode) =>
        Assert.Null(KrptVersionDeployedReceiptAdapter.Observe(
            Receipt() with { Status = status, ExitCode = exitCode }, Correlation));

    [Theory]
    [InlineData("correlation")]
    [InlineData("image")]
    [InlineData("malformed")]
    [InlineData("duplicate")]
    [InlineData("oversize")]
    [InlineData("stderr")]
    [InlineData("namespace")]
    [InlineData("tag")]
    public void Invalid_receipt_does_not_supply_deployment_evidence(string defect)
    {
        var receipt = Receipt();
        receipt = defect switch
        {
            "image" => receipt with { StdoutTail = receipt.StdoutTail.Replace("liveImage=" + Target, "liveImage=" + Rollback) },
            "malformed" => receipt with { StdoutTail = "{\nliveImage=" + Target + "\nserviceHealth={}\npublicHealth={}" },
            "duplicate" => receipt with { StdoutTail = receipt.StdoutTail.Replace("{\"runbookId\":", "{\"runbookId\":\"wrong\",\"runbookId\":") },
            "oversize" => receipt with { StdoutTail = receipt.StdoutTail + new string('x', 16384) },
            "stderr" => receipt with { StderrTail = "failure" },
            "namespace" => receipt with { StdoutTail = receipt.StdoutTail.Replace("\"default\"", "\"other\"") },
            "tag" => receipt with { StdoutTail = receipt.StdoutTail.Replace(Target, "korenetsacr.azurecr.io/korenet-api:latest") },
            _ => receipt,
        };
        Assert.Null(KrptVersionDeployedReceiptAdapter.Observe(receipt,
            defect == "correlation" ? "other" : Correlation));
    }

    private const string Tenant = "d59ae3c5-9728-4af7-ae86-2767d8ef1fca";
    private const string Subject = "isolated-deployment-observer";
    private static readonly DateTimeOffset Now = DateTimeOffset.Parse("2026-09-14T10:00:00Z");

    [Fact]
    public async Task Producer_reads_bound_execution_and_preserves_observe_policy()
    {
        var source = new ReceiptSource(Stored());
        var result = await Producer(source).ProduceAsync(Principal(), Correlation);
        Assert.Equal("DEPLOYMENT_RECEIPT_OBSERVED", result.Status);
        Assert.Equal((Tenant, Correlation), source.Request);
        Assert.Equal(Target, result.Deployment!.TargetImage);
        var envelope = Assert.IsType<KrptEnvelope>(result.Envelope);
        Assert.Equal(KrptExecutionMode.Observe, envelope.ExecutionMode);
        Assert.Equal(KrptBoundary.InternalTruth, envelope.Boundary);
        Assert.Equal(KrptOutcome.Pending, envelope.Outcome);
        Assert.Equal(Tenant, envelope.OrganizationId);
        Assert.Equal(Correlation, envelope.CausationId);
        Assert.Equal(Correlation, envelope.SourceEventId);
        Assert.Equal(Now.AddSeconds(-2), envelope.CreatedAt);
        Assert.Equal("runbook-executor", envelope.SourceSystem);
        Assert.Equal(Stored().EvidenceReference, envelope.EvidenceReferences[0]);
    }

    [Theory]
    [InlineData("anonymous")]
    [InlineData("tenant")]
    [InlineData("subject")]
    [InlineData("duplicate")]
    [InlineData("mixed-identities")]
    public async Task Untrusted_principal_never_reads_receipts(string defect)
    {
        var principal = Principal();
        var identity = (ClaimsIdentity)principal.Identity!;
        if (defect == "anonymous") principal = new ClaimsPrincipal(new ClaimsIdentity(identity.Claims));
        if (defect == "tenant") principal = Principal("other", Subject);
        if (defect == "subject") principal = Principal(Tenant, "other");
        if (defect == "duplicate") identity.AddClaim(new Claim("tid", Tenant));
        if (defect == "mixed-identities") principal.AddIdentity(new ClaimsIdentity());
        var source = new ReceiptSource(Stored());
        Assert.Equal("NOT_AUTHORIZED", (await Producer(source).ProduceAsync(principal, Correlation)).Status);
        Assert.Equal(0, source.Reads);
    }

    [Theory]
    [InlineData("missing", "RECEIPT_UNAVAILABLE")]
    [InlineData("tenant", "RECEIPT_BINDING_MISMATCH")]
    [InlineData("correlation", "RECEIPT_BINDING_MISMATCH")]
    [InlineData("runbook", "RECEIPT_BINDING_MISMATCH")]
    [InlineData("accepted", "DEPLOYMENT_NOT_ESTABLISHED")]
    [InlineData("failed", "DEPLOYMENT_NOT_ESTABLISHED")]
    [InlineData("unknown", "DEPLOYMENT_NOT_ESTABLISHED")]
    [InlineData("stale", "STALE_RECEIPT")]
    [InlineData("future", "STALE_RECEIPT")]
    [InlineData("tampered", "RECEIPT_INTEGRITY_FAILURE")]
    [InlineData("oversize", "RECEIPT_INTEGRITY_FAILURE")]
    [InlineData("malformed", "INVALID_RECEIPT")]
    [InlineData("duplicate", "INVALID_RECEIPT")]
    [InlineData("result-correlation", "RECEIPT_BINDING_MISMATCH")]
    [InlineData("execution-future", "STALE_RECEIPT")]
    [InlineData("execution-stale", "STALE_RECEIPT")]
    [InlineData("dry-run", "DEPLOYMENT_NOT_ESTABLISHED")]
    public async Task Invalid_evidence_never_creates_an_event(string defect, string status)
    {
        KrptVersionDeployedStoredRun? run = Stored();
        run = defect switch
        {
            "missing" => null,
            "tenant" => run with { TenantId = "other" },
            "correlation" => run with { CorrelationId = "other" },
            "runbook" => run with { RunbookId = "other" },
            "accepted" => run with { Phase = "ACCEPTED" },
            "failed" => run with { Phase = "FAILED" },
            "unknown" => run with { Phase = "UNKNOWN" },
            "stale" => run with { RecordedAt = Now.AddHours(-1) },
            "future" => run with { RecordedAt = Now.AddSeconds(1) },
            "tampered" => run with { ResultJson = run.ResultJson + " " },
            "oversize" => Rehash(run, new string(' ', KrptVersionDeployedProducer.MaximumResultBytes + 1)),
            "malformed" => Rehash(run, "{"),
            "duplicate" => Rehash(run, run.ResultJson!.Replace("{\"result\":", "{\"result\":null,\"result\":")),
            "result-correlation" => Rehash(run, run.ResultJson!.Replace(Correlation, "other")),
            "execution-future" => Stored(executedAt: Now.AddSeconds(1)),
            "execution-stale" => Stored(executedAt: Now.AddHours(-1)),
            "dry-run" => Stored(Receipt() with { StdoutTail = "{\"mode\":\"DRY_RUN\"}" }),
            _ => run,
        };
        var result = await Producer(new ReceiptSource(run)).ProduceAsync(Principal(), Correlation);
        Assert.Equal(status, result.Status);
        Assert.Null(result.Envelope);
        Assert.Null(result.Deployment);
    }

    [Fact]
    public async Task Concurrent_and_restarted_producers_use_same_durable_receipt_identity()
    {
        var source = new ReceiptSource(Stored());
        var producer = Producer(source);
        var results = await Task.WhenAll(Enumerable.Range(0, 12)
            .Select(_ => producer.ProduceAsync(Principal(), Correlation)));
        var restarted = await Producer(new ReceiptSource(Stored())).ProduceAsync(Principal(), Correlation);
        Assert.All(results, result => Assert.Equal(restarted.Envelope!.IdempotencyKey, result.Envelope!.IdempotencyKey));
        Assert.All(results, result => Assert.Equal(restarted.Envelope!.CreatedAt, result.Envelope!.CreatedAt));
    }

    [Fact]
    public async Task Current_dispatcher_does_not_execute_observe_event_or_imply_integration()
    {
        var result = await Producer(new ReceiptSource(Stored())).ProduceAsync(Principal(), Correlation);
        var dispatch = await new KrptDispatcher(Registry()).DispatchAsync(result.Envelope!);
        Assert.False(dispatch.Executed);
        Assert.Equal(KrptRefusalReason.NotImplemented, dispatch.Refusal);
    }

    [Fact]
    public async Task Source_failure_propagates_without_retry_or_success()
    {
        var source = new ReceiptSource(Stored()) { Failure = new IOException("isolated failure") };
        await Assert.ThrowsAsync<IOException>(() => Producer(source).ProduceAsync(Principal(), Correlation));
        Assert.Equal(1, source.Reads);
    }

    [Fact]
    public async Task Timeout_does_not_turn_missing_acknowledgement_into_an_event()
    {
        var source = new ReceiptSource(Stored()) { WaitUntilCancelled = true };
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
            Producer(source, TimeSpan.FromMilliseconds(25)).ProduceAsync(Principal(), Correlation));
        Assert.Equal(1, source.Reads);
    }

    [Fact]
    public async Task Cancelled_request_never_reads_source()
    {
        var source = new ReceiptSource(Stored());
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
            Producer(source).ProduceAsync(Principal(), Correlation, cancellation.Token));
        Assert.Equal(0, source.Reads);
    }

    private static KrptVersionDeployedProducer Producer(ReceiptSource source, TimeSpan? timeout = null) =>
        new(Registry(), source, NullLogger<KrptVersionDeployedProducer>.Instance, Tenant, Subject,
            TimeSpan.FromMinutes(5), timeout ?? TimeSpan.FromSeconds(1), new FixedClock());

    private static KrptTriggerRegistry Registry()
    {
        var directory = new DirectoryInfo(AppContext.BaseDirectory);
        while (directory is not null)
        {
            var path = Path.Combine(directory.FullName, "config", "krpt", "canonical-trigger-catalog.json");
            if (File.Exists(path)) return KrptTriggerRegistry.LoadFromFile(path);
            directory = directory.Parent;
        }
        throw new FileNotFoundException("Current canonical KRPT catalog is required.");
    }

    private static ClaimsPrincipal Principal(string tenant = Tenant, string subject = Subject) =>
        new(new ClaimsIdentity(new[] { new Claim("tid", tenant), new Claim("sub", subject) }, "isolated-test"));

    private static KrptVersionDeployedStoredRun Stored(KrptVersionDeployedReceipt? script = null, DateTimeOffset? executedAt = null)
    {
        script ??= Receipt();
        var json = JsonSerializer.Serialize(new
        {
            result = new
            {
                status = script.Status, runbookId = KrptVersionDeployedReceiptAdapter.RunbookId,
                correlationId = Correlation, executedAt = executedAt ?? Now.AddSeconds(-2),
                script = new { status = script.Status, exitCode = script.ExitCode, stdoutTail = script.StdoutTail, stderrTail = script.StderrTail },
            },
        });
        return Rehash(new(Tenant, Correlation, KrptVersionDeployedReceiptAdapter.RunbookId, "COMPLETED", null, null,
            Now.AddSeconds(-1), "isolated-executor-receipt"), json);
    }

    private static KrptVersionDeployedStoredRun Rehash(KrptVersionDeployedStoredRun run, string json) => run with
    {
        ResultJson = json, ResultSha256 = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(json))).ToLowerInvariant(),
    };

    private sealed class FixedClock : TimeProvider
    {
        public override DateTimeOffset GetUtcNow() => Now;
    }

    private sealed class ReceiptSource(KrptVersionDeployedStoredRun? run) : IKrptVersionDeployedReceiptSource
    {
        public (string, string)? Request { get; private set; }
        public int Reads;
        public Exception? Failure { get; init; }
        public bool WaitUntilCancelled { get; init; }

        public async Task<KrptVersionDeployedStoredRun?> ReadAsync(string tenantId, string correlationId, CancellationToken ct)
        {
            Interlocked.Increment(ref Reads);
            Request = (tenantId, correlationId);
            if (Failure is not null) throw Failure;
            if (WaitUntilCancelled) await Task.Delay(Timeout.InfiniteTimeSpan, ct);
            return run;
        }
    }

    private static KrptVersionDeployedReceipt Receipt() => new("COMPLETED", 0,
        JsonSerializer.Serialize(new
        {
            runbookId = KrptVersionDeployedReceiptAdapter.RunbookId,
            correlationId = Correlation, @namespace = "default", deployment = "korenet-korenet-api",
            container = "korenet-korenet-api", replacedSpecImage = "korenet-api:previous",
            rollbackImage = Rollback, targetImage = Target,
        }) + "\nliveImage=" + Target + "\nserviceHealth={\"version\":\"wrong-runtime-version\"}\npublicHealth={}", "");
}