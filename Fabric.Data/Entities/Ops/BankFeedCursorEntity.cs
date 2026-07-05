using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.Ops
{
    /// <summary>
    /// Entity for tracking bank feed cursor position.
    /// Ensures reliable feed ingestion with resume capability.
    /// Per Section H of KoreNet Ops Control Plane specification.
    /// </summary>
    [Table("bank_feed_cursor", Schema = "ops")]
    public class BankFeedCursorEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("bank_profile_id")]
        public Guid BankProfileId { get; set; }

        [Required]
        [Column("bank_code")]
        [MaxLength(20)]
        public string BankCode { get; set; } = string.Empty;

        [Required]
        [Column("account_number")]
        [MaxLength(50)]
        public string AccountNumber { get; set; } = string.Empty;

        [Required]
        [Column("feed_type")]
        [MaxLength(50)]
        public string FeedType { get; set; } = string.Empty;

        [Column("last_statement_date")]
        public DateTime? LastStatementDate { get; set; }

        [Column("last_statement_number")]
        [MaxLength(50)]
        public string? LastStatementNumber { get; set; }

        [Column("last_transaction_date")]
        public DateTime? LastTransactionDate { get; set; }

        [Column("last_transaction_reference")]
        [MaxLength(255)]
        public string? LastTransactionReference { get; set; }

        [Column("last_closing_balance")]
        [Precision(18, 4)]
        public decimal? LastClosingBalance { get; set; }

        [Column("last_closing_balance_date")]
        public DateTime? LastClosingBalanceDate { get; set; }

        [Column("cursor_position")]
        [MaxLength(500)]
        public string? CursorPosition { get; set; }

        [Column("cursor_metadata_json")]
        public string? CursorMetadataJson { get; set; }

        [Required]
        [Column("last_poll_at")]
        public DateTime LastPollAt { get; set; }

        [Column("last_poll_status")]
        [MaxLength(50)]
        public string? LastPollStatus { get; set; }

        [Column("last_poll_error")]
        [MaxLength(2000)]
        public string? LastPollError { get; set; }

        [Column("last_successful_poll_at")]
        public DateTime? LastSuccessfulPollAt { get; set; }

        [Column("consecutive_failures")]
        public int ConsecutiveFailures { get; set; } = 0;

        [Column("total_statements_processed")]
        public long TotalStatementsProcessed { get; set; } = 0;

        [Column("total_transactions_processed")]
        public long TotalTransactionsProcessed { get; set; } = 0;

        [Column("next_poll_at")]
        public DateTime? NextPollAt { get; set; }

        [Column("is_paused")]
        public bool IsPaused { get; set; } = false;

        [Column("paused_at")]
        public DateTime? PausedAt { get; set; }

        [Column("paused_reason")]
        [MaxLength(500)]
        public string? PausedReason { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }

        [ForeignKey("BankProfileId")]
        public virtual BankProfileEntity? BankProfile { get; set; }
    }
}
