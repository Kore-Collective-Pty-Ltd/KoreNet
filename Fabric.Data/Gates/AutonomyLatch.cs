using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Storage;
using System.Data;
using System.Data.Common;

namespace Fabric.Data.Gates;

/// <summary>
/// Autonomy latch — the single value every autonomous function reads before it acts.
/// The C# counterpart of <c>korenet_infrastructure/gates/autonomy_latch.py</c>, reading the
/// same <c>kore_control.autonomy_latch</c> row so the two cannot disagree.
///
/// Read directly from PostgreSQL on the caller's own connection. Not an HTTP call, not a
/// config binding, not an environment variable, not a cached snapshot: a path that reads it
/// this way cannot act on a value that has drifted from the one the owner set.
/// </summary>
public enum LatchState
{
    Disarmed,
    Armed,
    Activated,
}

/// <summary>Raised when an autonomous path attempts to act while not ARMED.</summary>
public sealed class AutonomyHaltedException(LatchState state, string action)
    : InvalidOperationException(
        $"Refused '{action}': autonomy latch is {state.ToString().ToUpperInvariant()}, " +
        "autonomous execution requires ARMED")
{
    public LatchState State { get; } = state;
    public string Action { get; } = action;
}

public sealed record AutonomyLatch(
    LatchState State,
    DateTime ChangedAtUtc,
    string ChangedBy,
    string? Reason)
{
    /// <summary>Autonomy is enabled in exactly one state.</summary>
    public bool AutonomyEnabled => State == LatchState.Armed;

    public void AssertMayAct(string action)
    {
        if (!AutonomyEnabled)
        {
            throw new AutonomyHaltedException(State, action);
        }
    }

    // FOR SHARE, not a plain read: it holds against a concurrent activation for the life of
    // the caller's transaction, so a write cannot commit alongside a stop thrown while it
    // was in flight. Callers without an ambient transaction still get the state check, but
    // not that hold - open a transaction to gate a write.
    private const string ReadSql = """
        SELECT state, changed_at_utc, changed_by, reason
        FROM kore_control.autonomy_latch
        WHERE id = 1
        FOR SHARE
        """;

    // SQL Server equivalent of FOR SHARE: an update lock held to end of transaction so a
    // concurrent activation cannot commit alongside a stop thrown while it was in flight.
    private const string ReadSqlServer = """
        SELECT state, changed_at_utc, changed_by, reason
        FROM kore_control.autonomy_latch WITH (UPDLOCK, HOLDLOCK)
        WHERE id = 1
        """;

    public static async Task<AutonomyLatch> ReadAsync(
        DbContext context, CancellationToken cancellationToken = default)
    {
        var connection = context.Database.GetDbConnection();
        var opened = false;
        if (connection.State != ConnectionState.Open)
        {
            await connection.OpenAsync(cancellationToken);
            opened = true;
        }

        try
        {
            await using var command = connection.CreateCommand();
            command.CommandText = context.Database.ProviderName?.Contains("SqlServer") == true
                ? ReadSqlServer
                : ReadSql;
            if (context.Database.CurrentTransaction is IDbContextTransaction ambient)
            {
                command.Transaction = ambient.GetDbTransaction();
            }

            await using var reader = await command.ExecuteReaderAsync(cancellationToken);
            if (!await reader.ReadAsync(cancellationToken))
            {
                // No row means the control plane is not provisioned. Treat as halted: an
                // absent latch must never read as permission.
                throw new AutonomyHaltedException(LatchState.Activated, "read_latch");
            }

            return new AutonomyLatch(
                ParseState(reader.GetString(0)),
                reader.GetDateTime(1),
                reader.GetString(2),
                await reader.IsDBNullAsync(3, cancellationToken) ? null : reader.GetString(3));
        }
        finally
        {
            if (opened)
            {
                await connection.CloseAsync();
            }
        }
    }

    /// <summary>Read the latch and refuse unless ARMED. The call every gated path makes.</summary>
    public static async Task<AutonomyLatch> RequireAutonomyAsync(
        DbContext context, string action, CancellationToken cancellationToken = default)
    {
        var latch = await ReadAsync(context, cancellationToken);
        latch.AssertMayAct(action);
        return latch;
    }

    /// <summary>
    /// Map the stored state string. Public so the fail-closed rule below is directly
    /// testable: it is the one line that decides what an unreadable latch means.
    /// </summary>
    public static LatchState ParseState(string? state) => state switch
    {
        "DISARMED" => LatchState.Disarmed,
        "ARMED" => LatchState.Armed,
        "ACTIVATED" => LatchState.Activated,
        // An unrecognised state is not a reason to proceed.
        _ => LatchState.Activated,
    };
}
