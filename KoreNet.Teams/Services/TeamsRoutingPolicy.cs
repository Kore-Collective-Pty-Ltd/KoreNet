using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.Common.Constants;
using KoreNet.Config.Options;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Shared.Teams.Interfaces;

namespace KoreNet.Teams.Services;

/// <summary>
/// Implementation of Teams channel routing policy.
/// Routes messages to appropriate channels based on event type and bank.
/// </summary>
public sealed class TeamsRoutingPolicy : ITeamsRoutingPolicy
{
    private readonly TeamsOptions _options;
    private readonly ILogger<TeamsRoutingPolicy> _logger;
    private readonly Dictionary<string, ChannelRoutingResult> _bankChannelCache;

    public TeamsRoutingPolicy(
        IOptions<TeamsOptions> options,
        ILogger<TeamsRoutingPolicy> logger)
    {
        _options = options.Value;
        _logger = logger;
        _bankChannelCache = BuildBankChannelCache();
    }

    private Dictionary<string, ChannelRoutingResult> BuildBankChannelCache()
    {
        var cache = new Dictionary<string, ChannelRoutingResult>(StringComparer.OrdinalIgnoreCase);
        var routing = _options.ChannelRouting;
        var teamId = _options.Graph.TeamId;

        foreach (var bank in routing.AllowedBanks)
        {
            var normalizedBank = bank.ToUpperInvariant();
            if (routing.BankChannels.TryGetValue(normalizedBank, out var channelId) && !string.IsNullOrEmpty(channelId))
            {
                cache[normalizedBank] = new ChannelRoutingResult
                {
                    TeamId = teamId,
                    ChannelId = channelId,
                    ChannelName = $"#bank-escalations-{bank.ToLowerInvariant()}",
                    Category = TeamsConstants.ChannelCategories.BankEscalations,
                    IsBankSpecific = true
                };
            }
        }

        return cache;
    }

    /// <inheritdoc />
    public ChannelRoutingResult GetRoutingForEvent(KoreNetEventDto eventDto)
    {
        var eventType = eventDto.EventType;
        var bank = eventDto.Bank;

        _logger.LogDebug("Routing event {EventType} for bank {Bank}", eventType, bank);

        // Bank-specific events go to bank channels
        if (IsBankSpecificEvent(eventType) && !string.IsNullOrEmpty(bank))
        {
            var bankRouting = GetRoutingForBankEscalation(bank);
            if (bankRouting.IsBankSpecific)
            {
                return bankRouting;
            }
        }

        // Compliance events go to compliance channel
        if (IsComplianceEvent(eventType))
        {
            return GetComplianceChannelRouting();
        }

        // Treasury/KRPT events go to treasury channel
        if (IsTreasuryEvent(eventType))
        {
            return GetTreasuryChannelRouting();
        }

        // Default to ops channel
        return GetOpsChannelRouting();
    }

    /// <inheritdoc />
    public ChannelRoutingResult GetRoutingForBankEscalation(string bank)
    {
        var normalizedBank = bank.ToUpperInvariant();

        if (_options.ChannelRouting.UseBankSpecificChannels &&
            _bankChannelCache.TryGetValue(normalizedBank, out var routing))
        {
            _logger.LogDebug("Routing to bank-specific channel for {Bank}", bank);
            return routing;
        }

        if (_options.ChannelRouting.FallbackToDefault)
        {
            _logger.LogDebug("Falling back to default bank escalations channel for {Bank}", bank);
            return new ChannelRoutingResult
            {
                TeamId = _options.Graph.TeamId,
                ChannelId = _options.ChannelRouting.BankEscalationsChannelId,
                ChannelName = TeamsConstants.DefaultChannels.BankEscalations,
                Category = TeamsConstants.ChannelCategories.BankEscalations,
                IsBankSpecific = false
            };
        }

        _logger.LogWarning("No channel found for bank {Bank} and fallback is disabled", bank);
        return GetOpsChannelRouting();
    }

    /// <inheritdoc />
    public ChannelRoutingResult GetRoutingForCategory(string category)
    {
        return category.ToUpperInvariant() switch
        {
            "OPS" or "OPERATIONS" => GetOpsChannelRouting(),
            "TREASURY" => GetTreasuryChannelRouting(),
            "COMPLIANCE" => GetComplianceChannelRouting(),
            "BANK" or "ESCALATIONS" => new ChannelRoutingResult
            {
                TeamId = _options.Graph.TeamId,
                ChannelId = _options.ChannelRouting.BankEscalationsChannelId,
                ChannelName = TeamsConstants.DefaultChannels.BankEscalations,
                Category = TeamsConstants.ChannelCategories.BankEscalations,
                IsBankSpecific = false
            },
            _ => GetOpsChannelRouting()
        };
    }

    /// <inheritdoc />
    public ChannelRoutingResult GetOpsChannelRouting()
    {
        return new ChannelRoutingResult
        {
            TeamId = _options.Graph.TeamId,
            ChannelId = _options.ChannelRouting.OpsChannelId,
            ChannelName = TeamsConstants.DefaultChannels.KoreNetOps,
            Category = TeamsConstants.ChannelCategories.Operations,
            IsBankSpecific = false
        };
    }

    /// <inheritdoc />
    public ChannelRoutingResult GetTreasuryChannelRouting()
    {
        return new ChannelRoutingResult
        {
            TeamId = _options.Graph.TeamId,
            ChannelId = _options.ChannelRouting.TreasuryChannelId,
            ChannelName = TeamsConstants.DefaultChannels.KoreNetTreasury,
            Category = TeamsConstants.ChannelCategories.Treasury,
            IsBankSpecific = false
        };
    }

    /// <inheritdoc />
    public ChannelRoutingResult GetComplianceChannelRouting()
    {
        return new ChannelRoutingResult
        {
            TeamId = _options.Graph.TeamId,
            ChannelId = _options.ChannelRouting.ComplianceChannelId,
            ChannelName = TeamsConstants.DefaultChannels.KoreNetCompliance,
            Category = TeamsConstants.ChannelCategories.Compliance,
            IsBankSpecific = false
        };
    }

    /// <inheritdoc />
    public bool IsBankAllowed(string bank)
    {
        if (string.IsNullOrEmpty(bank))
        {
            return false;
        }

        var normalizedBank = bank.ToUpperInvariant();
        return _options.ChannelRouting.AllowedBanks
            .Any(b => b.Equals(normalizedBank, StringComparison.OrdinalIgnoreCase));
    }

    /// <inheritdoc />
    public IReadOnlyDictionary<string, ChannelRoutingResult> GetAllBankChannels()
    {
        return _bankChannelCache;
    }

    private static bool IsBankSpecificEvent(string eventType)
    {
        return eventType switch
        {
            TeamsConstants.EventTypes.PaymentLimboDetected => true,
            TeamsConstants.EventTypes.PaymentStateChanged => true,
            TeamsConstants.EventTypes.EscalationInitiated => true,
            TeamsConstants.EventTypes.EscalationPackGenerated => true,
            TeamsConstants.EventTypes.BankAckReceived => true,
            TeamsConstants.EventTypes.FundsVisible => true,
            TeamsConstants.EventTypes.FundsSpendable => true,
            _ => false
        };
    }

    private static bool IsComplianceEvent(string eventType)
    {
        return eventType switch
        {
            TeamsConstants.EventTypes.ComplianceHoldApplied => true,
            TeamsConstants.EventTypes.ComplianceHoldReleased => true,
            _ => false
        };
    }

    private static bool IsTreasuryEvent(string eventType)
    {
        return eventType switch
        {
            TeamsConstants.EventTypes.KrptTriggerActivated => true,
            TeamsConstants.EventTypes.ApprovalRequested => true,
            TeamsConstants.EventTypes.ApprovalCompleted => true,
            TeamsConstants.EventTypes.ApprovalRejected => true,
            _ => false
        };
    }
}
