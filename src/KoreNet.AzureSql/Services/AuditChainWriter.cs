using System.Data;
using KoreNet.AzureSql.Entities.Evidence;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.AzureSql.Services;

/// <summary>
/// Serialised append for the hash-chained <c>evidence.audit_events</c> table.
/// </summary>
/// <remarks>
/// The chain trigger (<c>evidence.TR_audit_events_chain_intact</c>) rejects any
/// insert whose previous_hash is not the entry_hash of the immediately
/// preceding row (SQL error 50021). Two concurrent writers that read the same
/// tip therefore cannot both land: one wins, the other is rejected. Because
/// multiple host replicas write the chain, in-process locking alone is not
/// enough — the read-tip-plus-insert sequence is serialised at the database
/// with a SQL Server application lock (<c>sp_getapplock</c>, resource
/// 'evidence_audit_chain'), so cross-process writers queue instead of
/// colliding. A bounded retry that re-reads the tip is kept as a second line
/// of defence for any writer that bypasses the lock, and a process-wide
/// semaphore cheaply serialises writers inside this process. On non-SQL-Server
/// providers (tests) the application lock is skipped and the semaphore alone
/// applies. Failure after every retry is rethrown — an audit event is never
/// silently dropped.
/// </remarks>
internal static class AuditChainWriter
{
    internal const string LockResource = "evidence_audit_chain";
    private const int MaxAttempts = 5;
    private const int LockTimeoutMs = 15000;

    /// <summary>
    /// SQL error raised by the chain-intact trigger when the predecessor moved.
    /// </summary>
    internal const int ChainConflictError = 50021;

    /// <summary>
    /// "The transaction ended in the trigger" — surfaces alongside the trigger's
    /// own error because the trigger rolls back before throwing.
    /// </summary>
    private const int TriggerRollbackError = 3609;

    private static readonly SemaphoreSlim ProcessGate = new(1, 1);

    /// <summary>
    /// Read the current chain tip, link <paramref name="entity"/> to it, compute
    /// its entry hash and commit, all inside the serialised section. The entity
    /// must not already be tracked. Throws if the append cannot be committed
    /// after <see cref="MaxAttempts"/> attempts.
    /// </summary>
    public static async Task AppendAsync(
        KoreNetSqlDbContext db, AuditEvent entity, CancellationToken ct)
    {
        await ProcessGate.WaitAsync(ct);
        try
        {
            // GetDbConnection() is relational-only and throws on non-relational
            // providers (the InMemory test provider), so the provider check must
            // happen by name before any relational API is touched.
            var sql = db.Database.ProviderName?.Contains("SqlServer") == true
                ? db.Database.GetDbConnection() as SqlConnection
                : null;
            var openedHere = false;
            var lockHeld = false;
            if (sql is not null)
            {
                if (sql.State != ConnectionState.Open)
                {
                    await sql.OpenAsync(ct);
                    openedHere = true;
                }

                await AcquireAppLockAsync(sql, ct);
                lockHeld = true;
            }

            try
            {
                await AppendWithRetriesAsync(db, entity, ct);
            }
            finally
            {
                if (lockHeld)
                {
                    await ReleaseAppLockAsync(sql!, ct);
                }

                if (openedHere)
                {
                    sql!.Close();
                }
            }
        }
        finally
        {
            ProcessGate.Release();
        }
    }

    private static async Task AppendWithRetriesAsync(
        KoreNetSqlDbContext db, AuditEvent entity, CancellationToken ct)
    {
        var added = false;
        for (var attempt = 1; ; attempt++)
        {
            // The tip is re-read on every attempt: a retry that chained onto the
            // predecessor it first read would be rejected again for the same reason.
            var previousHash = await db.AuditEvents.AsNoTracking()
                .OrderByDescending(x => x.EventPk)
                .Select(x => x.EntryHash)
                .FirstOrDefaultAsync(ct);

            entity.PreviousHash = previousHash;
            entity.EntryHash = KoreNetDataGrpcService.ComputeEntryHash(entity);

            if (!added)
            {
                db.AuditEvents.Add(entity);
                added = true;
            }

            try
            {
                await db.SaveChangesAsync(ct);
                return;
            }
            catch (Exception ex) when (IsChainConflict(ex) && attempt < MaxAttempts)
            {
                // A writer that bypassed the application lock won the tip. The
                // failed save rolled back, so the entity is still Added and the
                // next attempt re-reads the new tip and recomputes both hashes.
                await Task.Delay(TimeSpan.FromMilliseconds(25 * attempt), ct);
            }
        }
    }

    /// <summary>
    /// True when the failure is the chain trigger rejecting an insert whose
    /// predecessor advanced under it — the only failure a retry can fix.
    /// </summary>
    internal static bool IsChainConflict(Exception ex)
    {
        for (var current = ex; current is not null; current = current.InnerException)
        {
            if (current is SqlException sql
                && sql.Errors.Cast<SqlError>().Any(
                    e => e.Number is ChainConflictError or TriggerRollbackError))
            {
                return true;
            }
        }

        return false;
    }

    private static async Task AcquireAppLockAsync(SqlConnection connection, CancellationToken ct)
    {
        await using var command = connection.CreateCommand();
        // The lock result is the procedure's return code, not a result set —
        // capture it into a variable and select it so ExecuteScalar can read it.
        command.CommandText =
            "DECLARE @lockResult int; " +
            "EXEC @lockResult = sp_getapplock @Resource = N'" + LockResource + "', " +
            "@LockMode = 'Exclusive', @LockOwner = 'Session', @LockTimeout = " + LockTimeoutMs + "; " +
            "SELECT @lockResult;";
        var result = Convert.ToInt32(await command.ExecuteScalarAsync(ct));
        if (result < 0)
        {
            // Loud, never silent: without the lock the chain append is a race.
            throw new InvalidOperationException(
                $"sp_getapplock '{LockResource}' returned {result}; the audit chain append " +
                "cannot be serialised and must not proceed unlocked.");
        }
    }

    private static async Task ReleaseAppLockAsync(SqlConnection connection, CancellationToken ct)
    {
        try
        {
            await using var command = connection.CreateCommand();
            command.CommandText =
                "EXEC sp_releaseapplock @Resource = N'" + LockResource + "', @LockOwner = 'Session';";
            await command.ExecuteNonQueryAsync(ct);
        }
        catch
        {
            // A failed release is not worth masking the outcome of the append
            // itself: the lock is session-scoped and dies with the connection.
        }
    }
}
