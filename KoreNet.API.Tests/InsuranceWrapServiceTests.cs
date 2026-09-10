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

    private static InsuranceWrapService CreateService() => new(
        NullLogger<InsuranceWrapService>.Instance, Mock.Of<IAuditTrail>());

    [Fact]
    public async Task MissingTenantMappingStopsBeforeDatabaseAccess()
    {
        var (request, _) = Evidence();
        var service = new InsuranceEvidenceService(new ConfigurationBuilder().Build());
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
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => new InsuranceEvidenceService(configuration).AssessAsync(request, default));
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