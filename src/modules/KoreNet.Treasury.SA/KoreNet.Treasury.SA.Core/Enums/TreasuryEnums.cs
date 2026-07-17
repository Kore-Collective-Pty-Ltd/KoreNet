namespace KoreNet.Treasury.SA.Core.Enums;

public enum PrefundingStatus
{
    Pending = 0,
    Funded = 1,
    InsufficientFunds = 2,
    LimitExceeded = 3,
    Cleared = 4
}

public enum PasaRailType
{
    Eft = 0,
    Rtc = 1,
    Samos = 2,
    PayShap = 3,
    SaSwitch = 4
}
