using System.Text;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Persistence.SqlServer.Conventions;

/// <summary>
/// SQL Server naming convention for the KoreNet MSSQL substrate.
///
/// Physical object names intentionally remain snake_case — this is NOT a
/// Postgres-ism. The consolidated MSSQL schema keeps the same identifiers
/// (outbox_messages, idempotency_keys, tenant_id, ...) because (a) the KRPT
/// stores and consumer raw SQL address those names verbatim, and (b) parity of
/// physical names is what lets WS-07 retarget consumers without rewriting
/// SQL. The differences vs Postgres are handled elsewhere: nvarchar(max)
/// instead of jsonb, datetime2 instead of timestamptz, bracket-quoted index
/// filters, and schema-scoped __EFMigrationsHistory.
/// </summary>
public static class SqlServerNamingConvention
{
    /// <summary>
    /// Applies snake_case naming to tables, columns, keys, foreign keys and
    /// indexes. Identical algorithm to the Postgres convention so generated
    /// names are 1:1 with the existing estate.
    /// </summary>
    public static void ApplySqlServerNaming(this ModelBuilder modelBuilder)
    {
        foreach (var entity in modelBuilder.Model.GetEntityTypes())
        {
            var tableName = ToSnakeCase(entity.GetTableName() ?? entity.ClrType.Name);
            entity.SetTableName(tableName);

            foreach (var property in entity.GetProperties())
            {
                property.SetColumnName(ToSnakeCase(property.Name));
            }

            foreach (var key in entity.GetKeys())
            {
                var keyName = key.GetName();
                if (keyName is not null)
                {
                    key.SetName(ToSnakeCase(keyName));
                }
            }

            foreach (var fk in entity.GetForeignKeys())
            {
                var fkName = fk.GetConstraintName();
                if (fkName is not null)
                {
                    fk.SetConstraintName(ToSnakeCase(fkName));
                }
            }

            foreach (var index in entity.GetIndexes())
            {
                var indexName = index.GetDatabaseName();
                if (indexName is not null)
                {
                    index.SetDatabaseName(ToSnakeCase(indexName));
                }
            }
        }
    }

    /// <summary>
    /// Drop-in parity alias so consumers that call ApplySnakeCaseNaming()
    /// retarget with a pure namespace change (WS-07). Semantics are identical
    /// to <see cref="ApplySqlServerNaming"/>.
    /// </summary>
    public static void ApplySnakeCaseNaming(this ModelBuilder modelBuilder)
        => modelBuilder.ApplySqlServerNaming();

    public static string ToSnakeCase(string input)
    {
        if (string.IsNullOrEmpty(input)) return input;

        var sb = new StringBuilder();
        sb.Append(char.ToLowerInvariant(input[0]));

        for (var i = 1; i < input.Length; i++)
        {
            var c = input[i];
            if (char.IsUpper(c))
            {
                if (i + 1 < input.Length && char.IsLower(input[i + 1]))
                {
                    sb.Append('_');
                }
                else if (i > 0 && char.IsLower(input[i - 1]))
                {
                    sb.Append('_');
                }
                sb.Append(char.ToLowerInvariant(c));
            }
            else
            {
                sb.Append(c);
            }
        }

        return sb.ToString();
    }
}
