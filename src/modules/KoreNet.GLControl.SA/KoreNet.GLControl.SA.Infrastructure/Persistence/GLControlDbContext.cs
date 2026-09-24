using KoreNet.GLControl.SA.Core.Entities;
using KoreNet.Persistence.Postgres.Conventions;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.GLControl.SA.Infrastructure.Persistence;

public sealed class GLControlDbContext : DbContext
{
    public DbSet<GlSuspense> GlSuspenses => Set<GlSuspense>();
    public DbSet<GlBalanceRun> GlBalanceRuns => Set<GlBalanceRun>();

    public GLControlDbContext(DbContextOptions<GLControlDbContext> options) : base(options) { }

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);

        modelBuilder.Entity<GlSuspense>(e =>
        {
            e.ToTable("sa_gl_suspense");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.SuspenseState).HasConversion<string>().HasMaxLength(50);
            e.Property(x => x.GlRefs).HasMaxLength(1024);
            e.Property(x => x.EvidenceJson).HasColumnType("jsonb");
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => new { x.TenantId, x.TransactionId });
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.Entity<GlBalanceRun>(e =>
        {
            e.ToTable("sa_gl_balance_runs");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.TotalsJson).HasColumnType("jsonb");
            e.Property(x => x.ExceptionsJson).HasColumnType("jsonb");
            e.HasIndex(x => x.TenantId);
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.ApplySnakeCaseNaming();
    }
}
