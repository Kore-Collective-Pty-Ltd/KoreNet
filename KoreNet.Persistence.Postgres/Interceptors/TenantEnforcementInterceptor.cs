using System.Data.Common;
using Microsoft.EntityFrameworkCore.Diagnostics;
using Microsoft.Extensions.Logging;

namespace KoreNet.Persistence.Postgres.Interceptors;

public class TenantEnforcementInterceptor : DbCommandInterceptor
{
    private readonly ILogger<TenantEnforcementInterceptor> _logger;

    public TenantEnforcementInterceptor(ILogger<TenantEnforcementInterceptor> logger)
    {
        _logger = logger;
    }

    public override InterceptionResult<DbDataReader> ReaderExecuting(
        DbCommand command,
        CommandEventData eventData,
        InterceptionResult<DbDataReader> result)
    {
        EnforceTenantFilter(command);
        return base.ReaderExecuting(command, eventData, result);
    }

    public override ValueTask<InterceptionResult<DbDataReader>> ReaderExecutingAsync(
        DbCommand command,
        CommandEventData eventData,
        InterceptionResult<DbDataReader> result,
        CancellationToken cancellationToken = default)
    {
        EnforceTenantFilter(command);
        return base.ReaderExecutingAsync(command, eventData, result, cancellationToken);
    }

    public override InterceptionResult<int> NonQueryExecuting(
        DbCommand command,
        CommandEventData eventData,
        InterceptionResult<int> result)
    {
        EnforceTenantFilter(command);
        return base.NonQueryExecuting(command, eventData, result);
    }

    public override ValueTask<InterceptionResult<int>> NonQueryExecutingAsync(
        DbCommand command,
        CommandEventData eventData,
        InterceptionResult<int> result,
        CancellationToken cancellationToken = default)
    {
        EnforceTenantFilter(command);
        return base.NonQueryExecutingAsync(command, eventData, result, cancellationToken);
    }

    private void EnforceTenantFilter(DbCommand command)
    {
        var commandText = command.CommandText;
        if (string.IsNullOrEmpty(commandText))
            return;

        if (commandText.Contains("__EFMigrationsHistory", StringComparison.OrdinalIgnoreCase))
            return;

        if (commandText.Contains("tenant_id", StringComparison.OrdinalIgnoreCase))
            return;

        var upperText = commandText.ToUpperInvariant();
        bool isRead = upperText.TrimStart().StartsWith("SELECT");
        bool isWrite = upperText.TrimStart().StartsWith("INSERT")
                    || upperText.TrimStart().StartsWith("UPDATE")
                    || upperText.TrimStart().StartsWith("DELETE");

        if (isRead || isWrite)
        {
            _logger.LogWarning(
                "Query executing without tenant_id filter. Ensure tenant isolation is enforced at the application layer. Command: {CommandTextPrefix}",
                commandText.Length > 200 ? commandText[..200] + "..." : commandText);
        }
    }
}
