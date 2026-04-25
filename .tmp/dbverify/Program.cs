using Npgsql;

var connectionString = args.Length > 0
    ? args[0]
    : Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING");
var resultPath = args.Length > 1
    ? args[1]
    : Path.Combine(AppContext.BaseDirectory, "dbverify-result.txt");
if (string.IsNullOrWhiteSpace(connectionString))
{
    Console.Error.WriteLine("A PostgreSQL connection string argument or POSTGRES_CONNECTION_STRING is required.");
    return 1;
}

await using var connection = new NpgsqlConnection(connectionString);
await connection.OpenAsync();

await using var tableCommand = new NpgsqlCommand(
    "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'OpenBankingPayments');",
    connection);
var tableExists = (bool)(await tableCommand.ExecuteScalarAsync() ?? false);

await using var migrationCommand = new NpgsqlCommand(
    "SELECT EXISTS (SELECT 1 FROM \"__EFMigrationsHistory\" WHERE \"MigrationId\" = '20260425043639_PendingModelSync_OpenBankingPayments');",
    connection);
var migrationExists = (bool)(await migrationCommand.ExecuteScalarAsync() ?? false);

Console.WriteLine($"OPENBANKINGPAYMENTS_EXISTS={tableExists}");
Console.WriteLine($"MIGRATION_RECORDED={migrationExists}");
await File.WriteAllLinesAsync(resultPath,
[
    $"OPENBANKINGPAYMENTS_EXISTS={tableExists}",
    $"MIGRATION_RECORDED={migrationExists}"
]);
return 0;
