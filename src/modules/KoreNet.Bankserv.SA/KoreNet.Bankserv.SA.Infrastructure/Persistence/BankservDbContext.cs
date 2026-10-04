using KoreNet.Bankserv.SA.Core.Entities;
using KoreNet.Persistence.SqlServer.Conventions;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Bankserv.SA.Infrastructure.Persistence;

public sealed class BankservDbContext : DbContext
{
    public DbSet<BankservFile> BankservFiles => Set<BankservFile>();
    public DbSet<BankservBatch> BankservBatches => Set<BankservBatch>();
    public DbSet<BankservItem> BankservItems => Set<BankservItem>();
    public DbSet<BankservReturn> BankservReturns => Set<BankservReturn>();
    public DbSet<BankservSettlementConfirmation> BankservSettlementConfirmations => Set<BankservSettlementConfirmation>();

    public BankservDbContext(DbContextOptions<BankservDbContext> options) : base(options) { }

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        var jsonColumnType = Database.IsSqlServer() ? "nvarchar(max)" : "jsonb";

        base.OnModelCreating(modelBuilder);

        modelBuilder.Entity<BankservFile>(e =>
        {
            e.ToTable("bankserv_files");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.Checksum).HasMaxLength(128);
            e.Property(x => x.FileName).HasMaxLength(512);
            e.Property(x => x.EvidenceJson).HasColumnType(jsonColumnType);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => new { x.TenantId, x.Checksum }).IsUnique();
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.Entity<BankservBatch>(e =>
        {
            e.ToTable("bankserv_batches");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.Cycle).HasMaxLength(64);
            e.Property(x => x.TotalsJson).HasColumnType(jsonColumnType);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => new { x.TenantId, x.FileId });
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.Entity<BankservItem>(e =>
        {
            e.ToTable("bankserv_items");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.TxnMatchKey).HasMaxLength(256);
            e.Property(x => x.ExternalReference).HasMaxLength(256);
            e.Property(x => x.Amount).HasColumnType("numeric(19,4)");
            e.Property(x => x.Currency).HasMaxLength(3);
            e.Property(x => x.PayloadJson).HasColumnType(jsonColumnType);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => new { x.TenantId, x.TxnMatchKey });
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.Entity<BankservReturn>(e =>
        {
            e.ToTable("bankserv_returns");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.ReasonCode).HasMaxLength(16);
            e.Property(x => x.ReasonText).HasMaxLength(512);
            e.Property(x => x.PayloadJson).HasColumnType(jsonColumnType);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => new { x.TenantId, x.TransactionId });
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.Entity<BankservSettlementConfirmation>(e =>
        {
            e.ToTable("bankserv_settlement_confirmations");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.PayloadJson).HasColumnType(jsonColumnType);
            e.Property(x => x.SettlementReference).HasMaxLength(256);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => new { x.TenantId, x.TransactionId }).IsUnique();
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.ApplySnakeCaseNaming();
    }
}
