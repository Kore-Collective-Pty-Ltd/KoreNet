using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Tests;

public sealed class BankProfileSqlFixture : IAsyncDisposable
{
    public OnboardingDbContext Db { get; }
    public BankProfileService Service { get; }

    private BankProfileSqlFixture(OnboardingDbContext db)
    {
        Db = db;
        var audit = new AuditFabric(db, new DsmHasher());
        var onboarding = new OnboardingService(db, new OnboardingStateMachine(), new TemplateResolver(),
            new CapabilityResolver(), new PolicyEngine(), audit, new RegistryQueryService(db));
        Service = new BankProfileService(db, onboarding, audit);
    }

    public static async Task<BankProfileSqlFixture> CreateAsync(OnboardingApplicationEntity application)
    {
        var database = $"KoreNetBankProfileTest_{Guid.NewGuid():N}";
        var db = new OnboardingDbContext(new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseSqlServer($"Server=(localdb)\\MSSQLLocalDB;Database={database};Integrated Security=true;Encrypt=true;TrustServerCertificate=true").Options);
        var fixture = new BankProfileSqlFixture(db);
        try
        {
            await db.Database.EnsureCreatedAsync();
            await db.Database.ExecuteSqlRawAsync("CREATE SCHEMA kore_control;");
            await db.Database.ExecuteSqlRawAsync("""
                CREATE TABLE kore_control.autonomy_latch (
                    id int NOT NULL PRIMARY KEY,
                    state nvarchar(16) NOT NULL,
                    changed_at_utc datetime2 NOT NULL,
                    changed_by nvarchar(128) NOT NULL,
                    reason nvarchar(256) NULL);
                INSERT kore_control.autonomy_latch (id, state, changed_at_utc, changed_by, reason)
                VALUES (1, 'ARMED', SYSUTCDATETIME(), 'isolated-test-fixture', 'Disposable LocalDB only');
                """);
            db.Applications.Add(application);
            await db.SaveChangesAsync();
            return fixture;
        }
        catch
        {
            await fixture.DisposeAsync();
            throw;
        }
    }

    public async ValueTask DisposeAsync()
    {
        try { await Db.Database.EnsureDeletedAsync(); }
        finally { await Db.DisposeAsync(); }
    }
}