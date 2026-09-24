using SentinelWebApi.Controllers;
using System.Collections.Concurrent;

namespace SentinelWebApi.Services;

/// <summary>
/// In-memory implementation of IGateDecisionStore for gate decisions and ACKs.
/// In production, this should be backed by a persistent store (PostgreSQL, Redis, etc.)
/// </summary>
public class GateDecisionStore : IGateDecisionStore
{
    private readonly ConcurrentDictionary<string, GateDecision> _decisions = new();
    private readonly ConcurrentDictionary<string, GateAck> _acks = new();
    private readonly ILogger<GateDecisionStore> _logger;

    public GateDecisionStore(ILogger<GateDecisionStore> logger)
    {
        _logger = logger;
    }

    public Task StoreDecisionAsync(GateDecision decision)
    {
        _decisions[decision.ActionId] = decision;
        _logger.LogInformation("Stored gate decision for action {ActionId}: {Decision} (Tier {Tier})",
            decision.ActionId, decision.Decision, decision.Tier);
        return Task.CompletedTask; // Production: async operation completed
    }

    public Task<GateDecision?> GetDecisionAsync(string actionId)
    {
        _decisions.TryGetValue(actionId, out var decision);
        return Task.FromResult(decision); // Production: result returned
    }

    public Task StoreAckAsync(GateAck ack)
    {
        _acks[ack.ActionId] = ack;
        _logger.LogInformation("Stored gate ACK for action {ActionId} by {Approver}",
            ack.ActionId, ack.HumanApprover);
        return Task.CompletedTask; // Production: async operation completed
    }

    public Task<GateAck?> GetAckAsync(string actionId)
    {
        _acks.TryGetValue(actionId, out var ack);
        return Task.FromResult(ack); // Production: result returned
    }
}
