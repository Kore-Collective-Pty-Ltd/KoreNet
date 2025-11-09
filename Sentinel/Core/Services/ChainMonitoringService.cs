using System.Text.Json;
using Microsoft.Extensions.Logging;
using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

public interface IChainMonitoringService
{
    Task<List<ChainTransaction>> GetTransactionsAsync(string chainId, int limit = 100);
    Task<List<ActionItem>> GetActionItemsAsync();
    Task<ActionItem> CreateActionItemAsync(string title, string description, string priority);
    Task<bool> UpdateActionItemStatusAsync(Guid actionItemId, string status);
    Task<ChainMetrics> GetChainMetricsAsync(string chainId);
    Task StartMonitoringAsync(string chainId);
    Task StopMonitoringAsync(string chainId);
}

public class ChainMonitoringService : IChainMonitoringService
{
    private readonly ILogger<ChainMonitoringService> _logger;
    private readonly Dictionary<string, bool> _monitoringStatus = new();

    public ChainMonitoringService(ILogger<ChainMonitoringService> logger)
    {
        _logger = logger;
    }

    public async Task<List<ChainTransaction>> GetTransactionsAsync(string chainId, int limit = 100)
    {
        try
        {
            var ackEnvVar = Environment.GetEnvironmentVariable("KORENET_DEMO_ACK");
            if (string.IsNullOrEmpty(ackEnvVar) || !ackEnvVar.Equals("yes", StringComparison.OrdinalIgnoreCase))
            {
                _logger.LogDebug("Real blockchain data source not configured for chain {ChainId}, returning empty list", chainId);
                return new List<ChainTransaction>();
            }

            _logger.LogWarning("⚠️ SIMULATION MODE - Generating simulated transaction data for chain {ChainId}", chainId);
            await Task.Delay(1000);
            
            var transactions = new List<ChainTransaction>();
            for (int i = 0; i < Math.Min(limit, 50); i++)
            {
                transactions.Add(new ChainTransaction
                {
                    Id = Guid.NewGuid(),
                    ChainId = chainId,
                    Hash = $"SIM-0x{Guid.NewGuid():N}",
                    BlockNumber = 1000000 + i,
                    Timestamp = DateTime.UtcNow.AddMinutes(-i * 5),
                    FromAddress = $"SIM-0x{Guid.NewGuid():N}",
                    ToAddress = $"SIM-0x{Guid.NewGuid():N}",
                    Value = (decimal)(Random.Shared.NextDouble() * 1000),
                    Status = Random.Shared.Next(0, 10) > 1 ? "Success" : "Failed",
                    GasUsed = Random.Shared.Next(21000, 500000)
                });
            }

            _logger.LogInformation("⚠️ SIMULATED - Retrieved {Count} simulated transactions for chain {ChainId}", transactions.Count, chainId);
            return transactions;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving transactions for chain {ChainId}", chainId);
            return new List<ChainTransaction>();
        }
    }

    public async Task<List<ActionItem>> GetActionItemsAsync()
    {
        try
        {
            var ackEnvVar = Environment.GetEnvironmentVariable("KORENET_DEMO_ACK");
            if (string.IsNullOrEmpty(ackEnvVar) || !ackEnvVar.Equals("yes", StringComparison.OrdinalIgnoreCase))
            {
                _logger.LogDebug("Real action item data source not configured, returning empty list");
                return new List<ActionItem>();
            }

            _logger.LogWarning("⚠️ SIMULATION MODE - Generating simulated action items");
            await Task.Delay(500);
            
            var actionItems = new List<ActionItem>
            {
                new ActionItem
                {
                    Id = Guid.NewGuid(),
                    Title = "⚠️ SIMULATED - High Gas Fee Alert",
                    Description = "Gas fees on Ethereum have exceeded threshold of 100 gwei",
                    Priority = "High",
                    Status = "Open",
                    CreatedAt = DateTime.UtcNow.AddMinutes(-30),
                    ChainId = "ethereum"
                },
                new ActionItem
                {
                    Id = Guid.NewGuid(),
                    Title = "⚠️ SIMULATED - Transaction Volume Spike",
                    Description = "Unusual transaction volume detected on Polygon network",
                    Priority = "Medium",
                    Status = "In Progress",
                    CreatedAt = DateTime.UtcNow.AddHours(-2),
                    ChainId = "polygon"
                },
                new ActionItem
                {
                    Id = Guid.NewGuid(),
                    Title = "⚠️ SIMULATED - Failed Transaction Pattern",
                    Description = "Multiple failed transactions detected from vault address",
                    Priority = "High",
                    Status = "Open",
                    CreatedAt = DateTime.UtcNow.AddMinutes(-15),
                    ChainId = "binance"
                }
            };

            _logger.LogInformation("⚠️ SIMULATED - Retrieved {Count} simulated action items", actionItems.Count);
            return actionItems;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving action items");
            return new List<ActionItem>();
        }
    }

    public async Task<ActionItem> CreateActionItemAsync(string title, string description, string priority)
    {
        try
        {
            await Task.Delay(200);
            
            var actionItem = new ActionItem
            {
                Id = Guid.NewGuid(),
                Title = title,
                Description = description,
                Priority = priority,
                Status = "Open",
                CreatedAt = DateTime.UtcNow,
                ChainId = "system"
            };

            _logger.LogInformation("Created action item: {Title} with priority {Priority}", title, priority);
            return actionItem;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating action item");
            throw;
        }
    }

    public async Task<bool> UpdateActionItemStatusAsync(Guid actionItemId, string status)
    {
        try
        {
            await Task.Delay(200);
            
            _logger.LogInformation("Updated action item {ActionItemId} status to {Status}", actionItemId, status);
            return true;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error updating action item {ActionItemId}", actionItemId);
            return false;
        }
    }

    public async Task<ChainMetrics> GetChainMetricsAsync(string chainId)
    {
        try
        {
            var ackEnvVar = Environment.GetEnvironmentVariable("KORENET_DEMO_ACK");
            if (string.IsNullOrEmpty(ackEnvVar) || !ackEnvVar.Equals("yes", StringComparison.OrdinalIgnoreCase))
            {
                _logger.LogDebug("Real blockchain metrics source not configured for chain {ChainId}, returning empty metrics", chainId);
                return new ChainMetrics
                {
                    ChainId = chainId,
                    BlockHeight = 0,
                    TransactionCount = 0,
                    AverageGasPrice = 0,
                    NetworkHashRate = "0 TH/s",
                    ActiveValidators = 0,
                    LastUpdated = DateTime.UtcNow
                };
            }

            _logger.LogWarning("⚠️ SIMULATION MODE - Generating simulated metrics for chain {ChainId}", chainId);
            await Task.Delay(800);
            
            var metrics = new ChainMetrics
            {
                ChainId = chainId,
                BlockHeight = Random.Shared.Next(1000000, 2000000),
                TransactionCount = Random.Shared.Next(10000, 50000),
                AverageGasPrice = (decimal)(Random.Shared.NextDouble() * 100),
                NetworkHashRate = $"{Random.Shared.Next(100, 500)} TH/s",
                ActiveValidators = Random.Shared.Next(100, 1000),
                LastUpdated = DateTime.UtcNow
            };

            _logger.LogInformation("⚠️ SIMULATED - Retrieved simulated metrics for chain {ChainId}", chainId);
            return metrics;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving metrics for chain {ChainId}", chainId);
            throw;
        }
    }

    public async Task StartMonitoringAsync(string chainId)
    {
        try
        {
            await Task.Delay(500);
            
            _monitoringStatus[chainId] = true;
            _logger.LogInformation("Started monitoring for chain {ChainId}", chainId);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error starting monitoring for chain {ChainId}", chainId);
            throw;
        }
    }

    public async Task StopMonitoringAsync(string chainId)
    {
        try
        {
            await Task.Delay(300);
            
            _monitoringStatus[chainId] = false;
            _logger.LogInformation("Stopped monitoring for chain {ChainId}", chainId);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error stopping monitoring for chain {ChainId}", chainId);
            throw;
        }
    }
}

public class ChainTransaction
{
    public Guid Id { get; set; }
    public string ChainId { get; set; } = "";
    public string Hash { get; set; } = "";
    public long BlockNumber { get; set; }
    public DateTime Timestamp { get; set; }
    public string FromAddress { get; set; } = "";
    public string ToAddress { get; set; } = "";
    public decimal Value { get; set; }
    public string Status { get; set; } = "";
    public long GasUsed { get; set; }
}

public class ActionItem
{
    public Guid Id { get; set; }
    public string Title { get; set; } = "";
    public string Description { get; set; } = "";
    public string Priority { get; set; } = "";
    public string Status { get; set; } = "";
    public DateTime CreatedAt { get; set; }
    public string ChainId { get; set; } = "";
    public string? AssignedTo { get; set; }
    public DateTime? DueDate { get; set; }
}

public class ChainMetrics
{
    public string ChainId { get; set; } = "";
    public long BlockHeight { get; set; }
    public long TransactionCount { get; set; }
    public decimal AverageGasPrice { get; set; }
    public string NetworkHashRate { get; set; } = "";
    public int ActiveValidators { get; set; }
    public DateTime LastUpdated { get; set; }
}
