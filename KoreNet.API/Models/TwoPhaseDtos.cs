using System;
using System.ComponentModel.DataAnnotations;

namespace KoreNet.API.Models
{
    // ── Prepare ──────────────────────────────────────────────────────────────────

    /// <summary>Request body for POST /api/v1/treasury/reservations/prepare</summary>
    public sealed class PrepareReservationHttpRequest
    {
        /// <summary>
        /// Canonical request identifier — a non-empty string describing the payment intent being reserved.
        /// Required. Must be a plain string (not a JSON object).
        /// </summary>
        [Required(ErrorMessage = "The 'request' field is required and must be a non-empty string.")]
        [StringLength(500, MinimumLength = 1, ErrorMessage = "The 'request' field must be between 1 and 500 characters.")]
        public string Request { get; set; } = string.Empty;

        [Required]
        public string VaultId { get; set; } = string.Empty;

        [Required]
        [Range(0.01, double.MaxValue, ErrorMessage = "Amount must be greater than zero.")]
        public decimal Amount { get; set; }

        [Required]
        [StringLength(10, MinimumLength = 3)]
        public string Currency { get; set; } = string.Empty;

        /// <summary>
        /// Caller-supplied idempotency key. Must be unique per logical operation.
        /// Re-submitting with the same key and same payload returns the existing reservation (200).
        /// Re-submitting with the same key but different payload returns 409.
        /// </summary>
        [Required]
        [StringLength(300, MinimumLength = 1)]
        public string IdempotencyKey { get; set; } = string.Empty;

        /// <summary>Optional TTL in seconds. Defaults to 900 (15 min).</summary>
        [Range(30, 86400)]
        public int? TtlSeconds { get; set; }

        public string? CorrelationId { get; set; }
        public string? Metadata      { get; set; }
        public string? Purpose       { get; set; }
    }

    /// <summary>Response body for a successful prepare (HTTP 200).</summary>
    public sealed class PrepareReservationHttpResponse
    {
        public string   ReservationId { get; set; } = string.Empty;
        public string   VaultId       { get; set; } = string.Empty;
        public string   Currency      { get; set; } = string.Empty;
        public decimal  Amount        { get; set; }
        public string   Status        { get; set; } = string.Empty;
        public DateTime ExpiresAt     { get; set; }
        public string?  CorrelationId { get; set; }
        public bool     Idempotent    { get; set; }
    }

    // ── Commit / Release ─────────────────────────────────────────────────────────

    public sealed class CommitReservationHttpRequest
    {
        public string? CorrelationId { get; set; }
    }

    public sealed class ReleaseReservationHttpRequest
    {
        public string? CorrelationId { get; set; }
    }

    // ── Error envelope ───────────────────────────────────────────────────────────

    public sealed class ReservationErrorResponse
    {
        public string  ReasonCode     { get; set; } = string.Empty;
        public string  Message        { get; set; } = string.Empty;
        public string? ReservationId  { get; set; }
        public string? CorrelationId  { get; set; }
        public string  Timestamp      { get; set; } = DateTime.UtcNow.ToString("O");
    }

    // ── Legacy DTOs (kept for backward compat) ────────────────────────────────────

    public record TwoPhasePrepareRequest(
        string Type, decimal Amount, string Currency,
        string? PreparedBy, string? ApprovalsJson, string? MetadataJson, DateTimeOffset? ExpiresAt);

    public record TwoPhaseStateRequest(byte[]? RowVersion);
}
