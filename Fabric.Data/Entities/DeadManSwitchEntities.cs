using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    /// <summary>
    /// Persisted Dead Man Switch configuration per user.
    /// Version 7.7.7 - No mocks, no stubs, no simulations.
    /// </summary>
    [Table("DeadManSwitchConfigs")]
    public class DeadManSwitchConfigEntity
    {
        [Key]
        public Guid Id { get; set; } = Guid.NewGuid();

        [Required]
        [StringLength(200)]
        public string UserId { get; set; } = string.Empty;

        public bool Enabled { get; set; }

        /// <summary>SHA-256 hash of the codeword. Never store plaintext.</summary>
        [Required]
        [StringLength(128)]
        public string CodewordHash { get; set; } = string.Empty;

        public int MissedCheckInThresholdHours { get; set; }

        public int WarningThresholdHours { get; set; }

        /// <summary>JSON-serialized List&lt;CheckInWindow&gt;</summary>
        public string CheckInWindowsJson { get; set; } = "[]";

        /// <summary>JSON-serialized List&lt;WithdrawalDestination&gt;</summary>
        public string DestinationsJson { get; set; } = "[]";

        /// <summary>JSON-serialized List&lt;string&gt;</summary>
        public string NotificationContactsJson { get; set; } = "[]";

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [StringLength(200)]
        public string CreatedBy { get; set; } = "system";
    }

    /// <summary>
    /// Persisted check-in record for a Dead Man Switch user.
    /// Version 7.7.7 - No mocks, no stubs, no simulations.
    /// </summary>
    [Table("DeadManSwitchCheckIns")]
    public class DeadManSwitchCheckInEntity
    {
        [Key]
        public Guid Id { get; set; } = Guid.NewGuid();

        [Required]
        [StringLength(100)]
        public string CheckInId { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string UserId { get; set; } = string.Empty;

        public DateTime CheckInTime { get; set; } = DateTime.UtcNow;

        public int WindowId { get; set; }

        [StringLength(100)]
        public string SourceIp { get; set; } = string.Empty;

        [StringLength(500)]
        public string UserAgent { get; set; } = string.Empty;

        public bool CodewordVerified { get; set; }

        [Required]
        [StringLength(50)]
        public string Status { get; set; } = "SUCCESS";

        /// <summary>JSON-serialized metadata dictionary</summary>
        public string? MetadataJson { get; set; }
    }
}
