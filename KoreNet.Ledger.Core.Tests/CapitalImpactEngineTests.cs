using FluentAssertions;
using Moq;
using Microsoft.Extensions.Logging;
using KoreNet.Ledger.Core.Domain;
using KoreNet.Ledger.Core.Enums;
using KoreNet.Ledger.Core.Interfaces;
using KoreNet.Ledger.Core.Services;
using Xunit;
using System.Security.Cryptography;

namespace KoreNet.Ledger.Core.Tests;

public class CapitalImpactEngineTests
{
    private readonly Mock<ILogger<CapitalImpactEngine>> _loggerMock;
    private readonly CapitalImpactEngine _capitalImpactEngine;

    public CapitalImpactEngineTests()
    {
        _loggerMock = new Mock<ILogger<CapitalImpactEngine>>();
        _capitalImpactEngine = new CapitalImpactEngine(_loggerMock.Object);
    }

    [Fact]
    public async Task CalculateRwaAsync_ShouldReturnValidResult()
    {
        var entry = CreateTestEntry();

        var result = await _capitalImpactEngine.CalculateRwaAsync(entry);

        result.Should().NotBeNull();
        result.ExposureAmount.Should().Be(entry.Amount);
        result.RiskWeight.Should().BeGreaterThanOrEqualTo(0);
        result.RwaAmount.Should().BeGreaterThanOrEqualTo(0);
    }

    [Fact]
    public async Task CalculateLiquidityUsageAsync_ShouldReturnValidResult()
    {
        var entry = CreateTestEntry();

        var result = await _capitalImpactEngine.CalculateLiquidityUsageAsync(entry);

        result.Should().NotBeNull();
        result.LiquidityUsage.Should().BeGreaterThanOrEqualTo(0);
        result.HighQualityLiquidAssets.Should().BeGreaterThanOrEqualTo(0);
    }

    [Fact]
    public async Task CalculateExposureAsync_ShouldReturnValidResult()
    {
        var entry = CreateTestEntry();

        var result = await _capitalImpactEngine.CalculateExposureAsync(entry);

        result.Should().NotBeNull();
        result.CurrentExposure.Should().Be(entry.Amount);
        result.ExposureAtDefault.Should().BeGreaterThanOrEqualTo(entry.Amount);
        result.ProbabilityOfDefault.Should().BeGreaterThan(0);
        result.LossGivenDefault.Should().BeGreaterThan(0);
    }

    [Fact]
    public async Task CalculateImpactAsync_ShouldReturnComprehensiveResult()
    {
        var entry = CreateTestEntry();

        var result = await _capitalImpactEngine.CalculateImpactAsync(entry);

        result.Should().NotBeNull();
        result.EntryId.Should().Be(entry.Id);
        result.RwaAmount.Should().BeGreaterThanOrEqualTo(0);
        result.ExposureAmount.Should().Be(entry.Amount);
        result.StressTestResults.Should().NotBeEmpty();
    }

    [Fact]
    public async Task RunStressScenariosAsync_ShouldReturnAllScenarios()
    {
        var entry = CreateTestEntry();

        var results = await _capitalImpactEngine.RunStressScenariosAsync(entry);

        results.Should().NotBeEmpty();
        results.Should().Contain(r => r.ScenarioType == StressScenarioType.BASELINE);
        results.Should().Contain(r => r.ScenarioType == StressScenarioType.ADVERSE);
        results.Should().Contain(r => r.ScenarioType == StressScenarioType.SEVERELY_ADVERSE);
    }

    [Theory]
    [InlineData(StressScenarioType.BASELINE)]
    [InlineData(StressScenarioType.ADVERSE)]
    [InlineData(StressScenarioType.SEVERELY_ADVERSE)]
    [InlineData(StressScenarioType.IDIOSYNCRATIC)]
    [InlineData(StressScenarioType.SYSTEMIC)]
    [InlineData(StressScenarioType.COMBINED)]
    public async Task RunStressScenarioAsync_AllScenarioTypes_ShouldComplete(StressScenarioType scenarioType)
    {
        var entry = CreateTestEntry();

        var result = await _capitalImpactEngine.RunStressScenarioAsync(entry, scenarioType);

        result.Should().NotBeNull();
        result.ScenarioType.Should().Be(scenarioType);
        result.StressedRwa.Should().BeGreaterThanOrEqualTo(0);
    }

    [Fact]
    public void GetImpactClass_ShouldReturnCorrectClassification()
    {
        _capitalImpactEngine.GetImpactClass(0m).Should().Be(CapitalImpactClass.NONE);
        _capitalImpactEngine.GetImpactClass(0.10m).Should().Be(CapitalImpactClass.LOW);
        _capitalImpactEngine.GetImpactClass(0.30m).Should().Be(CapitalImpactClass.MEDIUM);
        _capitalImpactEngine.GetImpactClass(0.75m).Should().Be(CapitalImpactClass.HIGH);
        _capitalImpactEngine.GetImpactClass(1.25m).Should().Be(CapitalImpactClass.VERY_HIGH);
        _capitalImpactEngine.GetImpactClass(2.00m).Should().Be(CapitalImpactClass.MAXIMUM);
    }

    [Fact]
    public async Task ValidateCapitalRequirementsAsync_ShouldReturnValidationResult()
    {
        var entry = CreateTestEntry();

        var result = await _capitalImpactEngine.ValidateCapitalRequirementsAsync(entry);

        result.Should().NotBeNull();
        result.EntryId.Should().Be(entry.Id);
        result.RequiredCapital.Should().BeGreaterThanOrEqualTo(0);
        result.CapitalRatio.Should().BeGreaterThan(0);
    }

    [Fact]
    public async Task CalculateAggregateImpactAsync_ShouldAggregateMultipleEntries()
    {
        var entries = new List<LedgerEntry>
        {
            CreateTestEntry(),
            CreateTestEntry(),
            CreateTestEntry()
        };

        var result = await _capitalImpactEngine.CalculateAggregateImpactAsync(entries);

        result.Should().NotBeNull();
        result.EntryCount.Should().Be(3);
        result.TotalRwa.Should().BeGreaterThan(0);
        result.TotalExposure.Should().BeGreaterThan(0);
    }

    private static LedgerEntry CreateTestEntry()
    {
        return new LedgerEntry
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            KoreId = $"TEST-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
            CorrelationId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
            Layer = LedgerLayer.OPERATIONAL,
            EntryType = "CREDIT",
            PromotionState = PromotionState.RECOGNIZED,
            LegalStatus = LegalStatus.RECOGNIZED,
            RecognitionState = RecognitionState.FULL,
            Amount = 1_000_000m,
            Currency = "USD",
            SourceAccountId = "SOURCE-001",
            TargetAccountId = "TARGET-CORPORATE-001",
            CreatedAtUtc = DateTime.UtcNow,
            CreatedBy = "test-user"
        };
    }
}
