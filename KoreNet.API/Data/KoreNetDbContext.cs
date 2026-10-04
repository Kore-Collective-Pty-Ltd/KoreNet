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

        // BIC Directory — Full global SWIFT BIC directory (~45,000 banks) persisted to PostgreSQL
        public DbSet<BicDirectoryEntity> BicDirectory { get; set; } = null!;
        public DbSet<BankDeploymentEntity> BankDeployments { get; set; } = null!;
        public DbSet<GlobalDeploymentRunEntity> GlobalDeploymentRuns { get; set; } = null!;
        public DbSet<OpenBankingPayment> OpenBankingPayments { get; set; } = null!;

        protected override void OnModelCreating(ModelBuilder modelBuilder)
        {
            base.OnModelCreating(modelBuilder);

            // The Azure SQL estate ports PostgreSQL public.<name> tables into the
            // fabric schema; unqualified entities must resolve there under the
            // SqlServer provider (dbo would miss them).
            var isSqlServer = Database.IsSqlServer();
            if (isSqlServer)
            {
                modelBuilder.HasDefaultSchema("fabric");
                foreach (var entityType in modelBuilder.Model.GetEntityTypes())
                foreach (var property in entityType.GetProperties())
                {
                    var columnType = property.GetColumnType();
                    var mapped = columnType switch
                    {
                        "jsonb" or "text" or "text[]" => "nvarchar(max)",
                        "uuid" => "uniqueidentifier",
                        "timestamptz" or "timestamp with time zone" or "timestamp without time zone" => "datetime2",
                        "bytea" => "varbinary(max)",
                        _ => columnType
                    };
                    if (!string.Equals(mapped, columnType, System.StringComparison.Ordinal))
                        property.SetColumnType(mapped);
                }
            }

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

            // ─── BIC Directory tables ────────────────────────────────────────
            modelBuilder.Entity<BicDirectoryEntity>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.InstitutionId).IsUnique();
                entity.HasIndex(e => e.SwiftBic).IsUnique();
                entity.HasIndex(e => e.Country);
                entity.HasIndex(e => e.Region);
                entity.HasIndex(e => e.PrimaryCurrency);
                entity.HasIndex(e => new { e.Country, e.Region });
                entity.HasIndex(e => e.DeploymentComplete);
                entity.HasIndex(e => e.FullyActivated);
            });

            modelBuilder.Entity<BankDeploymentEntity>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.InstitutionId);
                entity.HasIndex(e => e.SwiftBic);
                entity.HasIndex(e => e.DeploymentId);
                entity.HasIndex(e => e.Country);
                entity.HasIndex(e => e.DeployedAt);
            });

            modelBuilder.Entity<GlobalDeploymentRunEntity>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.DeploymentId).IsUnique();
                entity.HasIndex(e => e.DeployedAt);
            });

            modelBuilder.Entity<OpenBankingPayment>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.PaymentId).IsUnique();
                entity.HasIndex(e => e.Status);
                entity.HasIndex(e => e.SettlementStatus);
                entity.HasIndex(e => e.CreatedAt);
            });

            if (isSqlServer)
            {
                // SQL Server rejects cascade/set-null referential actions that
                // produce cycles or multiple cascade paths. Client* behaviours
                // preserve the EF-level semantics while the database enforces
                // plain referential integrity.
                foreach (var fk in modelBuilder.Model.GetEntityTypes().SelectMany(e => e.GetDeclaredForeignKeys()))
                {
                    fk.DeleteBehavior = fk.DeleteBehavior switch
                    {
                        DeleteBehavior.Cascade => DeleteBehavior.ClientCascade,
                        DeleteBehavior.SetNull => DeleteBehavior.ClientSetNull,
                        _ => fk.DeleteBehavior
                    };
                }
            }
        }
    }
}
