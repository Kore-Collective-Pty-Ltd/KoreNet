using System.Diagnostics;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptSchemaMigrationInput(
    string PythonExecutable, string RunnerPath, string MigrationPath, string ExpectedDatabase)
{
    public override string ToString() => nameof(KrptSchemaMigrationInput);
}

public sealed record KrptSchemaMigrationScript(string Name, string Sha256);

public sealed record KrptSchemaMigrationResult(
    string Status, bool DatabaseAccessed, bool DataParityVerified,
    string RunnerCorrelationId, string RunnerCausationId, DateTimeOffset RunnerTimestampUtc,
    IReadOnlyList<KrptSchemaMigrationScript> Scripts);

public sealed record KrptSchemaMigrationFailure(
    string Status, bool? DatabaseAccessed, bool DataParityVerified,
    string RunnerCorrelationId, string RunnerCausationId, DateTimeOffset RunnerTimestampUtc,
    string ErrorType, string? SqlState);

public sealed record KrptSchemaMigrationAudit(
    string EventType, string TriggerId, string KrptId, string CorrelationId,
    string? CausationId, string OrganizationId, string EntityId, string SourceEventId,
    DateTimeOffset TimestampUtc, string Status, KrptSeverity Severity);

public interface IKrptSchemaMigrationAuditSink
{
    Task PublishAsync(KrptSchemaMigrationAudit audit, CancellationToken ct);
}

public sealed class KrptSchemaMigrationAdapter : IKrptTriggerHandler
{
    public const string Id = "KRPT.SCHEMA.MIGRATION";
    public const int MaxOutputCharacters = 1024 * 1024;
    private readonly KrptEnvelope _trustedEnvelope;
    private readonly KrptSchemaMigrationInput _input;
    private readonly IKrptSchemaMigrationAuditSink _audit;
    private readonly TimeProvider _clock;
    private readonly TimeSpan _timeout;
    private readonly IReadOnlyList<KrptSchemaMigrationScript> _reviewedScripts;

    private sealed class RunnerFailure(KrptSchemaMigrationFailure evidence) : Exception("Migration parser reported failure.")
    {
        public KrptSchemaMigrationFailure Evidence { get; } = evidence;
    }

    public KrptSchemaMigrationAdapter(KrptEnvelope trustedEnvelope, KrptSchemaMigrationInput input,
        IKrptSchemaMigrationAuditSink audit, TimeSpan timeout, TimeProvider? clock = null)
    {
        ArgumentNullException.ThrowIfNull(trustedEnvelope);
        ArgumentNullException.ThrowIfNull(input);
        ArgumentNullException.ThrowIfNull(audit);
        if (timeout <= TimeSpan.Zero || timeout > TimeSpan.FromMinutes(5))
            throw new ArgumentOutOfRangeException(nameof(timeout));
        if (!Path.IsPathFullyQualified(input.PythonExecutable) || !File.Exists(input.PythonExecutable) ||
            !Path.IsPathFullyQualified(input.RunnerPath) || !File.Exists(input.RunnerPath) ||
            !Path.IsPathFullyQualified(input.MigrationPath) || !Directory.Exists(input.MigrationPath) ||
            string.IsNullOrWhiteSpace(input.ExpectedDatabase) || input.ExpectedDatabase.Length > 63 ||
            input.ExpectedDatabase.Any(char.IsControl))
            throw new ArgumentException("Host-selected migrator paths and reviewed database are required.", nameof(input));
        _trustedEnvelope = trustedEnvelope;
        _input = input;
        _audit = audit;
        _timeout = timeout;
        _clock = clock ?? TimeProvider.System;
        _reviewedScripts = SnapshotScripts(input.MigrationPath);
    }

    public string TriggerId => Id;

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        if (envelope != _trustedEnvelope || envelope.TriggerId != Id || envelope.Domain != "SYSTEM" ||
            envelope.Kind != KrptKind.Command || envelope.Risk != KrptRisk.High ||
            envelope.Authorization != KrptAuthorization.Operator || envelope.Boundary != KrptBoundary.InternalTruth ||
            envelope.Version != "1.0.0" || envelope.AuditClassification != "OPERATIONAL" ||
            envelope.DataClassification != "INTERNAL" ||
            new[] { envelope.KrptId, envelope.CorrelationId, envelope.IdempotencyKey, envelope.ActorId,
                envelope.OrganizationId, envelope.EntityId, envelope.SourceSystem, envelope.SourceEventId }
                .Any(value => string.IsNullOrWhiteSpace(value) || value.Length > 256 || value.Any(char.IsControl)) ||
            envelope.CreatedAt > _clock.GetUtcNow() || _clock.GetUtcNow() - envelope.CreatedAt > TimeSpan.FromMinutes(5))
        {
            await EmitAsync("refused", "INVALID_ENVELOPE", KrptSeverity.High, ct);
            return KrptDispatchResult.Refuse(Id, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, "Invalid or stale host-bound migration review envelope.");
        }

        if (envelope.ExecutionMode != KrptExecutionMode.Validate)
        {
            await EmitAsync("refused", "UNSUPPORTED_MODE", KrptSeverity.High, ct);
            return KrptDispatchResult.Refuse(Id, envelope.CorrelationId,
                envelope.ExecutionMode == KrptExecutionMode.Observe ? KrptRefusalReason.ObserveMode : KrptRefusalReason.NotAuthorized,
                "Only explicit parser validation is supported. No migration execution is authorized.");
        }

        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(_timeout);
        try
        {
            await EmitAsync("started", "PARSING", KrptSeverity.Info, deadline.Token);
            var result = await ParseAsync(deadline.Token);
            await EmitAsync("completed", result.Status, KrptSeverity.Info, deadline.Token);
            return KrptDispatchResult.Ran(Id, envelope.CorrelationId) with
            {
                Detail = JsonSerializer.Serialize(result),
            };
        }
        catch (Exception exception)
        {
            var status = ct.IsCancellationRequested ? "CANCELLED" : deadline.IsCancellationRequested ? "TIMED_OUT" :
                exception is RunnerFailure ? "FAILED" : exception is JsonException ? "INVALID_RUNNER_EVIDENCE" : "PARSER_OR_AUDIT_FAILED";
            using var auditDeadline = new CancellationTokenSource(TimeSpan.FromSeconds(5));
            try
            {
                await EmitAsync("failed", status, KrptSeverity.High, auditDeadline.Token);
            }
            catch (Exception)
            {
                throw new InvalidOperationException("Migration review failed; audit delivery is unconfirmed. Do not replay execution.");
            }
            if (ct.IsCancellationRequested) throw new OperationCanceledException("Migration review cancelled.", ct);
            var detail = status == "FAILED" && exception is RunnerFailure failure
                ? JsonSerializer.Serialize(failure.Evidence) : status;
            return KrptDispatchResult.Refuse(Id, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch, detail);
        }
    }

    private async Task<KrptSchemaMigrationResult> ParseAsync(CancellationToken ct)
    {
        MatchScripts(SnapshotScripts(_input.MigrationPath), _reviewedScripts);
        var start = new ProcessStartInfo(_input.PythonExecutable)
        {
            UseShellExecute = false, RedirectStandardOutput = true, RedirectStandardError = true,
            CreateNoWindow = true, WorkingDirectory = Path.GetDirectoryName(_input.RunnerPath)!,
            StandardOutputEncoding = Encoding.UTF8, StandardErrorEncoding = Encoding.UTF8,
        };
        foreach (var argument in new[] { "-I", _input.RunnerPath, "--migration-path", _input.MigrationPath,
                     "--expected-database", _input.ExpectedDatabase, "--dry-run" })
            start.ArgumentList.Add(argument);
        // Deny-by-default: the migrator inherits nothing it was not given. The POSIX entries are
        // interpreter bootstrap, not configuration - a relocated CPython (a CI tool cache, or any
        // --enable-shared build outside the default prefix) cannot find libpython or its stdlib
        // without them, and prints "Python path configuration:" to stderr instead of evidence.
        // LD_PRELOAD and PYTHONPATH stay out: both are code-injection vectors into the review.
        var allowedEnvironment = new HashSet<string>(
            ["SystemRoot", "WINDIR", "TEMP", "TMP", "LANG", "LC_ALL", "LD_LIBRARY_PATH", "PYTHONHOME"],
            StringComparer.OrdinalIgnoreCase);
        foreach (var name in start.Environment.Keys.Where(name => !allowedEnvironment.Contains(name)).ToArray())
            start.Environment.Remove(name);
        using var process = new Process { StartInfo = start };
        ct.ThrowIfCancellationRequested();
        if (!process.Start()) throw new InvalidOperationException("Migrator process could not start.");
        using var stop = ct.Register(() => Stop(process));
        var output = ReadBoundedAsync(process.StandardOutput, process, ct);
        var error = ReadBoundedAsync(process.StandardError, process, ct);
        try
        {
            await Task.WhenAll(output, error, process.WaitForExitAsync(ct));
            ct.ThrowIfCancellationRequested();
            var standardError = await error;
            if (process.ExitCode == 1 && string.IsNullOrWhiteSpace(await output))
            {
                if (!IsEvidence(standardError)) throw new InvalidOperationException(RunnerFault);
                throw new RunnerFailure(ReadFailure(standardError, _clock.GetUtcNow()));
            }
            if (!string.IsNullOrWhiteSpace(standardError) && !IsEvidence(standardError))
                throw new InvalidOperationException(RunnerFault);
            if (process.ExitCode != 0 || !string.IsNullOrWhiteSpace(standardError))
                throw new InvalidOperationException("Migration parser failed.");
            var result = ReadResult(await output, _clock.GetUtcNow(), _reviewedScripts);
            MatchScripts(SnapshotScripts(_input.MigrationPath), _reviewedScripts);
            return result;
        }
        finally
        {
            Stop(process);
        }
    }

    private static void Stop(Process process)
    {
        try { if (!process.HasExited) process.Kill(entireProcessTree: true); }
        catch (InvalidOperationException) { }
    }

    /// <summary>
    /// The runner reports both success and failure as a JSON object; anything else came from the
    /// interpreter rather than the review - a traceback, or the "Python path configuration" dump a
    /// relocated CPython emits when it cannot find its stdlib. Distinguishing the two structurally
    /// beats matching on message text, which differs by platform and Python version.
    /// </summary>
    private static bool IsEvidence(string standardError) =>
        standardError.AsSpan().TrimStart().StartsWith("{");

    /// <summary>
    /// Constant text: the runner's output can never reach a message or an audit record, because a
    /// parse error quotes the SQL under review and that SQL is what this adapter exists to contain.
    /// Without this the fault surfaced only as a JsonException naming its first character.
    /// </summary>
    private const string RunnerFault =
        "Migration parser failed: the runner produced no evidence. Check that the configured " +
        "interpreter starts and can import the runner's dependencies.";

    private static async Task<string> ReadBoundedAsync(StreamReader reader, Process process, CancellationToken ct)
    {
        var result = new StringBuilder();
        var buffer = new char[4096];
        while (true)
        {
            var count = await reader.ReadAsync(buffer.AsMemory(), ct);
            if (count == 0) return result.ToString();
            if (result.Length + count > MaxOutputCharacters)
            {
                Stop(process);
                throw new InvalidOperationException("Migrator output exceeds review limit.");
            }
            result.Append(buffer, 0, count);
        }
    }

    public static KrptSchemaMigrationResult ReadResult(string json, DateTimeOffset now,
        IReadOnlyList<KrptSchemaMigrationScript>? reviewedScripts = null)
    {
        if (string.IsNullOrWhiteSpace(json) || json.Length > MaxOutputCharacters)
            throw new JsonException("Invalid migration evidence size.");
        using var document = JsonDocument.Parse(json);
        var root = document.RootElement;
        CheckObject(root);
        if (Text(root, "status") != "PARSED_ONLY" || Text(root, "eventType") != "migration.batch.result" ||
            Text(root, "source") != "korenet-postgres-migrations" || Text(root, "severity") != "LOW" ||
            !root.TryGetProperty("databaseAccessed", out var database) || database.ValueKind != JsonValueKind.False ||
            !root.TryGetProperty("dataParityVerified", out var parity) || parity.ValueKind != JsonValueKind.False ||
            !Guid.TryParse(Text(root, "correlationId"), out _) ||
            Text(root, "causationId") != Text(root, "correlationId") ||
            !root.TryGetProperty("timestampUtc", out var timestamp) || timestamp.ValueKind != JsonValueKind.String ||
            !timestamp.TryGetDateTimeOffset(out var observed) ||
            observed.Offset != TimeSpan.Zero || observed > now || now - observed > TimeSpan.FromMinutes(5) ||
            !root.TryGetProperty("scripts", out var scripts) || scripts.ValueKind != JsonValueKind.Array ||
            scripts.GetArrayLength() is < 1 or > 4096)
            throw new JsonException("Runner did not provide current parse-only evidence.");
        var items = new List<KrptSchemaMigrationScript>();
        var names = new HashSet<string>(StringComparer.Ordinal);
        foreach (var script in scripts.EnumerateArray())
        {
            CheckObject(script);
            var name = Text(script, "name");
            var hash = Text(script, "sha256");
            if (name.Length > 255 || name.IndexOfAny(['/', '\\', ':']) >= 0 || name.Any(char.IsControl) ||
                !name.EndsWith(".sql", StringComparison.Ordinal) || !names.Add(name) || hash.Length != 64 ||
                hash.Any(character => !char.IsAsciiHexDigit(character) || char.IsUpper(character)))
                throw new JsonException("Invalid migration script evidence.");
            items.Add(new(name, hash));
        }
        if (reviewedScripts is not null) MatchScripts(items, reviewedScripts);
        return new("PARSED_ONLY", false, false, Text(root, "correlationId"), Text(root, "causationId"), observed, items);
    }

    private static IReadOnlyList<KrptSchemaMigrationScript> SnapshotScripts(string directory)
    {
        var paths = Directory.EnumerateFiles(directory, "*.sql").Take(4097).ToArray();
        if (paths.Length is < 1 or > 4096)
            throw new ArgumentException("A bounded, nonempty reviewed migration batch is required.");
        return paths.Select(path =>
        {
            using var stream = File.OpenRead(path);
            return new KrptSchemaMigrationScript(Path.GetFileName(path), Convert.ToHexStringLower(SHA256.HashData(stream)));
        }).ToArray();
    }

    public static KrptSchemaMigrationFailure ReadFailure(string json, DateTimeOffset now)
    {
        if (string.IsNullOrWhiteSpace(json) || json.Length > MaxOutputCharacters)
            throw new JsonException("Invalid migration failure evidence size.");
        using var document = JsonDocument.Parse(json);
        var root = document.RootElement;
        CheckObject(root);
        if (Text(root, "status") != "FAILED" || Text(root, "eventType") != "migration.batch.failed" ||
            Text(root, "source") != "korenet-postgres-migrations" || Text(root, "severity") != "HIGH" ||
            !root.TryGetProperty("dataParityVerified", out var parity) || parity.ValueKind != JsonValueKind.False ||
            !Guid.TryParse(Text(root, "correlationId"), out _) ||
            Text(root, "causationId") != Text(root, "correlationId") ||
            !root.TryGetProperty("timestampUtc", out var timestamp) || timestamp.ValueKind != JsonValueKind.String ||
            !timestamp.TryGetDateTimeOffset(out var observed) || observed.Offset != TimeSpan.Zero ||
            observed > now || now - observed > TimeSpan.FromMinutes(5) ||
            !root.TryGetProperty("sqlState", out var sqlState) ||
            sqlState.ValueKind is not (JsonValueKind.Null or JsonValueKind.String))
            throw new JsonException("Runner did not provide current migration failure evidence.");
        var errorType = Text(root, "errorType");
        var code = sqlState.ValueKind == JsonValueKind.String ? sqlState.GetString() : null;
        if (errorType.Length > 128 || !char.IsAsciiLetter(errorType[0]) ||
            errorType.Any(character => !char.IsAsciiLetterOrDigit(character) && character != '_') ||
            code is not null && (code.Length != 5 || code.Any(character =>
                !char.IsAsciiDigit(character) && character is not (>= 'A' and <= 'Z'))))
            throw new JsonException("Invalid migration failure classification.");
        return new("FAILED", null, false, Text(root, "correlationId"), Text(root, "causationId"), observed, errorType, code);
    }

    private static void MatchScripts(IReadOnlyList<KrptSchemaMigrationScript> actual,
        IReadOnlyList<KrptSchemaMigrationScript> expected)
    {
        if (expected.Count == 0 || actual.Count != expected.Count ||
            actual.Distinct().Count() != actual.Count || expected.Distinct().Count() != expected.Count ||
            !actual.ToHashSet().SetEquals(expected))
            throw new JsonException("Migration evidence does not match the host-reviewed batch.");
    }

    private static void CheckObject(JsonElement element)
    {
        if (element.ValueKind != JsonValueKind.Object ||
            element.EnumerateObject().Select(property => property.Name).Distinct(StringComparer.Ordinal).Count() !=
            element.EnumerateObject().Count())
            throw new JsonException("Invalid migration evidence object.");
    }

    private static string Text(JsonElement element, string name) =>
        element.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.String &&
        !string.IsNullOrWhiteSpace(value.GetString()) ? value.GetString()! : throw new JsonException("Missing migration evidence field.");

    private Task EmitAsync(string phase, string status, KrptSeverity severity, CancellationToken ct) =>
        _audit.PublishAsync(new($"krpt.schema.migration.{phase}", Id, _trustedEnvelope.KrptId,
            _trustedEnvelope.CorrelationId, _trustedEnvelope.CausationId, _trustedEnvelope.OrganizationId!,
            _trustedEnvelope.EntityId!, _trustedEnvelope.SourceEventId!, _clock.GetUtcNow(), status, severity), ct).WaitAsync(ct);
}
