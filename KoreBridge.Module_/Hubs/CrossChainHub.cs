using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.SignalR;
using Microsoft.Extensions.Logging;

namespace KoreBridge.Module.Hubs;

[Authorize]
public sealed class CrossChainHub : Hub
{
    private readonly ILogger<CrossChainHub> _logger;

    public CrossChainHub(ILogger<CrossChainHub> logger)
    {
        _logger = logger;
    }

    public override async Task OnConnectedAsync()
    {
        var userId = Context.User?.Identity?.Name ?? "anonymous";
        var zeroTrustToken = Context.GetHttpContext()?.Request.Headers["X-Zero-Trust-Token"].FirstOrDefault();
        _logger.LogInformation("CrossChainHub connected connectionId={ConnectionId} user={User} hasZeroTrustToken={HasToken}",
            Context.ConnectionId, userId, !string.IsNullOrEmpty(zeroTrustToken));
        await Groups.AddToGroupAsync(Context.ConnectionId, "cross-chain-subscribers");
        await base.OnConnectedAsync();
    }

    public override async Task OnDisconnectedAsync(Exception? exception)
    {
        _logger.LogInformation("CrossChainHub disconnected connectionId={ConnectionId}", Context.ConnectionId);
        await Groups.RemoveFromGroupAsync(Context.ConnectionId, "cross-chain-subscribers");
        await base.OnDisconnectedAsync(exception);
    }

    public async Task SubscribeToChain(string chainName)
    {
        try
        {
            await Groups.AddToGroupAsync(Context.ConnectionId, $"chain:{chainName}");
            await Clients.Caller.SendAsync("Subscribed", chainName);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SubscribeToChain failed chain={Chain} connectionId={ConnectionId}", chainName, Context.ConnectionId);
            await Clients.Caller.SendAsync("Error", new { message = "Subscribe failed", correlationId = Context.ConnectionId });
        }
    }

    public async Task UnsubscribeFromChain(string chainName)
    {
        try
        {
            await Groups.RemoveFromGroupAsync(Context.ConnectionId, $"chain:{chainName}");
            await Clients.Caller.SendAsync("Unsubscribed", chainName);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "UnsubscribeFromChain failed chain={Chain} connectionId={ConnectionId}", chainName, Context.ConnectionId);
            await Clients.Caller.SendAsync("Error", new { message = "Unsubscribe failed", correlationId = Context.ConnectionId });
        }
    }

    public async Task SubscribeToTransaction(string transactionHash)
    {
        try
        {
            await Groups.AddToGroupAsync(Context.ConnectionId, $"tx:{transactionHash}");
            await Clients.Caller.SendAsync("SubscribedToTransaction", transactionHash);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SubscribeToTransaction failed tx={Tx} connectionId={ConnectionId}", transactionHash, Context.ConnectionId);
            await Clients.Caller.SendAsync("Error", new { message = "Subscribe failed", correlationId = Context.ConnectionId });
        }
    }

    [Authorize(Roles = "KoreNetInternalService")]
    public async Task NotifyTransactionAnchored(string chainName, string transactionHash, string explorerUrl)
    {
        await Clients.Group($"chain:{chainName}").SendAsync("TransactionAnchored", new
        {
            chain = chainName,
            transactionHash,
            explorerUrl,
            timestamp = DateTimeOffset.UtcNow
        });

        await Clients.Group($"tx:{transactionHash}").SendAsync("TransactionAnchored", new
        {
            chain = chainName,
            transactionHash,
            explorerUrl,
            timestamp = DateTimeOffset.UtcNow
        });
    }

    [Authorize(Roles = "KoreNetInternalService")]
    public async Task NotifyTransactionBroadcasted(string transactionHash, string[] chains, Dictionary<string, string> explorerUrls)
    {
        // Scoped to subscribers only — never broadcasts to all connections
        await Clients.Group("cross-chain-subscribers").SendAsync("TransactionBroadcasted", new
        {
            transactionHash,
            chains,
            explorerUrls,
            timestamp = DateTimeOffset.UtcNow
        });
    }
}
