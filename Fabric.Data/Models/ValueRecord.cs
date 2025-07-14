using System;
using System.ComponentModel.DataAnnotations;

namespace Fabric.Data.Models
{
    public class ValueRecord
    {
        [Key]
        public string Id { get; set; } = string.Empty;
        public string ValueType { get; set; } = string.Empty;
        public string EncryptedValue { get; set; } = string.Empty;
        public string KeyId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public DateTime UpdatedAt { get; set; }
        public string CreatedBy { get; set; } = string.Empty;
        public bool IsActive { get; set; } = true;
    }
}
