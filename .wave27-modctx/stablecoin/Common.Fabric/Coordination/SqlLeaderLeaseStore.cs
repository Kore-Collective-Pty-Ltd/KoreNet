using System;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Data.SqlClient;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Coordination
{
    /// <summary>
    /// SQL Server fencing-token lease store — table
    /// <c>dbo.kore_leases</c> is created on first use. The epoch is bumped only
    /// by the conditional UPDATE, so a racing acquirer cannot both take the
    /// lease and inherit the old fencing token. Mirrors
    /// <c>services/shared/fencing.py::SqlLeaseStore</c>; the table is shared
    /// with the Python services so fleet leadership is one store, not two.
    /// </summary>
    public sealed class SqlLeaderLeaseStore : ILeaderLeaseStore
    {
        private readonly string _connectionString;
        private readonly ILogger<SqlLeaderLeaseStore>? _logger;
        private readonly string _table;

        public SqlLeaderLeaseStore(
            string connectionString,
            ILogger<SqlLeaderLeaseStore>? logger = null,
            string table = "dbo.kore_leases")
        {
            _connectionString = connectionString ?? throw new ArgumentNullException(nameof(connectionString));
            _logger = logger;
            _table = table;
        }

        public async Task EnsureTableExistsAsync(CancellationToken cancellationToken = default)
        {
            var ddl = $@"
                IF OBJECT_ID(N'{_table}', N'U') IS NULL
                CREATE TABLE {_table} (
                    name NVARCHAR(200) NOT NULL PRIMARY KEY,
                    holder NVARCHAR(300) NOT NULL,
                    epoch BIGINT NOT NULL,
                    acquired_at DATETIMEOFFSET NOT NULL,
                    expires_at DATETIMEOFFSET NOT NULL
                );";
            await using var connection = new SqlConnection(_connectionString);
            await connection.OpenAsync(cancellationToken);
            await using var command = new SqlCommand(ddl, connection);
            await command.ExecuteNonQueryAsync(cancellationToken);
        }

        public async Task<LeaderLease?> TryAcquireAsync(
            string name, string holder, TimeSpan ttl,
            CancellationToken cancellationToken = default)
        {
            await using var connection = new SqlConnection(_connectionString);
            await connection.OpenAsync(cancellationToken);

            var update = new SqlCommand(
                $@"UPDATE {_table} SET holder=@holder, epoch=epoch+1,
                   acquired_at=SYSUTCDATETIME(),
                   expires_at=DATEADD(second, @ttl, SYSUTCDATETIME())
                   OUTPUT inserted.epoch
                   WHERE name=@name AND (expires_at <= SYSUTCDATETIME() OR holder=@holder)",
                connection);
            update.Parameters.AddWithValue("@name", name);
            update.Parameters.AddWithValue("@holder", holder);
            update.Parameters.AddWithValue("@ttl", (int)ttl.TotalSeconds);
            var epochObj = await update.ExecuteScalarAsync(cancellationToken);
            if (epochObj != null)
            {
                return new LeaderLease(name, holder, Convert.ToInt64(epochObj),
                    DateTimeOffset.UtcNow, DateTimeOffset.UtcNow + ttl);
            }

            try
            {
                var insert = new SqlCommand(
                    $@"INSERT INTO {_table} (name, holder, epoch, acquired_at, expires_at)
                       VALUES (@name, @holder, 1, SYSUTCDATETIME(),
                               DATEADD(second, @ttl, SYSUTCDATETIME()))",
                    connection);
                insert.Parameters.AddWithValue("@name", name);
                insert.Parameters.AddWithValue("@holder", holder);
                insert.Parameters.AddWithValue("@ttl", (int)ttl.TotalSeconds);
                await insert.ExecuteNonQueryAsync(cancellationToken);
                return new LeaderLease(name, holder, 1, DateTimeOffset.UtcNow,
                    DateTimeOffset.UtcNow + ttl);
            }
            catch (SqlException ex) when (ex.Number is 2601 or 2627)
            {
                return null; // lost the insert race — someone else leads
            }
        }

        public async Task<LeaderLease?> RenewAsync(
            LeaderLease lease, TimeSpan ttl,
            CancellationToken cancellationToken = default)
        {
            await using var connection = new SqlConnection(_connectionString);
            await connection.OpenAsync(cancellationToken);
            var command = new SqlCommand(
                $@"UPDATE {_table} SET expires_at=DATEADD(second, @ttl, SYSUTCDATETIME())
                   WHERE name=@name AND holder=@holder AND epoch=@epoch",
                connection);
            command.Parameters.AddWithValue("@name", lease.Name);
            command.Parameters.AddWithValue("@holder", lease.Holder);
            command.Parameters.AddWithValue("@epoch", lease.Epoch);
            command.Parameters.AddWithValue("@ttl", (int)ttl.TotalSeconds);
            var rows = await command.ExecuteNonQueryAsync(cancellationToken);
            if (rows != 1)
                return null; // fenced: epoch or holder changed under us
            return new LeaderLease(lease.Name, lease.Holder, lease.Epoch,
                lease.AcquiredAtUtc, DateTimeOffset.UtcNow + ttl);
        }

        public async Task ReleaseAsync(LeaderLease lease, CancellationToken cancellationToken = default)
        {
            await using var connection = new SqlConnection(_connectionString);
            await connection.OpenAsync(cancellationToken);
            var command = new SqlCommand(
                $@"DELETE FROM {_table} WHERE name=@name AND holder=@holder AND epoch=@epoch",
                connection);
            command.Parameters.AddWithValue("@name", lease.Name);
            command.Parameters.AddWithValue("@holder", lease.Holder);
            command.Parameters.AddWithValue("@epoch", lease.Epoch);
            await command.ExecuteNonQueryAsync(cancellationToken);
        }

        public async Task<LeaderLease?> CurrentAsync(string name, CancellationToken cancellationToken = default)
        {
            await using var connection = new SqlConnection(_connectionString);
            await connection.OpenAsync(cancellationToken);
            var command = new SqlCommand(
                $@"SELECT name, holder, epoch, acquired_at, expires_at
                   FROM {_table} WHERE name=@name",
                connection);
            command.Parameters.AddWithValue("@name", name);
            await using var reader = await command.ExecuteReaderAsync(cancellationToken);
            if (!await reader.ReadAsync(cancellationToken)) return null;
            return new LeaderLease(
                reader.GetString(0), reader.GetString(1), reader.GetInt64(2),
                reader.GetDateTimeOffset(3), reader.GetDateTimeOffset(4));
        }
    }
}
