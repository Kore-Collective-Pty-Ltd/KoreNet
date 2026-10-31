using BlockchainMonitor.Module.Services;

namespace Fabric.Data.Data.Models;

/// <summary>Persistent chain configuration (migrated from BlockchainMonitor.Module's private "blockchainmonitor" schema into the shared Fabric store).</summary>
public class ChainConfigEntity
{
    public string ChainId { get; set; } = default!;
    public string Name { get; set; } = default!;
    public ChainType Type { get; set; }
    public string RpcUrl { get; set; } = default!;
    public bool Enabled { get; set; }
    public int ConfirmationBlocks { get; set; }
}

/// <summary>Persistent watched-address record.</summary>
public class WatchedAddressEntity
{
    /// <summary>Composite key: "{chainId}:{address-lower}".</summary>
    public string Key { get; set; } = default!;
    public string ChainId { get; set; } = default!;
    public string Address { get; set; } = default!;
    public bool NotifyOnReceive { get; set; }
    public bool NotifyOnSend { get; set; }
    public decimal? MinAmount { get; set; }
    public List<string> TokenAddresses { get; set; } = new();
    public DateTime WatchedSince { get; set; }
}

/// <summary>Persistent alert record.</summary>
public class AlertEntity
{
    public string AlertId { get; set; } = default!;
    public string ChainId { get; set; } = default!;
    public AlertType Type { get; set; }
    public string Message { get; set; } = default!;
    public AlertSeverity Severity { get; set; }
    public DateTime CreatedAt { get; set; }
    public bool IsAcknowledged { get; set; }
}

/// <summary>Persistent alert-rule record.</summary>
public class AlertRuleEntity
{
    public string RuleId { get; set; } = default!;
    public string ChainId { get; set; } = default!;
    public AlertType Type { get; set; }
    public string Condition { get; set; } = default!;
    public decimal? Threshold { get; set; }
    public AlertSeverity Severity { get; set; }
    public bool IsEnabled { get; set; }
}
