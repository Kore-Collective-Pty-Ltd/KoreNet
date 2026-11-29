using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    [Table("KoreNetNodes")]
    public class KoreNetNodeEntity
    {
        [Key]
        [StringLength(200)]
        public string NodeId { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string KoreId { get; set; } = string.Empty;

        [Required]
        [StringLength(300)]
        public string DisplayName { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string NodeType { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string GenesisContextId { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string State { get; set; } = string.Empty;

        [StringLength(500)]
        public string? CertificateThumbprint { get; set; }

        [StringLength(500)]
        public string? Endpoint { get; set; }

        public DateTimeOffset RegisteredAtUtc { get; set; }

        public DateTimeOffset? CertifiedAtUtc { get; set; }

        public DateTimeOffset? ActiveSinceUtc { get; set; }

        public DateTimeOffset CreatedAtUtc { get; set; } = DateTimeOffset.UtcNow;
    }

    [Table("KoreNetSessions")]
    public class KoreNetSessionEntity
    {
        [Key]
        [StringLength(200)]
        public string SessionId { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string InitiatorNodeId { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string ResponderNodeId { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string CorrelationId { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string State { get; set; } = string.Empty;

        public DateTimeOffset CreatedAtUtc { get; set; } = DateTimeOffset.UtcNow;

        public DateTimeOffset? ActiveSinceUtc { get; set; }

        public DateTimeOffset? TerminatedAtUtc { get; set; }

        [StringLength(1000)]
        public string? TerminationReason { get; set; }
    }

    [Table("KoreNetCorridors")]
    public class KoreNetCorridorEntity
    {
        [Key]
        [StringLength(200)]
        public string CorridorId { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string OriginNodeId { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string DestinationNodeId { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string CorridorType { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string GenesisContextId { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string AuthorizedByKoreId { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string State { get; set; } = string.Empty;

        public DateTimeOffset CreatedAtUtc { get; set; } = DateTimeOffset.UtcNow;

        public DateTimeOffset? ActiveSinceUtc { get; set; }
    }

    [Table("KoreNetConnectivityIdempotencyCache")]
    public class KoreNetConnectivityIdempotencyCacheEntity
    {
        [Key]
        [StringLength(500)]
        public string Id { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string ServiceName { get; set; } = string.Empty;

        [Required]
        [StringLength(300)]
        public string CacheKey { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string CachedValue { get; set; } = string.Empty;

        public DateTimeOffset CreatedAtUtc { get; set; } = DateTimeOffset.UtcNow;
    }
}
