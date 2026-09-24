using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    [Table("regulatory_restrictions")]
    public class RegulatoryRestrictionEntity
    {
        [Key]
        [Column("restriction_id")]
        public Guid RestrictionId { get; set; }

        [Column("entity_id")]
        [MaxLength(100)]
        public string? EntityId { get; set; }

        [Required]
        [Column("restriction_type")]
        [MaxLength(100)]
        public string RestrictionType { get; set; } = string.Empty;

        [Column("reason")]
        [MaxLength(1000)]
        public string? Reason { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("regulatory_reference")]
        [MaxLength(200)]
        public string? RegulatoryReference { get; set; }

        [Column("sanctions_program")]
        [MaxLength(200)]
        public string? SanctionsProgram { get; set; }

        [Column("fedwire_ref")]
        [MaxLength(100)]
        public string? FedwireRef { get; set; }

        [Column("sla_deadline")]
        public DateTime? SlaDeadline { get; set; }

        [Required]
        [Column("source")]
        [MaxLength(50)]
        public string Source { get; set; } = string.Empty;

        [Required]
        [Column("is_active")]
        public bool IsActive { get; set; } = true;

        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        [Column("deactivated_at")]
        public DateTime? DeactivatedAt { get; set; }

        [Column("deactivated_by")]
        [MaxLength(100)]
        public string? DeactivatedBy { get; set; }

        [Column("entity_name")]
        [MaxLength(200)]
        public string? EntityName { get; set; }

        [Column("reporting_entity_name")]
        [MaxLength(200)]
        public string? ReportingEntityName { get; set; }

        [Column("target_entity_name")]
        [MaxLength(200)]
        public string? TargetEntityName { get; set; }

        [Column("reference_entity_name")]
        [MaxLength(200)]
        public string? ReferenceEntityName { get; set; }

        [Column("reported_by")]
        [MaxLength(200)]
        public string? ReportedBy { get; set; }
    }
}
