using Microsoft.AspNetCore.SignalR;

namespace KoreBridge.Module.Hubs;

public class CrossChainHub : Hub
{
    public async Task SubscribeToChain(string chainName)
    {
        await Groups.AddToGroupAsync(Context.ConnectionId, $"chain:{chainName}");
        await Clients.Caller.SendAsync("Subscribed", chainName);
    }

    public async Task UnsubscribeFromChain(string chainName)
    {
        await Groups.RemoveFromGroupAsync(Context.ConnectionId, $"chain:{chainName}");
        await Clients.Caller.SendAsync("Unsubscribed", chainName);
    }

    public async Task SubscribeToTransaction(string transactionHash)
    {
        await Groups.AddToGroupAsync(Context.ConnectionId, $"tx:{transactionHash}");
        await Clients.Caller.SendAsync("SubscribedToTransaction", transactionHash);
    }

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

    public async Task NotifyTransactionBroadcasted(string transactionHash, string[] chains, Dictionary<string, string> explorerUrls)
    {
        await Clients.All.SendAsync("TransactionBroadcasted", new
        {
            transactionHash,
            chains,
            explorerUrls,
            timestamp = DateTimeOffset.UtcNow
        });
    }
}
