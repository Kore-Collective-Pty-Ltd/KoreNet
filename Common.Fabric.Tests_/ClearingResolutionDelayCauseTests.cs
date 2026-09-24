using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Messaging;

// IUniversalLickService is declared in both Common.Fabric.Services and
// Common.Fabric.Genesis.Reconcile; the service under test binds the Services one.
using Common.Fabric.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace Common.Fabric.Tests;

/// <summary>
/// The delay-cause classifier derived all four factors from
/// <c>new Random(transactionReference.GetHashCode())</c>. Seeding on the reference
/// made every answer stable per transaction, so it read as a real lookup while
/// querying nothing, and the service emitted HIGH-priority operational
/// instructions naming a counterparty on that basis.
/// </summary>
public class ClearingResolutionDelayCauseTests
{
    private static ClearingResolutionService CreateService() => new(
        NullLogger<ClearingResolutionService>.Instance,
        Mock.Of<IAuditTrail>(),
        Mock.Of<IMessageBus>(),
        Mock.Of<IUniversalLickService>(),
        Mock.Of<ITreasuryOpsContactService>(),
        Mock.Of<IUniversalSettlementService>(),
        Mock.Of<IAPOVisibilityPipelineService>());

    // Chosen so their hash codes differ; under the old code these produced a
    // spread of causes rather than one answer.
    private static readonly string[] References =
    {
        "TXN-0001", "TXN-0002", "TXN-0003", "TXN-0004", "TXN-0005",
        "TXN-0006", "TXN-0007", "TXN-0008", "PAY-ABC-1", "PAY-XYZ-9",
        "UETR-8f14e45f", "REF-JPM-540", "REF-ABL-60B", "MT103-77712",
    };

    [Fact]
    public async Task NoEvidenceSourceMeansNoCauseIsAsserted()
    {
        var classification = await CreateService()
            .ClassifyDelayCauseAsync("TXN-0001");

        Assert.Equal(DelayCause.Undetermined, classification.DelayCause);
    }

    [Fact]
    public async Task EveryReferenceReportsUndetermined()
    {
        // The regression that matters: the old classifier returned a DIFFERENT
        // cause per reference. A spread here means fabrication is back.
        var service = CreateService();
        var causes = new List<DelayCause>();

        foreach (var reference in References)
        {
            causes.Add((await service.ClassifyDelayCauseAsync(reference)).DelayCause);
        }

        Assert.Single(causes.Distinct());
        Assert.Equal(DelayCause.Undetermined, causes.Distinct().Single());
    }

    [Fact]
    public async Task NoCounterpartyIsBlamedWithoutEvidence()
    {
        var service = CreateService();

        foreach (var reference in References)
        {
            var classification = await service.ClassifyDelayCauseAsync(reference);

            Assert.NotEqual(DelayCause.ReceivingBankCreditNotActioned, classification.DelayCause);
            Assert.NotEqual(DelayCause.HeldInSuspenseOrIntradayControl, classification.DelayCause);
            Assert.DoesNotContain("Receiving bank has not actioned", classification.Description);
            Assert.DoesNotContain("held in suspense", classification.Description);
        }
    }

    [Fact]
    public async Task AnUndeterminedCauseIsNotEscalatedAsHighPriority()
    {
        var classification = await CreateService()
            .ClassifyDelayCauseAsync("TXN-0002");

        Assert.Equal("UNKNOWN", classification.Priority);
        Assert.NotEqual("HIGH", classification.Priority);
    }

    [Fact]
    public async Task TheDescriptionSaysItCannotBeDetermined()
    {
        var classification = await CreateService()
            .ClassifyDelayCauseAsync("TXN-0003");

        Assert.Contains("cannot be determined", classification.Description);
        Assert.Contains("Obtain ledger", classification.RecommendedAction);
    }

    [Fact]
    public async Task ClassificationStillCarriesItsAuditIdentifiers()
    {
        var classification = await CreateService()
            .ClassifyDelayCauseAsync("TXN-0004");

        Assert.Equal("TXN-0004", classification.TransactionReference);
        Assert.False(string.IsNullOrWhiteSpace(classification.TraceId));
        Assert.NotEqual(default, classification.ClassifiedAt);
    }

    [Fact]
    public void UndeterminedDoesNotCollideWithAnExistingCause()
    {
        // Existing values are persisted by name via ToString(), but a colliding
        // numeric value would still silently alias an older record.
        var values = System.Enum.GetValues<DelayCause>().Cast<int>().ToArray();

        Assert.Equal(values.Length, values.Distinct().Count());
        Assert.Equal(99, (int)DelayCause.Undetermined);
    }
}
