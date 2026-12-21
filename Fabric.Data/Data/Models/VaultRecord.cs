using System;
using System.ComponentModel.DataAnnotations;
namespace Fabric.Data.Data.Models
{
    public class VaultRecord
    {
        [Key] public string Id { get; set; } = string.Empty;
        public string OwnerId { get; set; } = string.Empty;
        public double Balance { get; set; }
        public string EncryptedOwnerId { get; set; } = string.Empty;
        public VaultType VaultType { get; set; } = VaultType.Standard;
        public OrganizationType OrganizationType { get; set; } = OrganizationType.STANDARD;
        public bool IsPayLockXVault { get; set; } = false;
        public int MultiSigThreshold { get; set; } = 1;
        public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
        public double WeeklyLimit { get; set; } = 1000000;
        public double DailyLimit { get; set; } = 200000;
        public double PerTxLimit { get; set; } = 100000;
        public string CallableInsuranceBondId { get; set; } = string.Empty;
        public JurisdictionType? Jurisdiction { get; set; }
        public string RegulatoryComplianceLevel { get; set; } = string.Empty;
        public bool EnableInfinityFeatures { get; set; } = false;
        public bool EnableDrawdownManagement { get; set; } = false;
        public bool EnableImmediateSettlement { get; set; } = false;
        public string Custodian { get; set; } = string.Empty;
        public string[] SecondaryCustodians { get; set; } = Array.Empty<string>();
        public string[] JointOwners { get; set; } = Array.Empty<string>();
        public OwnershipTier OwnershipTier { get; set; } = OwnershipTier.Unassigned;
        public string OwnershipEvidenceRef { get; set; } = string.Empty;
        public string[] IntegrationTags { get; set; } = Array.Empty<string>();
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime LastModified { get; set; } = DateTime.UtcNow;
        public string? AuditTrail { get; set; }
        public bool IsLocked { get; set; } = false;
        public string Currency { get; set; } = "EUR";
        public string VaultName { get; set; } = string.Empty;
        public string[] PairedWallets { get; set; } = Array.Empty<string>();
        public string[] IssuedCards { get; set; } = Array.Empty<string>();
    }
}
