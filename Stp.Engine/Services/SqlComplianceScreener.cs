using Microsoft.Data.SqlClient;
using Stp.Module.Models;
using Stp.Module.Services;

namespace Stp.Engine.Services;

/// <summary>
/// Sanctions/AML screener — screens beneficiary legal name, destination
/// address, BICs and KoreID against the durable stp_screening_entries list.
/// A hit refuses deterministically (the ComplianceControl maps it to
/// COMPLIANCE_EXCEPTION). Optionally also delegates to an external screening
/// endpoint when COMPLIANCE_SCREEN_URL is configured; an upstream failure
/// refines nothing — it refuses closed rather than passing unscreened.
/// </summary>
public sealed class SqlComplianceScreener : IComplianceScreener
{
    private readonly string _connectionString;
    private readonly HttpClient? _http;
    private readonly string? _screenUrl;
    private bool _schemaReady;

    public SqlComplianceScreener(IConfiguration configuration, IHttpClientFactory httpFactory)
    {
        _connectionString = configuration.GetConnectionString("FabricSqlDb")
            ?? configuration.GetConnectionString("FabricDb")
            ?? configuration["DATABASE_CONNECTION_STRING"]
            ?? throw new InvalidOperationException("SqlComplianceScreener requires ConnectionStrings:FabricSqlDb");
        _screenUrl = configuration["COMPLIANCE_SCREEN_URL"];
        if (!string.IsNullOrWhiteSpace(_screenUrl))
            _http = httpFactory.CreateClient("compliance-screen");
    }

    public async Task<ComplianceDecision> ScreenAsync(CanonicalTransfer transfer, CancellationToken ct)
    {
        var local = await ScreenLocalListAsync(transfer, ct);
        if (!local.Allowed) return local;

        if (_http is not null)
        {
            try
            {
                using var response = await _http.PostAsJsonAsync(
                    _screenUrl,
                    new
                    {
                        paymentId = transfer.PaymentId,
                        correlationId = transfer.CorrelationId,
                        beneficiaryId = transfer.Beneficiary.BeneficiaryId,
                        legalName = transfer.Beneficiary.LegalName,
                        destination = transfer.Destination.Address,
                        amount = transfer.Amount,
                        currency = transfer.Currency,
                    }, ct);
                var body = await response.Content.ReadAsStringAsync(ct);
                if (!response.IsSuccessStatusCode)
                    return ComplianceDecision.Refuse(
                        $"external screener unavailable ({(int)response.StatusCode}); refusing unscreened");
                if (body.Contains("\"allowed\":false", StringComparison.OrdinalIgnoreCase))
                    return ComplianceDecision.Refuse("external screener refusal");
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                return ComplianceDecision.Refuse(
                    $"external screener error; refusing unscreened ({ex.GetType().Name})");
            }
        }

        return ComplianceDecision.Allow;
    }

    private async Task<ComplianceDecision> ScreenLocalListAsync(
        CanonicalTransfer transfer, CancellationToken ct)
    {
        await EnsureSchemaAsync(ct);
        await using var conn = new SqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            SELECT ListName, EntryName FROM stp_screening_entries
            WHERE Active = 1
              AND (
                    UPPER(EntryName) = UPPER(@LegalName)
                 OR UPPER(EntryName) = UPPER(@BeneficiaryId)
                 OR UPPER(EntryName) = UPPER(@KoreId)
                 OR UPPER(EntryName) = UPPER(@Destination)
                 OR EXISTS (SELECT 1 FROM STRING_SPLIT(@Bics, ',') b
                            WHERE UPPER(b.value) = UPPER(EntryName))
                  )
            """;
        cmd.Parameters.AddWithValue("@LegalName", transfer.Beneficiary.LegalName);
        cmd.Parameters.AddWithValue("@BeneficiaryId", transfer.Beneficiary.BeneficiaryId);
        cmd.Parameters.AddWithValue("@KoreId", transfer.BeneficialHolderKoreId);
        cmd.Parameters.AddWithValue("@Destination", transfer.Destination.Address);
        cmd.Parameters.AddWithValue("@Bics", string.Join(',', transfer.Destination.BankIdentifiers.Values));
        await using var r = await cmd.ExecuteReaderAsync(ct);
        if (await r.ReadAsync(ct))
            return ComplianceDecision.Refuse(
                $"sanctions hit on list '{r.GetString(0)}': {r.GetString(1)}");
        return ComplianceDecision.Allow;
    }

    public async Task AddEntryAsync(string listName, string entryName, CancellationToken ct)
    {
        await EnsureSchemaAsync(ct);
        await using var conn = new SqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            IF NOT EXISTS (SELECT 1 FROM stp_screening_entries
                           WHERE ListName = @ListName AND EntryName = @EntryName)
            INSERT INTO stp_screening_entries (ListName, EntryName, Active, CreatedUtc)
            VALUES (@ListName, @EntryName, 1, SYSUTCDATETIME());
            """;
        cmd.Parameters.AddWithValue("@ListName", listName);
        cmd.Parameters.AddWithValue("@EntryName", entryName);
        await cmd.ExecuteNonQueryAsync(ct);
    }

    public async Task RemoveEntryAsync(string listName, string entryName, CancellationToken ct)
    {
        await EnsureSchemaAsync(ct);
        await using var conn = new SqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            UPDATE stp_screening_entries SET Active = 0
            WHERE ListName = @ListName AND EntryName = @EntryName;
            """;
        cmd.Parameters.AddWithValue("@ListName", listName);
        cmd.Parameters.AddWithValue("@EntryName", entryName);
        await cmd.ExecuteNonQueryAsync(ct);
    }

    private async Task EnsureSchemaAsync(CancellationToken ct)
    {
        if (_schemaReady) return;
        await using var conn = new SqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            IF OBJECT_ID('dbo.stp_screening_entries', 'U') IS NULL
            CREATE TABLE dbo.stp_screening_entries (
                ListName NVARCHAR(64) NOT NULL,
                EntryName NVARCHAR(256) NOT NULL,
                Active BIT NOT NULL DEFAULT 1,
                CreatedUtc DATETIME2 NOT NULL,
                CONSTRAINT PK_stp_screening_entries PRIMARY KEY (ListName, EntryName)
            );
            """;
        await cmd.ExecuteNonQueryAsync(ct);
        _schemaReady = true;
    }
}
