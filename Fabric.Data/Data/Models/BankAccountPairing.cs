using System;
using System.ComponentModel.DataAnnotations;

namespace Fabric.Data.Data.Models
{
    public class BankAccountPairing
    {
        [Key] public string Id { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string RoutingNumber { get; set; } = string.Empty;
        public string IBAN { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
        public JurisdictionType Jurisdiction { get; set; }
        /// <summary>
        /// Internal provisioning state — the pairing record exists and may be used
        /// by KoreNet-side flows. IsActive does NOT mean the bank/correspondent
        /// accepted the relationship; see <see cref="BankAccepted"/>.
        /// </summary>
        public bool IsActive { get; set; } = true;
        /// <summary>
        /// External acceptance: set true only when bank-side confirmation evidence
        /// (bank acknowledgement, signed acceptance, live credential-bound exchange)
        /// has been recorded in <see cref="BankAcceptanceEvidence"/>. An internal
        /// record write must never set this.
        /// </summary>
        public bool BankAccepted { get; set; } = false;
        public DateTime? BankAcceptedAt { get; set; }
        public string BankAcceptanceEvidence { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime LastModified { get; set; } = DateTime.UtcNow;

        public bool IsGlobalCollateralAccount { get; set; } = false;
        public bool IsNostroAccount { get; set; } = false;
        public bool IsInfinityAccount { get; set; } = false;
        public bool IsClientFacing { get; set; } = false;
        public string CollateralAccountType { get; set; } = string.Empty;
        public string NostroAccountReference { get; set; } = string.Empty;
        public bool EscrowEnabled { get; set; } = true;
        public bool LedgerSyncEnabled { get; set; } = true;
        public bool STPEnabled { get; set; } = true;
        public bool MoneyCreationEnabled { get; set; } = true;
        public bool GoldCertificatesEnabled { get; set; } = true;

        
        public VaultRecord Vault { get; set; }
    }
}
