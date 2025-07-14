using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data.Models;

namespace Fabric.Data.Data
{
    public class FabricDbContext : DbContext
    {
        public FabricDbContext(DbContextOptions<FabricDbContext> opts) : base(opts) { }
        public DbSet<VaultRecord> Vaults { get; set; }
        public DbSet<IdentityRecord> Identities { get; set; }
        public DbSet<ValueRecord> Values { get; set; }
        public DbSet<SequenceRecord> Sequences { get; set; }
        
        public DbSet<KoreIdType> KoreIdTypes { get; set; }
        public DbSet<KoreTreasury> KoreTreasuries { get; set; }
        public DbSet<KoreNetwork> KoreNetworks { get; set; }
        public DbSet<KoreNetworkCurrent> KoreNetworkCurrents { get; set; }
        public DbSet<KoreCurrency> KoreCurrencies { get; set; }
        public DbSet<KoreSequence> KoreSequences { get; set; }
        public DbSet<KoreGuidRegistry> KoreGuidRegistry { get; set; }

        protected override void OnModelCreating(ModelBuilder model)
        {
            model.Entity<SequenceRecord>()
                 .HasKey(s => new { s.Type, s.MonthYear });
                 
            model.Entity<KoreSequence>()
                 .HasKey(s => new { s.MonthYear, s.CurrentType, s.Treasury, s.Network, s.Currency });
        }
    }
}
