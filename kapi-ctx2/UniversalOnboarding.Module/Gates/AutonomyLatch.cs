using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Storage;
using System.Data;
using System.Data.Common;

namespace UniversalOnboarding.Module.Gates;

/// <summary>
/// SqlServer-only autonomy latch for this module — the same
/// <c>kore_control.autonomy_latch</c> row <c>Fabric.Data.Gates.AutonomyLatch</c>
/// reads, duplicated here because this module deliberately carries no Npgsql
/// (transitively or directly) and therefore cannot reference Fabric.Data.
///
/// Semantics are identical: only ARMED permits autonomous writes, an absent or
/// unrecognised state fails closed, and UPDLOCK+HOLDLOCK holds the row against
/// a concurrent activation for the life of the caller's transaction.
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

    private const string ReadSql = """
        SELECT [state], [changed_at_utc], [changed_by], [reason]
        FROM [kore_control].[autonomy_latch] WITH (UPDLOCK, HOLDLOCK)
        WHERE [id] = 1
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
            command.CommandText = ReadSql;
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

    public static LatchState ParseState(string? state) => state switch
    {
        "DISARMED" => LatchState.Disarmed,
        "ARMED" => LatchState.Armed,
        "ACTIVATED" => LatchState.Activated,
        // An unrecognised state is not a reason to proceed.
        _ => LatchState.Activated,
    };
}
