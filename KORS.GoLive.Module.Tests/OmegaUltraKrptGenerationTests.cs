using System.Globalization;
using Common.Fabric.Audit;
using Common.Fabric.Models;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KORS.GoLive.Module.Tests;

public sealed class OmegaUltraKrptGenerationTests
{
    [Theory]
    [InlineData("en-US")]
    [InlineData("fr-FR")]
    public async Task Nonempty_reports_preserve_exact_amounts_and_unique_pending_records(string culture)
    {
        var previous = CultureInfo.CurrentCulture;
        try
        {
            CultureInfo.CurrentCulture = CultureInfo.GetCultureInfo(culture);
            var service = new OmegaUltraKrptService(NullLogger<OmegaUltraKrptService>.Instance,
                Mock.Of<IAuditTrail>(), Mock.Of<IOmegaUltraVisibilityService>(), Mock.Of<ISentinelPersonaService>());
            var report = new OmegaUltraVisibilityReport
            {
                Positions = new List<OmegaUltraPosition>
                {
                    new() { Amount = 1234.567891m, Currency = "ZAR" },
                    new() { Amount = 0.000001m, Currency = "ZAR" }
                }
            };
            var records = await service.GenerateKrptRecordsAsync(report);
            Assert.Equal(2, records.Count);
            Assert.NotEqual(records[0].KrptHeader.KrptId, records[1].KrptHeader.KrptId);
            Assert.Equal("1234.567891", records[0].VaultOperation.Amount);
            Assert.Equal("0.000001", records[1].VaultOperation.Amount);
            foreach (var record in records)
            {
                Assert.Matches("^ID-[0-9A-F]{32}$", record.KrptHeader.KrptId);
                Assert.Equal("pending", record.Execution.ExecutionStatus);
                Assert.Equal("not_verified", record.Validation.SchemaValidation.Status);
                Assert.Empty(record.Validation.SchemaValidation.Validator);
                Assert.Equal(default, record.Validation.SchemaValidation.ValidationTimestamp);
                Assert.False(record.Validation.BusinessRules.ComplianceCheck);
                Assert.Equal("not_verified", record.Validation.BusinessRules.RiskAssessment);
                Assert.Equal("not_verified", record.AuditMetadata.EncryptionStatus);
                Assert.Same(record, await service.GetKrptRecordAsync(record.KrptHeader.KrptId));
            }
        }
        finally { CultureInfo.CurrentCulture = previous; }
    }

    [Fact]
    public async Task Precancelled_generation_does_not_create_or_audit_records()
    {
        var audit = new Mock<IAuditTrail>(MockBehavior.Strict);
        var service = new OmegaUltraKrptService(NullLogger<OmegaUltraKrptService>.Instance,
            audit.Object, Mock.Of<IOmegaUltraVisibilityService>(), Mock.Of<ISentinelPersonaService>());
        using var caller = new CancellationTokenSource();
        caller.Cancel();
        var error = await Assert.ThrowsAsync<OperationCanceledException>(() => service.GenerateKrptRecordsAsync(
            new OmegaUltraVisibilityReport { Positions = [new OmegaUltraPosition { Amount = 1m }] }, caller.Token));
        Assert.Equal(caller.Token, error.CancellationToken);
        audit.VerifyNoOtherCalls();
    }
}