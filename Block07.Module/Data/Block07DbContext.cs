using Block07.Module.Models;
using Microsoft.EntityFrameworkCore;

namespace Block07.Module.Data;

/// <summary>
/// EF Core persistence context for the Block07 final-extinguishment ledger.
/// Replaces the previous in-memory ConcurrentDictionary store. Extinguishment
/// records are append-only/immutable, so the domain record is used directly as
/// the entity (insert + query only — never mutated).
/// </summary>
public class Block07DbContext : DbContext
{
    public Block07DbContext(DbContextOptions<Block07DbContext> options) : base(options) { }

    public DbSet<ExtinguishmentRecord> Extinguishments { get; set; } = null!;

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);
        modelBuilder.HasDefaultSchema("block07");

        modelBuilder.Entity<ExtinguishmentRecord>(entity =>
        {
            entity.ToTable("extinguishments");
            entity.HasKey(e => e.RecordId);
            entity.Property(e => e.RecordId).ValueGeneratedNever();
            entity.Property(e => e.ExtinguishedAmount).HasPrecision(38, 18);
            entity.HasIndex(e => e.ObligationId);
            entity.HasIndex(e => e.ExtinguishedAt);
            entity.HasIndex(e => e.AuditHash);
        });
    }
}
