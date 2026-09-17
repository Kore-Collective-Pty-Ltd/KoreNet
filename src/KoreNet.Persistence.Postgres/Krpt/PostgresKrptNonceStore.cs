using System.Security.Cryptography;
using System.Text;
using KoreNet.Common.Krpt;
using Npgsql;

namespace KoreNet.Persistence.Postgres.Krpt;

public sealed class PostgresKrptNonceStore(NpgsqlDataSource dataSource) : IKrptNonceStore
{
    public const string ConsumerName = "krpt-approval-nonce-v1";

    public bool TryConsume(string nonce)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(nonce);
        var messageId = Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(nonce)));
        using var command = dataSource.CreateCommand("""
            INSERT INTO idempotency_keys
                (id, message_id, consumer_name, processed_at, expires_at)
            VALUES ($1, $2, $3, CURRENT_TIMESTAMP, 'infinity'::timestamptz)
            ON CONFLICT (message_id, consumer_name) DO NOTHING
            """);
        command.Parameters.AddWithValue(Guid.NewGuid());
        command.Parameters.AddWithValue(messageId);
        command.Parameters.AddWithValue(ConsumerName);
        return command.ExecuteNonQuery() == 1;
    }
}