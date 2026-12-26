using System.Data;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.API.Services;

public static class EscrowSettlementEvidenceReadStore
{
    public const string CurrentEvidenceSource = "korenet.EscrowSettlements projection";
    public const string LegacyEvidenceSource = "escrow.EscrowSettlements legacy projection";

    public sealed record EvidenceRecord(EscrowSettlementEntity Settlement, string EvidenceSource);

    public static async Task<EvidenceRecord?> FindByEscrowIdAsync(
        FabricDbContext dbContext,
        string escrowId,
        CancellationToken ct)
    {
        var current = await dbContext.EscrowSettlements
            .AsNoTracking()
            .FirstOrDefaultAsync(e => e.EscrowId == escrowId, ct);
        if (current is not null)
            return new EvidenceRecord(current, CurrentEvidenceSource);

        var legacy = await ReadLegacyByEscrowIdAsync(dbContext, escrowId, ct);
        return legacy is null ? null : new EvidenceRecord(legacy, LegacyEvidenceSource);
    }

    private static async Task<EscrowSettlementEntity?> ReadLegacyByEscrowIdAsync(
        FabricDbContext dbContext,
        string escrowId,
        CancellationToken ct)
    {
        if (!dbContext.Database.IsRelational())
            return null;

        var connection = dbContext.Database.GetDbConnection();
        if (connection.State != ConnectionState.Open)
            await connection.OpenAsync(ct);

        await using var command = connection.CreateCommand();
        command.CommandText = """
            SELECT TOP (1)
                EscrowId, Amount, Currency, Purpose,
                BeneficiaryAccountName, BeneficiaryAccountNumber, BeneficiaryBankName, BeneficiaryRoutingNumber,
                EscrowContractHash, TreasuryHoldId, Uetr, BankInstructionReference, ClientPortalRef,
                FinalStatus, ErrorMessage, InitiatedAt, CompletedAt,
                VaultDebitSucceeded, SwiftDispatchSucceeded, BankCreditConfirmed,
                TreasurySignerName, TreasurySignature, TreasurySignedAt,
                LegalSignerName, LegalSignature, LegalSignedAt,
                ComprehensivePdfPath, CreatedAt, UpdatedAt
            FROM escrow.EscrowSettlements
            WHERE EscrowId = @escrowId
            """;
        var parameter = command.CreateParameter();
        parameter.ParameterName = "@escrowId";
        parameter.Value = escrowId;
        command.Parameters.Add(parameter);

        await using var reader = await command.ExecuteReaderAsync(CommandBehavior.SingleRow, ct);
        if (!await reader.ReadAsync(ct))
            return null;

        var ordinals = Enumerable.Range(0, reader.FieldCount).ToDictionary(reader.GetName);
        object? Value(string name) => reader.IsDBNull(ordinals[name]) ? null : reader.GetValue(ordinals[name]);
        string Text(string name) => Value(name) as string ?? string.Empty;
        DateTime RequiredDate(string name) => Convert.ToDateTime(Value(name));
        DateTime? OptionalDate(string name) => Value(name) is null ? null : Convert.ToDateTime(Value(name));

        return new EscrowSettlementEntity
        {
            EscrowId = Text("EscrowId"),
            Amount = Convert.ToDecimal(Value("Amount")),
            Currency = Text("Currency"),
            Purpose = Text("Purpose"),
            BeneficiaryAccountName = Text("BeneficiaryAccountName"),
            BeneficiaryAccountNumber = Text("BeneficiaryAccountNumber"),
            BeneficiaryBankName = Text("BeneficiaryBankName"),
            BeneficiaryRoutingNumber = Text("BeneficiaryRoutingNumber"),
            EscrowContractHash = Text("EscrowContractHash"),
            TreasuryHoldId = Text("TreasuryHoldId"),
            Uetr = Text("Uetr"),
            BankInstructionReference = Text("BankInstructionReference"),
            ClientPortalRef = Text("ClientPortalRef"),
            FinalStatus = Text("FinalStatus"),
            ErrorMessage = Text("ErrorMessage"),
            InitiatedAt = RequiredDate("InitiatedAt"),
            CompletedAt = OptionalDate("CompletedAt"),
            VaultDebitSucceeded = Convert.ToBoolean(Value("VaultDebitSucceeded")),
            SwiftDispatchSucceeded = Convert.ToBoolean(Value("SwiftDispatchSucceeded")),
            BankCreditConfirmed = Convert.ToBoolean(Value("BankCreditConfirmed")),
            TreasurySignerName = Text("TreasurySignerName"),
            TreasurySignature = Text("TreasurySignature"),
            TreasurySignedAt = OptionalDate("TreasurySignedAt"),
            LegalSignerName = Text("LegalSignerName"),
            LegalSignature = Text("LegalSignature"),
            LegalSignedAt = OptionalDate("LegalSignedAt"),
            ComprehensivePdfPath = Text("ComprehensivePdfPath"),
            CreatedAt = RequiredDate("CreatedAt"),
            UpdatedAt = RequiredDate("UpdatedAt")
        };
    }
}
