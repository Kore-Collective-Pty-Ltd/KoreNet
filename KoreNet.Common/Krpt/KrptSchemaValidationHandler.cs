using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace KoreNet.Common.Krpt;

public sealed record KrptCanonicalCatalogInput(string CatalogJson)
{
    public override string ToString() => nameof(KrptCanonicalCatalogInput);
}

public sealed record KrptSchemaValidationAudit(
    string EventType, string CorrelationId, string? CausationId,
    DateTimeOffset TimestampUtc, string TriggerId, string Status,
    KrptSeverity Severity);

public interface IKrptSchemaValidationAuditSink
{
    Task PublishAsync(KrptSchemaValidationAudit audit, CancellationToken ct);
}

public sealed class KrptSchemaValidationHandler : IKrptTriggerHandler
{
    public const string Id = "KRPT.SCHEMA.VALIDATION";
    public const int MaxCatalogUtf8Bytes = 1024 * 1024;
    private readonly KrptCanonicalCatalogInput _input;
    private readonly IKrptSchemaValidationAuditSink _auditSink;
    private readonly ILogger<KrptSchemaValidationHandler> _logger;

    public KrptSchemaValidationHandler(
        KrptCanonicalCatalogInput input,
        IKrptSchemaValidationAuditSink auditSink,
        ILogger<KrptSchemaValidationHandler> logger)
    {
        ArgumentNullException.ThrowIfNull(input);
        ArgumentNullException.ThrowIfNull(auditSink);
        ArgumentNullException.ThrowIfNull(logger);
        _input = input;
        _auditSink = auditSink;
        _logger = logger;
    }

    public string TriggerId => Id;

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        if (envelope.TriggerId != Id || envelope.Domain != "SYSTEM" ||
            envelope.Kind != KrptKind.Policy || envelope.Boundary != KrptBoundary.InternalTruth ||
            string.IsNullOrWhiteSpace(envelope.CorrelationId) || string.IsNullOrWhiteSpace(envelope.KrptId))
            throw new ArgumentException("Invalid schema validation envelope.", nameof(envelope));

        ct.ThrowIfCancellationRequested();
        try
        {
            return await ValidateAsync(envelope, ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested && envelope.ExecutionMode == KrptExecutionMode.Validate)
        {
            using var auditTimeout = new CancellationTokenSource(TimeSpan.FromSeconds(5));
            try
            {
                await EmitAsync(envelope, "failed", "CANCELLED", KrptSeverity.High, auditTimeout.Token)
                    .WaitAsync(auditTimeout.Token);
            }
            catch (OperationCanceledException) when (auditTimeout.IsCancellationRequested)
            {
                throw new OperationCanceledException("Schema cancellation audit delivery timed out.", ct);
            }
            throw new OperationCanceledException(ct);
        }
    }

    private async Task<KrptDispatchResult> ValidateAsync(KrptEnvelope envelope, CancellationToken ct)
    {
        if (envelope.ExecutionMode != KrptExecutionMode.Validate)
        {
            await EmitAsync(envelope, "refused", "UNSUPPORTED_MODE", KrptSeverity.Medium, ct);
            return KrptDispatchResult.Refuse(Id, envelope.CorrelationId,
                envelope.ExecutionMode == KrptExecutionMode.Observe
                    ? KrptRefusalReason.ObserveMode : KrptRefusalReason.NotAuthorized,
                "Canonical catalog parser validation requires Validate mode.");
        }

        await EmitAsync(envelope, "started", "VALIDATING", KrptSeverity.Info, ct);
        var json = _input.CatalogJson;
        if (string.IsNullOrWhiteSpace(json) || json.Length > MaxCatalogUtf8Bytes)
            return await RefuseAsync(envelope, "INVALID_INPUT", ct);

        int utf8Bytes;
        try
        {
            utf8Bytes = new UTF8Encoding(false, true).GetByteCount(json);
        }
        catch (EncoderFallbackException)
        {
            return await RefuseAsync(envelope, "PARSER_REJECTED", ct);
        }
        if (utf8Bytes > MaxCatalogUtf8Bytes)
            return await RefuseAsync(envelope, "INVALID_INPUT", ct);

        KrptTriggerRegistry registry;
        try
        {
            using var document = JsonDocument.Parse(json);
            ValidateJson(document.RootElement, ct);
            ValidateCatalogProperties(document.RootElement);
            registry = KrptTriggerRegistry.Load(json);
        }
        catch (Exception exception) when (exception is KrptRegistryException or JsonException or InvalidOperationException or ArgumentException)
        {
            return await RefuseAsync(envelope, "PARSER_REJECTED", ct);
        }

        ct.ThrowIfCancellationRequested();
        await EmitAsync(envelope, "completed", "PARSER_ACCEPTED", KrptSeverity.Info, ct);
        return KrptDispatchResult.Ran(Id, envelope.CorrelationId) with
        {
            Detail = Detail("PARSER_ACCEPTED", true, registry.Count),
        };
    }

    private static void ValidateJson(JsonElement element, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        if (element.ValueKind == JsonValueKind.Object)
        {
            var names = new HashSet<string>(StringComparer.Ordinal);
            foreach (var property in element.EnumerateObject())
            {
                if (!names.Add(property.Name))
                    throw new JsonException("Duplicate JSON property.");
                ValidateJson(property.Value, ct);
            }
        }
        else if (element.ValueKind == JsonValueKind.Array)
        {
            foreach (var item in element.EnumerateArray())
                ValidateJson(item, ct);
        }
        else if (element.ValueKind == JsonValueKind.String)
        {
            _ = element.GetString();
        }
    }

    private static void ValidateCatalogProperties(JsonElement root)
    {
        ValidateStrings(root, "schemaVersion");
        if (!root.TryGetProperty("domains", out var domains)) return;
        foreach (var domain in domains.EnumerateArray())
        {
            ValidateStrings(domain, "id", "boundary");
            if (domain.TryGetProperty("requiresExternalAuthority", out var external) &&
                external.ValueKind is not (JsonValueKind.True or JsonValueKind.False))
                throw new JsonException("Invalid boolean property.");
            if (domain.TryGetProperty("defaults", out var defaults))
                ValidateDefaults(defaults);
            if (!domain.TryGetProperty("triggers", out var triggers)) continue;
            foreach (var trigger in triggers.EnumerateArray())
            {
                ValidateDefaults(trigger);
                ValidateStrings(trigger, "id", "runbookId", "approvalPolicyKey", "notes");
                if (!trigger.TryGetProperty("rbacRoles", out var roles)) continue;
                foreach (var role in roles.EnumerateArray())
                    if (role.ValueKind != JsonValueKind.String)
                        throw new JsonException("Invalid role property.");
            }
        }
    }

    private static void ValidateDefaults(JsonElement element) =>
        ValidateStrings(element, "kind", "risk", "authorization", "mode", "boundary",
            "auditClassification", "dataClassification");

    private static void ValidateStrings(JsonElement element, params string[] names)
    {
        if (element.ValueKind != JsonValueKind.Object)
            throw new JsonException("Expected JSON object.");
        foreach (var name in names)
            if (element.TryGetProperty(name, out var value) && value.ValueKind != JsonValueKind.String)
                throw new JsonException("Invalid string property.");
    }

    private async Task<KrptDispatchResult> RefuseAsync(KrptEnvelope envelope, string status, CancellationToken ct)
    {
        await EmitAsync(envelope, "failed", status, KrptSeverity.High, ct);
        return KrptDispatchResult.Refuse(Id, envelope.CorrelationId,
            KrptRefusalReason.EvidenceMismatch, Detail(status, false, null));
    }

    private static string Detail(string status, bool parserAccepted, int? triggerCount) =>
        JsonSerializer.Serialize(new
        {
            scope = "supplied-canonical-krpt-catalog",
            validation = "KrptTriggerRegistry.Load",
            status,
            parserAccepted,
            triggerCount,
            authenticityVerified = false,
            fullJsonSchemaValidated = false,
            implementationVerified = false,
            provenance = "caller-supplied-unverified",
        });

    private async Task EmitAsync(
        KrptEnvelope envelope, string phase, string status, KrptSeverity severity, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        var audit = new KrptSchemaValidationAudit($"krpt.schema.validation.{phase}",
            envelope.CorrelationId, envelope.CausationId, DateTimeOffset.UtcNow, Id, status, severity);
        var loggingFailed = false;
        try
        {
            _logger.LogInformation("{KrptSchemaValidationAudit}", JsonSerializer.Serialize(audit));
        }
        catch (Exception)
        {
            loggingFailed = true;
            audit = audit with
            {
                EventType = "krpt.schema.validation.failed",
                Status = "LOGGING_FAILED",
                Severity = KrptSeverity.High,
            };
        }
        try
        {
            await _auditSink.PublishAsync(audit, ct).WaitAsync(ct);
            ct.ThrowIfCancellationRequested();
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        catch (Exception)
        {
            try
            {
                _logger.LogError("{KrptSchemaValidationAudit}", JsonSerializer.Serialize(audit with
                {
                    EventType = "krpt.schema.validation.audit_failed",
                    Status = "AUDIT_UNAVAILABLE",
                    Severity = KrptSeverity.High,
                }));
            }
            catch (Exception)
            {
                throw new InvalidOperationException("Schema validation audit delivery and logging failed.");
            }
            throw new InvalidOperationException("Schema validation audit delivery failed.");
        }
        if (loggingFailed)
            throw new InvalidOperationException("Schema validation audit logging failed.");
    }
}