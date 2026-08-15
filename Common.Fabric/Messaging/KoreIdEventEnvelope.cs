using System;

namespace Common.Fabric.Messaging
{
    /// <summary>
    /// Canonical KoreNet event-bus envelope. Every message on the bus is (or can
    /// be normalized into) one of these so the wire format is uniform and every
    /// message carries a KoreID with unbroken provenance.
    /// </summary>
    /// <remarks>
    /// KoreID lineage doctrine: <b>everything</b> in KoreNet — entities, actors,
    /// modules, components — has a KoreID. A message is itself an entity, so it
    /// gets its own <see cref="KoreId"/>. The <b>sender</b> (the module / component
    /// / actor that published it) is the <b>predecessor</b> of that message's
    /// KoreID — recorded in <see cref="SenderKoreId"/>. Chaining message KoreIDs
    /// back through their sender-predecessors yields a complete, auditable
    /// provenance graph ("who emitted this, and what emitted them").
    ///
    /// This type is a plain immutable record so it serializes cleanly to any bus
    /// transport (Service Bus / Event Grid / Event Hub / Kafka). It is not required
    /// — the presence-checking decorators (<see cref="KoreIdEnforcingMessageBus"/>,
    /// <see cref="CorrelationEnforcingMessageBus"/>) work on any payload — but using
    /// it guarantees a schema-conformant, lineage-complete message by construction.
    /// </remarks>
    /// <typeparam name="TPayload">The domain payload type.</typeparam>
    public sealed record KoreIdEventEnvelope<TPayload>
    {
        /// <summary>This message's own KoreID (the message is an entity too).</summary>
        public required string KoreId { get; init; }

        /// <summary>
        /// The sender's KoreID — the module/component/actor that published this
        /// message. This is the <b>predecessor</b> of <see cref="KoreId"/> in the
        /// KoreID lineage graph. Never blank on a well-formed envelope.
        /// </summary>
        public required string SenderKoreId { get; init; }

        /// <summary>The event/topic name this envelope was published under.</summary>
        public required string EventType { get; init; }

        /// <summary>Cross-operation correlation id (KoreNet doctrine).</summary>
        public required string CorrelationId { get; init; }

        /// <summary>The id of the message that caused this one, if any.</summary>
        public string? CausationId { get; init; }

        /// <summary>UTC instant the event occurred.</summary>
        public DateTimeOffset OccurredAtUtc { get; init; } = DateTimeOffset.UtcNow;

        /// <summary>Optional severity (LOW/MEDIUM/HIGH/CRITICAL) for error/audit topics.</summary>
        public string? Severity { get; init; }

        /// <summary>The domain payload.</summary>
        public required TPayload Payload { get; init; }

        /// <summary>
        /// Build a lineage-complete envelope. Generates a fresh KoreID for the
        /// message and records <paramref name="senderKoreId"/> as its predecessor.
        /// </summary>
        /// <param name="senderKoreId">
        /// KoreID of the publishing module/component/actor (the predecessor).
        /// </param>
        /// <param name="eventType">Event/topic name.</param>
        /// <param name="correlationId">Correlation id (doctrine).</param>
        /// <param name="payload">Domain payload.</param>
        /// <param name="causationId">Optional causing-message id.</param>
        /// <param name="severity">Optional severity.</param>
        public static KoreIdEventEnvelope<TPayload> Create(
            string senderKoreId,
            string eventType,
            string correlationId,
            TPayload payload,
            string? causationId = null,
            string? severity = null)
        {
            if (string.IsNullOrWhiteSpace(senderKoreId))
                throw new ArgumentException("senderKoreId (predecessor) is required — a message's KoreID must have a predecessor.", nameof(senderKoreId));
            if (string.IsNullOrWhiteSpace(eventType))
                throw new ArgumentException("eventType is required.", nameof(eventType));
            if (string.IsNullOrWhiteSpace(correlationId))
                throw new ArgumentException("correlationId is required.", nameof(correlationId));

            return new KoreIdEventEnvelope<TPayload>
            {
                KoreId = NewMessageKoreId(),
                SenderKoreId = senderKoreId,
                EventType = eventType,
                CorrelationId = correlationId,
                CausationId = causationId,
                Severity = severity,
                Payload = payload,
                OccurredAtUtc = DateTimeOffset.UtcNow,
            };
        }

        /// <summary>Mint a new message-scoped KoreID (KID-MSG-&lt;guid-n&gt;).</summary>
        public static string NewMessageKoreId()
            => "KID-MSG-" + Guid.NewGuid().ToString("N");
    }
}
