using Microsoft.EntityFrameworkCore;
using KoreNet.API.Models;
using KoreNet.API.Models.OpenBanking;

namespace KoreNet.API.Data
{
    public class KoreNetDbContext : DbContext
    {
        public KoreNetDbContext(DbContextOptions<KoreNetDbContext> options) : base(options)
        {
        }
        
        public DbSet<EscrowSettlementEntity> EscrowSettlements { get; set; } = null!;
        public DbSet<TransactionErrorLog> TransactionErrorLogs { get; set; } = null!;
        public DbSet<BankConsent> BankConsents { get; set; } = null!;
        public DbSet<LinkedBankAccount> LinkedBankAccounts { get; set; } = null!;
        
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
            
            modelBuilder.Entity<TransactionErrorLog>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => new { e.Context, e.EntityId });
                entity.HasIndex(e => e.CorrelationId);
                entity.HasIndex(e => e.UserEmail);
                entity.HasIndex(e => e.Timestamp);
            });

            modelBuilder.Entity<BankConsent>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.UserId);
                entity.HasIndex(e => e.ConsentId).IsUnique();
                entity.HasIndex(e => e.RedirectState);
                entity.HasIndex(e => new { e.Provider, e.Status });
                entity.HasIndex(e => e.Status);
            });

            modelBuilder.Entity<LinkedBankAccount>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.ConsentId);
                entity.HasIndex(e => new { e.ProviderAccountId, e.Provider }).IsUnique();
                entity.HasOne(e => e.Consent)
                    .WithMany(c => c.Accounts)
                    .HasForeignKey(e => e.ConsentId)
                    .OnDelete(DeleteBehavior.Cascade);
            });
        }
    }
}
