using System.Globalization;

namespace KoreNet.API.Services;

public sealed record BackingRecordIdentity(
    Guid TenantId, string PaymentKoreId, string MasterVaultId,
    string EscrowVaultId, string InsuranceVaultId, string Currency);

public sealed record EscrowBackingRecord(
    BackingRecordIdentity Identity, string ReservationId, string Amount,
    string Status, DateTimeOffset ReservedAt, DateTimeOffset ExpiresAt,
    string FundingEvidenceHash);

public sealed record InsuranceBackingRecord(
    BackingRecordIdentity Identity, Guid ClaimId, Guid CoverageId, Guid FundId,
    string PolicyEvidenceHash, string Amount, DateTimeOffset EffectiveAt,
    DateTimeOffset ExpiresAt);

public sealed record VaultMirrorReceipt(
    BackingRecordIdentity Identity, string EventId, string OperationId,
    string SourceVaultId, string DestinationVaultId, long Version,
    string Amount, string EvidenceHash, DateTimeOffset ObservedAt);

public sealed record PaymentBackingRecords(
    BackingRecordIdentity Identity, string OperationId, long Version,
    DateTimeOffset RequiredUntil, EscrowBackingRecord? Escrow,
    InsuranceBackingRecord? Insurance, IReadOnlyList<VaultMirrorReceipt>? Mirrors);

public sealed record PaymentBackingAssessment(
    string Status, IReadOnlyList<InsuranceEvidenceCheck> Checks)
{
    public bool BackingVerified => false;
    public bool FinancialExecution => false;
    public double MaximumMirrorAgeSeconds { get; init; }
    public string EvidenceSource => "SUPPLIED_RECORDS_NOT_AUTHENTICATED";
    public string[] UnverifiedRequirements => [
        "Authoritative tenant/payment/vault ownership",
        "Bank-held escrow funding and exclusive reservation utilization",
        "Insurer signatures, policy conditions and aggregate utilization",
        "Mirror signatures, durable delivery and authoritative latest version",
        "Human approval and payment-path enforcement"
    ];
}

public static class PaymentBackingEvidence
{
    public static PaymentBackingAssessment Assess(
        InsuranceEvidenceRequest request, InsuranceEvidenceSnapshot snapshot,
        DateTimeOffset now, TimeSpan maximumMirrorAge)
    {
        if (maximumMirrorAge <= TimeSpan.Zero)
            throw new ArgumentOutOfRangeException(nameof(maximumMirrorAge));
        var amount = InsuranceEvidenceService.Validate(request);
        PaymentBackingAssessment Result(string status, IReadOnlyList<InsuranceEvidenceCheck> checks) =>
            new(status, checks) { MaximumMirrorAgeSeconds = maximumMirrorAge.TotalSeconds };
        var records = request.BackingRecords;
        if (records is null)
            return Result("EVIDENCE_MISSING", [new("backing_records_supplied", false)]);
        var identity = records.Identity;
        if (identity is null)
            return Result("RECORD_DISCREPANCIES", [new("backing_identity_present", false)]);
        var checks = new List<InsuranceEvidenceCheck>();
        void Check(string code, bool passed) => checks.Add(new(code, passed));
        var vaults = new[] { identity.MasterVaultId, identity.EscrowVaultId, identity.InsuranceVaultId };
        Check("tenant_matches_request", identity.TenantId != Guid.Empty && identity.TenantId == request.TenantId);
        Check("payment_and_operation_present", Present(identity.PaymentKoreId) && Present(records.OperationId));
        Check("distinct_vault_roles", vaults.All(Present) && vaults.Distinct(StringComparer.Ordinal).Count() == 3);
        Check("currency_matches_request", identity.Currency == request.Currency);
        Check("positive_version", records.Version > 0);
        Check("future_required_horizon", records.RequiredUntil > now);

        var escrow = records.Escrow;
        Check("escrow_identity_matches", escrow is not null && escrow.Identity == identity);
        Check("escrow_reservation_present", escrow is not null && Present(escrow.ReservationId));
        Check("escrow_exact_amount", escrow is not null && ExactAmount(escrow.Amount, amount));
        Check("escrow_active_through_horizon", escrow is not null && escrow.Status == "RESERVED" &&
            escrow.ReservedAt != default && escrow.ReservedAt <= now && escrow.ExpiresAt > now &&
            escrow.ExpiresAt >= records.RequiredUntil);
        Check("escrow_funding_reference", escrow is not null && Hash(escrow.FundingEvidenceHash));

        var insurance = records.Insurance;
        Check("insurance_identity_matches", insurance is not null && insurance.Identity == identity);
        Check("insurance_matches_loaded_records", insurance is not null && insurance.ClaimId == request.ClaimId &&
            insurance.ClaimId == snapshot.ClaimId && insurance.CoverageId == request.CoverageId &&
            insurance.CoverageId == snapshot.CoverageId && insurance.FundId != Guid.Empty && insurance.FundId == snapshot.FundId);
        Check("insurance_exact_amount", insurance is not null && ExactAmount(insurance.Amount, amount));
        Check("insurance_loaded_record_state", snapshot.CoverageActive && snapshot.FundActive &&
            snapshot.ClaimStatus is "FILED" or "UNDER_REVIEW" && snapshot.ClaimedAmount == amount &&
            snapshot.Currency == request.Currency && snapshot.CoverageCurrency == request.Currency &&
            snapshot.FundCurrency == request.Currency && snapshot.MaximumCoveragePerEntity >= amount &&
            snapshot.MaximumCoveragePerEvent >= amount && snapshot.AggregateLimit >= amount &&
            snapshot.AvailableFundValue >= amount);
        Check("insurance_loaded_coverage_horizon", snapshot.EffectiveDateUtc.Kind == DateTimeKind.Utc &&
            snapshot.EffectiveDateUtc != default && new DateTimeOffset(snapshot.EffectiveDateUtc) <= now &&
            (!snapshot.ExpiryDateUtc.HasValue || (snapshot.ExpiryDateUtc.Value.Kind == DateTimeKind.Utc &&
                new DateTimeOffset(snapshot.ExpiryDateUtc.Value) >= records.RequiredUntil)));
        Check("insurance_event_within_coverage", snapshot.EventDateUtc.Kind == DateTimeKind.Utc &&
            snapshot.EventDateUtc != default && snapshot.EventDateUtc >= snapshot.EffectiveDateUtc &&
            new DateTimeOffset(snapshot.EventDateUtc) <= now &&
            (!snapshot.ExpiryDateUtc.HasValue || snapshot.EventDateUtc < snapshot.ExpiryDateUtc.Value));
        Check("insurance_active_through_horizon", insurance is not null && insurance.EffectiveAt != default &&
            insurance.EffectiveAt <= now && insurance.ExpiresAt > now && insurance.ExpiresAt >= records.RequiredUntil);
        Check("insurance_policy_reference", insurance is not null && Hash(insurance.PolicyEvidenceHash) &&
            insurance.PolicyEvidenceHash == snapshot.DocumentHash);

        var mirrors = records.Mirrors;
        Check("four_directional_receipts", mirrors is { Count: 4 } && mirrors.All(receipt => receipt is not null));
        if (mirrors is { Count: 4 } && mirrors.All(receipt => receipt is not null))
        {
            var expected = new HashSet<(string, string)> {
                (identity.MasterVaultId, identity.EscrowVaultId), (identity.EscrowVaultId, identity.MasterVaultId),
                (identity.MasterVaultId, identity.InsuranceVaultId), (identity.InsuranceVaultId, identity.MasterVaultId)
            };
            Check("mirror_directions_complete", expected.SetEquals(mirrors.Select(receipt => (receipt.SourceVaultId, receipt.DestinationVaultId))));
            Check("mirror_events_unique", mirrors.All(receipt => Present(receipt.EventId)) &&
                mirrors.Select(receipt => receipt.EventId).Distinct(StringComparer.Ordinal).Count() == 4);
            Check("mirror_identity_and_version", mirrors.All(receipt => receipt.Identity == identity &&
                receipt.OperationId == records.OperationId && receipt.Version == records.Version));
            Check("mirror_exact_amounts", mirrors.All(receipt => ExactAmount(receipt.Amount, amount)));
            Check("mirror_freshness", mirrors.All(receipt => receipt.ObservedAt != default &&
                receipt.ObservedAt <= now && now - receipt.ObservedAt <= maximumMirrorAge &&
                escrow is not null && receipt.ObservedAt >= escrow.ReservedAt));
            Check("mirror_evidence_matches", mirrors.All(receipt => Hash(receipt.EvidenceHash) &&
                (receipt.SourceVaultId == identity.EscrowVaultId || receipt.DestinationVaultId == identity.EscrowVaultId
                    ? receipt.EvidenceHash == escrow?.FundingEvidenceHash
                    : receipt.EvidenceHash == insurance?.PolicyEvidenceHash)));
        }
        return Result(checks.All(check => check.Passed) ? "SUPPLIED_RECORDS_CONSISTENT" : "RECORD_DISCREPANCIES", checks);
    }

    private static bool Present(string? value) => !string.IsNullOrWhiteSpace(value) &&
        value.Length <= 300 && value == value.Trim();

    private static bool Hash(string? value) => value is { Length: 64 } &&
        value.All(character => character is >= '0' and <= '9' or >= 'a' and <= 'f');

    private static bool ExactAmount(string? value, decimal expected)
    {
        if (value is null || value.Length > 48 || !System.Text.RegularExpressions.Regex.IsMatch(value, "^[0-9]{1,28}(\\.[0-9]{1,18})?$"))
            return false;
        if (!decimal.TryParse(value, NumberStyles.AllowDecimalPoint, CultureInfo.InvariantCulture, out var amount) || amount != expected)
            return false;
        var scale = value.Contains('.') ? value.Split('.')[1].Length : 0;
        return System.Numerics.BigInteger.Parse(value.Replace(".", ""), CultureInfo.InvariantCulture) ==
            System.Numerics.BigInteger.Parse(amount.ToString("F" + scale, CultureInfo.InvariantCulture).Replace(".", ""), CultureInfo.InvariantCulture);
    }
}
