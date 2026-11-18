using Fabric.Data.Data;
using System.Security.Cryptography;
using System.Text;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Teams.Services;

public interface ITeamsCardNonceStore
{
    bool TryConsume(string nonce, DateTimeOffset expiresAt);
    bool Contains(string nonce);
    Task<int> CleanupAsync(CancellationToken cancellationToken);
}

public sealed class SqlCardNonceStore(IServiceScopeFactory scopes) : ITeamsCardNonceStore
{
    private static string Hash(string nonce)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(nonce);
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(nonce))).ToLowerInvariant();
    }

    public bool TryConsume(string nonce, DateTimeOffset expiresAt)
    {
        var hash = Hash(nonce);
        if (expiresAt <= DateTimeOffset.UtcNow) return false;
        using var scope = scopes.CreateScope();
        var database = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
        return database.Database.ExecuteSqlInterpolated($"IF NOT EXISTS (SELECT 1 FROM teams.teams_card_nonce WITH (UPDLOCK, HOLDLOCK) WHERE nonce_sha256 = {hash}) INSERT INTO teams.teams_card_nonce (nonce_sha256, expires_at) VALUES ({hash}, {expiresAt.UtcDateTime})") == 1;
    }

    public bool Contains(string nonce)
    {
        var hash = Hash(nonce);
        using var scope = scopes.CreateScope();
        var database = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
        return database.Database.SqlQuery<bool>($"SELECT CAST(CASE WHEN EXISTS(SELECT 1 FROM teams.teams_card_nonce WHERE nonce_sha256 = {hash} AND expires_at > SYSUTCDATETIME()) THEN 1 ELSE 0 END AS bit) AS [Value]").Single();
    }

    public async Task<int> CleanupAsync(CancellationToken cancellationToken)
    {
        using var scope = scopes.CreateScope();
        var database = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
        return await database.Database.ExecuteSqlRawAsync("DELETE FROM teams.teams_card_nonce WHERE expires_at <= SYSUTCDATETIME()", cancellationToken);
    }
}