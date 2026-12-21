namespace KoreNet.Channel.SA.Core.Enums;

public enum ChannelType
{
    OnlineBanking = 0,
    MobileBanking = 1,
    ApiBalance = 2,
    AtmBalance = 3,
    BranchInquiry = 4
}

public enum ChannelSyncState
{
    Pending = 0,
    Synced = 1,
    Mismatch = 2,
    RefreshRequested = 3,
    RefreshConfirmed = 4,
    Failed = 5
}
