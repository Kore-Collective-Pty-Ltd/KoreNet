using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    [Table("treasury_ops_contacts")]
    public class TreasuryOpsContactEntity
    {
        [Key]
        [Column("contact_id")]
        public string ContactId { get; set; } = string.Empty;

        [Column("country")]
        [Required]
        [StringLength(100)]
        public string Country { get; set; } = string.Empty;

        [Column("country_code")]
        [StringLength(3)]
        public string CountryCode { get; set; } = string.Empty;

        [Column("institution_name")]
        [Required]
        [StringLength(500)]
        public string InstitutionName { get; set; } = string.Empty;

        [Column("institution_type")]
        [StringLength(100)]
        public string InstitutionType { get; set; } = string.Empty;

        [Column("swift_code")]
        [StringLength(11)]
        public string SwiftCode { get; set; } = string.Empty;

        [Column("department")]
        [StringLength(200)]
        public string Department { get; set; } = string.Empty;

        [Column("contact_name")]
        [StringLength(200)]
        public string ContactName { get; set; } = string.Empty;

        [Column("contact_title")]
        [StringLength(200)]
        public string ContactTitle { get; set; } = string.Empty;

        [Column("contact_email")]
        [StringLength(500)]
        public string ContactEmail { get; set; } = string.Empty;

        [Column("contact_phone")]
        [StringLength(100)]
        public string ContactPhone { get; set; } = string.Empty;

        [Column("secondary_email")]
        [StringLength(500)]
        public string SecondaryEmail { get; set; } = string.Empty;

        [Column("secondary_phone")]
        [StringLength(100)]
        public string SecondaryPhone { get; set; } = string.Empty;

        [Column("contact_type")]
        [Required]
        [StringLength(50)]
        public string ContactType { get; set; } = "TreasuryOps";

        [Column("status")]
        [Required]
        [StringLength(50)]
        public string Status { get; set; } = "Pending";

        [Column("verification_level")]
        [StringLength(50)]
        public string VerificationLevel { get; set; } = "Unverified";

        [Column("ops_risk_flag")]
        public bool OpsRiskFlag { get; set; } = false;

        [Column("ops_risk_reason")]
        [StringLength(1000)]
        public string OpsRiskReason { get; set; } = string.Empty;

        [Column("last_verified_at")]
        public DateTime? LastVerifiedAt { get; set; }

        [Column("verified_by")]
        [StringLength(200)]
        public string VerifiedBy { get; set; } = string.Empty;

        [Column("verification_method")]
        [StringLength(100)]
        public string VerificationMethod { get; set; } = string.Empty;

        [Column("verification_reference")]
        [StringLength(500)]
        public string VerificationReference { get; set; } = string.Empty;

        [Column("sentinel_notified")]
        public bool SentinelNotified { get; set; } = false;

        [Column("sentinel_notification_at")]
        public DateTime? SentinelNotificationAt { get; set; }

        [Column("notes")]
        public string Notes { get; set; } = string.Empty;

        [Column("metadata")]
        public string Metadata { get; set; } = string.Empty;

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [Column("created_by")]
        [StringLength(200)]
        public string CreatedBy { get; set; } = string.Empty;

        [Column("updated_by")]
        [StringLength(200)]
        public string UpdatedBy { get; set; } = string.Empty;
    }

    [Table("treasury_ops_outreach_logs")]
    public class TreasuryOpsOutreachEntity
    {
        [Key]
        [Column("outreach_id")]
        public string OutreachId { get; set; } = string.Empty;

        [Column("contact_id")]
        public string ContactId { get; set; } = string.Empty;

        [Column("country")]
        [Required]
        [StringLength(100)]
        public string Country { get; set; } = string.Empty;

        [Column("institution_name")]
        [Required]
        [StringLength(500)]
        public string InstitutionName { get; set; } = string.Empty;

        [Column("request_type")]
        [Required]
        [StringLength(50)]
        public string RequestType { get; set; } = "TreasuryOps";

        [Column("priority_level")]
        [Required]
        [StringLength(20)]
        public string PriorityLevel { get; set; } = "Normal";

        [Column("requestor_identity")]
        [Required]
        [StringLength(200)]
        public string RequestorIdentity { get; set; } = string.Empty;

        [Column("requestor_email")]
        [StringLength(500)]
        public string RequestorEmail { get; set; } = string.Empty;

        [Column("recipient_email")]
        [Required]
        [StringLength(500)]
        public string RecipientEmail { get; set; } = string.Empty;

        [Column("recipient_name")]
        [StringLength(200)]
        public string RecipientName { get; set; } = string.Empty;

        [Column("email_subject")]
        [StringLength(500)]
        public string EmailSubject { get; set; } = string.Empty;

        [Column("email_body")]
        public string EmailBody { get; set; } = string.Empty;

        [Column("email_sent")]
        public bool EmailSent { get; set; } = false;

        [Column("email_sent_at")]
        public DateTime? EmailSentAt { get; set; }

        [Column("email_message_id")]
        [StringLength(500)]
        public string EmailMessageId { get; set; } = string.Empty;

        [Column("email_delivery_status")]
        [StringLength(50)]
        public string EmailDeliveryStatus { get; set; } = "Pending";

        [Column("response_received")]
        public bool ResponseReceived { get; set; } = false;

        [Column("response_received_at")]
        public DateTime? ResponseReceivedAt { get; set; }

        [Column("response_content")]
        public string ResponseContent { get; set; } = string.Empty;

        [Column("response_from")]
        [StringLength(500)]
        public string ResponseFrom { get; set; } = string.Empty;

        [Column("status")]
        [Required]
        [StringLength(50)]
        public string Status { get; set; } = "Pending";

        [Column("escalation_level")]
        public int EscalationLevel { get; set; } = 0;

        [Column("escalated_at")]
        public DateTime? EscalatedAt { get; set; }

        [Column("escalation_reason")]
        [StringLength(1000)]
        public string EscalationReason { get; set; } = string.Empty;

        [Column("escalation_contact_id")]
        [StringLength(100)]
        public string EscalationContactId { get; set; } = string.Empty;

        [Column("response_deadline")]
        public DateTime ResponseDeadline { get; set; }

        [Column("sla_breached")]
        public bool SlaBreached { get; set; } = false;

        [Column("sla_breach_at")]
        public DateTime? SlaBreachAt { get; set; }

        [Column("audit_trail")]
        public string AuditTrail { get; set; } = string.Empty;

        [Column("lick_signature")]
        [StringLength(500)]
        public string LickSignature { get; set; } = string.Empty;

        [Column("lick_timestamp")]
        public DateTime? LickTimestamp { get; set; }

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [Column("created_by")]
        [StringLength(200)]
        public string CreatedBy { get; set; } = string.Empty;
    }

    public enum TreasuryOpsRequestType
    {
        TreasuryOps,
        Settlement,
        Reconciliation,
        Escalation
    }

    public enum TreasuryOpsContactStatus
    {
        Pending,
        Verified,
        Escalated,
        Unverified,
        OpsRisk
    }

    public enum TreasuryOpsPriorityLevel
    {
        Low,
        Normal,
        High,
        Critical,
        Urgent
    }

    public enum TreasuryOpsOutreachStatus
    {
        Pending,
        Sent,
        Delivered,
        Responded,
        Escalated,
        Closed,
        Failed
    }
}
