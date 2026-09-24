using System.Security.Cryptography;
using System.Text;
using KoreNet.Approvals.Core.Enums;

namespace KoreNet.Approvals.Host.Services;

/// <summary>
/// Translates a validated <see cref="GraphChangeNotification"/> into an
/// <see cref="ApprovalRequestMessage"/>. All behaviour is driven by
/// <see cref="EventHubIngestorOptions"/> so operators can tune routing without code
/// changes. Returns <c>null</c> when the notification should be ignored.
/// </summary>
public sealed class GraphApprovalMapper
{
    private readonly EventHubIngestorOptions _options;

    public GraphApprovalMapper(EventHubIngestorOptions options)
    {
        _options = options ?? throw new ArgumentNullException(nameof(options));
    }

    public ApprovalRequestMessage? Map(GraphChangeNotification notification)
    {
        ArgumentNullException.ThrowIfNull(notification);

        // changeType filter — only configured change types trigger an approval request.
        if (string.IsNullOrWhiteSpace(notification.ChangeType)
            || !_options.IncludedChangeTypes.Contains(notification.ChangeType, StringComparer.OrdinalIgnoreCase))
        {
            return null;
        }

        var resource = notification.Resource ?? string.Empty;

        return new ApprovalRequestMessage
        {
            TenantId = ResolveTenantId(notification.TenantId),
            SubjectType = ResolveSubjectType(resource),
            SubjectId = DeriveDeterministicGuid(
                !string.IsNullOrEmpty(resource) ? resource : notification.SubscriptionId ?? Guid.NewGuid().ToString()),
            PolicyKey = ResolvePolicyKey(resource, notification.ChangeType),
            RequestedBy = string.IsNullOrEmpty(notification.TenantId)
                ? "msgraph"
                : $"msgraph:{notification.TenantId}",
            RequestPayloadJson = notification.RawJson
        };
    }

    private ApprovalSubjectType ResolveSubjectType(string resource)
    {
        foreach (var (prefix, subjectType) in _options.ResourceSubjectTypeMap)
        {
            if (!string.IsNullOrEmpty(prefix)
                && resource.StartsWith(prefix, StringComparison.OrdinalIgnoreCase))
            {
                return subjectType;
            }
        }
        return _options.DefaultSubjectType;
    }

    private string ResolvePolicyKey(string resource, string changeType)
    {
        // First path segment of the resource, e.g. "teams" from "teams/{id}/channels/...".
        var segment = resource.Split('/', StringSplitOptions.RemoveEmptyEntries).FirstOrDefault();
        var scope = string.IsNullOrEmpty(segment) ? "notification" : segment.ToLowerInvariant();
        return $"{_options.PolicyKeyPrefix}.{scope}.{changeType.ToLowerInvariant()}";
    }

    /// <summary>Graph tenantId is a GUID; fall back to a deterministic derivation if not.</summary>
    private static Guid ResolveTenantId(string? tenantId)
    {
        if (Guid.TryParse(tenantId, out var parsed))
        {
            return parsed;
        }
        return string.IsNullOrEmpty(tenantId) ? Guid.Empty : DeriveDeterministicGuid(tenantId);
    }

    /// <summary>
    /// Stable GUID derived from a string (first 16 bytes of its SHA-256). Deterministic so
    /// retried deliveries of the same Graph resource map to the same approval subject.
    /// </summary>
    public static Guid DeriveDeterministicGuid(string value)
    {
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes(value));
        return new Guid(hash.AsSpan(0, 16));
    }
}
