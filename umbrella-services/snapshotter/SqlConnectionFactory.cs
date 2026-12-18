using Azure.Core;
using Microsoft.Data.SqlClient;

namespace UmbrellaSnapshotter;

public static class SqlConnectionFactory
{
    public static async Task<SqlConnection> OpenAsync(string connectionString, TokenCredential credential, CancellationToken cancellationToken)
    {
        var builder = new SqlConnectionStringBuilder(connectionString)
        {
            ConnectTimeout = 12,
            Encrypt = true,
            TrustServerCertificate = false
        };

        var authenticationMode = string.Empty;
        if (builder.TryGetValue("Authentication", out var configuredMode) && configuredMode is not null)
            authenticationMode = configuredMode.ToString() ?? string.Empty;

        var usesDriverNativeAuthentication =
            authenticationMode.Equals("ActiveDirectoryServicePrincipal", StringComparison.OrdinalIgnoreCase) ||
            authenticationMode.Equals("ActiveDirectoryPassword", StringComparison.OrdinalIgnoreCase) ||
            authenticationMode.Equals("ActiveDirectoryIntegrated", StringComparison.OrdinalIgnoreCase) ||
            (string.IsNullOrWhiteSpace(authenticationMode) && !string.IsNullOrWhiteSpace(builder.UserID) && !string.IsNullOrWhiteSpace(builder.Password));

        SqlConnection connection;
        if (usesDriverNativeAuthentication)
        {
            connection = new SqlConnection(builder.ConnectionString);
        }
        else
        {
            // Active Directory Default/MSI modes are normalized to an explicitly acquired AAD token.
            // This makes workload identity deterministic and avoids ambiguity from imported process env.
            builder.Remove("Authentication");
            connection = new SqlConnection(builder.ConnectionString);
            var token = await credential.GetTokenAsync(
                new TokenRequestContext(["https://database.windows.net/.default"]), cancellationToken);
            connection.AccessToken = token.Token;
        }

        try
        {
            await connection.OpenAsync(cancellationToken);
            return connection;
        }
        catch
        {
            await connection.DisposeAsync();
            throw;
        }
    }

    public static string PublicError(SqlException error)
    {
        var message = (error.Message ?? string.Empty).Replace('\r', ' ').Replace('\n', ' ');
        if (message.Length > 300) message = message[..300];
        return $"SQL error {error.Number}: {message}";
    }
}
