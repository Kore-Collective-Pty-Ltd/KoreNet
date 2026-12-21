using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    /// <summary>
    /// Persisted KoreNation Genesis context (one per KoreNation instantiation).
    /// Version 7.7.7 — No mocks, no stubs, no simulations.
    /// </summary>
    [Table("KoreNationGenesisContexts")]
    public class KoreNationGenesisContextEntity
    {
        [Key]
        [StringLength(200)]
        public string ContextId { get; set; } = string.Empty;

        [Required]
        [StringLength(500)]
        public string NetworkName { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string CurrentState { get; set; } = "DORMANT";

        [StringLength(100)]
        public string? StateBeforeSuspension { get; set; }

        [StringLength(500)]
        public string? GenesisBlockId { get; set; }

        [StringLength(200)]
        public string? GenesisEpochId { get; set; }

        public DateTimeOffset CreatedAtUtc { get; set; }

        public DateTimeOffset? LaunchAuthorizedAtUtc { get; set; }

        [Required]
        [StringLength(20)]
        public string SchemaVersion { get; set; } = "7.7.7";

        public DateTimeOffset UpdatedAtUtc { get; set; }
    }

    /// <summary>
    /// Persisted KoreNation genesis state transition (append-only history).
    /// Version 7.7.7 — append-only.
    /// </summary>
    [Table("KoreNationGenesisTransitions")]
    public class KoreNationGenesisTransitionEntity
    {
        [Key]
        [StringLength(200)]
        public string TransitionId { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string GenesisBlockId { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string CorrelationId { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string ContextId { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string PreviousState { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string NextState { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string Reason { get; set; } = string.Empty;

        [Required]
        [StringLength(2000)]
        public string Description { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string AuthorizedByKoreId { get; set; } = string.Empty;

        /// <summary>JSON-serialized list of co-signatories KoreIds.</summary>
        public string CoSignatoriesJson { get; set; } = "[]";

        public DateTimeOffset TransitionAtUtc { get; set; }

        [StringLength(2000)]
        public string? LickSignature { get; set; }

        [StringLength(500)]
        public string? KoreChainTxId { get; set; }

        public bool IsAnchored { get; set; }

        /// <summary>JSON-serialized metadata dictionary.</summary>
        public string MetadataJson { get; set; } = "{}";
    }

    /// <summary>
    /// Persisted KoreNation genesis participant record.
    /// Version 7.7.7.
    /// </summary>
    [Table("KoreNationGenesisParticipants")]
    public class KoreNationGenesisParticipantEntity
    {
        [Key]
        public Guid Id { get; set; } = Guid.NewGuid();

        [Required]
        [StringLength(200)]
        public string KoreId { get; set; } = string.Empty;

        [Required]
        [StringLength(500)]
        public string DisplayName { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string Role { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string EnrollmentState { get; set; } = "PENDING_REGISTRATION";

        [StringLength(500)]
        public string? CertificateThumbprint { get; set; }

        [StringLength(500)]
        public string? KoreIdVerificationRef { get; set; }

        [Required]
        [StringLength(200)]
        public string GenesisContextId { get; set; } = string.Empty;

        public DateTimeOffset RegisteredAtUtc { get; set; }

        public DateTimeOffset LastModifiedAtUtc { get; set; }

        [StringLength(1000)]
        public string? LastStateChangeReason { get; set; }

        [StringLength(200)]
        public string? LastModifiedByKoreId { get; set; }
    }

    /// <summary>
    /// Persisted idempotency cache for KoreNation Genesis Orchestrator operations.
    /// Version 7.7.7.
    /// </summary>
    [Table("KoreNationGenesisIdempotencyCache")]
    public class KoreNationGenesisIdempotencyCacheEntity
    {
        [Key]
        [StringLength(500)]
        public string CacheKey { get; set; } = string.Empty;

        [Required]
        public string ResultJson { get; set; } = string.Empty;

        public DateTimeOffset CreatedAtUtc { get; set; }
    }
}
