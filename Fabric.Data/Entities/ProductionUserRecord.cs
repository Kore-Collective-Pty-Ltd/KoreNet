using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    [Table("ProductionUsers")]
    public class ProductionUserRecord
    {
        [Key]
        [MaxLength(34)]
        public string UserId { get; set; } = string.Empty;

        [Required]
        [MaxLength(200)]
        public string Username { get; set; } = string.Empty;

        [Required]
        [MaxLength(500)]
        public string EncryptedEmail { get; set; } = string.Empty;

        [Required]
        [MaxLength(500)]
        public string EncryptedFullName { get; set; } = string.Empty;

        [Required]
        [MaxLength(50)]
        public string UserType { get; set; } = string.Empty;

        [MaxLength(34)]
        public string? SandboxUserId { get; set; }

        public DateTime CreatedAt { get; set; }
        public DateTime? LastLoginAt { get; set; }
        public bool IsActive { get; set; }
        public bool ComplianceVerified { get; set; }

        [MaxLength(34)]
        public string? AssociatedVaultId { get; set; }

        public string Roles { get; set; } = string.Empty;

        [MaxLength(1000)]
        public string? KycAmlCertificateId { get; set; }

        public DateTime? KycAmlValidatedAt { get; set; }
        public DateTime? LastComplianceCheckAt { get; set; }

        [MaxLength(200)]
        public string? ApiKeyHash { get; set; }

        public DateTime? ApiKeyCreatedAt { get; set; }
        public int FailedLoginAttempts { get; set; }
        public DateTime? AccountLockedUntil { get; set; }
        public string? Metadata { get; set; }
    }

    [Table("UserMigrationHistory")]
    public class UserMigrationHistoryRecord
    {
        [Key]
        public int Id { get; set; }

        [Required]
        [MaxLength(34)]
        public string MigrationId { get; set; } = string.Empty;

        [MaxLength(34)]
        public string? SandboxUserId { get; set; }

        [MaxLength(34)]
        public string? ProductionUserId { get; set; }

        [Required]
        [MaxLength(50)]
        public string Status { get; set; } = string.Empty;

        [MaxLength(50)]
        public string? Stage { get; set; }

        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public bool KycAmlPassed { get; set; }
        public bool OfacScreeningPassed { get; set; }
        public int RetryCount { get; set; }
        public string? ErrorDetails { get; set; }
        public string? ValidationErrors { get; set; }
        public string? AssignedRoles { get; set; }

        [MaxLength(200)]
        public string? InitiatedBy { get; set; }

        public string? AuditTrail { get; set; }
    }

    [Table("MigrationNotifications")]
    public class MigrationNotificationRecord
    {
        [Key]
        public int Id { get; set; }

        [Required]
        [MaxLength(34)]
        public string MigrationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(50)]
        public string NotificationType { get; set; } = string.Empty;

        [Required]
        [MaxLength(500)]
        public string Recipient { get; set; } = string.Empty;

        [Required]
        [MaxLength(50)]
        public string Status { get; set; } = string.Empty;

        public DateTime CreatedAt { get; set; }
        public DateTime? SentAt { get; set; }
        public int RetryCount { get; set; }
        public string? ErrorMessage { get; set; }
        public string? NotificationContent { get; set; }
    }
}
