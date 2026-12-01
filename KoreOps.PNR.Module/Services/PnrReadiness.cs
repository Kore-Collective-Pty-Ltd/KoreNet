namespace KoreOps.PNR.Module.Services;

public sealed record PnrReadinessResult(bool Ready, string Reason);

/// <summary>
/// Readiness for the PNR control plane: can the go-live latch be read. Armed or
/// not-armed is deliberately not a readiness signal; a disarmed PNR still serves.
/// </summary>
public static class PnrReadiness
{
    public static PnrReadinessResult Check(IPnrGoLiveStateStore? store)
    {
        if (store is null)
        {
            return new PnrReadinessResult(false, "go-live state store unavailable");
        }

        try
        {
            _ = store.IsGoLiveArmed;
            _ = store.IsKillSwitchArmed;
            return new PnrReadinessResult(true, "ready");
        }
        catch (Exception)
        {
            return new PnrReadinessResult(false, "go-live state store unreadable");
        }
    }
}
