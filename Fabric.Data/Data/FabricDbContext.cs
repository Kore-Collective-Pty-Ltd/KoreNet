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

        protected override void OnModelCreating(ModelBuilder model)
        {
            model.Entity<SequenceRecord>()
                 .HasKey(s => new { s.Type, s.MonthYear });
        }
    }
}
