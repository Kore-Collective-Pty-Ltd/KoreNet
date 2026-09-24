namespace KoreNet.GLControl.SA.Core.Enums;

public enum SuspenseState
{
    Active = 0,
    PendingRelease = 1,
    Released = 2,
    Escalated = 3,
    WriteOff = 4
}

public enum BalanceRunOutcome
{
    Balanced = 0,
    Exception = 1,
    InProgress = 2
}
