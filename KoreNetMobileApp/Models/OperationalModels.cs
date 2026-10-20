using System.Text.Json;
using System.Text.Json.Serialization;

namespace KoreNetMobileApp.Models;

/// <summary>
/// Remote feature-flag / remote-config envelope from GET /api/v1/mobile/config
/// (route verified 401 = auth-gated, 2026-10-03). Wire shape unverified until an
/// authenticated run — tolerant fields plus extension data; a missing flag is
/// absent, never fabricated as on.
/// </summary>
public sealed class MobileConfigResponse
{
    [JsonPropertyName("featureFlags")]
    public Dictionary<string, bool> FeatureFlags { get; set; } = new(StringComparer.OrdinalIgnoreCase);

    [JsonPropertyName("minAppVersion")]
    public string? MinAppVersion { get; set; }

    [JsonPropertyName("maintenanceMode")]
    public bool? MaintenanceMode { get; set; }

    [JsonPropertyName("maintenanceMessage")]
    public string? MaintenanceMessage { get; set; }

    [JsonExtensionData]
    public Dictionary<string, JsonElement>? Extra { get; set; }
}

/// <summary>
/// Device enrolment request for POST /api/v1/devices/enroll (route verified
/// 401 = auth-gated). Enrolment is what provisions the device LICK signing key —
/// until it succeeds, LICK-protected mutations fail closed by design.
/// </summary>
public sealed class DeviceEnrolmentRequest
{
    [JsonPropertyName("deviceId")] public string DeviceId { get; set; } = string.Empty;
    [JsonPropertyName("platform")] public string Platform { get; set; } = "android";
    [JsonPropertyName("publicKey")] public string? PublicKey { get; set; }
    [JsonPropertyName("integritySignals")] public Dictionary<string, string>? IntegritySignals { get; set; }
}

public sealed class DeviceEnrolmentResponse
{
    [JsonPropertyName("enrolled")] public bool? Enrolled { get; set; }
    [JsonPropertyName("deviceId")] public string? DeviceId { get; set; }
    [JsonPropertyName("lickKeyId")] public string? LickKeyId { get; set; }

    /// <summary>Device-bound LICK HMAC key — returned ONCE at enrolment; the
    /// status endpoint exposes only <see cref="LickKeyId"/>. Consumed by
    /// <c>SecureLickKeyProvider.ProvisionAsync</c>, never logged.</summary>
    [JsonPropertyName("lickKey")] public string? LickKey { get; set; }

    [JsonPropertyName("status")] public string? Status { get; set; }

    [JsonExtensionData]
    public Dictionary<string, JsonElement>? Extra { get; set; }
}

/// <summary>A server-side notification (GET /api/v1/notifications — 401 gated).</summary>
public sealed class KoreNotification
{
    [JsonPropertyName("id")] public string Id { get; set; } = string.Empty;
    [JsonPropertyName("kind")] public string? Kind { get; set; }
    [JsonPropertyName("title")] public string? Title { get; set; }
    [JsonPropertyName("body")] public string? Body { get; set; }
    [JsonPropertyName("severity")] public string? Severity { get; set; }
    [JsonPropertyName("subjectRef")] public string? SubjectRef { get; set; }
    [JsonPropertyName("read")] public bool Read { get; set; }
    [JsonPropertyName("createdAt")] public DateTimeOffset? CreatedAt { get; set; }

    [JsonExtensionData]
    public Dictionary<string, JsonElement>? Extra { get; set; }
}

/// <summary>Push-token registration for POST /api/v1/push/register (401 gated).</summary>
public sealed class PushRegistration
{
    [JsonPropertyName("deviceId")] public string DeviceId { get; set; } = string.Empty;
    [JsonPropertyName("platform")] public string Platform { get; set; } = "android";
    [JsonPropertyName("token")] public string Token { get; set; } = string.Empty;
}

/// <summary>
/// Cross-module workflow execution — POST /api/v1/workflows/execute (401 gated).
/// State-changing orchestration: always idempotency-scoped and LICK-signed.
/// </summary>
public sealed class WorkflowExecutionRequest
{
    [JsonPropertyName("workflowId")] public string WorkflowId { get; set; } = string.Empty;
    [JsonPropertyName("parameters")] public Dictionary<string, string>? Parameters { get; set; }
}

public sealed class WorkflowExecutionResult
{
    [JsonPropertyName("executionId")] public string? ExecutionId { get; set; }
    [JsonPropertyName("workflowId")] public string? WorkflowId { get; set; }
    [JsonPropertyName("status")] public string? Status { get; set; }
    [JsonPropertyName("correlationId")] public string? CorrelationId { get; set; }

    [JsonExtensionData]
    public Dictionary<string, JsonElement>? Extra { get; set; }
}

// ---------- Sentinel / tenant-portal host (sentinelapi.korenet.cloud) ----------

/// <summary>
/// A Sentinel/tenant-portal event from GET /api/sentinel/events on the
/// sentinelapi.* host. The route exists (500 on anonymous probe — auth or
/// parameter dependent). Fields are tolerant: the wire shape is unverified
/// until an authenticated run.
/// </summary>
public sealed class SentinelEvent
{
    [JsonPropertyName("id")] public string Id { get; set; } = string.Empty;
    [JsonPropertyName("eventType")] public string? EventType { get; set; }
    [JsonPropertyName("severity")] public string? Severity { get; set; }
    [JsonPropertyName("source")] public string? Source { get; set; }
    [JsonPropertyName("summary")] public string? Summary { get; set; }
    [JsonPropertyName("correlationId")] public string? CorrelationId { get; set; }
    [JsonPropertyName("timestamp")] public DateTimeOffset? Timestamp { get; set; }

    [JsonExtensionData]
    public Dictionary<string, JsonElement>? Extra { get; set; }
}

/// <summary>
/// Generic item from the tenant-portal feeds under
/// /api/v1/tenants/portal/{payments|settlements|deals|proof-of-reserves}/feed.
/// These routes returned 404 on anonymous probe — wired per the published
/// OpenAPI contract but unverified until an authenticated run.
/// </summary>
public sealed class PortalFeedItem
{
    [JsonPropertyName("id")] public string Id { get; set; } = string.Empty;
    [JsonPropertyName("kind")] public string? Kind { get; set; }
    [JsonPropertyName("reference")] public string? Reference { get; set; }
    [JsonPropertyName("summary")] public string? Summary { get; set; }
    [JsonPropertyName("amount")] public decimal? Amount { get; set; }
    [JsonPropertyName("currency")] public string? Currency { get; set; }
    [JsonPropertyName("status")] public string? Status { get; set; }
    [JsonPropertyName("timestamp")] public DateTimeOffset? Timestamp { get; set; }

    [JsonExtensionData]
    public Dictionary<string, JsonElement>? Extra { get; set; }
}

/// <summary>Portal notification item (GET /api/portal/notifications).</summary>
public sealed class PortalNotification
{
    [JsonPropertyName("id")] public string Id { get; set; } = string.Empty;
    [JsonPropertyName("title")] public string? Title { get; set; }
    [JsonPropertyName("body")] public string? Body { get; set; }
    [JsonPropertyName("read")] public bool Read { get; set; }
    [JsonPropertyName("createdAt")] public DateTimeOffset? CreatedAt { get; set; }

    [JsonExtensionData]
    public Dictionary<string, JsonElement>? Extra { get; set; }
}
