using System.Text.Json;
using KoreNet.Approvals.Application.Services;
using KoreNet.Common.Eventing;

namespace KoreNet.Approvals.Host.Services;

/// <summary>
/// Pure routing/deserialization logic for approval messages, extracted from the
/// Service Bus background service so it can be unit-tested without a broker.
/// </summary>
public static class ApprovalMessageDispatcher
{
    public const string ConsumerActor = "servicebus-consumer";

    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web)
    {
        PropertyNameCaseInsensitive = true
    };

    /// <summary>
    /// Routes an <see cref="EventEnvelope"/> to the matching <see cref="IApprovalsService"/> operation.
    /// Returns <c>false</c> when the message type is not recognised (caller should dead-letter).
    /// Throws for malformed payloads / business-rule violations (caller should dead-letter);
    /// throws transient exceptions from the service (caller should abandon).
    /// </summary>
    public static async Task<bool> DispatchAsync(
        string type,
        EventEnvelope envelope,
        IApprovalsService approvals,
        string correlationId,
        CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ArgumentNullException.ThrowIfNull(approvals);

        if (type.Equals(ApprovalMessageTypes.Request, StringComparison.OrdinalIgnoreCase))
        {
            var req = DeserializePayload<ApprovalRequestMessage>(envelope)
                ?? throw new ArgumentException("Empty approval request payload.");
            await approvals.RequestApprovalAsync(
                req.TenantId, req.SubjectType, req.SubjectId, req.PolicyKey, req.RequestedBy,
                req.RequestPayloadJson, correlationId, req.ExpiresAt, ConsumerActor, ct);
            return true;
        }

        if (type.Equals(ApprovalMessageTypes.Approve, StringComparison.OrdinalIgnoreCase))
        {
            var dec = RequireDecision(envelope);
            if (string.IsNullOrWhiteSpace(dec.DecidedBy))
            {
                throw new ArgumentException("Approve message requires 'decidedBy'.");
            }
            await approvals.ApproveAsync(dec.ApprovalId, dec.DecidedBy, dec.Actor ?? ConsumerActor, null, ct);
            return true;
        }

        if (type.Equals(ApprovalMessageTypes.Reject, StringComparison.OrdinalIgnoreCase))
        {
            var dec = RequireDecision(envelope);
            await approvals.RejectAsync(dec.ApprovalId, dec.Actor ?? ConsumerActor, null, ct);
            return true;
        }

        if (type.Equals(ApprovalMessageTypes.Cancel, StringComparison.OrdinalIgnoreCase))
        {
            var dec = RequireDecision(envelope);
            await approvals.CancelAsync(dec.ApprovalId, dec.Actor ?? ConsumerActor, ct);
            return true;
        }

        return false;
    }

    /// <summary>Whether an exception is permanent (dead-letter) rather than transient (abandon/retry).</summary>
    public static bool IsPermanent(Exception ex) =>
        ex is JsonException or ArgumentException or FormatException or InvalidOperationException or KeyNotFoundException;

    private static ApprovalDecisionMessage RequireDecision(EventEnvelope envelope)
    {
        var dec = DeserializePayload<ApprovalDecisionMessage>(envelope)
            ?? throw new ArgumentException("Empty approval decision payload.");
        if (dec.ApprovalId == Guid.Empty)
        {
            throw new ArgumentException("Approval decision message requires a non-empty 'approvalId'.");
        }
        return dec;
    }

    internal static T? DeserializePayload<T>(EventEnvelope envelope)
    {
        if (envelope.Payload is null)
        {
            return default;
        }

        // Payload arrives as a JsonElement after envelope deserialization.
        if (envelope.Payload is JsonElement element)
        {
            return element.Deserialize<T>(JsonOptions);
        }

        var json = JsonSerializer.Serialize(envelope.Payload, JsonOptions);
        return JsonSerializer.Deserialize<T>(json, JsonOptions);
    }
}
