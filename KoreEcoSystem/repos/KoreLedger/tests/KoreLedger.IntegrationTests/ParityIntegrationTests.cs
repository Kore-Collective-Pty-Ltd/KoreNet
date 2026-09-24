using Xunit;
using KoreLedger.Core;
using KoreLedger.Core.Services;
using Microsoft.Extensions.Logging.Abstractions;

namespace KoreLedger.IntegrationTests;

public class ParityIntegrationTests
{
    [Fact]
    public void LedgerAndParity_EndToEnd()
    {
        var ledger = new LedgerService(NullLogger<LedgerService>.Instance);
        var parity = new ParityEngine(NullLogger<ParityEngine>.Instance);

        ledger.PostEntry("CORE-001", "TXN001", "Credit", 100_000m, "ZAR");
        ledger.PostEntry("GL-001", "TXN001", "Credit", 100_000m, "ZAR");

        var coreBalance = ledger.GetAccountBalance("CORE-001");
        var glBalance = ledger.GetAccountBalance("GL-001");
        var result = parity.CheckCoreLedgerParity(coreBalance, glBalance);
        Assert.True(result.InParity);
    }
}
