using KoreNet.EdgeNode.Configuration;
using KoreNet.EdgeNode.Models;
using Microsoft.Extensions.Options;

namespace KoreNet.EdgeNode.Services;

public interface IDataSovereigntyGuard
{
    Task<bool> ValidateDataFlowAsync(string sourceBank, string destinationBank, Dictionary<string, string> metadata);
    Task<DataSovereigntyAuditEntry> AuditDataAccessAsync(string action, string dataClassification, string operatorId);
    IReadOnlyList<DataSovereigntyAuditEntry> GetRecentAuditEntries(int count = 100);
}

public sealed class DataSovereigntyGuard : IDataSovereigntyGuard
{
    private readonly DataSovereigntyConfig _config;
    private readonly BankConfiguration _bank;
    private readonly ILogger<DataSovereigntyGuard> _logger;
    private readonly List<DataSovereigntyAuditEntry> _auditLog = new();
    private readonly object _auditLock = new();

    // SA banks are all within the ZA data residency zone
    private static readonly HashSet<string> SouthAfricanBankCodes = new(StringComparer.OrdinalIgnoreCase)
    {
        "ABSA", "FNB", "NED", "CAP", "STD", "INV", "BIDVEST",
        "ABSAZAJJ", "FIRNZAJJ", "NEDSZAJJ", "CABLZAJJ", "SBZAZAJJ",
        "IVESZAJJ", "BIDBZAJJ"
    };

    public DataSovereigntyGuard(
        IOptions<EdgeNodeConfiguration> edgeConfig,
        IOptions<BankConfiguration> bank,
        ILogger<DataSovereigntyGuard> logger)
    {
        _config = edgeConfig.Value.DataSovereignty;
        _bank = bank.Value;
        _logger = logger;
    }

    public Task<bool> ValidateDataFlowAsync(
        string sourceBank, string destinationBank, Dictionary<string, string> metadata)
    {
        // If cross-border is blocked, ensure data stays within ZA
        if (_config.CrossBorderBlocked)
        {
            var sourceIsZa = IsSouthAfricanBank(sourceBank);
            var destIsZa = IsSouthAfricanBank(destinationBank);

            if (sourceIsZa && !destIsZa)
            {
                // Check if explicit cross-border approval exists
                if (!metadata.ContainsKey("cross_border_approval"))
                {
                    _logger.LogWarning(
                        "Cross-border data flow blocked: {Source} -> {Destination}. " +
                        "No cross_border_approval in metadata.",
                        sourceBank, destinationBank);

                    RecordAuditEntry(new DataSovereigntyAuditEntry
                    {
                        EntryId = Guid.NewGuid().ToString("N"),
                        Action = "CROSS_BORDER_TRANSFER",
                        DataClassification = _config.DataClassification,
                        SourceRegion = "ZA",
                        DestinationRegion = "FOREIGN",
                        Allowed = false,
                        BlockReason = "Cross-border blocked without explicit approval (POPIA/SARB)",
                        Timestamp = DateTimeOffset.UtcNow,
                        OperatorId = "system"
                    });

                    return Task.FromResult(false);
                }
            }
        }

        RecordAuditEntry(new DataSovereigntyAuditEntry
        {
            EntryId = Guid.NewGuid().ToString("N"),
            Action = "DATA_FLOW_VALIDATION",
            DataClassification = _config.DataClassification,
            SourceRegion = "ZA",
            DestinationRegion = IsSouthAfricanBank(destinationBank) ? "ZA" : "FOREIGN",
            Allowed = true,
            Timestamp = DateTimeOffset.UtcNow,
            OperatorId = "system"
        });

        return Task.FromResult(true);
    }

    public Task<DataSovereigntyAuditEntry> AuditDataAccessAsync(
        string action, string dataClassification, string operatorId)
    {
        var entry = new DataSovereigntyAuditEntry
        {
            EntryId = Guid.NewGuid().ToString("N"),
            Action = action,
            DataClassification = dataClassification,
            SourceRegion = _config.DataResidency,
            Allowed = true,
            Timestamp = DateTimeOffset.UtcNow,
            OperatorId = operatorId
        };

        RecordAuditEntry(entry);
        return Task.FromResult(entry);
    }

    public IReadOnlyList<DataSovereigntyAuditEntry> GetRecentAuditEntries(int count = 100)
    {
        lock (_auditLock)
        {
            return _auditLog.TakeLast(count).ToList();
        }
    }

    private void RecordAuditEntry(DataSovereigntyAuditEntry entry)
    {
        lock (_auditLock)
        {
            _auditLog.Add(entry);
            // Keep the process-local diagnostic view bounded. It is not durable evidence.
            if (_auditLog.Count > 10_000)
                _auditLog.RemoveRange(0, _auditLog.Count - 5_000);
        }
    }

    private static bool IsSouthAfricanBank(string bankIdentifier)
    {
        return SouthAfricanBankCodes.Contains(bankIdentifier);
    }
}
