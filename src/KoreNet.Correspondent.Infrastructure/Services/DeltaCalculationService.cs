namespace KoreNet.Correspondent.Infrastructure.Services;

using KoreNet.Correspondent.Domain.Models;

public static class DeltaCalculationService
{
    public static DeltaLedger Calculate(string gliId, decimal internalBalanceEstimate, decimal closingBalance, decimal breachThreshold)
    {
        var delta = Math.Abs(internalBalanceEstimate - closingBalance);
        return new DeltaLedger
        {
            GliId = gliId,
            InternalBalanceEstimate = internalBalanceEstimate,
            ClosingBalance = closingBalance,
            Delta = delta,
            BreachThreshold = breachThreshold,
            Breached = delta > breachThreshold
        };
    }
}
