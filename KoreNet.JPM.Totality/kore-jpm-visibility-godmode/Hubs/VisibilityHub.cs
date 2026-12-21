using Microsoft.AspNetCore.SignalR;
using Microsoft.Extensions.Logging;

namespace KoreNet.JPM.VisibilityGodMode.Hubs
{
    public class VisibilityHub : Hub
    {
        private readonly ILogger<VisibilityHub> _logger;

        public VisibilityHub(ILogger<VisibilityHub> logger)
        {
            _logger = logger;
        }

        public override async Task OnConnectedAsync()
        {
            _logger.LogInformation("Client connected: {ConnectionId}", Context.ConnectionId);
            await Groups.AddToGroupAsync(Context.ConnectionId, "visibility-subscribers");
            await base.OnConnectedAsync();
        }

        public override async Task OnDisconnectedAsync(Exception? exception)
        {
            _logger.LogInformation("Client disconnected: {ConnectionId}", Context.ConnectionId);
            await Groups.RemoveFromGroupAsync(Context.ConnectionId, "visibility-subscribers");
            await base.OnDisconnectedAsync(exception);
        }

        public async Task SubscribeToTransaction(string transactionId)
        {
            _logger.LogInformation("Client {ConnectionId} subscribing to transaction {TransactionId}", 
                Context.ConnectionId, transactionId);
            await Groups.AddToGroupAsync(Context.ConnectionId, $"tx-{transactionId}");
        }

        public async Task UnsubscribeFromTransaction(string transactionId)
        {
            _logger.LogInformation("Client {ConnectionId} unsubscribing from transaction {TransactionId}", 
                Context.ConnectionId, transactionId);
            await Groups.RemoveFromGroupAsync(Context.ConnectionId, $"tx-{transactionId}");
        }

        public async Task SubscribeToAccount(string accountId)
        {
            _logger.LogInformation("Client {ConnectionId} subscribing to account {AccountId}", 
                Context.ConnectionId, accountId);
            await Groups.AddToGroupAsync(Context.ConnectionId, $"account-{accountId}");
        }

        public async Task UnsubscribeFromAccount(string accountId)
        {
            _logger.LogInformation("Client {ConnectionId} unsubscribing from account {AccountId}", 
                Context.ConnectionId, accountId);
            await Groups.RemoveFromGroupAsync(Context.ConnectionId, $"account-{accountId}");
        }

        public async Task SubscribeToAPOStateChanges()
        {
            _logger.LogInformation("Client {ConnectionId} subscribing to APO state changes", Context.ConnectionId);
            await Groups.AddToGroupAsync(Context.ConnectionId, "apo-state-changes");
        }

        public async Task BroadcastTransactionUpdate(string transactionId, object update)
        {
            await Clients.Group($"tx-{transactionId}").SendAsync("TransactionUpdated", update);
        }

        public async Task BroadcastAPOStateChange(string transactionId, string newState, object details)
        {
            await Clients.Group("apo-state-changes").SendAsync("APOStateChanged", new
            {
                TransactionId = transactionId,
                NewState = newState,
                Details = details,
                Timestamp = DateTime.UtcNow
            });
        }

        public async Task BroadcastAlert(string alertType, string message, object? data = null)
        {
            await Clients.Group("visibility-subscribers").SendAsync("AlertReceived", new
            {
                AlertType = alertType,
                Message = message,
                Data = data,
                Timestamp = DateTime.UtcNow
            });
        }
    }
}
