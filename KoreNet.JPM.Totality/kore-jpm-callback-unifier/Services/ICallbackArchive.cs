using System;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.JPM.CallbackUnifier.Services
{
    /// <summary>
    /// Disposition recorded against an inbound counterparty callback. Both values are
    /// durable outcomes: a rejected callback is still evidence of what the bank sent.
    /// </summary>
    public static class CallbackDisposition
    {
        public const string Accepted = "accepted";
        public const string DeadLettered = "dead-lettered";
    }

    /// <summary>
    /// The verbatim inbound callback as received from the counterparty, together with the
    /// verification outcome. <see cref="RawPayload"/> is stored byte-for-byte as received so
    /// the record does not depend on any assumed counterparty schema.
    /// </summary>
    public sealed class ArchivedCallback
    {
        public string CallbackId { get; init; } = string.Empty;
        public string CorrelationId { get; init; } = string.Empty;
        public string PayloadSha256 { get; init; } = string.Empty;
        public string Source { get; init; } = string.Empty;
        public string ContentType { get; init; } = string.Empty;
        public string SignatureAlgorithm { get; init; } = string.Empty;
        public string SignatureHex { get; init; } = string.Empty;
        public string RawPayload { get; init; } = string.Empty;
        public DateTime ReceivedAtUtc { get; init; }
        public string Disposition { get; init; } = CallbackDisposition.Accepted;
        public string? DeadLetterReason { get; init; }
    }

    /// <summary>
    /// Durable system of record for inbound counterparty callbacks.
    /// Retention is governed by policy (an external retention job), never by a cache TTL:
    /// implementations must not attach an expiry to a written record.
    /// </summary>
    public interface ICallbackArchive
    {
        /// <summary>Creates the backing schema. Throws if the store is unreachable — the service must not start half-durable.</summary>
        Task InitializeAsync(CancellationToken ct = default);

        /// <summary>
        /// Durably commits the record and returns the callback id actually persisted.
        /// Redelivery of an identical payload under the same correlation id returns the
        /// originally stored id so the counterparty-visible acknowledgement always matches
        /// what is on record. Must not return before the write is committed.
        /// </summary>
        Task<string> AppendAsync(ArchivedCallback record, CancellationToken ct = default);

        /// <summary>Most recent record for the correlation id, or null.</summary>
        Task<ArchivedCallback?> GetByCorrelationIdAsync(string correlationId, CancellationToken ct = default);

        /// <summary>Record for a persisted callback id, or null.</summary>
        Task<ArchivedCallback?> GetByCallbackIdAsync(string callbackId, CancellationToken ct = default);

        /// <summary>Counts observed in the window, derived from stored rows — never estimated.</summary>
        Task<ArchiveCounts> CountAsync(DateTime fromUtc, DateTime toUtc, CancellationToken ct = default);
    }

    public sealed class ArchiveCounts
    {
        public int Total { get; init; }
        public int Accepted { get; init; }
        public int DeadLettered { get; init; }
    }
}
