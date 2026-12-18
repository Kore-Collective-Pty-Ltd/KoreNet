using KoreNet.Shared.Teams.DTOs;

namespace KoreNet.Shared.Teams.Interfaces;

/// <summary>
/// Interface for Teams channel routing policy.
/// Determines which Teams channel to route messages to based on event type and bank.
/// </summary>
public interface ITeamsRoutingPolicy
{
    /// <summary>
    /// Gets the routing result for a KoreNet event.
    /// </summary>
    /// <param name="eventDto">The event to route</param>
    /// <returns>Channel routing result</returns>
    ChannelRoutingResult GetRoutingForEvent(KoreNetEventDto eventDto);

    /// <summary>
    /// Gets the routing result for a bank-specific escalation.
    /// </summary>
    /// <param name="bank">Bank identifier</param>
    /// <returns>Channel routing result for the bank escalation channel</returns>
    ChannelRoutingResult GetRoutingForBankEscalation(string bank);

    /// <summary>
    /// Gets the routing result for a specific channel category.
    /// </summary>
    /// <param name="category">Channel category</param>
    /// <returns>Channel routing result</returns>
    ChannelRoutingResult GetRoutingForCategory(string category);

    /// <summary>
    /// Gets the default operations channel routing.
    /// </summary>
    /// <returns>Channel routing result for ops channel</returns>
    ChannelRoutingResult GetOpsChannelRouting();

    /// <summary>
    /// Gets the treasury channel routing.
    /// </summary>
    /// <returns>Channel routing result for treasury channel</returns>
    ChannelRoutingResult GetTreasuryChannelRouting();

    /// <summary>
    /// Gets the GBCC channel routing.
    /// </summary>
    /// <returns>Channel routing result for GBCC channel</returns>
    ChannelRoutingResult GetGbccChannelRouting();

    /// <summary>
    /// Gets the errors channel routing.
    /// </summary>
    /// <returns>Channel routing result for errors channel</returns>
    ChannelRoutingResult GetErrorsChannelRouting();

    /// <summary>
    /// Gets the payment mirror channel routing.
    /// </summary>
    /// <returns>Channel routing result for payment mirror channel</returns>
    ChannelRoutingResult GetPaymentMirrorChannelRouting();

    /// <summary>
    /// Gets the compliance channel routing.
    /// </summary>
    /// <returns>Channel routing result for compliance channel</returns>
    ChannelRoutingResult GetComplianceChannelRouting();

    /// <summary>
    /// Validates if a bank is in the allow list.
    /// </summary>
    /// <param name="bank">Bank identifier</param>
    /// <returns>True if bank is allowed</returns>
    bool IsBankAllowed(string bank);

    /// <summary>
    /// Gets all configured bank channels.
    /// </summary>
    /// <returns>Dictionary of bank to channel routing</returns>
    IReadOnlyDictionary<string, ChannelRoutingResult> GetAllBankChannels();
}
