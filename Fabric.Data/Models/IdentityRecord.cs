using System;
using System.ComponentModel.DataAnnotations;

namespace Fabric.Data.Models
{
    public class IdentityRecord
    {
        [Key]
        public string Id { get; set; } = string.Empty;
        public string UserId { get; set; } = string.Empty;
        public string IdentityType { get; set; } = string.Empty;
        public string EncryptedIdentityData { get; set; } = string.Empty;
        public string KeyId { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public DateTime UpdatedAt { get; set; }
        public bool IsVerified { get; set; } = false;
        public bool IsActive { get; set; } = true;
    }
}
