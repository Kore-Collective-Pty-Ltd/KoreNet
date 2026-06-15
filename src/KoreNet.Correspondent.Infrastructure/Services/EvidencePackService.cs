namespace KoreNet.Correspondent.Infrastructure.Services;

using KoreNet.Correspondent.Domain.Interfaces;
using KoreNet.Correspondent.Domain.Models;
using System.Text.Json;

public sealed class EvidencePackService
{
    private readonly ICorrespondentRepository _repo;
    private readonly string _basePath;

    public EvidencePackService(ICorrespondentRepository repo, string basePath = "var/evidence")
    {
        _repo = repo;
        _basePath = basePath;
    }

    public async Task<EvidencePack> GenerateAsync(Guid requestId, string gliId, CancellationToken ct = default)
    {
        var statements = await _repo.GetStatementsAsync(gliId, ct);
        var deltas = await _repo.GetDeltasAsync(gliId, ct);
        var transactions = await _repo.GetRecentTransactionsAsync(gliId, 5000, ct);

        var pack = new
        {
            RequestId = requestId,
            GliId = gliId,
            GeneratedUtc = DateTimeOffset.UtcNow,
            Statements = statements,
            Deltas = deltas,
            NormalizedTransactions = transactions
        };

        Directory.CreateDirectory(_basePath);
        var filePath = Path.Combine(_basePath, $"{requestId}.json");
        var json = JsonSerializer.Serialize(pack, new JsonSerializerOptions
        {
            WriteIndented = true,
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase
        });
        await File.WriteAllTextAsync(filePath, json, ct);

        var result = new EvidencePack
        {
            RequestId = requestId,
            GliId = gliId,
            FilePath = filePath,
            TransactionCount = transactions.Count,
            DeltaCount = deltas.Count,
            StatementCount = statements.Count
        };

        return await _repo.SaveEvidencePackAsync(result, ct);
    }
}
