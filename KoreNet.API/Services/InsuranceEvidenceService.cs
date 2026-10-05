using System.Data;
using System.Globalization;
using Dapper;
using Microsoft.Extensions.Configuration;
using Npgsql;
using System.Data.Common;
using KoreNet.Common.Persistence;

namespace KoreNet.API.Services;

public sealed record InsuranceEvidenceRequest(
    Guid TenantId, Guid ClaimId, Guid CoverageId, Guid EvidenceId, string Amount, string Currency)
{
    public PaymentBackingRecords? BackingRecords { get; init; }
}

public sealed class InsuranceEvidenceSnapshot
{
    public Guid ClaimId { get; set; }
    public Guid CoverageId { get; set; }
    public Guid FundId { get; set; }
    public string ClaimStatus { get; set; } = "";
    public decimal ClaimedAmount { get; set; }
    public string Currency { get; set; } = "";
    public string CoverageCurrency { get; set; } = "";
    public string FundCurrency { get; set; } = "";
    public bool CoverageActive { get; set; }
    public bool FundActive { get; set; }
    public DateTime EventDateUtc { get; set; }
    public DateTime EffectiveDateUtc { get; set; }
    public DateTime? ExpiryDateUtc { get; set; }
    public decimal MaximumCoveragePerEntity { get; set; }
    public decimal MaximumCoveragePerEvent { get; set; }
    public decimal AggregateLimit { get; set; }
    public decimal AvailableFundValue { get; set; }
    public string CoverageHash { get; set; } = "";
    public string ClaimHash { get; set; } = "";
    public string DocumentHash { get; set; } = "";
    public bool EvidenceLinked { get; set; }
    public DateTime ClaimModifiedAtUtc { get; set; }
    public DateTime CoverageModifiedAtUtc { get; set; }
    public DateTime FundModifiedAtUtc { get; set; }
}

public sealed record InsuranceEvidenceCheck(string Code, bool Passed);

public sealed record InsuranceEvidenceAssessment(
    string Status, Guid ClaimId, Guid CoverageId, Guid FundId, string ClaimStatus,
    string Amount, string Currency, DateTime AsOfUtc, IReadOnlyList<InsuranceEvidenceCheck> Checks,
    string ClaimHash, string CoverageHash, string DocumentHash,
    DateTime ClaimModifiedAtUtc, DateTime CoverageModifiedAtUtc, DateTime FundModifiedAtUtc)
{
    public bool FinancialExecution => false;
    public bool CoverageVerified => false;
    public PaymentBackingAssessment? BackingAssessment { get; init; }
    public string[] UnverifiedRequirements => [
        "Claimant eligibility and exclusions", "Mandatory policy conditions",
        "Aggregate utilization and concurrent reservations", "Document authenticity and signatures",
        "Vault and transaction linkage", "Human claim approval", "External reimbursement finality"
    ];
}

public sealed class InsuranceEvidenceService(IConfiguration configuration, KoreNet.API.Data.IDbConnectionSource connections)
{
    public static decimal Validate(InsuranceEvidenceRequest request)
    {
        if (request.TenantId == Guid.Empty || request.ClaimId == Guid.Empty ||
            request.CoverageId == Guid.Empty || request.EvidenceId == Guid.Empty)
            throw new ArgumentException("Tenant, claim, coverage and evidence IDs are required.");
        if (request.Currency is null || !System.Text.RegularExpressions.Regex.IsMatch(request.Currency, "^[A-Z]{3}$"))
            throw new ArgumentException("An uppercase currency code is required.");
        if (request.Amount is null || !System.Text.RegularExpressions.Regex.IsMatch(request.Amount, "^[0-9]{1,28}(\\.[0-9]{1,18})?$") ||
            !decimal.TryParse(request.Amount, NumberStyles.AllowDecimalPoint, CultureInfo.InvariantCulture, out var amount) || amount <= 0)
            throw new ArgumentException("An exact positive decimal amount is required.");
        if (System.Numerics.BigInteger.Parse(request.Amount.Replace(".", ""), CultureInfo.InvariantCulture) !=
            System.Numerics.BigInteger.Parse(amount.ToString("F" + (request.Amount.Contains('.') ? request.Amount.Split('.')[1].Length : 0), CultureInfo.InvariantCulture).Replace(".", ""), CultureInfo.InvariantCulture))
            throw new ArgumentException("Amount cannot be represented exactly.");
        return amount;
    }

    public async Task<InsuranceEvidenceAssessment?> AssessAsync(InsuranceEvidenceRequest request, CancellationToken ct)
    {
        Validate(request);
        if (!Guid.TryParse(configuration[$"InsuranceEvidence:TenantFunds:{request.TenantId:D}"], out var fundId) || fundId == Guid.Empty)
            throw new InvalidOperationException("Tenant insurance fund mapping is not configured.");
        var connectionString = configuration.GetConnectionString("InsuranceEvidence");
        if (string.IsNullOrWhiteSpace(connectionString))
            throw new InvalidOperationException("Insurance evidence data source is not configured.");
        await using var connection = connections.CreateConnection(connectionString);
        await connection.OpenAsync(ct);
        await using var transaction = await connection.BeginTransactionAsync(IsolationLevel.RepeatableRead, ct);
        await connection.ExecuteAsync(new CommandDefinition("SET TRANSACTION READ ONLY", transaction: transaction, cancellationToken: ct));
        var snapshot = await connection.QuerySingleOrDefaultAsync<InsuranceEvidenceSnapshot>(new CommandDefinition(
            """
            SELECT claim."Id" AS "ClaimId", coverage."Id" AS "CoverageId", fund."Id" AS "FundId",
                   claim."ClaimStatus", claim."ClaimedAmount", claim."Currency", claim."EventDateUtc",
                   coverage."Currency" AS "CoverageCurrency", fund."BaseCurrency" AS "FundCurrency",
                   coverage."IsActive" AS "CoverageActive", fund."IsActive" AS "FundActive",
                   coverage."EffectiveDateUtc", coverage."ExpiryDateUtc", coverage."MaximumCoveragePerEntity",
                   coverage."MaximumCoveragePerEvent", coverage."AggregateLimit", fund."AvailableFundValue",
                   coverage."CoverageHash", claim."ClaimHash", document."DocumentHash",
                   (document."Id" IS NOT NULL AND document."StorageReference" <> '') AS "EvidenceLinked",
                   claim."ModifiedAtUtc" AS "ClaimModifiedAtUtc", coverage."ModifiedAtUtc" AS "CoverageModifiedAtUtc",
                   fund."ModifiedAtUtc" AS "FundModifiedAtUtc"
            FROM insurance_claims claim
            JOIN insurance_coverages coverage ON coverage."Id" = claim."CoverageId"
                 AND coverage."InsuranceFundId" = claim."InsuranceFundId"
            JOIN systemic_insurance_funds fund ON fund."Id" = claim."InsuranceFundId"
            LEFT JOIN claim_documents document ON document."Id" = @EvidenceId AND document."ClaimId" = claim."Id"
            WHERE claim."Id" = @ClaimId AND coverage."Id" = @CoverageId AND fund."Id" = @FundId
            """,
            new { request.ClaimId, request.CoverageId, request.EvidenceId, FundId = fundId }, transaction,
            commandTimeout: 20, cancellationToken: ct));
        await transaction.CommitAsync(ct);
        return snapshot is null ? null : Assess(request, snapshot, DateTime.UtcNow);
    }

    public static InsuranceEvidenceAssessment Assess(InsuranceEvidenceRequest request, InsuranceEvidenceSnapshot snapshot, DateTime now)
    {
        if (now.Kind != DateTimeKind.Utc)
            throw new ArgumentException("Assessment time must be UTC.", nameof(now));
        var amount = Validate(request);
        var checks = new InsuranceEvidenceCheck[] {
            new("claim_coverage_match", snapshot.ClaimId == request.ClaimId && snapshot.CoverageId == request.CoverageId),
            new("amount_matches_claim", amount == snapshot.ClaimedAmount),
            new("currency_matches_records", request.Currency == snapshot.Currency && request.Currency == snapshot.CoverageCurrency && request.Currency == snapshot.FundCurrency),
            new("coverage_active", snapshot.CoverageActive), new("fund_active", snapshot.FundActive),
            new("event_within_coverage", snapshot.EffectiveDateUtc != default && snapshot.EventDateUtc >= snapshot.EffectiveDateUtc && snapshot.EventDateUtc <= now &&
                (!snapshot.ExpiryDateUtc.HasValue || snapshot.EventDateUtc < snapshot.ExpiryDateUtc.Value)),
            new("within_entity_limit", snapshot.MaximumCoveragePerEntity > 0 && amount <= snapshot.MaximumCoveragePerEntity),
            new("within_event_limit", snapshot.MaximumCoveragePerEvent > 0 && amount <= snapshot.MaximumCoveragePerEvent),
            new("within_aggregate_ceiling", snapshot.AggregateLimit > 0 && amount <= snapshot.AggregateLimit),
            new("within_recorded_available_fund", amount <= snapshot.AvailableFundValue),
            new("evidence_document_linked", snapshot.EvidenceLinked && !string.IsNullOrWhiteSpace(snapshot.DocumentHash)),
            new("source_hashes_present", !string.IsNullOrWhiteSpace(snapshot.CoverageHash) && !string.IsNullOrWhiteSpace(snapshot.ClaimHash)),
            new("claim_open_for_review", snapshot.ClaimStatus is "FILED" or "UNDER_REVIEW")
        };
        return new(checks.All(check => check.Passed) ? "RECORD_CHECKS_PASSED" : "RECORD_DISCREPANCIES",
            snapshot.ClaimId, snapshot.CoverageId, snapshot.FundId, snapshot.ClaimStatus, request.Amount,
            request.Currency, now, checks, snapshot.ClaimHash, snapshot.CoverageHash, snapshot.DocumentHash,
            snapshot.ClaimModifiedAtUtc, snapshot.CoverageModifiedAtUtc, snapshot.FundModifiedAtUtc)
        {
            BackingAssessment = PaymentBackingEvidence.Assess(request, snapshot,
                new DateTimeOffset(now), TimeSpan.FromMinutes(5))
        };
    }
}