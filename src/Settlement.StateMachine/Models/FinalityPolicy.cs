namespace KoreNet.Settlement.StateMachine.Models;

public sealed record FinalityPolicy
{
    public required string Net           { get; init; }
    public required string Rail          { get; init; }
    public int MinConfirmations          { get; init; } = 1;
    public TimeSpan ReorgSafetyWindow    { get; init; } = TimeSpan.FromMinutes(10);
    public TimeSpan ChallengeWindow      { get; init; } = TimeSpan.Zero;
    public TimeSpan FinalityTimeout      { get; init; } = TimeSpan.FromHours(2);
    public bool     IsBanking            { get; init; }
    public TimeSpan BankingCutoff        { get; init; } = TimeSpan.FromHours(16);
}

public static class DefaultFinalityPolicies
{
    public static readonly IReadOnlyList<FinalityPolicy> All =
    [
        new FinalityPolicy { Net = "EVM",     Rail = "EVM",    MinConfirmations = 12, ReorgSafetyWindow = TimeSpan.FromMinutes(3), FinalityTimeout = TimeSpan.FromMinutes(30) },
        new FinalityPolicy { Net = "L2",      Rail = "L2",     MinConfirmations = 1,  ChallengeWindow   = TimeSpan.FromDays(7),    FinalityTimeout = TimeSpan.FromDays(8) },
        new FinalityPolicy { Net = "NOSTRO",  Rail = "SWIFT",  IsBanking = true,  BankingCutoff = TimeSpan.FromHours(15), FinalityTimeout = TimeSpan.FromHours(48) },
        new FinalityPolicy { Net = "ACH",     Rail = "ACH",    IsBanking = true,  BankingCutoff = TimeSpan.FromHours(16), FinalityTimeout = TimeSpan.FromHours(2)  },
        new FinalityPolicy { Net = "RTGS",    Rail = "RTGS",   IsBanking = true,  BankingCutoff = TimeSpan.FromHours(14), FinalityTimeout = TimeSpan.FromHours(1)  },
    ];
}
