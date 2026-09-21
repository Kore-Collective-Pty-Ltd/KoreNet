using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Services;
using Fabric.Data.Entities;
using Fabric.Data.Repositories;
using KoreNet.API.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// Only the auto-fix route used to reject compliance-blocked credits. The direct push, release,
/// posting and visibility routes advanced them, so the block could be stepped around entirely.
/// </summary>
public sealed class ForcedCreditComplianceBlockTests
{
    private const string BlockedClassification = "BLOCKED_BY_COMPLIANCE_OR_AML";

    public static TheoryData<string> BlockedOperations() => new()
    {
        "PUSH_TO_UNIVERSAL_SETTLEMENT",
        "RELEASE_FROM_SUSPENSE",
        "TRIGGER_POSTING_AUTHORITY",
        "SYNC_VISIBILITY",
        "AUTO_FIX"
    };

    [Theory]
    [MemberData(nameof(BlockedOperations))]
    public async Task BlockedCreditIsRefusedAndNeverReachesFinancialServices(string operation)
    {
        var id = Guid.NewGuid();

        var forcedCreditRepo = new Mock<IVaultForcedCreditRepository>(MockBehavior.Strict);
        forcedCreditRepo
            .Setup(r => r.GetAsync(id))
            .ReturnsAsync(new VaultForcedCreditEntity
            {
                Id = id,
                Classification = BlockedClassification
            });

        var auditTrail = new Mock<IAuditTrail>(MockBehavior.Strict);
        var encryption = new Mock<IEncryptionService>(MockBehavior.Strict);
        var settlementRepo = new Mock<ISettlementTransactionRepository>(MockBehavior.Strict);
        var universalSettlement = new Mock<IUniversalSettlementService>(MockBehavior.Strict);
        var lickKeyService = new Mock<ILickKeyService>(MockBehavior.Strict);

        var httpClientFactory = new Mock<IHttpClientFactory>(MockBehavior.Strict);
        httpClientFactory
            .Setup(f => f.CreateClient("BankCoreLedger"))
            .Returns(new HttpClient());

        var service = new ForcedCreditService(
            auditTrail.Object,
            encryption.Object,
            NullLogger<ForcedCreditService>.Instance,
            settlementRepo.Object,
            forcedCreditRepo.Object,
            new ConfigurationBuilder().Build(),
            universalSettlement.Object,
            lickKeyService.Object,
            httpClientFactory.Object);

        var result = operation switch
        {
            "PUSH_TO_UNIVERSAL_SETTLEMENT" => await service.PushToUniversalSettlementAsync(id),
            "RELEASE_FROM_SUSPENSE" => await service.ReleaseFromSuspenseAsync(id),
            "TRIGGER_POSTING_AUTHORITY" => await service.TriggerPostingAuthorityAsync(id),
            "SYNC_VISIBILITY" => await service.SyncVisibilityAsync(id),
            _ => await service.FixForcedCreditAsync(id)
        };

        Assert.False(result.Success);
        Assert.Equal(BlockedClassification, result.PreviousClassification);
        Assert.Contains("compliance-blocked", result.Error, StringComparison.OrdinalIgnoreCase);

        // Strict mocks would already have thrown; this states the intent explicitly.
        settlementRepo.VerifyNoOtherCalls();
        universalSettlement.VerifyNoOtherCalls();
        lickKeyService.VerifyNoOtherCalls();
        encryption.VerifyNoOtherCalls();
    }
}
