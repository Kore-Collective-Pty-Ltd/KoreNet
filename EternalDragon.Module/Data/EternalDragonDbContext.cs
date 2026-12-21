using Microsoft.EntityFrameworkCore;
using EternalDragon.Module.Models;

namespace EternalDragon.Module.Data;

public sealed class EternalDragonDbContext : DbContext
{
    public EternalDragonDbContext(DbContextOptions<EternalDragonDbContext> options) : base(options) { }

    public DbSet<ChronicleEntry> Chronicles => Set<ChronicleEntry>();
    public DbSet<DoctrineDocument> Doctrines => Set<DoctrineDocument>();
    public DbSet<ContinuityCustodian> Custodians => Set<ContinuityCustodian>();

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<ChronicleEntry>(e =>
        {
            e.HasKey(x => x.EntryId);
            e.HasIndex(x => x.CorrelationId);
            e.HasIndex(x => x.EntryType);
            e.HasIndex(x => x.RecordedAt);
            e.Property(x => x.IsActive).HasComputedColumnSql("(\"SupersededBy\" IS NULL)", stored: true);
        });

        modelBuilder.Entity<DoctrineDocument>(e =>
        {
            e.HasKey(x => x.DoctrineId);
            e.HasIndex(x => new { x.DoctrineKey, x.Version }).IsUnique();
            e.HasIndex(x => x.Status);
            e.Ignore(x => x.IsActive);
        });

        modelBuilder.Entity<ContinuityCustodian>(e =>
        {
            e.HasKey(x => x.CustodianId);
            e.HasIndex(x => x.Role);
            e.Ignore(x => x.IsActive);
        });
    }
}
