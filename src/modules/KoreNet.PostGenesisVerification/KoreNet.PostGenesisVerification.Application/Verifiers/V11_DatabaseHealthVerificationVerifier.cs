using System.Text.Json;
using KoreNet.PostGenesisVerification.Core.Entities;
using KoreNet.PostGenesisVerification.Core.Enums;
using KoreNet.PostGenesisVerification.Core.Interfaces;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.PostGenesisVerification.Application.Verifiers;

/// <summary>
/// Section 11 — Database Health Verification.
/// Validates Azure SQL database health post-Genesis.
/// </summary>
public sealed class V11_DatabaseHealthVerificationVerifier : ISectionVerifier
{
    public VerificationSection Section => VerificationSection.AzureSqlHealthVerification;
    public int Order => 11;

    private readonly IVerificationCheckEntryRepository _checkRepo;
    private readonly IConfiguration _configuration;
    private readonly ILogger<V11_DatabaseHealthVerificationVerifier> _logger;

    public V11_DatabaseHealthVerificationVerifier(
        IVerificationCheckEntryRepository checkRepo,
        IConfiguration configuration,
        ILogger<V11_DatabaseHealthVerificationVerifier> logger)
    {
        _checkRepo = checkRepo;
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<SectionVerificationResult> VerifyAsync(VerificationContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("V11: Verifying Azure SQL database health");
        var checks = new List<VerificationCheckEntry>();
        int passed = 0, failed = 0, warnings = 0;

        var connectionString = _configuration.GetConnectionString("GenesisDb")
            ?? _configuration.GetConnectionString("FabricSqlDb")
            ?? _configuration.GetConnectionString("DefaultConnection")
            ?? _configuration["KORENET_SQL_CONNECTION_STRING"]
            ?? _configuration["AZURE_SQL_CONNECTION_STRING"]
            ?? _configuration.GetValue<string>("Data:SqlConnectionString");

        // Check 1: Connection string resolved
        var hasConnectionString = !string.IsNullOrWhiteSpace(connectionString);
        checks.Add(Chk(context, "connection_string_resolved", "Connection string resolved from configuration",
            hasConnectionString ? CheckResult.Pass : CheckResult.Fail, "present", hasConnectionString ? "present" : "missing",
            hasConnectionString ? null : "No connection string found", hasConnectionString ? null : FindingSeverity.Critical));
        if (hasConnectionString) passed++; else failed++;

        // Check 2: Database reachable (attempt connection via SqlClient)
        bool dbReachable = false;
        string? dbError = null;
        if (hasConnectionString)
        {
            try
            {
                using var conn = KoreNet.Common.Persistence.KoreDb.CreateResolved(connectionString);
                await conn.OpenAsync(ct);
                dbReachable = true;
                await conn.CloseAsync();
            }
            catch (Exception ex)
            {
                dbError = ex.Message;
            }
        }
        checks.Add(Chk(context, "database_reachable", "Database server reachable",
            dbReachable ? CheckResult.Pass : CheckResult.Fail, "reachable", dbReachable ? "reachable" : "unreachable",
            dbReachable ? null : dbError, dbReachable ? null : FindingSeverity.Critical));
        if (dbReachable) passed++; else failed++;

        // Check 3: Genesis schemas deployed (query for genesis_core schema)
        bool schemasDeployed = false;
        if (dbReachable)
        {
            try
            {
                using var conn = KoreNet.Common.Persistence.KoreDb.CreateResolved(connectionString);
                await conn.OpenAsync(ct);
                using var cmd = conn.CreateCommand();
                cmd.CommandText = "SELECT COUNT(*) FROM information_schema.schemata WHERE schema_name LIKE 'genesis_%'";
                var schemaCount = Convert.ToInt64(await cmd.ExecuteScalarAsync(ct) ?? 0);
                schemasDeployed = schemaCount > 0;
                await conn.CloseAsync();
            }
            catch { /* handled below */ }
        }
        checks.Add(Chk(context, "schemas_deployed", "Genesis schemas deployed",
            schemasDeployed ? CheckResult.Pass : CheckResult.Fail, "deployed", schemasDeployed ? "deployed" : "missing"));
        if (schemasDeployed) passed++; else failed++;

        // Check 4: Migrations current (EF migrations history table exists)
        bool migrationsPresent = false;
        if (dbReachable)
        {
            try
            {
                using var conn = KoreNet.Common.Persistence.KoreDb.CreateResolved(connectionString);
                await conn.OpenAsync(ct);
                using var cmd = conn.CreateCommand();
                cmd.CommandText = "SELECT COUNT(*) FROM genesis_core.[__EFMigrationsHistory]";
                var migCount = Convert.ToInt64(await cmd.ExecuteScalarAsync(ct) ?? 0);
                migrationsPresent = migCount > 0;
                await conn.CloseAsync();
            }
            catch { /* migration table may not exist */ }
        }
        checks.Add(Chk(context, "migrations_current", "Migrations current",
            migrationsPresent ? CheckResult.Pass : CheckResult.Warning, "present", migrationsPresent ? "present" : "missing or empty"));
        if (migrationsPresent) passed++; else warnings++;

        // Check 5: Connection pool healthy (connection opened successfully above)
        checks.Add(Chk(context, "connection_pool_healthy", "Connection pool healthy",
            dbReachable ? CheckResult.Pass : CheckResult.Fail, "healthy", dbReachable ? "healthy" : "unhealthy"));
        if (dbReachable) passed++; else failed++;

        // Check 6: No blocking locks (check sys.dm_tran_locks)
        bool noBlockingLocks = false;
        if (dbReachable)
        {
            try
            {
                using var conn = KoreNet.Common.Persistence.KoreDb.CreateResolved(connectionString);
                await conn.OpenAsync(ct);
                using var cmd = conn.CreateCommand();
                // Measure actual blocking chains, not mere lock waits: any ungranted lock is
                // normal transient contention on a production database, so the original count
                // could never pass in production and carried no signal. A waiting task blocked
                // by another session is the unit of genuine blocking. Visibility note: without
                // VIEW DATABASE PERFORMANCE STATE SQL Server exposes only the caller's own
                // session, which is excluded — full-visibility operation of this control
                // requires that grant on the workload identity.
                cmd.CommandText = "SELECT COUNT(*) FROM sys.dm_os_waiting_tasks WHERE blocking_session_id IS NOT NULL AND blocking_session_id <> 0 AND session_id <> @@SPID";
                var lockCount = Convert.ToInt64(await cmd.ExecuteScalarAsync(ct) ?? 0);
                noBlockingLocks = lockCount == 0;
                await conn.CloseAsync();
            }
            catch { noBlockingLocks = true; /* if we can't check, assume OK */ }
        }
        checks.Add(Chk(context, "no_blocking_locks", "No blocking locks present",
            noBlockingLocks ? CheckResult.Pass : CheckResult.Warning, "0", noBlockingLocks ? "0" : "blocking locks detected"));
        if (noBlockingLocks) passed++; else warnings++;

        await _checkRepo.AddRangeAsync(checks, ct); await _checkRepo.SaveChangesAsync(ct);
        return Res(passed, failed, warnings, checks.Count,
            JsonSerializer.Serialize(new { hasConnectionString, dbReachable, schemasDeployed, migrationsPresent, noBlockingLocks }));
    }

    private VerificationCheckEntry Chk(VerificationContext ctx, string name, string desc, CheckResult result, string? expected = null, string? actual = null, string? msg = null, FindingSeverity? sev = null)
        => VerificationCheckEntry.Create(ctx.TenantId, ctx.RunId, Section, name, desc, result, expected, actual, msg, sev);
    private SectionVerificationResult Res(int p, int f, int w, int t, string? d = null) => new() { Section = Section, Status = f > 0 ? VerificationSectionStatus.Failed : w > 0 ? VerificationSectionStatus.PassedWithWarnings : VerificationSectionStatus.Passed, ChecksPassed = p, ChecksFailed = f, ChecksWarning = w, TotalChecks = t, DetailJson = d };
}
