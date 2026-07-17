using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.PostSettlement
{
    /// <summary>
    /// Posting visibility entity.
    /// Tracks customer-facing visibility of payments after settlement.
    /// </summary>
    [Table("posting_visibility", Schema = "settlement")]
    [Index(nameof(PaymentId))]
    [Index(nameof(IsCustomerVisible))]
    [Index(nameof(LastCheckedAt))]
    public class PostingVisibilityEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>Reference to the payment</summary>
        [Required]
        [Column("payment_id")]
        public Guid PaymentId { get; set; }

        /// <summary>Whether the payment is visible to the customer</summary>
        [Required]
        [Column("is_customer_visible")]
        public bool IsCustomerVisible { get; set; } = false;

        /// <summary>Whether available balance is indicated</summary>
        [Required]
        [Column("available_balance_indicated")]
        public bool AvailableBalanceIndicated { get; set; } = false;

        /// <summary>Last time visibility was checked</summary>
        [Required]
        [Column("last_checked_at")]
        public DateTime LastCheckedAt { get; set; }

        /// <summary>Hold code if funds are held</summary>
        [Column("hold_code")]
        [MaxLength(50)]
        public string? HoldCode { get; set; }

        /// <summary>Reason for the hold</summary>
        [Column("hold_reason")]
        [MaxLength(500)]
        public string? HoldReason { get; set; }

        /// <summary>Expected hold release date</summary>
        [Column("hold_release_date")]
        public DateTime? HoldReleaseDate { get; set; }

        /// <summary>Operations ticket reference</summary>
        [Column("ops_ticket")]
        [MaxLength(100)]
        public string? OpsTicket { get; set; }

        /// <summary>Additional notes</summary>
        [Column("notes")]
        [MaxLength(1000)]
        public string? Notes { get; set; }

        /// <summary>Source of the visibility update</summary>
        [Column("source")]
        [MaxLength(50)]
        public string? Source { get; set; }

        /// <summary>Bank statement reference</summary>
        [Column("statement_ref")]
        [MaxLength(100)]
        public string? StatementRef { get; set; }

        /// <summary>Statement date</summary>
        [Column("statement_date")]
        public DateTime? StatementDate { get; set; }

        /// <summary>Additional metadata as JSON</summary>
        [Column("metadata_json", TypeName = "jsonb")]
        public string? MetadataJson { get; set; }

        /// <summary>Record creation timestamp</summary>
        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        /// <summary>Last update timestamp</summary>
        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        /// <summary>User/system that last updated this record</summary>
        [Column("updated_by")]
        [MaxLength(100)]
        public string? UpdatedBy { get; set; }

        /// <summary>Navigation property to Payment</summary>
        [ForeignKey(nameof(PaymentId))]
        public virtual PaymentEntity? Payment { get; set; }
    }
}
