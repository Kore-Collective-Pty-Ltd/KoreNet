using System;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Sentinel.ForceClear.Domain.Models;
using Sentinel.ForceClear.Infrastructure.CosmosDb;

namespace Sentinel.ForceClear.Application.Services;

/// <summary>
/// Background service that builds hourly merkle roots for evidence records
/// </summary>
public class MerkleRootBuilderService : BackgroundService
{
    private readonly ILogger<MerkleRootBuilderService> _logger;
    private readonly IEvidenceRepository _evidenceRepository;
    private readonly IMerkleRootRepository _merkleRootRepository;
    private readonly TimeSpan _interval = TimeSpan.FromHours(1);

    public MerkleRootBuilderService(
        ILogger<MerkleRootBuilderService> logger,
        IEvidenceRepository evidenceRepository,
        IMerkleRootRepository merkleRootRepository)
    {
        _logger = logger;
        _evidenceRepository = evidenceRepository;
        _merkleRootRepository = merkleRootRepository;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("Merkle root builder service starting");

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await BuildMerkleRootForLastHourAsync();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error building merkle root");
            }

            await Task.Delay(_interval, stoppingToken);
        }

        _logger.LogInformation("Merkle root builder service stopping");
    }

    private async Task BuildMerkleRootForLastHourAsync()
    {
        var now = DateTime.UtcNow;
        var periodEnd = new DateTime(now.Year, now.Month, now.Day, now.Hour, 0, 0, DateTimeKind.Utc);
        var periodStart = periodEnd.AddHours(-1);

        _logger.LogInformation("Building merkle root for period {PeriodStart} to {PeriodEnd}", periodStart, periodEnd);

        // Check if merkle root already exists for this period
        var existing = await _merkleRootRepository.GetByPeriodAsync(periodStart, periodEnd);
        if (existing != null)
        {
            _logger.LogDebug("Merkle root already exists for period {PeriodStart} to {PeriodEnd}", periodStart, periodEnd);
            return;
        }

        // Get all evidence records for the period
        var evidenceRecords = await _evidenceRepository.GetByPeriodAsync(periodStart, periodEnd);
        var hashes = evidenceRecords.Select(e => e.Hash).ToList();

        if (hashes.Count == 0)
        {
            _logger.LogDebug("No evidence records for period {PeriodStart} to {PeriodEnd}", periodStart, periodEnd);
            return;
        }

        // Build merkle root
        var merkleRoot = MerkleTreeBuilder.BuildMerkleRoot(hashes);

        // Create merkle root record
        var record = new MerkleRootRecord
        {
            PeriodStart = periodStart,
            PeriodEnd = periodEnd,
            MerkleRoot = merkleRoot,
            EvidenceCount = hashes.Count,
            LeafHashes = hashes
        };

        await _merkleRootRepository.CreateAsync(record);

        _logger.LogInformation("Merkle root created: {MerkleRoot}, EvidenceCount={Count}", merkleRoot, hashes.Count);
    }
}
