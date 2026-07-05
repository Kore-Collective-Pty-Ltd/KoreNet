using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities.CardIssuance
{
    /// <summary>
    /// Represents a batch of blank, unissued card stock received from a supplier.
    /// KoreOne Global Black Mastercard World Elite issuing program.
    /// </summary>
    [Table("card_stock_batches")]
    public class CardStockBatchEntity
    {
        [Key]
        [Column("id")]
        public long Id { get; set; }

        [Required]
        [Column("scheme")]
        [MaxLength(50)]
        public string Scheme { get; set; } = "MASTERCARD";

        [Required]
        [Column("product_tier")]
        [MaxLength(50)]
        public string ProductTier { get; set; } = "WORLD_ELITE";

        [Required]
        [Column("program_code")]
        [MaxLength(100)]
        public string ProgramCode { get; set; } = "KOREONE_GLOBAL_BLACK_WE";

        [Required]
        [Column("supplier")]
        [MaxLength(200)]
        public string Supplier { get; set; } = string.Empty;

        [Required]
        [Column("batch_ref")]
        [MaxLength(100)]
        public string BatchRef { get; set; } = string.Empty;

        [Required]
        [Column("quantity")]
        public int Quantity { get; set; }

        [Required]
        [Column("status")]
        [MaxLength(50)]
        public string Status { get; set; } = CardStockBatchStatus.RECEIVED;

        [Column("received_at")]
        public DateTime ReceivedAt { get; set; } = DateTime.UtcNow;

        [Column("qc_passed_at")]
        public DateTime? QcPassedAt { get; set; }

        [Column("locked_at")]
        public DateTime? LockedAt { get; set; }

        [Column("depleted_at")]
        public DateTime? DepletedAt { get; set; }

        [Column("supplier_invoice_ref")]
        [MaxLength(100)]
        public string? SupplierInvoiceRef { get; set; }

        [Column("supplier_delivery_note")]
        [MaxLength(100)]
        public string? SupplierDeliveryNote { get; set; }

        [Column("warehouse_location")]
        [MaxLength(200)]
        public string? WarehouseLocation { get; set; }

        [Column("bin_range")]
        [MaxLength(20)]
        public string? BinRange { get; set; }

        [Column("card_design_ref")]
        [MaxLength(100)]
        public string? CardDesignRef { get; set; }

        [Column("chip_type")]
        [MaxLength(50)]
        public string? ChipType { get; set; }

        [Column("contactless_enabled")]
        public bool ContactlessEnabled { get; set; } = true;

        [Column("dual_interface")]
        public bool DualInterface { get; set; } = true;

        [Column("notes")]
        public string? Notes { get; set; }

        [Column("lick_signature_hash")]
        [MaxLength(128)]
        public string? LickSignatureHash { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        // Navigation property
        public virtual ICollection<CardStockItemEntity> Items { get; set; } = new List<CardStockItemEntity>();
    }

    /// <summary>
    /// Card stock batch status values
    /// </summary>
    public static class CardStockBatchStatus
    {
        public const string RECEIVED = "RECEIVED";
        public const string QC_PASSED = "QC_PASSED";
        public const string LOCKED = "LOCKED";
        public const string DEPLETED = "DEPLETED";
    }
}
