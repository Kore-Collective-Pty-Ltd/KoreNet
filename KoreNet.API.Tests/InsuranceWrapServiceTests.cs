using Common.Fabric.Audit;
using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;
using Microsoft.Extensions.Configuration;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Controllers;

namespace KoreNet.API.Tests;

public sealed class InsuranceWrapServiceTests
{
    private static readonly DateTime Now = new(2026, 9, 10, 12, 0, 0, DateTimeKind.Utc);

    private static (InsuranceEvidenceRequest Request, InsuranceEvidenceSnapshot Snapshot) Evidence()
    {
        var request = new InsuranceEvidenceRequest(Guid.NewGuid(), Guid.NewGuid(), Guid.NewGuid(), Guid.NewGuid(), "10.01", "ZAR");
        var snapshot = new InsuranceEvidenceSnapshot {
            ClaimId = request.ClaimId, CoverageId = request.CoverageId, FundId = Guid.NewGuid(),
            ClaimStatus = "FILED", ClaimedAmount = 10.01m, Currency = "ZAR", CoverageCurrency = "ZAR", FundCurrency = "ZAR",
            CoverageActive = true, FundActive = true, EventDateUtc = Now.AddDays(-1), EffectiveDateUtc = Now.AddDays(-10),
            MaximumCoveragePerEntity = 100, MaximumCoveragePerEvent = 100, AggregateLimit = 100,
            AvailableFundValue = 100, CoverageHash = "test-policy-hash", ClaimHash = "test-claim-hash",
            DocumentHash = "test-document-hash", EvidenceLinked = true
        };
        return (request, snapshot);
    }

    [Fact]
    public void ConsistentRecordsDoNotProveCoverageOrPayment()
    {
        var (request, snapshot) = Evidence();
        var result = InsuranceEvidenceService.Assess(request, snapshot, Now);
        Assert.Equal("RECORD_CHECKS_PASSED", result.Status);
        Assert.False(result.CoverageVerified);
        Assert.False(result.FinancialExecution);
        Assert.Equal("10.01", result.Amount);
        Assert.NotEmpty(result.UnverifiedRequirements);
    }

    [Theory]
    [InlineData("expired")]
    [InlineData("inactive")]
    [InlineData("currency")]
    [InlineData("amount")]
    [InlineData("limit")]
    [InlineData("fund")]
    [InlineData("document")]
    [InlineData("paid")]
    [InlineData("future")]
    public void ConflictingEvidenceIsVisible(string conflict)
    {
        var (request, snapshot) = Evidence();
        switch (conflict) {
            case "expired": snapshot.ExpiryDateUtc = Now.AddDays(-2); break;
            case "inactive": snapshot.CoverageActive = false; break;
            case "currency": snapshot.FundCurrency = "USD"; break;
            case "amount": snapshot.ClaimedAmount = 9; break;
            case "limit": snapshot.MaximumCoveragePerEntity = 10; break;
            case "fund": snapshot.AvailableFundValue = 0; break;
            case "document": snapshot.EvidenceLinked = false; break;
            case "paid": snapshot.ClaimStatus = "PAID"; break;
            case "future": snapshot.EventDateUtc = Now.AddDays(1); break;
        }
        var result = InsuranceEvidenceService.Assess(request, snapshot, Now);
        Assert.Equal("RECORD_DISCREPANCIES", result.Status);
        Assert.Contains(result.Checks, check => !check.Passed);
    }

    [Theory]
    [InlineData("0")]
    [InlineData("-1")]
    [InlineData("NaN")]
    [InlineData("1e2")]
    [InlineData("1234567890123456789012345678.123456789012345678")]
    public void InvalidOrRoundedAmountsAreRejected(string amount)
    {
        var (request, _) = Evidence();
        Assert.Throws<ArgumentException>(() => InsuranceEvidenceService.Validate(request with { Amount = amount }));
    }

    private static InsuranceEvidenceRequest WithBacking(
        InsuranceEvidenceRequest request, InsuranceEvidenceSnapshot snapshot)
    {
        var identity = new BackingRecordIdentity(request.TenantId, "payment-fixture", "master-fixture",
            "escrow-fixture", "insurance-fixture", request.Currency);
        var time = new DateTimeOffset(Now);
        var hash = new string('a', 64);
        snapshot.DocumentHash = hash;
        var escrow = new EscrowBackingRecord(identity, "reservation-fixture", request.Amount, "RESERVED",
            time.AddMinutes(-2), time.AddHours(2), hash);
        var insurance = new InsuranceBackingRecord(identity, request.ClaimId, request.CoverageId,
            snapshot.FundId, hash, request.Amount, time.AddDays(-1), time.AddDays(1));
        VaultMirrorReceipt Receipt(string eventId, string source, string destination) =>
            new(identity, eventId, "operation-fixture", source, destination, 1, request.Amount, hash, time.AddMinutes(-1));
        return request with { BackingRecords = new(identity, "operation-fixture", 1, time.AddHours(1), escrow, insurance, [
            Receipt("event-1", identity.MasterVaultId, identity.EscrowVaultId),
            Receipt("event-2", identity.EscrowVaultId, identity.MasterVaultId),
            Receipt("event-3", identity.MasterVaultId, identity.InsuranceVaultId),
            Receipt("event-4", identity.InsuranceVaultId, identity.MasterVaultId)
        ]) };
    }

    [Fact]
    public void BackingIsMissingUnlessRecordsAreSupplied()
    {
        var (request, snapshot) = Evidence();
        var result = InsuranceEvidenceService.Assess(request, snapshot, Now);
        Assert.Equal("EVIDENCE_MISSING", result.BackingAssessment!.Status);
        Assert.False(result.BackingAssessment.BackingVerified);
    }

    [Fact]
    public void MatchingBackingRecordsNeverGrantFinancialAuthority()
    {
        var (request, snapshot) = Evidence();
        request = WithBacking(request, snapshot);
        var result = InsuranceEvidenceService.Assess(request, snapshot, Now);
        Assert.Equal("SUPPLIED_RECORDS_CONSISTENT", result.BackingAssessment!.Status);
        Assert.False(result.BackingAssessment.BackingVerified);
        Assert.False(result.BackingAssessment.FinancialExecution);
        Assert.False(result.CoverageVerified);
        Assert.Equal("SUPPLIED_RECORDS_NOT_AUTHENTICATED", result.BackingAssessment.EvidenceSource);
        Assert.Equal(300, result.BackingAssessment.MaximumMirrorAgeSeconds);
        Assert.NotEmpty(result.BackingAssessment.UnverifiedRequirements);
    }

    [Theory]
    [InlineData("tenant")]
    [InlineData("vault-role")]
    [InlineData("currency")]
    [InlineData("no-escrow")]
    [InlineData("no-insurance")]
    [InlineData("escrow-expired")]
    [InlineData("escrow-released")]
    [InlineData("escrow-horizon")]
    [InlineData("escrow-amount")]
    [InlineData("escrow-rounded")]
    [InlineData("insurance-fund")]
    [InlineData("insurance-expired")]
    [InlineData("policy-hash")]
    [InlineData("mirror-missing")]
    [InlineData("mirror-duplicate")]
    [InlineData("mirror-direction")]
    [InlineData("mirror-version")]
    [InlineData("mirror-identity")]
    [InlineData("mirror-amount")]
    [InlineData("mirror-future")]
    [InlineData("mirror-stale")]
    [InlineData("mirror-hash")]
    [InlineData("mirror-null")]
    [InlineData("loaded-inactive")]
    [InlineData("loaded-expiry")]
    [InlineData("loaded-currency")]
    [InlineData("event-future")]
    [InlineData("event-missing")]
    [InlineData("event-unspecified")]
    [InlineData("event-before-coverage")]
    public void MismatchedBackingRecordsFailConsistency(string conflict)
    {
        var (request, snapshot) = Evidence();
        request = WithBacking(request, snapshot);
        var records = request.BackingRecords!;
        var mirrors = records.Mirrors!.ToArray();
        switch (conflict)
        {
            case "event-future": snapshot.EventDateUtc = Now.AddTicks(1); break;
            case "event-missing": snapshot.EventDateUtc = default; break;
            case "event-unspecified": snapshot.EventDateUtc = DateTime.SpecifyKind(Now, DateTimeKind.Unspecified); break;
            case "event-before-coverage": snapshot.EventDateUtc = snapshot.EffectiveDateUtc.AddTicks(-1); break;
            case "loaded-inactive": snapshot.CoverageActive = false; break;
            case "loaded-expiry": snapshot.ExpiryDateUtc = Now.AddMinutes(1); break;
            case "loaded-currency": snapshot.CoverageCurrency = "USD"; break;
            case "tenant": records = records with { Identity = records.Identity with { TenantId = Guid.NewGuid() } }; break;
            case "vault-role": records = records with { Identity = records.Identity with { InsuranceVaultId = records.Identity.MasterVaultId } }; break;
            case "currency": records = records with { Identity = records.Identity with { Currency = "USD" } }; break;
            case "no-escrow": records = records with { Escrow = null }; break;
            case "no-insurance": records = records with { Insurance = null }; break;
            case "escrow-expired": records = records with { Escrow = records.Escrow! with { ExpiresAt = new(Now) } }; break;
            case "escrow-released": records = records with { Escrow = records.Escrow! with { Status = "RELEASED" } }; break;
            case "escrow-horizon": records = records with { Escrow = records.Escrow! with { ExpiresAt = new DateTimeOffset(Now).AddMinutes(1) } }; break;
            case "escrow-amount": records = records with { Escrow = records.Escrow! with { Amount = "10.02" } }; break;
            case "escrow-rounded": records = records with { Escrow = records.Escrow! with { Amount = "10.0100000000000000001" } }; break;
            case "insurance-fund": records = records with { Insurance = records.Insurance! with { FundId = Guid.NewGuid() } }; break;
            case "insurance-expired": records = records with { Insurance = records.Insurance! with { ExpiresAt = new(Now) } }; break;
            case "policy-hash": records = records with { Insurance = records.Insurance! with { PolicyEvidenceHash = new string('b', 64) } }; break;
            case "mirror-missing": records = records with { Mirrors = mirrors.Take(3).ToArray() }; break;
            case "mirror-duplicate": mirrors[1] = mirrors[1] with { EventId = mirrors[0].EventId }; break;
            case "mirror-direction": mirrors[1] = mirrors[1] with { SourceVaultId = mirrors[0].SourceVaultId, DestinationVaultId = mirrors[0].DestinationVaultId }; break;
            case "mirror-version": mirrors[0] = mirrors[0] with { Version = 2 }; break;
            case "mirror-identity": mirrors[0] = mirrors[0] with { Identity = records.Identity with { PaymentKoreId = "other-payment" } }; break;
            case "mirror-amount": mirrors[0] = mirrors[0] with { Amount = "0" }; break;
            case "mirror-future": mirrors[0] = mirrors[0] with { ObservedAt = new DateTimeOffset(Now).AddSeconds(1) }; break;
            case "mirror-stale": mirrors[0] = mirrors[0] with { ObservedAt = new DateTimeOffset(Now).AddMinutes(-6) }; break;
            case "mirror-hash": mirrors[0] = mirrors[0] with { EvidenceHash = new string('b', 64) }; break;
            case "mirror-null": mirrors[0] = null!; break;
        }
        if (conflict.StartsWith("mirror-") && conflict != "mirror-missing") records = records with { Mirrors = mirrors };
        var result = InsuranceEvidenceService.Assess(request with { BackingRecords = records }, snapshot, Now);
        Assert.Equal("RECORD_DISCREPANCIES", result.BackingAssessment!.Status);
        Assert.Contains(result.BackingAssessment.Checks, check => !check.Passed);
        Assert.False(result.BackingAssessment.BackingVerified);
    }

    private static InsuranceWrapService CreateService() => new(
        NullLogger<InsuranceWrapService>.Instance, Mock.Of<IAuditTrail>());

    [Fact]
    public async Task MissingTenantMappingStopsBeforeDatabaseAccess()
    {
        var (request, _) = Evidence();
        var service = new InsuranceEvidenceService(new ConfigurationBuilder().Build(),
            Mock.Of<KoreNet.API.Data.IDbConnectionSource>());
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => service.AssessAsync(request, default));
        Assert.Contains("Tenant insurance fund mapping", error.Message);
    }

    [Fact]
    public async Task MissingEvidenceDataSourceStopsBeforeDatabaseAccess()
    {
        var (request, _) = Evidence();
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?> {
            [$"InsuranceEvidence:TenantFunds:{request.TenantId:D}"] = Guid.NewGuid().ToString()
        }).Build();
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            new InsuranceEvidenceService(configuration, Mock.Of<KoreNet.API.Data.IDbConnectionSource>())
                .AssessAsync(request, default));
        Assert.Contains("data source", error.Message);
    }

    [Fact]
    public async Task LegacyEndpointsReturnConflictWithoutEvidence()
    {
        var controller = new InsuranceWrapController(CreateService(),
            Mock.Of<global::Common.Fabric.Services.IUniversalLickService>(),
            Mock.Of<global::Common.Fabric.Services.IUniversalVisibilityService>());
        var results = new IActionResult[] {
            await controller.ValidateCoverage("test-claim", 10),
            await controller.ProcessClaim("test-claim", 10, 0),
            await controller.TriggerSubrogation(new SubrogationRequest { ClaimId = "test-claim" }),
            await controller.ProcessRiskMitigation(new RiskMitigationRequest { ClaimId = "test-claim" })
        };
        foreach (var result in results) {
            var response = Assert.IsType<ConflictObjectResult>(result);
            var body = Assert.IsType<InsuranceWrapResult>(response.Value);
            Assert.False(body.Success);
            Assert.False(body.FinancialExecution);
        }
    }

    [Theory]
    [InlineData(-1)]
    [InlineData(0)]
    [InlineData(1)]
    [InlineData(50_000_000)]
    [InlineData(50_000_001)]
    public async Task AmountAloneDoesNotEstablishCoverage(decimal amount)
    {
        var result = await CreateService().ValidateInsuranceCoverageAsync("test-claim", amount);
        Assert.False(result.Success);
        Assert.Equal("COVERAGE_EVIDENCE_REQUIRED", result.Status);
    }

    [Fact]
    public async Task LoggingDoesNotProcessAClaim()
    {
        var result = await CreateService().ProcessClaimAsync("test-claim", 10m, 5m);
        Assert.False(result.Success);
        Assert.Equal("CLAIM_PROCESSING_EVIDENCE_REQUIRED", result.Status);
    }

    [Fact]
    public async Task LoggingDoesNotInitiateSubrogation()
    {
        var result = await CreateService().TriggerSubrogationProcessAsync(new SubrogationRequest
        {
            ClaimId = "test-claim", Amount = 10m, PolicyNumber = "test-policy"
        });
        Assert.False(result.Success);
        Assert.Empty(result.SubrogationId);
        Assert.Equal("SUBROGATION_EVIDENCE_REQUIRED", result.Status);
    }

    [Fact]
    public async Task LoggingDoesNotMitigateRisk()
    {
        var result = await CreateService().ProcessRiskMitigationAsync(new RiskMitigationRequest
        {
            ClaimId = "test-claim", ExposureAmount = 10m
        });
        Assert.False(result.Success);
        Assert.Equal("MITIGATION_EVIDENCE_REQUIRED", result.Status);
    }
}
