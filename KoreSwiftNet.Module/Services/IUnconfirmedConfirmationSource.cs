<<<<<<< HEAD
using Microsoft.Extensions.Logging;
using Npgsql;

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
/// Bounded, parameterized PostgreSQL reader for canonical SWIFT transactions whose
/// confirmation state is not terminal. It performs no inserts, updates, or locks.
/// </summary>
public sealed class PostgresCanonicalUnconfirmedPaymentReader : ICanonicalUnconfirmedPaymentReader
{
    private readonly IConfiguration _configuration;
    private readonly ILogger<PostgresCanonicalUnconfirmedPaymentReader> _logger;

    public PostgresCanonicalUnconfirmedPaymentReader(
        IConfiguration configuration,
        ILogger<PostgresCanonicalUnconfirmedPaymentReader> logger)
    {
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<IReadOnlyList<UnconfirmedPayment>> ReadAsync(int max, CancellationToken ct)
    {
        var connectionString = SwiftNetReadiness.ResolvePersistenceConnectionString(_configuration);
        if (string.IsNullOrWhiteSpace(connectionString))
        {
            _logger.LogWarning(
                "Canonical persistence is not configured; confirmation escalation source is unavailable. source=koreswiftnet");
            return Array.Empty<UnconfirmedPayment>();
        }

        const string sql = """
            SELECT uetr,
                   sender_bic,
                   COALESCE(NULLIF(beneficiary_bic, ''), receiver_bic) AS receiver_bic,
                   created_at
              FROM transactions
             WHERE NULLIF(uetr, '') IS NOT NULL
               AND NULLIF(sender_bic, '') IS NOT NULL
               AND NULLIF(COALESCE(NULLIF(beneficiary_bic, ''), receiver_bic), '') IS NOT NULL
               AND UPPER(COALESCE(NULLIF(rail, ''), NULLIF(payment_type, ''), ''))
                   IN ('SWIFT', 'MT103', 'PACS.008')
               AND UPPER(COALESCE(NULLIF(kore_status, ''), NULLIF(core_status, ''), status, ''))
                   NOT IN ('ACCC', 'ACKP', 'COMPLETED', 'CONFIRMED', 'SETTLED', 'REJECTED', 'FAILED', 'CANCELLED')
             ORDER BY created_at
             LIMIT @max;
            """;

        try
        {
            var results = new List<UnconfirmedPayment>();
            await using var connection = new NpgsqlConnection(connectionString);
            await connection.OpenAsync(ct);
            await using var command = new NpgsqlCommand(sql, connection);
            command.Parameters.AddWithValue("max", Math.Clamp(max, 1, 1000));
            await using var reader = await command.ExecuteReaderAsync(ct);
            while (await reader.ReadAsync(ct))
            {
                var createdAtText = reader.GetString(3);
                if (!DateTimeOffset.TryParse(createdAtText, out var createdAt))
                {
                    _logger.LogError(
                        "Invalid canonical transaction timestamp uetr={Uetr} errorTopic={ErrorTopic} source=koreswiftnet",
                        reader.GetString(0), "korenet-settlement-errors");
                    continue;
                }

                results.Add(new UnconfirmedPayment
                {
                    Uetr = reader.GetString(0),
                    SenderBic = reader.GetString(1),
                    ReceiverBic = reader.GetString(2),
                    CreatedAtUtc = createdAt.UtcDateTime,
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
=======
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

    /// <summary>
    /// The payment's existing LICK signature, if known. Required for the status-request
    /// to pass the fail-closed LICK gate; when absent the gateway returns REJECTED
    /// (still a valid, audited outcome — no money moves either way).
    /// </summary>
    public string? LickSignature { get; init; }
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
/// Safe default source used until a real, canonical-store-backed provider is wired.
/// Returns nothing and fabricates no settlement data — the escalation worker stays idle.
/// </summary>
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
>>>>>>> origin/main
