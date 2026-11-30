using KoreNet.Common.Persistence;
using Microsoft.Extensions.Logging;

namespace KoreSwiftNet.Module.Services;

/// <summary>
/// A payment whose settlement confirmation / ACK is still outstanding. Supplied to
/// the confirmation-escalation worker by an <see cref="IUnconfirmedConfirmationSource"/>.
/// </summary>
public sealed class UnconfirmedPayment
{
    public string Uetr { get; init; } = string.Empty;
    public string SenderBic { get; init; } = string.Empty;
    public string ReceiverBic { get; init; } = string.Empty;

    /// <summary>When the payment was created / last observed unconfirmed (UTC). Drives SLA age.</summary>
    public DateTime CreatedAtUtc { get; init; }

}

/// <summary>
/// Source of payments awaiting settlement confirmation / ACK. This is the seam to the
/// (currently fragmented, canonical-store-pending) settlement datastore. It is a READ
/// contract only — implementations must never move money or fabricate settlement rows.
/// </summary>
public interface IUnconfirmedConfirmationSource
{
    Task<IReadOnlyList<UnconfirmedPayment>> GetUnconfirmedAsync(int max, CancellationToken ct);
}

/// <summary>
/// Read-only access to the canonical persistence transaction projection.
/// </summary>
public interface ICanonicalUnconfirmedPaymentReader
{
    Task<IReadOnlyList<UnconfirmedPayment>> ReadAsync(int max, CancellationToken ct);
}

public sealed class CanonicalUnconfirmedConfirmationSource : IUnconfirmedConfirmationSource
{
    private readonly ICanonicalUnconfirmedPaymentReader _reader;

    public CanonicalUnconfirmedConfirmationSource(ICanonicalUnconfirmedPaymentReader reader)
    {
        _reader = reader;
    }

    public Task<IReadOnlyList<UnconfirmedPayment>> GetUnconfirmedAsync(int max, CancellationToken ct)
    {
        if (max <= 0)
        {
            return Task.FromResult<IReadOnlyList<UnconfirmedPayment>>(Array.Empty<UnconfirmedPayment>());
        }

        return _reader.ReadAsync(max, ct);
    }
}

/// <summary>
/// Bounded, parameterized SQL Server reader over the canonical settlement ledger
/// (fabric.settlement_transactions) for SWIFT-rail payments whose confirmation /
/// ACK state is not terminal. Read-only: no inserts, updates, or locks. Returns
/// empty (fail-closed) when the canonical store is unconfigured or unreachable —
/// it never fabricates confirmation state.
/// </summary>
public sealed class SqlServerCanonicalUnconfirmedPaymentReader : ICanonicalUnconfirmedPaymentReader
{
    private readonly IConfiguration _configuration;
    private readonly ILogger<SqlServerCanonicalUnconfirmedPaymentReader> _logger;

    public SqlServerCanonicalUnconfirmedPaymentReader(
        IConfiguration configuration,
        ILogger<SqlServerCanonicalUnconfirmedPaymentReader> logger)
    {
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<IReadOnlyList<UnconfirmedPayment>> ReadAsync(int max, CancellationToken ct)
    {
        string? connectionString;
        try
        {
            connectionString = KoreDb.ResolveConnectionString(_configuration, "FabricSqlDb");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "Canonical persistence provider is misconfigured; confirmation escalation source is unavailable. source=koreswiftnet");
            return Array.Empty<UnconfirmedPayment>();
        }

        if (string.IsNullOrWhiteSpace(connectionString))
        {
            _logger.LogWarning(
                "Canonical persistence is not configured; confirmation escalation source is unavailable. source=koreswiftnet");
            return Array.Empty<UnconfirmedPayment>();
        }

        const string sql = """
            SELECT TOP (@max)
                   uetr,
                   sender_bic,
                   COALESCE(NULLIF(beneficiary_bic, ''), receiver_bic) AS receiver_bic,
                   created_at
              FROM fabric.settlement_transactions
             WHERE NULLIF(uetr, '') IS NOT NULL
               AND NULLIF(sender_bic, '') IS NOT NULL
               AND NULLIF(COALESCE(NULLIF(beneficiary_bic, ''), receiver_bic), '') IS NOT NULL
               AND (
                    UPPER(COALESCE(NULLIF(rail, ''), NULLIF(payment_type, ''), '')) LIKE 'SWIFT%'
                    OR UPPER(COALESCE(NULLIF(rail, ''), NULLIF(payment_type, ''), ''))
                       IN ('MT103', 'MT202', 'MT199', 'PACS.008', 'PACS008')
                   )
               AND UPPER(COALESCE(NULLIF(settlement_status, ''), NULLIF(status, ''), ''))
                   NOT IN ('ACCC', 'ACKP', 'COMPLETED', 'CONFIRMED', 'SETTLED',
                           'REJECTED', 'FAILED', 'CANCELLED', 'SETTLEMENT_LOCK')
             ORDER BY created_at;
            """;

        try
        {
            var results = new List<UnconfirmedPayment>();
            await using var connection = KoreDb.CreateResolved(null, _configuration, "FabricSqlDb");
            await connection.OpenAsync(ct);
            await using var command = connection.CreateCommand();
            command.CommandText = sql;
            command.AddParam("@max", Math.Clamp(max, 1, 1000));
            await using var reader = await command.ExecuteReaderAsync(ct);
            while (await reader.ReadAsync(ct))
            {
                if (reader.IsDBNull(0) || reader.IsDBNull(3))
                {
                    continue;
                }

                var createdAt = reader.GetDateTime(3);
                results.Add(new UnconfirmedPayment
                {
                    Uetr = reader.IsDBNull(0) ? string.Empty : reader.GetString(0),
                    SenderBic = reader.IsDBNull(1) ? string.Empty : reader.GetString(1),
                    ReceiverBic = reader.IsDBNull(2) ? string.Empty : reader.GetString(2),
                    CreatedAtUtc = createdAt.Kind == DateTimeKind.Utc
                        ? createdAt
                        : DateTime.SpecifyKind(createdAt, DateTimeKind.Utc),
                });
            }

            return results;
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "Canonical unconfirmed-payment query failed errorTopic={ErrorTopic} source=koreswiftnet",
                "korenet-settlement-errors");
            return Array.Empty<UnconfirmedPayment>();
        }
    }
}

/// <summary>Safe no-op source retained for explicit test or emergency configuration.</summary>
public sealed class NullUnconfirmedConfirmationSource : IUnconfirmedConfirmationSource
{
    private readonly ILogger<NullUnconfirmedConfirmationSource> _logger;

    public NullUnconfirmedConfirmationSource(ILogger<NullUnconfirmedConfirmationSource> logger)
    {
        _logger = logger;
    }

    public Task<IReadOnlyList<UnconfirmedPayment>> GetUnconfirmedAsync(int max, CancellationToken ct)
    {
        _logger.LogDebug(
            "No unconfirmed-payment source wired (NullUnconfirmedConfirmationSource) — escalation idle. source=koreswiftnet");
        return Task.FromResult<IReadOnlyList<UnconfirmedPayment>>(Array.Empty<UnconfirmedPayment>());
    }
}
