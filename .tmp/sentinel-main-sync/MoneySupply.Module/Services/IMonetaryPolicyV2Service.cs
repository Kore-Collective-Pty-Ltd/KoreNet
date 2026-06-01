using System.Security.Cryptography;
using System.Text;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.KoreChain;

namespace MoneySupply.Module.Services;

// ─── Types ────────────────────────────────────────────────────────────────────

public record GenesisReserveSeedRequest(
    decimal M0Amount,
    string  Currency,
    string  AuthorizationId,
    string  LickSignature,
    long    LickTimestamp);

public record GenesisReserveSeedResult(
    bool    Success,
    string? GenesisId,
    decimal M0Amount,
    string? TxHash,
    string? ErrorMessage);

public record MintM1Request(
    decimal Amount,
    string  Currency,
    string  RecipientVault,
    string  AuthorizationId,
    string  Reason,
    string  LickSignature,
    long    LickTimestamp);

public record MintM1Result(
    bool    Success,
    string? MintId,
    decimal AmountMinted,
    decimal M0ReservesAtMint,
    decimal M1CirculatingAfter,
    decimal HeadroomRemaining,
    string? TxHash,
    string? ErrorMessage);

public record BurnCycleRequest(
    decimal Amount,
    string  Currency,
    string  SourceVault,
    string  Reason,
    string  AuthorizationId,
    string  LickSignature,
    long    LickTimestamp);

public record BurnCycleResult(
    bool    Success,
    string? CycleId,
    decimal AmountBurned,
    decimal M0CreditApplied,
    decimal M0ReservesAfter,
    decimal M1CirculatingAfter,
    uint    TotalBurnCycles,
    string? TxHash,
    string? ErrorMessage);

public record MonetaryPolicyState(
    bool    GenesisSeedComplete,
    decimal GenesisM0Amount,
    DateTime GenesisTimestamp,
    decimal M0SovereignReserves,
    decimal M1Circulating,
    decimal M1TotalMinted,
    decimal M1TotalBurned,
    decimal ReserveRatioBps,
    decimal M1MintableHeadroom,
    decimal ReserveCoverage,
    uint    TotalBurnCycles,
    uint    TotalMintOperations,
    string  Currency,
    DateTime AsOf);

public record BurnCycleRecord(
    uint    CycleId,
    string  Initiator,
    string  BurnedFrom,
    decimal AmountBurned,
    decimal M0CreditApplied,
    decimal M0ReservesAfter,
    decimal M1CirculatingAfter,
    DateTime Timestamp,
    string  Reason);

public record SetReserveRatioRequest(
    decimal NewRatioBps,
    string  Reason,
    string  AuthorizationId,
    string  LickSignature,
    long    LickTimestamp);

// ─── Interface ────────────────────────────────────────────────────────────────

/// <summary>
/// Monetary Policy V2 — burn cycle integration into genesis M0 and M1 minting.
///
/// Doctrine:
///   M0: Sovereign base-money seeded from genesis block allocation.
///       Never tokenised directly; represents the reserve floor.
///   M1: KoreStableV2 (KUSDv2) — demand-payable transactional layer.
///       Minting bounded by: M1_circulating ≤ M0_reserves × reserveRatio.
///
/// Burn cycle invariant:
///   burnCycle(amount) retires M1 and credits M0 by the same amount,
///   contracting the monetary base symmetrically.
/// </summary>
public interface IMonetaryPolicyV2Service
{
    /// <summary>Seed the sovereign M0 reserve from genesis — once only.</summary>
    Task<GenesisReserveSeedResult> SeedGenesisReserveAsync(
        GenesisReserveSeedRequest request, CancellationToken ct = default);

    /// <summary>Mint KUSDv2 (M1) to a vault, bounded by the reserve ratio.</summary>
    Task<MintM1Result> MintM1Async(
        MintM1Request request, CancellationToken ct = default);

    /// <summary>Execute a burn cycle: retire M1 and credit M0.</summary>
    Task<BurnCycleResult> ExecuteBurnCycleAsync(
        BurnCycleRequest request, CancellationToken ct = default);

    /// <summary>Return the live monetary policy state for a given currency.</summary>
    Task<MonetaryPolicyState> GetPolicyStateAsync(
        string currency, CancellationToken ct = default);

    /// <summary>Return the most recent burn cycle records (descending).</summary>
    Task<IReadOnlyList<BurnCycleRecord>> GetBurnCycleHistoryAsync(
        string currency, int limit = 20, CancellationToken ct = default);

    /// <summary>Update the reserve ratio (policy governance).</summary>
    Task<bool> SetReserveRatioAsync(
        SetReserveRatioRequest request, CancellationToken ct = default);
}
