using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptSchemaMigrationAdapterTests
{
    private static readonly DateTimeOffset Now = new(2026, 9, 14, 12, 0, 0, TimeSpan.Zero);

    private sealed class Sink : IKrptSchemaMigrationAuditSink
    {
        public List<KrptSchemaMigrationAudit> Records { get; } = [];
        public bool Fail { get; init; }
        public bool BlockStarted { get; init; }
        public Action<KrptSchemaMigrationAudit>? OnPublish { get; init; }
        public Task PublishAsync(KrptSchemaMigrationAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            if (Fail) throw new IOException("private-transport-error");
            Records.Add(audit);
            OnPublish?.Invoke(audit);
            if (BlockStarted && audit.Status == "PARSING") return Task.Delay(Timeout.Infinite, ct);
            return Task.CompletedTask;
        }
    }

    private sealed class ReviewFixture : IDisposable
    {
        public string DirectoryPath { get; } = Path.Combine(Path.GetTempPath(), "krpt-schema-migration-" + Guid.NewGuid());
        public string SqlPath => Path.Combine(DirectoryPath, "001_reviewed.sql");
        public string Python { get; }
        public KrptEnvelope Envelope { get; }
        public KrptSchemaMigrationInput Input { get; }

        public ReviewFixture()
        {
            Python = Environment.GetEnvironmentVariable("KRPT_SCHEMA_MIGRATION_TEST_PYTHON") ??
                (OperatingSystem.IsWindows() ? "C:/Python313/python.exe" : "/usr/bin/python3");
            Assert.True(File.Exists(Python), "Set KRPT_SCHEMA_MIGRATION_TEST_PYTHON to Python with pyodbc installed.");
            AssertRunnerImportsResolve(Python);
            var root = new DirectoryInfo(AppContext.BaseDirectory);
            while (root is not null && !File.Exists(Path.Combine(root.FullName, "infra", "sql", "migrate.py")))
                root = root.Parent;
            Assert.NotNull(root);
            Directory.CreateDirectory(DirectoryPath);
            File.WriteAllText(SqlPath, "CREATE TABLE migration_review_fixture (id bigint PRIMARY KEY);\n");
            Input = new(Python, Path.Combine(root!.FullName, "infra", "sql", "migrate.py"), DirectoryPath, "isolated_review_only");
            Envelope = KrptConformanceTests.EnvelopeFor(
                KrptConformanceTests.LoadRegistry().Get(KrptSchemaMigrationAdapter.Id), KrptExecutionMode.Validate) with
            {
                ActorId = "test-operator", OrganizationId = "test-tenant", EntityId = "reviewed-test-batch",
                SourceSystem = "test-authenticated-host", SourceEventId = "test-request", CausationId = "test-cause",
                AuditClassification = "OPERATIONAL", DataClassification = "INTERNAL", CreatedAt = DateTimeOffset.UtcNow,
            };
        }

        public KrptSchemaMigrationAdapter Adapter(Sink sink, KrptEnvelope? envelope = null) =>
            new(envelope ?? Envelope, Input, sink, TimeSpan.FromSeconds(30));

        /// <summary>
        /// migrate.py needs pyodbc to apply a batch (_sql_env imports it when connecting). Proving
        /// the configured interpreter has it keeps an unprovisioned machine from passing the
        /// dry-run tests here and then failing the first real migration.
        /// </summary>
        private static void AssertRunnerImportsResolve(string python)
        {
            using var probe = System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo(python)
            {
                ArgumentList = { "-c", "import pyodbc" },
                RedirectStandardError = true,
                UseShellExecute = false,
            });
            Assert.NotNull(probe);
            var error = probe!.StandardError.ReadToEnd();
            probe.WaitForExit();
            Assert.True(probe.ExitCode == 0,
                $"The schema-migration runner needs pyodbc on '{python}': {error.Trim()}");
        }

        public void Dispose() => Directory.Delete(DirectoryPath, recursive: true);
    }

    private static string Evidence(string status = "PARSED_ONLY", bool databaseAccessed = false,
        bool parity = false, string? timestamp = null) => JsonSerializer.Serialize(new
    {
        status, databaseAccessed, dataParityVerified = parity,
        eventType = "migration.batch.result", source = "korenet-sql-migrations", severity = "LOW",
        correlationId = "29d9d07b-9aec-45d6-906e-54c83b30e922", causationId = "29d9d07b-9aec-45d6-906e-54c83b30e922",
        timestampUtc = timestamp ?? Now.ToString("O"),
        scripts = new[] { new { name = "001_reviewed.sql", sha256 = new string('a', 64) } },
    });

    [Fact]
    public void Parses_native_runner_evidence_without_claiming_database_or_parity_success()
    {
        var result = KrptSchemaMigrationAdapter.ReadResult(Evidence(), Now);
        Assert.Equal("PARSED_ONLY", result.Status);
        Assert.False(result.DatabaseAccessed);
        Assert.False(result.DataParityVerified);
        Assert.Equal(result.RunnerCorrelationId, result.RunnerCausationId);
        Assert.Equal(Now, result.RunnerTimestampUtc);
        Assert.Equal(new string('a', 64), Assert.Single(result.Scripts).Sha256);
    }

    [Theory]
    [InlineData("BATCH_COMMITTED", false, false)]
    [InlineData("FAILED", false, false)]
    [InlineData("PARSED_ONLY", true, false)]
    [InlineData("PARSED_ONLY", false, true)]
    public void Rejects_execution_and_parity_claims(string status, bool accessed, bool parity) =>
        Assert.Throws<JsonException>(() => KrptSchemaMigrationAdapter.ReadResult(Evidence(status, accessed, parity), Now));

    [Theory]
    [InlineData("changed")]
    [InlineData("missing")]
    [InlineData("extra")]
    public void Rejects_evidence_not_matching_the_host_reviewed_batch(string defect)
    {
        var expected = new List<KrptSchemaMigrationScript> { new("001_reviewed.sql", new string('a', 64)) };
        if (defect == "changed") expected[0] = expected[0] with { Sha256 = new string('b', 64) };
        if (defect == "missing") expected.Clear();
        if (defect == "extra") expected.Add(new("002_reviewed.sql", new string('b', 64)));
        Assert.Throws<JsonException>(() => KrptSchemaMigrationAdapter.ReadResult(Evidence(), Now, expected));
    }

    [Fact]
    public void Accepts_evidence_matching_the_host_reviewed_batch()
    {
        KrptSchemaMigrationScript[] expected = [new("001_reviewed.sql", new string('a', 64))];
        var result = KrptSchemaMigrationAdapter.ReadResult(Evidence(), Now, expected);
        Assert.Equal(expected, result.Scripts);
        Assert.Equal("PARSED_ONLY", result.Status);
    }

    [Theory]
    [InlineData("2026-09-14T11:54:59Z")]
    [InlineData("2026-09-14T12:00:01Z")]
    [InlineData("2026-09-14T13:00:00+01:00")]
    public void Rejects_stale_future_or_non_utc_evidence(string timestamp) =>
        Assert.Throws<JsonException>(() => KrptSchemaMigrationAdapter.ReadResult(Evidence(timestamp: timestamp), Now));

    [Theory]
    [InlineData("{}")]
    [InlineData("[]")]
    [InlineData("null")]
    [InlineData("{\"status\":\"PARSED_ONLY\",\"status\":\"BATCH_COMMITTED\"}")]
    public void Rejects_missing_or_duplicate_fields(string json) =>
        Assert.Throws<JsonException>(() => KrptSchemaMigrationAdapter.ReadResult(json, Now));

    [Theory]
    [InlineData("source", "untrusted")]
    [InlineData("correlationId", "not-a-uuid")]
    [InlineData("causationId", "unbound")]
    [InlineData("eventType", "migration.batch.failed")]
    public void Rejects_wrong_native_provenance(string name, string value)
    {
        var json = System.Text.Json.Nodes.JsonNode.Parse(Evidence())!;
        json[name] = value;
        Assert.Throws<JsonException>(() => KrptSchemaMigrationAdapter.ReadResult(json.ToJsonString(), Now));
    }

    [Theory]
    [InlineData("timestamp")]
    [InlineData("hash")]
    [InlineData("path")]
    [InlineData("duplicate")]
    [InlineData("empty")]
    [InlineData("missing")]
    public void Rejects_malformed_or_incomplete_evidence(string defect)
    {
        var json = System.Text.Json.Nodes.JsonNode.Parse(Evidence())!;
        switch (defect)
        {
            case "timestamp": json["timestampUtc"] = 123; break;
            case "hash": json["scripts"]![0]!["sha256"] = "not-a-checksum"; break;
            case "path": json["scripts"]![0]!["name"] = "../private.sql"; break;
            case "duplicate": json["scripts"]!.AsArray().Add(json["scripts"]![0]!.DeepClone()); break;
            case "empty": json["scripts"] = new System.Text.Json.Nodes.JsonArray(); break;
            case "missing": json.AsObject().Remove("databaseAccessed"); break;
        }
        Assert.Throws<JsonException>(() => KrptSchemaMigrationAdapter.ReadResult(json.ToJsonString(), Now));
    }

    [Fact]
    public void Catalog_remains_operator_high_observe_and_has_no_execution_runbook()
    {
        var spec = KrptConformanceTests.LoadRegistry().Get(KrptSchemaMigrationAdapter.Id);
        Assert.Equal(KrptExecutionMode.Observe, spec.Mode);
        Assert.Equal(KrptAuthorization.Operator, spec.Authorization);
        Assert.Equal(KrptRisk.High, spec.Risk);
        Assert.Null(spec.RunbookId);
    }

    [Fact]
    public async Task Dispatching_the_observe_declared_migration_command_is_refused_by_the_catalog()
    {
        using var fixture = new ReviewFixture();
        var sink = new Sink();
        var dispatcher = new KrptDispatcher(KrptConformanceTests.LoadRegistry(), [fixture.Adapter(sink)]);

        var result = await dispatcher.DispatchAsync(fixture.Envelope);

        // The catalog declares this command OBSERVE, so no caller-selected mode may run it. The
        // parse-only review itself stays covered by the direct handler tests below.
        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.ObserveMode, result.Refusal);
        Assert.Empty(sink.Records);
    }

    [Fact]
    public async Task Real_runner_parses_only_and_preserves_native_checksum_and_audit_context()
    {
        using var fixture = new ReviewFixture();
        var sink = new Sink();

        var result = await fixture.Adapter(sink).HandleAsync(fixture.Envelope);

        Assert.True(result.Executed, result.Detail);
        var parsed = JsonSerializer.Deserialize<KrptSchemaMigrationResult>(result.Detail!)!;
        Assert.Equal("PARSED_ONLY", parsed.Status);
        Assert.False(parsed.DatabaseAccessed);
        Assert.False(parsed.DataParityVerified);
        Assert.Equal(Convert.ToHexStringLower(System.Security.Cryptography.SHA256.HashData(File.ReadAllBytes(fixture.SqlPath))),
            Assert.Single(parsed.Scripts).Sha256);
        Assert.Equal(new[] { "PARSING", "PARSED_ONLY" }, sink.Records.Select(record => record.Status));
        Assert.All(sink.Records, record =>
        {
            Assert.Equal(fixture.Envelope.CorrelationId, record.CorrelationId);
            Assert.Equal(fixture.Envelope.CausationId, record.CausationId);
            Assert.Equal(fixture.Envelope.OrganizationId, record.OrganizationId);
            Assert.Equal(fixture.Envelope.EntityId, record.EntityId);
            Assert.Equal(fixture.Envelope.SourceEventId, record.SourceEventId);
        });
        Assert.DoesNotContain(fixture.DirectoryPath, result.Detail);
    }

    [Fact]
    public async Task Real_runner_rejects_invalid_sql_without_exposing_script_or_paths()
    {
        using var fixture = new ReviewFixture();
        File.WriteAllText(fixture.SqlPath, "PRIVATE_SQL_MUST_NOT_ESCAPE ?!?!");
        var sink = new Sink();
        var result = await fixture.Adapter(sink).HandleAsync(fixture.Envelope);
        Assert.False(result.Executed);
        var failure = JsonSerializer.Deserialize<KrptSchemaMigrationFailure>(result.Detail!)!;
        Assert.Equal("FAILED", failure.Status);
        Assert.Equal("ParseError", failure.ErrorType);
        Assert.Null(failure.DatabaseAccessed);
        Assert.False(failure.DataParityVerified);
        Assert.Equal("krpt.schema.migration.failed", sink.Records[^1].EventType);
        Assert.DoesNotContain("PRIVATE_SQL", result.Detail + JsonSerializer.Serialize(sink.Records));
    }

    /// <summary>
    /// The fixture's precondition proves the configured interpreter can import the runner's
    /// dependencies, but it probes with the ambient environment; the adapter runs the migrator with
    /// that environment stripped. This covers the gap - any interpreter that cannot produce
    /// evidence must be reported as a runner fault rather than as bad runner output.
    /// The dry run needs no third-party package (pyodbc is imported lazily, only to connect), so a
    /// bare venv alone can run it. A start-up hook makes this one die before the runner loads,
    /// the same shape as a relocated CPython printing its path-configuration dump.
    /// </summary>
    [Fact]
    public async Task An_interpreter_that_cannot_run_the_runner_is_named_and_leaks_nothing()
    {
        using var fixture = new ReviewFixture();
        File.WriteAllText(fixture.SqlPath, "PRIVATE_SQL_MUST_NOT_ESCAPE ?!?!");
        // Outside the migration path: anything under it is scanned as migration content.
        var bare = Path.Combine(Path.GetTempPath(), "krpt-bare-python-" + Guid.NewGuid());
        try
        {
            using (var build = System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo(
                fixture.Python, ["-m", "venv", "--without-pip", bare]) { UseShellExecute = false })!)
            {
                await build.WaitForExitAsync();
                Assert.Equal(0, build.ExitCode);
            }

            // Linux venvs expose site-packages twice (lib64 is a symlink to lib); either path works.
            var sitePackages = Directory.GetDirectories(bare, "site-packages", SearchOption.AllDirectories)
                .OrderBy(path => path, StringComparer.Ordinal).First();
            File.WriteAllText(Path.Combine(sitePackages, "krpt_broken_interpreter.pth"),
                "import sys; sys.stderr.write('Fatal Python error: interpreter start-up failed\\n'); sys.exit(1)\n");

            var python = Path.GetFullPath(Path.Combine(
                bare, OperatingSystem.IsWindows() ? "Scripts/python.exe" : "bin/python"));
            var sink = new Sink();
            var result = await new KrptSchemaMigrationAdapter(
                fixture.Envelope, fixture.Input with { PythonExecutable = python },
                sink, TimeSpan.FromSeconds(30)).HandleAsync(fixture.Envelope);

            // Previously this surfaced only as a JsonException naming the first character of
            // whatever the interpreter printed instead of evidence.
            Assert.False(result.Executed);
            Assert.Equal("PARSER_OR_AUDIT_FAILED", result.Detail);
            Assert.DoesNotContain("PRIVATE_SQL", JsonSerializer.Serialize(sink.Records), StringComparison.Ordinal);
        }
        finally
        {
            if (Directory.Exists(bare)) Directory.Delete(bare, recursive: true);
        }
    }

    [Theory]
    [InlineData(KrptExecutionMode.Observe)]
    [InlineData(KrptExecutionMode.Propose)]
    [InlineData(KrptExecutionMode.ControlledExecution)]
    [InlineData(KrptExecutionMode.LiveExecution)]
    public async Task Other_modes_never_start_runner(KrptExecutionMode mode)
    {
        using var fixture = new ReviewFixture();
        var envelope = fixture.Envelope with { ExecutionMode = mode };
        var sink = new Sink();
        var result = await fixture.Adapter(sink, envelope).HandleAsync(envelope);
        Assert.False(result.Executed);
        Assert.Equal("UNSUPPORTED_MODE", Assert.Single(sink.Records).Status);
    }

    [Theory]
    [InlineData("tenant")]
    [InlineData("entity")]
    [InlineData("source")]
    [InlineData("actor")]
    public async Task Does_not_accept_an_envelope_from_another_host_context(string field)
    {
        using var fixture = new ReviewFixture();
        var envelope = field switch
        {
            "tenant" => fixture.Envelope with { OrganizationId = "other" },
            "entity" => fixture.Envelope with { EntityId = "other" },
            "source" => fixture.Envelope with { SourceSystem = "other" },
            _ => fixture.Envelope with { ActorId = "other" },
        };
        var sink = new Sink();
        var result = await fixture.Adapter(sink).HandleAsync(envelope);
        Assert.False(result.Executed);
        Assert.Equal("INVALID_ENVELOPE", Assert.Single(sink.Records).Status);
    }

    [Fact]
    public async Task Cancel_after_started_audits_with_independent_token_without_starting_runner()
    {
        using var fixture = new ReviewFixture();
        using var cancellation = new CancellationTokenSource();
        var sink = new Sink { OnPublish = audit => { if (audit.Status == "PARSING") cancellation.Cancel(); } };
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => fixture.Adapter(sink).HandleAsync(fixture.Envelope, cancellation.Token));
        Assert.Equal(new[] { "PARSING", "CANCELLED" }, sink.Records.Select(record => record.Status));
    }

    [Fact]
    public async Task Audit_failure_never_becomes_success_and_does_not_expose_transport_details()
    {
        using var fixture = new ReviewFixture();
        var exception = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            fixture.Adapter(new Sink { Fail = true }).HandleAsync(fixture.Envelope));
        Assert.DoesNotContain("private-", exception.ToString());
        Assert.Null(exception.InnerException);
    }

    [Fact]
    public async Task Deadline_during_start_audit_prevents_process_launch_and_emits_timeout()
    {
        using var fixture = new ReviewFixture();
        var sink = new Sink { BlockStarted = true };
        var adapter = new KrptSchemaMigrationAdapter(fixture.Envelope, fixture.Input, sink, TimeSpan.FromMilliseconds(50));
        var result = await adapter.HandleAsync(fixture.Envelope);
        Assert.False(result.Executed);
        Assert.Equal("TIMED_OUT", result.Detail);
        Assert.Equal(new[] { "PARSING", "TIMED_OUT" }, sink.Records.Select(record => record.Status));
    }

    [Fact]
    public async Task Stale_host_context_is_rejected_even_when_bound_to_the_adapter()
    {
        using var fixture = new ReviewFixture();
        var envelope = fixture.Envelope with { CreatedAt = DateTimeOffset.UtcNow.AddMinutes(-6) };
        var sink = new Sink();
        var result = await fixture.Adapter(sink, envelope).HandleAsync(envelope);
        Assert.False(result.Executed);
        Assert.Equal("INVALID_ENVELOPE", Assert.Single(sink.Records).Status);
    }

    [Fact]
    public async Task Duplicate_parse_reviews_have_no_database_side_effect_and_stable_hashes()
    {
        using var fixture = new ReviewFixture();
        var first = await fixture.Adapter(new Sink()).HandleAsync(fixture.Envelope);
        var second = await fixture.Adapter(new Sink()).HandleAsync(fixture.Envelope);
        Assert.True(first.Executed, first.Detail);
        Assert.True(second.Executed, second.Detail);
        var firstResult = JsonSerializer.Deserialize<KrptSchemaMigrationResult>(first.Detail!)!;
        var secondResult = JsonSerializer.Deserialize<KrptSchemaMigrationResult>(second.Detail!)!;
        Assert.Equal(firstResult.Scripts, secondResult.Scripts);
        Assert.False(firstResult.DatabaseAccessed);
        Assert.False(secondResult.DatabaseAccessed);
    }

    [Fact]
    public async Task Changed_scripts_after_host_binding_are_rejected_before_process_launch()
    {
        using var fixture = new ReviewFixture();
        var sink = new Sink();
        var adapter = fixture.Adapter(sink);
        File.WriteAllText(fixture.SqlPath, "CREATE TABLE changed_after_review (id bigint);\n");
        var result = await adapter.HandleAsync(fixture.Envelope);
        Assert.False(result.Executed);
        Assert.Equal("INVALID_RUNNER_EVIDENCE", result.Detail);
        Assert.Equal(new[] { "PARSING", "INVALID_RUNNER_EVIDENCE" }, sink.Records.Select(record => record.Status));
    }

    private static string FailureEvidence() => JsonSerializer.Serialize(new
    {
        status = "FAILED", eventType = "migration.batch.failed", source = "korenet-sql-migrations",
        severity = "HIGH", dataParityVerified = false, errorType = "ParseError", sqlState = (string?)null,
        correlationId = "29d9d07b-9aec-45d6-906e-54c83b30e922", causationId = "29d9d07b-9aec-45d6-906e-54c83b30e922",
        timestampUtc = Now.ToString("O"),
    });

    [Fact]
    public void Preserves_native_failure_without_inventing_counts_or_database_access()
    {
        var failure = KrptSchemaMigrationAdapter.ReadFailure(FailureEvidence(), Now);
        Assert.Equal("FAILED", failure.Status);
        Assert.Equal("ParseError", failure.ErrorType);
        Assert.Null(failure.SqlState);
        Assert.Null(failure.DatabaseAccessed);
        Assert.False(failure.DataParityVerified);
        Assert.Equal(failure.RunnerCorrelationId, failure.RunnerCausationId);
    }

    [Theory]
    [InlineData("source", "untrusted")]
    [InlineData("eventType", "migration.batch.result")]
    [InlineData("status", "BATCH_COMMITTED")]
    [InlineData("severity", "LOW")]
    [InlineData("correlationId", "missing")]
    [InlineData("causationId", "unbound")]
    [InlineData("timestampUtc", "2026-09-14T11:54:59Z")]
    [InlineData("timestampUtc", "2026-09-14T12:00:01Z")]
    [InlineData("errorType", "private error text")]
    [InlineData("sqlState", "bad")]
    public void Rejects_invalid_native_failure_evidence(string field, string value)
    {
        var json = System.Text.Json.Nodes.JsonNode.Parse(FailureEvidence())!;
        json[field] = value;
        Assert.Throws<JsonException>(() => KrptSchemaMigrationAdapter.ReadFailure(json.ToJsonString(), Now));
    }
}
