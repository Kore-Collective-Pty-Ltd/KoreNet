using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.API.Data
{
    /// <summary>
    /// Backward-compatibility shim. The KoreNet.API persistence model has been
    /// folded into the shared <see cref="FabricDbContext"/> (SQL Server, schema
    /// "korenet"): entity types live in Fabric.Data/Data/Models/KoreNetApiEntities.cs
    /// and KoreNetApiBicEntities.cs, the fluent configuration — ported verbatim
    /// from this class's original OnModelCreating — in
    /// Fabric.Data/Data/Configuration/KoreNetApiConfigurations.cs, and the DbSets in
    /// Fabric.Data/Data/FabricDbContext.KoreNetApi.cs.
    ///
    /// Keeps the legacy type name so EscrowSettlementService, the design-time
    /// factory, the migration snapshot and DI registrations keep compiling.
    ///
    /// Note on LinkedBankAccounts: the base context exposes
    /// <c>OpenBankingLinkedAccounts</c> for the open-banking domain because the
    /// un-prefixed name belongs to the vault-linked account domain
    /// (<c>LinkedBankAccountEntity</c>). The alias below preserves the original
    /// open-banking semantics of this DbSet under its historical name.
    /// </summary>
    public class KoreNetDbContext : FabricDbContext
    {
        public KoreNetDbContext(DbContextOptions<KoreNetDbContext> options) : base(options)
        {
        }

        /// <summary>
        /// Historical open-banking linked accounts set (Consent-navigated).
        /// Alias for the shared <c>OpenBankingLinkedAccounts</c> set.
        /// </summary>
        public new DbSet<OpenBankingLinkedAccount> LinkedBankAccounts => Set<OpenBankingLinkedAccount>();
    }
}
