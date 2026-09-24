using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    /// <summary>
    /// Entity for Sentinel operators.
    /// Per 07-sentinel-operator-prune.md: Tracks all Sentinel operators and their authorization status.
    /// Only explicitly authorized operators should remain active.
    /// </summary>
    [Table("sentinel_operators")]
    public class SentinelOperatorEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("operator_id")]
        [MaxLength(100)]
        public string OperatorId { get; set; } = string.Empty;

        [Required]
        [Column("operator_name")]
        [MaxLength(255)]
        public string OperatorName { get; set; } = string.Empty;

        [Column("display_name")]
        [MaxLength(255)]
        public string? DisplayName { get; set; }

        [Column("email")]
        [MaxLength(255)]
        public string? Email { get; set; }

        [Required]
        [Column("operator_type")]
        [MaxLength(50)]
        public string OperatorType { get; set; } = "user";

        [Required]
        [Column("role")]
        [MaxLength(100)]
        public string Role { get; set; } = "SentinelOperator";

        [Column("kore_identity_id")]
        [MaxLength(100)]
        public string? KoreIdentityId { get; set; }

        [Column("azure_principal_id")]
        [MaxLength(100)]
        public string? AzurePrincipalId { get; set; }

        [Column("app_registration_id")]
        [MaxLength(100)]
        public string? AppRegistrationId { get; set; }

        [Column("service_principal_id")]
        [MaxLength(100)]
        public string? ServicePrincipalId { get; set; }

        [Column("api_key_hash")]
        [MaxLength(128)]
        public string? ApiKeyHash { get; set; }

        [Column("api_key_prefix")]
        [MaxLength(10)]
        public string? ApiKeyPrefix { get; set; }

        [Column("api_key_expires_at")]
        public DateTime? ApiKeyExpiresAt { get; set; }

        [Column("access_token_hash")]
        [MaxLength(128)]
        public string? AccessTokenHash { get; set; }

        [Column("access_token_expires_at")]
        public DateTime? AccessTokenExpiresAt { get; set; }

        [Required]
        [Column("is_active")]
        public bool IsActive { get; set; } = true;

        [Required]
        [Column("is_authorized")]
        public bool IsAuthorized { get; set; } = false;

        [Column("authorized_by")]
        [MaxLength(100)]
        public string? AuthorizedBy { get; set; }

        [Column("authorized_at")]
        public DateTime? AuthorizedAt { get; set; }

        [Column("authorization_notes")]
        [MaxLength(1000)]
        public string? AuthorizationNotes { get; set; }

        [Required]
        [Column("is_canonical_allowed")]
        public bool IsCanonicalAllowed { get; set; } = false;

        [Column("trust_level")]
        [MaxLength(50)]
        public string? TrustLevel { get; set; }

        [Column("permissions_json")]
        public string? PermissionsJson { get; set; }

        [Column("metadata")]
        public string? Metadata { get; set; }

        [Column("last_activity_at")]
        public DateTime? LastActivityAt { get; set; }

        [Column("last_login_at")]
        public DateTime? LastLoginAt { get; set; }

        [Column("login_count")]
        public int LoginCount { get; set; } = 0;

        [Column("disabled_at")]
        public DateTime? DisabledAt { get; set; }

        [Column("disabled_by")]
        [MaxLength(100)]
        public string? DisabledBy { get; set; }

        [Column("disable_reason")]
        [MaxLength(500)]
        public string? DisableReason { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("created_by")]
        [MaxLength(100)]
        public string? CreatedBy { get; set; }

        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        [Column("updated_by")]
        [MaxLength(100)]
        public string? UpdatedBy { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }
}
