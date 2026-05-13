using ACB.Module.Models;
using Microsoft.Extensions.Logging;
using System.Collections.Concurrent;

namespace ACB.Module.Services;

public sealed class ClearingService : IClearingService
{
    private readonly ILogger<ClearingService> _logger;
    private readonly ConcurrentDictionary<string, ClearingResult> _store = new();

    public ClearingService(ILogger<ClearingService> logger) => _logger = logger;

    public Task<ClearingResult> ProcessClearingAsync(ClearingInstruction instruction, CancellationToken ct)
    {
        var correlationId = Guid.NewGuid().ToString("N");
        _logger.LogInformation("{\"event\":\"acb.clearing.processing\",\"correlationId\":\"{CorrelationId}\",\"instructionId\":\"{InstructionId}\",\"corridor\":\"{Corridor}\",\"amount\":{Amount},\"currency\":\"{Currency}\",\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
            correlationId, instruction.InstructionId, instruction.Corridor, instruction.Amount, instruction.Currency, DateTimeOffset.UtcNow);

        // Validate: no unbacked clearing
        if (instruction.Amount <= 0)
            throw new InvalidOperationException("ACB-CLEARING-001: Amount must be positive. No unbacked clearing permitted.");

        var result = new ClearingResult
        {
            InstructionId = instruction.InstructionId,
            ClearingRef = $"ACB-CLR-{DateTimeOffset.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N8}".ToUpperInvariant(),
            Status = "CLEARED",
            SettlementProofHash = Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(
                System.Text.Encoding.UTF8.GetBytes($"{instruction.InstructionId}:{instruction.Amount}:{instruction.Currency}:{DateTimeOffset.UtcNow:O}"))),
            ProcessedAt = DateTimeOffset.UtcNow,
            CorrelationId = correlationId
        };

        _store[instruction.InstructionId] = result;

        _logger.LogInformation("{\"event\":\"acb.clearing.cleared\",\"correlationId\":\"{CorrelationId}\",\"clearingRef\":\"{ClearingRef}\",\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
            correlationId, result.ClearingRef, DateTimeOffset.UtcNow);

        return Task.FromResult(result);
    }

    public Task<ClearingResult?> GetClearingResultAsync(string instructionId, CancellationToken ct) =>
        Task.FromResult(_store.TryGetValue(instructionId, out var r) ? r : null);

    public Task<IReadOnlyList<ClearingResult>> GetCorridorClearingHistoryAsync(string corridor, DateTimeOffset from, DateTimeOffset to, CancellationToken ct) =>
        Task.FromResult<IReadOnlyList<ClearingResult>>(
            _store.Values.Where(r => r.ProcessedAt >= from && r.ProcessedAt <= to).ToList());
}

public sealed class InterbankSettlementService : IInterbankSettlementService
{
    private readonly ILogger<InterbankSettlementService> _logger;
    private readonly IClearingService _clearing;
    private readonly ConcurrentQueue<ClearingResult> _pending = new();

    public InterbankSettlementService(ILogger<InterbankSettlementService> logger, IClearingService clearing)
    {
        _logger = logger;
        _clearing = clearing;
    }

    public async Task<ClearingResult> SettleAsync(InterbankSettlementRequest request, CancellationToken ct)
    {
        var instruction = new ClearingInstruction
        {
            InstructionId = request.SettlementId,
            OriginBic = request.DebtorBic,
            DestinationBic = request.CreditorBic,
            Corridor = $"{request.DebtorBic[4..6]}-{request.CreditorBic[4..6]}",
            Amount = request.Amount,
            Currency = request.Currency,
            Uetr = request.Uetr,
            ValueDate = DateTimeOffset.UtcNow
        };
        return await _clearing.ProcessClearingAsync(instruction, ct);
    }

    public Task<IReadOnlyList<ClearingResult>> GetPendingSettlementsAsync(CancellationToken ct) =>
        Task.FromResult<IReadOnlyList<ClearingResult>>(_pending.ToList());
}

public sealed class CorridorLiquidityService : ICorridorLiquidityService
{
    private readonly ILogger<CorridorLiquidityService> _logger;
    private readonly ConcurrentDictionary<string, CorridorLiquidityPosition> _positions = new();

    public CorridorLiquidityService(ILogger<CorridorLiquidityService> logger) => _logger = logger;

    public Task<CorridorLiquidityPosition> GetLiquidityAsync(string corridorId, CancellationToken ct) =>
        Task.FromResult(_positions.GetOrAdd(corridorId, id => new CorridorLiquidityPosition
        {
            CorridorId = id,
            AvailableLiquidity = 0,
            Currency = "USD",
            LiquidityStatus = "UNINITIALIZED",
            AsAt = DateTimeOffset.UtcNow
        }));

    public Task<IReadOnlyList<CorridorLiquidityPosition>> GetAllCorridorsAsync(CancellationToken ct) =>
        Task.FromResult<IReadOnlyList<CorridorLiquidityPosition>>(_positions.Values.ToList());

    public Task AdjustLiquidityAsync(string corridorId, decimal delta, string currency, CancellationToken ct)
    {
        _positions.AddOrUpdate(corridorId,
            _ => new CorridorLiquidityPosition { CorridorId = corridorId, AvailableLiquidity = delta, Currency = currency, LiquidityStatus = delta > 0 ? "LIQUID" : "ILLIQUID", AsAt = DateTimeOffset.UtcNow },
            (_, existing) => existing with { AvailableLiquidity = existing.AvailableLiquidity + delta, LiquidityStatus = (existing.AvailableLiquidity + delta) > 0 ? "LIQUID" : "ILLIQUID", AsAt = DateTimeOffset.UtcNow });

        _logger.LogInformation("{\"event\":\"acb.liquidity.adjusted\",\"corridorId\":\"{CorridorId}\",\"delta\":{Delta},\"currency\":\"{Currency}\",\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
            corridorId, delta, currency, DateTimeOffset.UtcNow);
        return Task.CompletedTask;
    }
}

public sealed class SovereignSettlementCoordinatorService : ISovereignSettlementCoordinatorService
{
    private readonly ILogger<SovereignSettlementCoordinatorService> _logger;
    private readonly IClearingService _clearing;

    public SovereignSettlementCoordinatorService(ILogger<SovereignSettlementCoordinatorService> logger, IClearingService clearing)
    {
        _logger = logger;
        _clearing = clearing;
    }

    public async Task<ClearingResult> CoordinateSovereignSettlementAsync(SovereignCoordinationRequest request, CancellationToken ct)
    {
        var correlationId = Guid.NewGuid().ToString("N");
        _logger.LogInformation("{\"event\":\"acb.sovereign.coordination\",\"correlationId\":\"{CorrelationId}\",\"nation\":\"{Nation}\",\"centralBank\":\"{CentralBank}\",\"type\":\"{Type}\",\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
            correlationId, request.NationCode, request.CentralBankBic, request.SettlementType, DateTimeOffset.UtcNow);

        var instruction = new ClearingInstruction
        {
            InstructionId = $"SOV-{request.NationCode}-{Guid.NewGuid():N8}",
            OriginBic = request.CentralBankBic,
            DestinationBic = "KRNTZAJJ",
            Corridor = $"{request.NationCode}-KORE",
            Amount = request.Amount,
            Currency = request.Currency,
            RegulatoryRef = request.TreatyReference,
            ValueDate = DateTimeOffset.UtcNow
        };
        return await _clearing.ProcessClearingAsync(instruction, ct);
    }
}
