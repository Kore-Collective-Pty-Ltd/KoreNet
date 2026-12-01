using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Infrastructure;

namespace KoreNet.Teams.Services;

internal static class TeamsSqlLock
{
    public static Task<int> AcquireAsync(DatabaseFacade database, string resource, CancellationToken cancellationToken)
    {
        if (!database.IsSqlServer() || database.CurrentTransaction is null)
            throw new InvalidOperationException("Teams SQL locks require an active SQL Server transaction");

        return database.ExecuteSqlInterpolatedAsync($"""
            DECLARE @lockResult INT;
            EXEC @lockResult = sys.sp_getapplock @Resource = {resource},
                @LockMode = N'Exclusive', @LockOwner = N'Transaction', @LockTimeout = 10000;
            IF @lockResult < 0
                THROW 51000, 'Teams transaction lock could not be acquired', 1;
            """, cancellationToken);
    }
}
