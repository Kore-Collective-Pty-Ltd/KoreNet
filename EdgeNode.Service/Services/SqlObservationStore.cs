using System.Data.Common;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Azure.Core;
using KoreNet.Common.Persistence;
using KoreNet.EdgeNode.Configuration;
using KoreNet.EdgeNode.Models;
using Microsoft.Data.SqlClient;
using Microsoft.Extensions.Options;
namespace KoreNet.EdgeNode.Services;

public interface ISqlConnectionFactory
{
    Task<DbConnection> OpenAsync(CancellationToken cancellationToken = default);
}

public sealed class DatabaseConfigurationException : InvalidOperationException
{
    public DatabaseConfigurationException(string message) : base(message) { }
}

public sealed class EntraSqlConnectionFactory : ISqlConnectionFactory
{
    private static readonly string[] AzureSqlScopes =
        ["https://database.windows.net/.default"];

    private readonly IConfiguration _configuration;
    private readonly TokenCredential _credential;

    public EntraSqlConnectionFactory(
        IConfiguration configuration,
        TokenCredential credential)
    {
        _configuration = configuration;
        _credential = credential;
    }

    public async Task<DbConnection> OpenAsync(
        CancellationToken cancellationToken = default)
    {
        var host = _configuration["DB_HOST"];
        var database = _configuration["DB_NAME"];
        var username = _configuration["DB_USERNAME"];
        if (string.IsNullOrWhiteSpace(host)
            || string.IsNullOrWhiteSpace(database)
            || string.IsNullOrWhiteSpace(username))
        {
            throw new DatabaseConfigurationException(
                "Database host/database/username are not configured");
        }

        if (!host.EndsWith(".database.windows.net", StringComparison.OrdinalIgnoreCase))
        {
            throw new DatabaseConfigurationException(
                "Database host must be an Azure SQL managed endpoint (.database.windows.net)");
        }

        var sqlPort = int.TryParse(_configuration["DB_PORT"], out var configuredSqlPort)
            ? configuredSqlPort
            : 1433;
        if (sqlPort != 1433)
        {
            throw new DatabaseConfigurationException(
                "Azure SQL port must be 1433");
        }

        var sqlToken = await _credential.GetTokenAsync(
            new TokenRequestContext(AzureSqlScopes),
            cancellationToken);
        var sqlConnection = new SqlConnection(new SqlConnectionStringBuilder
        {
            DataSource = $"tcp:{host},1433",
            InitialCatalog = database,
            Encrypt = true,
            TrustServerCertificate = false,
            ConnectTimeout = 5,
            CommandTimeout = 5,
            ApplicationName = "korenet-edge-observer"
        }.ConnectionString)
        {
            AccessToken = sqlToken.Token
        };
        try
        {
            await sqlConnection.OpenAsync(cancellationToken);
            return sqlConnection;
        }
        catch
        {
            await sqlConnection.DisposeAsync();
            throw;
        }
    }
}

public interface IObservationAuditStore
{
    Task AppendTransactionObservationAsync(
        TransactionRelayRequest request,
        TransactionRelayResponse response,
        CancellationToken cancellationToken = default);
}

public sealed class SqlObservationAuditStore : IObservationAuditStore
{
    private const string EventType = "bank.edge.transaction.observed";
    private readonly ISqlConnectionFactory _connectionFactory;
    private readonly BankConfiguration _bank;

    public SqlObservationAuditStore(
        ISqlConnectionFactory connectionFactory,
        IOptions<BankConfiguration> bank)
    {
        _connectionFactory = connectionFactory;
        _bank = bank.Value;
    }

    public async Task AppendTransactionObservationAsync(
        TransactionRelayRequest request,
        TransactionRelayResponse response,
        CancellationToken cancellationToken = default)
    {
        var uetrHash = Sha256(request.Uetr);
        var payload = JsonSerializer.Serialize(new
        {
            correlationId = request.TransactionId,
            causationId = request.TransactionId,
            timestampUtc = response.ProcessedAt,
            eventType = EventType,
            bankCode = _bank.Code,
            request.SourceBank,
            request.DestinationBank,
            request.Amount,
            request.Currency,
            uetrSha256 = uetrHash,
            response.Status,
            response.Compliance?.SarbStatus,
            response.Compliance?.PopiaStatus,
            response.Compliance?.AmlStatus,
            response.Compliance?.Flags
        });
        var eventId = Sha256(
            $"{_bank.Code}|{request.TransactionId}|{response.Status}|{uetrHash}");
        var payloadHash = Sha256(payload);

        await using var connection = await _connectionFactory.OpenAsync(cancellationToken);
        await using var command = connection.CreateCommand();
        command.CommandText = """
            IF NOT EXISTS (SELECT 1 FROM observer.observation_events WHERE event_id = @event_id)
            INSERT INTO observer.observation_events (
                event_id,
                correlation_id,
                causation_id,
                event_type,
                bank_code,
                observed_at,
                payload,
                payload_sha256
            ) VALUES (
                @event_id,
                @correlation_id,
                @causation_id,
                @event_type,
                @bank_code,
                @observed_at,
                @payload,
                @payload_sha256
            )
            """;
        command.AddParam("event_id", eventId);
        command.AddParam("correlation_id", request.TransactionId);
        command.AddParam("causation_id", request.TransactionId);
        command.AddParam("event_type", EventType);
        command.AddParam("bank_code", _bank.Code);
        command.AddParam("observed_at", response.ProcessedAt);
        command.AddParam("payload", payload).DbType = System.Data.DbType.String;
        command.AddParam("payload_sha256", payloadHash);
        await command.ExecuteNonQueryAsync(cancellationToken);
    }

    private static string Sha256(string value) =>
        Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(value)))
            .ToLowerInvariant();
}
