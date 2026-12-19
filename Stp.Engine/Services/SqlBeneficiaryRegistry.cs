using Microsoft.Data.SqlClient;
using Stp.Module.Models;
using Stp.Module.Services;

namespace Stp.Engine.Services;

/// <summary>
/// Durable beneficiary registry — verified beneficiaries and their approved
/// destination lists in SQL. Resolution is exact-match on
/// (koreId, beneficiaryId) among VERIFIED rows only; destination approval is
/// an exact (kind + address) match. Unresolvable beneficiaries return null,
/// which the BeneficiaryControl turns into a deterministic refusal.
/// Admin endpoints upsert rows — nothing is auto-approved.
/// </summary>
public sealed class SqlBeneficiaryRegistry : IBeneficiaryRegistry
{
    private readonly string _connectionString;
    private bool _schemaReady;

    public SqlBeneficiaryRegistry(IConfiguration configuration)
    {
        _connectionString = configuration.GetConnectionString("FabricSqlDb")
            ?? configuration.GetConnectionString("FabricDb")
            ?? configuration["DATABASE_CONNECTION_STRING"]
            ?? throw new InvalidOperationException("SqlBeneficiaryRegistry requires ConnectionStrings:FabricSqlDb");
    }

    public async Task<LegalBeneficiary?> ResolveVerifiedAsync(
        string koreId, string beneficiaryId, CancellationToken ct)
    {
        await EnsureSchemaAsync(ct);
        await using var conn = new SqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            SELECT BeneficiaryId, LegalName, KoreId
            FROM stp_beneficiaries
            WHERE BeneficiaryId = @BeneficiaryId
              AND KoreId = @KoreId
              AND Verified = 1
            """;
        cmd.Parameters.AddWithValue("@BeneficiaryId", beneficiaryId);
        cmd.Parameters.AddWithValue("@KoreId", koreId);
        await using var r = await cmd.ExecuteReaderAsync(ct);
        if (!await r.ReadAsync(ct)) return null;
        return new LegalBeneficiary
        {
            BeneficiaryId = r.GetString(0),
            LegalName = r.GetString(1),
            KoreId = r.IsDBNull(2) ? null : r.GetString(2),
        };
    }

    public async Task<bool> IsApprovedDestinationAsync(
        string beneficiaryId, ApprovedDestination destination, CancellationToken ct)
    {
        await EnsureSchemaAsync(ct);
        await using var conn = new SqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            SELECT COUNT(1)
            FROM stp_beneficiary_destinations
            WHERE BeneficiaryId = @BeneficiaryId
              AND Kind = @Kind
              AND Address = @Address
              AND Approved = 1
            """;
        cmd.Parameters.AddWithValue("@BeneficiaryId", beneficiaryId);
        cmd.Parameters.AddWithValue("@Kind", destination.Kind);
        cmd.Parameters.AddWithValue("@Address", destination.Address);
        return (int)(await cmd.ExecuteScalarAsync(ct))! > 0;
    }

    public async Task UpsertBeneficiaryAsync(
        string beneficiaryId, string koreId, string legalName, bool verified, CancellationToken ct)
    {
        await EnsureSchemaAsync(ct);
        await using var conn = new SqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            MERGE stp_beneficiaries AS t
            USING (SELECT @BeneficiaryId AS BeneficiaryId, @KoreId AS KoreId) AS s
            ON t.BeneficiaryId = s.BeneficiaryId AND t.KoreId = s.KoreId
            WHEN MATCHED THEN UPDATE SET LegalName = @LegalName, Verified = @Verified
            WHEN NOT MATCHED THEN
                INSERT (BeneficiaryId, KoreId, LegalName, Verified, CreatedUtc)
                VALUES (@BeneficiaryId, @KoreId, @LegalName, @Verified, SYSUTCDATETIME());
            """;
        cmd.Parameters.AddWithValue("@BeneficiaryId", beneficiaryId);
        cmd.Parameters.AddWithValue("@KoreId", koreId);
        cmd.Parameters.AddWithValue("@LegalName", legalName);
        cmd.Parameters.AddWithValue("@Verified", verified);
        await cmd.ExecuteNonQueryAsync(ct);
    }

    public async Task UpsertDestinationAsync(
        string beneficiaryId, string kind, string address, bool approved, CancellationToken ct)
    {
        await EnsureSchemaAsync(ct);
        await using var conn = new SqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            MERGE stp_beneficiary_destinations AS t
            USING (SELECT @BeneficiaryId AS BeneficiaryId, @Kind AS Kind, @Address AS Address) AS s
            ON t.BeneficiaryId = s.BeneficiaryId AND t.Kind = s.Kind AND t.Address = s.Address
            WHEN MATCHED THEN UPDATE SET Approved = @Approved
            WHEN NOT MATCHED THEN
                INSERT (BeneficiaryId, Kind, Address, Approved, CreatedUtc)
                VALUES (@BeneficiaryId, @Kind, @Address, @Approved, SYSUTCDATETIME());
            """;
        cmd.Parameters.AddWithValue("@BeneficiaryId", beneficiaryId);
        cmd.Parameters.AddWithValue("@Kind", kind);
        cmd.Parameters.AddWithValue("@Address", address);
        cmd.Parameters.AddWithValue("@Approved", approved);
        await cmd.ExecuteNonQueryAsync(ct);
    }

    private async Task EnsureSchemaAsync(CancellationToken ct)
    {
        if (_schemaReady) return;
        await using var conn = new SqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            IF OBJECT_ID('dbo.stp_beneficiaries', 'U') IS NULL
            CREATE TABLE dbo.stp_beneficiaries (
                BeneficiaryId NVARCHAR(128) NOT NULL,
                KoreId NVARCHAR(128) NOT NULL,
                LegalName NVARCHAR(256) NOT NULL,
                Verified BIT NOT NULL DEFAULT 0,
                CreatedUtc DATETIME2 NOT NULL,
                CONSTRAINT PK_stp_beneficiaries PRIMARY KEY (BeneficiaryId, KoreId)
            );
            IF OBJECT_ID('dbo.stp_beneficiary_destinations', 'U') IS NULL
            CREATE TABLE dbo.stp_beneficiary_destinations (
                BeneficiaryId NVARCHAR(128) NOT NULL,
                Kind NVARCHAR(32) NOT NULL,
                Address NVARCHAR(256) NOT NULL,
                Approved BIT NOT NULL DEFAULT 0,
                CreatedUtc DATETIME2 NOT NULL,
                CONSTRAINT PK_stp_beneficiary_destinations PRIMARY KEY (BeneficiaryId, Kind, Address)
            );
            """;
        await cmd.ExecuteNonQueryAsync(ct);
        _schemaReady = true;
    }
}
