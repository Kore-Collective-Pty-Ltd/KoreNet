using System.Data.Common;
using System.Security.Cryptography;
using System.Text;
using KoreNet.Common.Krpt;
using KoreNet.Common.Persistence;

namespace KoreNet.Persistence.SqlServer.Krpt;

/// <summary>
/// MSSQL single-use nonce store for the KRPT approval gate. SqlServer-only
/// equivalent of PostgresKrptNonceStore: the INSERT races on the
/// (message_id, consumer_name) unique index; a swallowed 2627/2601 means the
/// nonce was already consumed. "Never expires" is represented as 9999-12-31
/// (datetime2 max) — parity with the SqlServer arm of the Postgres store.
/// </summary>
public sealed class SqlServerKrptNonceStore(DbDataSource dataSource) : IKrptNonceStore
{
    public const string ConsumerName = "krpt-approval-nonce-v1";
    private const string Table = "payments_sa.idempotency_keys";

    public bool TryConsume(string nonce)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(nonce);
        var messageId = Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(nonce)));
        using var command = dataSource.CreateCommand(
            $"""
            BEGIN TRY
            INSERT INTO {Table}
                (id, message_id, consumer_name, processed_at, expires_at)
            VALUES (@p1, @p2, @p3, SYSUTCDATETIME(), '9999-12-31')
            END TRY
            BEGIN CATCH
            IF ERROR_NUMBER() NOT IN (2627, 2601) THROW;
            END CATCH
            """);
        command.AddParam(Guid.NewGuid());
        command.AddParam(messageId);
        command.AddParam(ConsumerName);
        return command.ExecuteNonQuery() == 1;
    }
}
