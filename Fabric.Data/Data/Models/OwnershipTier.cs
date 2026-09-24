namespace Fabric.Data.Data.Models
{
    /// <summary>
    /// Ownership class of a vault. Determines which parties may be recorded in
    /// OwnerId / JointOwners and which instrument must be referenced in
    /// OwnershipEvidenceRef before the record is relied on externally.
    /// </summary>
    public enum OwnershipTier
    {
        /// <summary>No ownership instrument identified. Record must not be presented as evidence.</summary>
        Unassigned = 0,

        /// <summary>Infinity account — single natural-person holder.</summary>
        InfinityAccount = 1,

        /// <summary>Infinity vault — entity plus joint natural-person holder, with named custodians.</summary>
        InfinityVault = 2,

        /// <summary>Infinity Foundation account — held by the 4ONE7 / NOMFC foundation entity.</summary>
        InfinityFoundationAccount = 3,

        /// <summary>Corporate treasury vault held by the operating entity.</summary>
        Corporate = 4,

        /// <summary>Owned by the operating entity, operated by a third-party custodian tenant.</summary>
        TenantCustodied = 5,

        /// <summary>Platform-internal vault with no external ownership claim.</summary>
        SystemInternal = 6
    }
}
