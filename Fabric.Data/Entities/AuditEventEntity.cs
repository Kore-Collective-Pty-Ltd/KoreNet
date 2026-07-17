using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    [Table("audit_events")]
    public class AuditEventEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("event_type")]
        [MaxLength(100)]
        public string EventType { get; set; } = string.Empty;

        [Required]
        [Column("entity_id")]
        [MaxLength(100)]
        public string EntityId { get; set; } = string.Empty;

        [Column("entity_type")]
        [MaxLength(100)]
        public string? EntityType { get; set; }

        [Column("action")]
        [MaxLength(100)]
        public string? Action { get; set; }

        [Column("user_id")]
        [MaxLength(100)]
        public string? UserId { get; set; }

        [Column("details_json")]
        public string? DetailsJson { get; set; }

        [Required]
        [Column("timestamp")]
        public DateTime Timestamp { get; set; }

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    }
}
