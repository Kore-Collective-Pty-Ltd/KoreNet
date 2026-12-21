using EternalGateway.Module.Models;
using Microsoft.EntityFrameworkCore;

namespace EternalGateway.Module.Data;

public sealed class EternalGatewayDbContext : DbContext
{
    public EternalGatewayDbContext(DbContextOptions<EternalGatewayDbContext> options) : base(options) { }

    public DbSet<SovereignTreaty> Treaties => Set<SovereignTreaty>();
    public DbSet<TreatySignature> TreatySignatures => Set<TreatySignature>();
    public DbSet<SovereignParticipant> Participants => Set<SovereignParticipant>();

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<SovereignTreaty>(e =>
        {
            e.HasKey(x => x.TreatyId);
            e.HasIndex(x => new { x.ParticipantASovereignId, x.ParticipantBSovereignId, x.Status });
            e.HasMany(x => x.Signatures).WithOne().HasForeignKey(s => s.TreatyId);
            e.Ignore(x => x.IsActive);
        });

        modelBuilder.Entity<TreatySignature>(e =>
        {
            e.HasKey(x => x.SignatureId);
            e.HasIndex(x => x.TreatyId);
        });

        modelBuilder.Entity<SovereignParticipant>(e =>
        {
            e.HasKey(x => x.ParticipantId);
            e.HasIndex(x => x.SovereignId).IsUnique();
            e.HasIndex(x => x.Jurisdiction);
        });
    }
}
