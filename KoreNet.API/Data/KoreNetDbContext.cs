using Microsoft.EntityFrameworkCore;

namespace KoreNet.API.Data
{
    public class KoreNetDbContext : DbContext
    {
        public KoreNetDbContext(DbContextOptions<KoreNetDbContext> options) : base(options)
        {
        }
        
        public DbSet<EscrowSettlementEntity> EscrowSettlements { get; set; } = null!;
        
        protected override void OnModelCreating(ModelBuilder modelBuilder)
        {
            base.OnModelCreating(modelBuilder);
            
            modelBuilder.Entity<EscrowSettlementEntity>(entity =>
            {
                entity.HasKey(e => e.EscrowId);
                entity.HasIndex(e => e.Uetr);
                entity.HasIndex(e => e.BankInstructionReference);
                entity.HasIndex(e => e.InitiatedAt);
                entity.HasIndex(e => e.FinalStatus);
            });
        }
    }
}
