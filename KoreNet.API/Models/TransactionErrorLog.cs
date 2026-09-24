using System;
using System.ComponentModel.DataAnnotations;

namespace KoreNet.API.Models
{
    public class TransactionErrorLog
    {
        [Key]
        public int Id { get; set; }
        
        [Required]
        [MaxLength(50)]
        public string Context { get; set; } = string.Empty; // card, banking, crypto, payment, bond, vault, subdomain
        
        [Required]
        [MaxLength(200)]
        public string EntityId { get; set; } = string.Empty; // cardId, accountId, walletId, etc.
        
        [Required]
        [MaxLength(100)]
        public string Operation { get; set; } = string.Empty; // freezeCard, bankTransfer, etc.
        
        public int? StatusCode { get; set; }
        
        [MaxLength(100)]
        public string? ErrorCode { get; set; }
        
        [MaxLength(2000)]
        public string? ErrorMessage { get; set; }
        
        [MaxLength(64)]
        public string? PayloadHash { get; set; } // SHA256 hash, no PII
        
        [MaxLength(100)]
        public string? CorrelationId { get; set; }
        
        [MaxLength(200)]
        public string? UserEmail { get; set; }
        
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
        
        [MaxLength(500)]
        public string? AdditionalData { get; set; } // JSON for extra context
    }
}
