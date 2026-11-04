using FastPass.Module.Models;
using Microsoft.EntityFrameworkCore;

namespace FastPass.Module.Data;

public sealed class FastPassDbContext : DbContext
{
    public FastPassDbContext(DbContextOptions<FastPassDbContext> options) : base(options) { }

    public DbSet<SettlementInstruction> Instructions => Set<SettlementInstruction>();
    public DbSet<TransitEnvelope> TransitLog => Set<TransitEnvelope>();

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<SettlementInstruction>(e =>
        {
            e.HasKey(x => x.InstructionId);
            e.HasIndex(x => x.CorrelationId).IsUnique();
            e.HasIndex(x => x.State);
            e.HasIndex(x => x.DebtorSovereignId);
            e.HasIndex(x => x.CreditSovereignId);
            e.HasIndex(x => x.SubmittedAt);
            e.Property(x => x.Amount).HasPrecision(28, 8);
            e.HasMany(x => x.TransitLog).WithOne().HasForeignKey(t => t.InstructionId);
            e.Ignore(x => x.IsFinal);
        });

        modelBuilder.Entity<TransitEnvelope>(e =>
        {
            e.HasKey(x => x.EnvelopeId);
            e.HasIndex(x => x.InstructionId);
            e.HasIndex(x => x.TransitionedAt);
        });
    }
}
