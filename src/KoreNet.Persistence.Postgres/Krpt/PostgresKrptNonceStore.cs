using System.Data.Common;
using System.Security.Cryptography;
using System.Text;
using KoreNet.Common.Krpt;
using KoreNet.Common.Persistence;

namespace KoreNet.Persistence.Postgres.Krpt;

public sealed class PostgresKrptNonceStore(DbDataSource dataSource) : IKrptNonceStore
{
    public const string ConsumerName = "krpt-approval-nonce-v1";

    public bool TryConsume(string nonce)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(nonce);
        var messageId = Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(nonce)));
        var sqlServer = KoreDb.IsSqlServer(KoreDb.Provider());
        using var command = dataSource.CreateCommand(sqlServer
            ? """
            BEGIN TRY
            INSERT INTO payments_sa.idempotency_keys
                (id, message_id, consumer_name, processed_at, expires_at)
            VALUES (@p1, @p2, @p3, SYSUTCDATETIME(), '9999-12-31')
            END TRY
            BEGIN CATCH
            IF ERROR_NUMBER() NOT IN (2627, 2601) THROW;
            END CATCH
            """
            : """
            INSERT INTO idempotency_keys
                (id, message_id, consumer_name, processed_at, expires_at)
            VALUES ($1, $2, $3, CURRENT_TIMESTAMP, 'infinity'::timestamptz)
            ON CONFLICT (message_id, consumer_name) DO NOTHING
            """);
        command.AddParam(Guid.NewGuid());
        command.AddParam(messageId);
        command.AddParam(ConsumerName);
        return command.ExecuteNonQuery() == 1;
    }
}
