using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace KoreNet.Sovereign.Core.Services;

public sealed record ReserveEvidenceLine
{
    public required string EvidenceId { get; init; }
    public required string AssetCode { get; init; }
    public required decimal Value { get; init; }
    public required string Currency { get; init; }
    public required DateTime AsOfUtc { get; init; }
    public required bool Eligible { get; init; }
    public required bool Encumbered { get; init; }
    public required string SourceSha256 { get; init; }
}

public sealed record LiabilityEvidenceLine
{
    public required string EvidenceId { get; init; }
    public required string LiabilityClass { get; init; }
    public required decimal Value { get; init; }
    public required string Currency { get; init; }
    public required DateTime AsOfUtc { get; init; }
    public required string SourceSha256 { get; init; }
}

public sealed record ProofOfReservesEvaluationRequest
{
    public required string CorrelationId { get; init; }
    public required string CausationId { get; init; }
    public required string ReserveKoreId { get; init; }
    public required DateTime CutoffUtc { get; init; }
    public required TimeSpan MaximumEvidenceAge { get; init; }
    public required decimal RequiredCoverageRatio { get; init; }
    public required string ValuationCurrency { get; init; }
    public required bool EvidenceAuthenticityVerified { get; init; }
    public required IReadOnlyList<ReserveEvidenceLine> Reserves { get; init; }
    public required IReadOnlyList<LiabilityEvidenceLine> Liabilities { get; init; }
}

public sealed record ProofOfReservesFinding
{
    public required string Code { get; init; }
    public required string EvidenceId { get; init; }
    public required string Detail { get; init; }
}

public sealed record ProofOfReservesEvaluation
{
    public required string EventType { get; init; }
    public required string CorrelationId { get; init; }
    public required string CausationId { get; init; }
    public required string ReserveKoreId { get; init; }
    public required DateTime CutoffUtc { get; init; }
    public required bool ShadowModeOnly { get; init; }
    public required string AttestationStatus { get; init; }
    public required decimal EligibleUnencumberedReserves { get; init; }
    public required decimal TotalLiabilities { get; init; }
    public required decimal CoverageRatio { get; init; }
    public required bool Passed { get; init; }
    public required IReadOnlyList<ProofOfReservesFinding> Findings { get; init; }
    public required string MerkleRoot { get; init; }
    public required string EvaluationSha256 { get; init; }
}

public sealed class ProofOfReservesEvaluator
{
    public ProofOfReservesEvaluation Evaluate(ProofOfReservesEvaluationRequest request)
    {
        ArgumentNullException.ThrowIfNull(request);
        Validate(request);
        var findings = new List<ProofOfReservesFinding>();
        if (!request.EvidenceAuthenticityVerified)
            findings.Add(Finding("EVIDENCE_AUTHENTICITY_UNVERIFIED", "evidence", "Reserve and liability evidence authenticity was not verified by an authoritative adapter"));
        decimal reserves = 0m;
        foreach (var line in request.Reserves.OrderBy(item => item.EvidenceId, StringComparer.Ordinal))
        {
            if (!line.Eligible) findings.Add(Finding("INELIGIBLE_RESERVE", line.EvidenceId, "Reserve asset is not eligible"));
            if (line.Encumbered) findings.Add(Finding("ENCUMBERED_RESERVE", line.EvidenceId, "Reserve asset is encumbered"));
            if (IsStale(line.AsOfUtc, request)) findings.Add(Finding("STALE_RESERVE_EVIDENCE", line.EvidenceId, "Reserve evidence is outside the cutoff window"));
            if (line.Eligible && !line.Encumbered && !IsStale(line.AsOfUtc, request)) reserves += line.Value;
        }
        decimal liabilities = 0m;
        foreach (var line in request.Liabilities.OrderBy(item => item.EvidenceId, StringComparer.Ordinal))
        {
            if (IsStale(line.AsOfUtc, request))
                findings.Add(Finding("STALE_LIABILITY_EVIDENCE", line.EvidenceId, "Liability evidence is outside the cutoff window"));
            liabilities += line.Value;
        }
        if (request.Reserves.Count == 0) findings.Add(Finding("NO_RESERVE_EVIDENCE", "reserves", "No reserve evidence supplied"));
        if (request.Liabilities.Count == 0) findings.Add(Finding("NO_LIABILITY_EVIDENCE", "liabilities", "No liability evidence supplied"));
        var coverage = liabilities == 0m ? 0m : reserves / liabilities;
        var orderedFindings = findings.OrderBy(item => item.Code, StringComparer.Ordinal)
            .ThenBy(item => item.EvidenceId, StringComparer.Ordinal).ToArray();
        var leaves = request.Reserves.Select(LineHash).Concat(request.Liabilities.Select(LineHash))
            .OrderBy(value => value, StringComparer.Ordinal).ToArray();
        var merkle = MerkleRoot(leaves);
        var passed = liabilities > 0m && coverage >= request.RequiredCoverageRatio &&
            orderedFindings.All(item => item.Code is "INELIGIBLE_RESERVE" or "ENCUMBERED_RESERVE");
        var evaluationHash = Hash(new
        {
            request.CorrelationId, request.CausationId, request.ReserveKoreId, request.CutoffUtc,
            request.MaximumEvidenceAge, request.RequiredCoverageRatio, request.ValuationCurrency,
            request.EvidenceAuthenticityVerified,
            EligibleUnencumberedReserves = reserves, TotalLiabilities = liabilities,
            CoverageRatio = coverage, Passed = passed, Findings = orderedFindings, MerkleRoot = merkle
        });
        return new ProofOfReservesEvaluation
        {
            EventType = "reserves.coverage.evaluated",
            CorrelationId = request.CorrelationId,
            CausationId = request.CausationId,
            ReserveKoreId = request.ReserveKoreId,
            CutoffUtc = request.CutoffUtc,
            ShadowModeOnly = true,
            AttestationStatus = "UNSIGNED_SHADOW_EVALUATION",
            EligibleUnencumberedReserves = reserves,
            TotalLiabilities = liabilities,
            CoverageRatio = coverage,
            Passed = passed,
            Findings = orderedFindings,
            MerkleRoot = merkle,
            EvaluationSha256 = evaluationHash
        };
    }

    private static bool IsStale(DateTime asOf, ProofOfReservesEvaluationRequest request) =>
        asOf > request.CutoffUtc || request.CutoffUtc - asOf > request.MaximumEvidenceAge;

    private static void Validate(ProofOfReservesEvaluationRequest request)
    {
        if (string.IsNullOrWhiteSpace(request.CorrelationId) || string.IsNullOrWhiteSpace(request.CausationId) ||
            string.IsNullOrWhiteSpace(request.ReserveKoreId) || string.IsNullOrWhiteSpace(request.ValuationCurrency))
            throw new ArgumentException("Correlation, causation, reserve KoreID and currency are required");
        if (request.CutoffUtc.Kind != DateTimeKind.Utc || request.MaximumEvidenceAge <= TimeSpan.Zero ||
            request.RequiredCoverageRatio <= 0m)
            throw new ArgumentException("Cutoff must be UTC and evidence age/coverage must be positive");
        var allIds = request.Reserves.Select(item => item.EvidenceId).Concat(request.Liabilities.Select(item => item.EvidenceId)).ToArray();
        if (allIds.Any(string.IsNullOrWhiteSpace) || allIds.Distinct(StringComparer.Ordinal).Count() != allIds.Length)
            throw new ArgumentException("Evidence IDs must be non-empty and unique");
        if (request.Reserves.Any(item => item.Value < 0m || item.AsOfUtc.Kind != DateTimeKind.Utc ||
                item.Currency != request.ValuationCurrency || !IsHash(item.SourceSha256)) ||
            request.Liabilities.Any(item => item.Value < 0m || item.AsOfUtc.Kind != DateTimeKind.Utc ||
                item.Currency != request.ValuationCurrency || !IsHash(item.SourceSha256)))
            throw new ArgumentException("Evidence values, UTC timestamps, currencies or source hashes are invalid");
    }

    private static bool IsHash(string value) => System.Text.RegularExpressions.Regex.IsMatch(value, "^[a-f0-9]{64}$");
    private static ProofOfReservesFinding Finding(string code, string id, string detail) => new() { Code = code, EvidenceId = id, Detail = detail };
    private static string LineHash(object value) => Hash(value);
    private static string MerkleRoot(IReadOnlyList<string> leaves)
    {
        if (leaves.Count == 0) return new string('0', 64);
        var level = leaves.ToList();
        while (level.Count > 1)
        {
            var next = new List<string>();
            for (var index = 0; index < level.Count; index += 2)
                next.Add(Hash(level[index] + level[Math.Min(index + 1, level.Count - 1)]));
            level = next;
        }
        return level[0];
    }
    private static string Hash(object value) => Convert.ToHexString(SHA256.HashData(
        Encoding.UTF8.GetBytes(value is string text ? text : JsonSerializer.Serialize(value)))).ToLowerInvariant();
}