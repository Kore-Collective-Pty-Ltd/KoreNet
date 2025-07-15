using System;
using System.ComponentModel.DataAnnotations;

namespace Fabric.Data.Data.Models
{
    public class BankAccountPairing
    {
        [Key] public Guid Id { get; set; }
        public Guid VaultId { get; set; }
        public string BankName { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string RoutingNumber { get; set; } = string.Empty;
        public string IBAN { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
        public JurisdictionType Jurisdiction { get; set; }
        public bool IsActive { get; set; } = true;
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime LastModified { get; set; } = DateTime.UtcNow;
        
        public VaultRecord Vault { get; set; }
    }
}
