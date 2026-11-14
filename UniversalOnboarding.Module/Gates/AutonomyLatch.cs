using System.Data;
using Microsoft.EntityFrameworkCore;

namespace UniversalOnboarding.Module.Gates;

/// <summary>
/// Autonomy latch — fail-closed gate on state-changing onboarding writes.
/// Reads the singleton row in <c>kore_control.autonomy_latch</c> (id=1);
/// the write proceeds only while <c>state = 'ARMED'</c> (owner-set).
/// A missing row, any other state, or an unreachable latch blocks the call.
/// </summary>
public static class AutonomyLatch
{
    private const string ArmedState = "ARMED";

    /// <summary>
    /// Throws <see cref="InvalidOperationException"/> unless the latch is ARMED.
    /// </summary>
    public static async Task RequireAutonomyAsync(
        DbContext db, string operationKey, CancellationToken ct = default)
    {
        var conn = db.Database.GetDbConnection();
        var wasOpen = conn.State == ConnectionState.Open;
        if (!wasOpen) await conn.OpenAsync(ct);
        try
        {
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = "SELECT TOP (1) [state] FROM [kore_control].[autonomy_latch] WHERE [id] = 1";
            var state = await cmd.ExecuteScalarAsync(ct) as string;
            if (!string.Equals(state, ArmedState, StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException(
                    $"Autonomy latch blocks '{operationKey}': latch state is " +
                    $"'{state ?? "<missing>"}', required '{ArmedState}'.");
        }
        finally
        {
            if (!wasOpen) await conn.CloseAsync();
        }
    }
}
