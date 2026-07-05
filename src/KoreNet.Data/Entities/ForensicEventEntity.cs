using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace KoreNet.Data.Entities
{
    /// <summary>
    /// Immutable forensic audit trail for all system events.
    /// This table is APPEND-ONLY - NO UPDATE or DELETE operations are permitted.
    /// Immutability is enforced at the database level via triggers.
    /// </summary>
    [Table("ForensicEvents", Schema = "ledger")]
    public class ForensicEventEntity
    {
        [Key]
        [Column("Id")]
        public Guid Id { get; set; }

        [Required]
        [Column("EventId")]
        [MaxLength(100)]
        public string EventId { get; set; } = string.Empty;

        [Required]
        [Column("EventType")]
        [MaxLength(100)]
        public string EventType { get; set; } = string.Empty;

        [Required]
        [Column("EventCategory")]
        [MaxLength(50)]
        public string EventCategory { get; set; } = string.Empty;

        [Required]
        [Column("EventSeverity")]
        [MaxLength(20)]
        public string EventSeverity { get; set; } = "INFO";

        [Required]
        [Column("SourceSystem")]
        [MaxLength(100)]
        public string SourceSystem { get; set; } = string.Empty;

        [Column("SourceComponent")]
        [MaxLength(100)]
        public string? SourceComponent { get; set; }

        [Column("SourceHost")]
        [MaxLength(255)]
        public string? SourceHost { get; set; }

        [Column("SourceIp")]
        [MaxLength(45)]
        public string? SourceIp { get; set; }

        [Required]
        [Column("ActorType")]
        [MaxLength(50)]
        public string ActorType { get; set; } = string.Empty;

        [Required]
        [Column("ActorId")]
        [MaxLength(100)]
        public string ActorId { get; set; } = string.Empty;

        [Column("ActorName")]
        [MaxLength(255)]
        public string? ActorName { get; set; }

        [Column("ActorRole")]
        [MaxLength(100)]
        public string? ActorRole { get; set; }

        [Column("TargetType")]
        [MaxLength(50)]
        public string? TargetType { get; set; }

        [Column("TargetId")]
        [MaxLength(100)]
        public string? TargetId { get; set; }

        [Column("TargetName")]
        [MaxLength(255)]
        public string? TargetName { get; set; }

        [Required]
        [Column("EventTimestamp")]
        public DateTime EventTimestamp { get; set; }

        [Required]
        [Column("EventDescription")]
        [MaxLength(1000)]
        public string EventDescription { get; set; } = string.Empty;

        [Column("EventDataJson")]
        public string? EventDataJson { get; set; }

        [Column("CorrelationId")]
        public Guid? CorrelationId { get; set; }

        [Column("CausationId")]
        public Guid? CausationId { get; set; }

        [Column("SessionId")]
        [MaxLength(100)]
        public string? SessionId { get; set; }

        [Column("RequestId")]
        [MaxLength(100)]
        public string? RequestId { get; set; }

        [Column("KoreId")]
        [MaxLength(100)]
        public string? KoreId { get; set; }

        [Column("TransactionId")]
        [MaxLength(100)]
        public string? TransactionId { get; set; }

        [Column("VaultId")]
        [MaxLength(34)]
        public string? VaultId { get; set; }

        [Column("Uetr")]
        public Guid? Uetr { get; set; }

        [Required]
        [Column("EventHash")]
        [MaxLength(128)]
        public string EventHash { get; set; } = string.Empty;

        [Column("PreviousEventHash")]
        [MaxLength(128)]
        public string? PreviousEventHash { get; set; }

        [Column("Signature")]
        [MaxLength(512)]
        public string? Signature { get; set; }

        [Column("GenesisAnchorId")]
        public Guid? GenesisAnchorId { get; set; }

        [ForeignKey("GenesisAnchorId")]
        public virtual GenesisAnchorEntity? GenesisAnchor { get; set; }

        [Required]
        [Column("CreatedAt")]
        public DateTime CreatedAt { get; set; }

        [Required]
        [Column("CreatedBy")]
        [MaxLength(100)]
        public string CreatedBy { get; set; } = string.Empty;
    }

    /// <summary>
    /// Valid event categories for ForensicEvents.
    /// </summary>
    public static class EventCategories
    {
        public const string Security = "SECURITY";
        public const string Compliance = "COMPLIANCE";
        public const string Transaction = "TRANSACTION";
        public const string System = "SYSTEM";
        public const string Audit = "AUDIT";
        public const string Access = "ACCESS";
        public const string Configuration = "CONFIGURATION";
        public const string Error = "ERROR";

        public static readonly string[] All = new[]
        {
            Security, Compliance, Transaction, System, Audit, Access, Configuration, Error
        };

        public static bool IsValid(string category) => All.Contains(category);
    }

    /// <summary>
    /// Valid event severities for ForensicEvents.
    /// </summary>
    public static class EventSeverities
    {
        public const string Debug = "DEBUG";
        public const string Info = "INFO";
        public const string Warning = "WARNING";
        public const string Error = "ERROR";
        public const string Critical = "CRITICAL";
        public const string Alert = "ALERT";

        public static readonly string[] All = new[]
        {
            Debug, Info, Warning, Error, Critical, Alert
        };

        public static bool IsValid(string severity) => All.Contains(severity);
    }

    /// <summary>
    /// Valid actor types for ForensicEvents.
    /// </summary>
    public static class ActorTypes
    {
        public const string User = "USER";
        public const string System = "SYSTEM";
        public const string Service = "SERVICE";
        public const string External = "EXTERNAL";
        public const string Automated = "AUTOMATED";
        public const string Admin = "ADMIN";

        public static readonly string[] All = new[]
        {
            User, System, Service, External, Automated, Admin
        };

        public static bool IsValid(string actorType) => All.Contains(actorType);
    }
}
