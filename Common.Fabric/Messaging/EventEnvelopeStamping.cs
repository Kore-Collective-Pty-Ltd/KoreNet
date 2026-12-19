using System;
using System.Text.Json;
using Azure.Messaging.ServiceBus;

namespace Common.Fabric.Messaging
{
    /// <summary>
    /// Shared audit-envelope stamping for every Service Bus publish path. The KoreNet
    /// publication gate (PUB-05) requires receiptId, auditId, correlationId, actorId and a
    /// timestamp on every event; this helper is the single implementation so no publishing
    /// component can forget to stamp. Fields present on the payload are preserved (never
    /// overridden — provenance belongs to the producer); absent fields are minted so the
    /// audit chain is never broken.
    /// </summary>
    public static class EventEnvelopeStamping
    {
        /// <summary>The five audit fields extracted from a payload or minted fresh.</summary>
        public sealed record Stamp(
            string CorrelationId,
            string? CausationId,
            string ActorId,
            string AuditId,
            string ReceiptId);

        /// <summary>
        /// Reads audit fields off <paramref name="payload"/> (serializing it if necessary) and
        /// mints any that are absent. Never throws: a malformed payload still yields a fully
        /// stamped result so a bad message cannot break the publish path.
        /// </summary>
        /// <param name="payload">The domain payload about to be serialized into the body.</param>
        /// <param name="defaultActorId">
        /// Actor identity to use when the payload carries none — pass the publishing service's
        /// own identity (e.g. <c>service:korenet-api</c>). The <c>KORE_ACTOR_ID</c> environment
        /// variable always wins when set, so deployed pods identify themselves uniformly.
        /// </param>
        public static Stamp ExtractOrMint(object? payload, string defaultActorId)
        {
            string? correlationId = null;
            string? causationId = null;
            string? actorId = null;
            string? auditId = null;
            string? receiptId = null;

            try
            {
                var element = payload is JsonElement je
                    ? je
                    : JsonSerializer.SerializeToElement(payload);

                if (element.ValueKind == JsonValueKind.Object)
                {
                    // Producers serialize both camelCase and PascalCase depending on their
                    // serializer settings — accept either so existing provenance is preserved.
                    static string? Read(JsonElement el, params string[] names)
                    {
                        foreach (var n in names)
                            if (el.TryGetProperty(n, out var v) && v.ValueKind == JsonValueKind.String)
                                return v.GetString();
                        return null;
                    }

                    correlationId = Read(element, "correlationId", "CorrelationId");
                    causationId = Read(element, "causationId", "CausationId");
                    actorId = Read(element, "actorId", "ActorId", "actor", "Actor", "source", "Source");
                    auditId = Read(element, "auditId", "AuditId");
                    receiptId = Read(element, "receiptId", "ReceiptId");
                }
            }
            catch
            {
                // fail open on extraction — the message must still publish, fully minted.
            }

            return new Stamp(
                CorrelationId: string.IsNullOrWhiteSpace(correlationId) ? Guid.NewGuid().ToString() : correlationId!,
                CausationId: causationId,
                ActorId: string.IsNullOrWhiteSpace(actorId)
                    ? Environment.GetEnvironmentVariable("KORE_ACTOR_ID") ?? defaultActorId
                    : actorId!,
                AuditId: string.IsNullOrWhiteSpace(auditId) ? $"aud-{Guid.NewGuid():N}" : auditId!,
                ReceiptId: string.IsNullOrWhiteSpace(receiptId) ? $"rcp-{Guid.NewGuid():N}" : receiptId!);
        }

        /// <summary>
        /// Stamps a <see cref="ServiceBusMessage"/> with the audit envelope: broker
        /// <c>CorrelationId</c> plus application properties <c>correlationId</c>,
        /// <c>actorId</c>, <c>auditId</c>, <c>receiptId</c>, <c>schemaVersion</c> and
        /// <c>causationId</c> when present. Call this on every message before send, with the
        /// payload object the body was serialized from (pre-encryption).
        /// </summary>
        public static Stamp Apply(ServiceBusMessage message, object? payload, string defaultActorId)
        {
            ArgumentNullException.ThrowIfNull(message);
            var stamp = ExtractOrMint(payload, defaultActorId);

            message.CorrelationId = stamp.CorrelationId;
            message.ApplicationProperties["correlationId"] = stamp.CorrelationId;
            message.ApplicationProperties["schemaVersion"] = "1.0";
            message.ApplicationProperties["actorId"] = stamp.ActorId;
            message.ApplicationProperties["auditId"] = stamp.AuditId;
            message.ApplicationProperties["receiptId"] = stamp.ReceiptId;
            if (!string.IsNullOrEmpty(stamp.CausationId))
                message.ApplicationProperties["causationId"] = stamp.CausationId;

            return stamp;
        }
    }
}
