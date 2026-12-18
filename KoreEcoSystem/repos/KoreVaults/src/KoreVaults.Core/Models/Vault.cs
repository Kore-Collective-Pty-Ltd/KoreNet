namespace KoreVaults.Core.Models;

public sealed record Vault
{
    public required string VaultId { get; init; }
    public required string InstitutionId { get; init; }
    public required string Currency { get; init; }
    public required string VaultType { get; init; }
    public decimal Balance { get; init; }
    public decimal ReservedBalance { get; init; }
    public decimal AvailableBalance => Balance - ReservedBalance;
    public string? PairedVaultId { get; init; }
    public string? ParentVaultId { get; init; }
    public required string Status { get; init; }
    public DateTimeOffset LastUpdated { get; init; } = DateTimeOffset.UtcNow;
}

public sealed record VaultHierarchy
{
    public required string RootVaultId { get; init; }
    public required IReadOnlyList<Vault> Children { get; init; }
    public decimal TotalBalance => Children.Sum(v => v.Balance);
    public decimal TotalAvailable => Children.Sum(v => v.AvailableBalance);
}

public sealed record LiquidityPool
{
    public required string PoolId { get; init; }
    public required string Currency { get; init; }
    public required IReadOnlyList<string> MemberVaultIds { get; init; }
    public decimal TotalLiquidity { get; init; }
    public decimal AllocatedLiquidity { get; init; }
    public decimal AvailableLiquidity => TotalLiquidity - AllocatedLiquidity;
    public required string Status { get; init; }
}
