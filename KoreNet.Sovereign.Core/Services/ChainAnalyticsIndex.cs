using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace KoreNet.Sovereign.Core.Services;

public sealed record IndexedChainTransaction(string TransactionHash, string From, string To, decimal Value, IReadOnlyList<string> RiskLabels);
public sealed record IndexedChainBlock(long Height, string BlockHash, string ParentHash, DateTime TimestampUtc, IReadOnlyList<IndexedChainTransaction> Transactions);
public sealed record ChainIndexReport(bool Valid, long TipHeight, string TipHash, int FinalizedTransactions, IReadOnlyList<string> Findings, string IndexSha256);

public sealed class ChainAnalyticsIndex
{
    public ChainIndexReport Build(IReadOnlyList<IndexedChainBlock> blocks, int requiredConfirmations)
    {
        ArgumentNullException.ThrowIfNull(blocks);
        if (requiredConfirmations < 1 || blocks.Count == 0) throw new ArgumentException("Blocks and positive confirmation policy are required");
        var ordered = blocks.OrderBy(item => item.Height).ToArray();
        if (ordered.Any(item => item.Height < 0 || item.TimestampUtc.Kind != DateTimeKind.Utc || !Hash(item.BlockHash) || !Hash(item.ParentHash) ||
            item.Transactions.Any(tx => !Hash(tx.TransactionHash) || tx.Value < 0m || string.IsNullOrWhiteSpace(tx.From) || string.IsNullOrWhiteSpace(tx.To))))
            throw new ArgumentException("Chain block or transaction evidence is invalid");
        var findings = new List<string>();
        for (var index = 1; index < ordered.Length; index++)
        {
            if (ordered[index].Height != ordered[index - 1].Height + 1) findings.Add($"HEIGHT_GAP:{ordered[index].Height}");
            if (ordered[index].ParentHash != ordered[index - 1].BlockHash) findings.Add($"PARENT_MISMATCH:{ordered[index].Height}");
            if (ordered[index].TimestampUtc < ordered[index - 1].TimestampUtc) findings.Add($"CLOCK_REGRESSION:{ordered[index].Height}");
        }
        foreach (var duplicate in ordered.SelectMany(item => item.Transactions).GroupBy(item => item.TransactionHash).Where(group => group.Count() > 1))
            findings.Add($"DUPLICATE_TRANSACTION:{duplicate.Key}");
        var tip = ordered[^1];
        var finalized = ordered.Sum(block => block.Transactions.Count) == 0 ? 0 : ordered
            .Where(block => tip.Height - block.Height + 1 >= requiredConfirmations).Sum(block => block.Transactions.Count);
        var sortedFindings = findings.Order(StringComparer.Ordinal).ToArray();
        var digest = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(JsonSerializer.Serialize(new
        {
            Blocks = ordered, RequiredConfirmations = requiredConfirmations, Findings = sortedFindings
        })))).ToLowerInvariant();
        return new ChainIndexReport(sortedFindings.Length == 0, tip.Height, tip.BlockHash, finalized, sortedFindings, digest);
    }
    private static bool Hash(string value) => System.Text.RegularExpressions.Regex.IsMatch(value, "^[a-f0-9]{64}$");
}