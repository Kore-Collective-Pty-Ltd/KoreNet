using System;
using System.Threading.Tasks;
using Microsoft.AspNetCore.SignalR;
using Microsoft.Extensions.Logging;

namespace OmegaOmega.KoreNet.Infrastructure.Hubs
{
    public class KoreNetHub : Hub<IKoreNetHubClient>
    {
        private readonly ILogger<KoreNetHub> _logger;

        public KoreNetHub(ILogger<KoreNetHub> logger)
        {
            _logger = logger;
        }

        public override async Task OnConnectedAsync()
        {
            _logger.LogInformation("Client connected: {ConnectionId}", Context.ConnectionId);
            await Groups.AddToGroupAsync(Context.ConnectionId, "AllClients");
            await base.OnConnectedAsync();
        }

        public override async Task OnDisconnectedAsync(Exception? exception)
        {
            _logger.LogInformation("Client disconnected: {ConnectionId}", Context.ConnectionId);
            await Groups.RemoveFromGroupAsync(Context.ConnectionId, "AllClients");
            await base.OnDisconnectedAsync(exception);
        }

        public async Task SubscribeToModule(string moduleName)
        {
            _logger.LogInformation("Client {ConnectionId} subscribing to module {ModuleName}", Context.ConnectionId, moduleName);
            await Groups.AddToGroupAsync(Context.ConnectionId, $"Module_{moduleName}");
        }

        public async Task UnsubscribeFromModule(string moduleName)
        {
            _logger.LogInformation("Client {ConnectionId} unsubscribing from module {ModuleName}", Context.ConnectionId, moduleName);
            await Groups.RemoveFromGroupAsync(Context.ConnectionId, $"Module_{moduleName}");
        }

        public async Task SubscribeToEscrow(string escrowId)
        {
            _logger.LogInformation("Client {ConnectionId} subscribing to escrow {EscrowId}", Context.ConnectionId, escrowId);
            await Groups.AddToGroupAsync(Context.ConnectionId, $"Escrow_{escrowId}");
        }

        public async Task SubscribeToSettlement(string settlementId)
        {
            _logger.LogInformation("Client {ConnectionId} subscribing to settlement {SettlementId}", Context.ConnectionId, settlementId);
            await Groups.AddToGroupAsync(Context.ConnectionId, $"Settlement_{settlementId}");
        }

        public async Task SubscribeToTransaction(string transactionId)
        {
            _logger.LogInformation("Client {ConnectionId} subscribing to transaction {TransactionId}", Context.ConnectionId, transactionId);
            await Groups.AddToGroupAsync(Context.ConnectionId, $"Transaction_{transactionId}");
        }

        public async Task SubscribeToWorkflow(string workflowId)
        {
            _logger.LogInformation("Client {ConnectionId} subscribing to workflow {WorkflowId}", Context.ConnectionId, workflowId);
            await Groups.AddToGroupAsync(Context.ConnectionId, $"Workflow_{workflowId}");
        }
    }

    public interface IKoreNetHubClient
    {
        Task OnSystemHealthUpdate(SystemHealthUpdate update);
        Task OnEscrowUpdate(EscrowUpdate update);
        Task OnSettlementUpdate(SettlementUpdate update);
        Task OnTransactionUpdate(TransactionUpdate update);
        Task OnWorkflowUpdate(WorkflowUpdate update);
        Task OnAlertReceived(AlertNotification alert);
        Task OnModuleStatusChange(ModuleStatusChange change);
        Task OnULLBroadcast(ULLBroadcastNotification broadcast);
        Task OnBlockchainEvent(BlockchainEventNotification blockchainEvent);
        Task OnCronjobExecution(CronjobExecutionNotification execution);
        Task OnGenericBroadcast(GenericBroadcast broadcast);
    }

    public class GenericBroadcast
    {
        public string Method { get; set; } = string.Empty;
        public object? Data { get; set; }
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    }

    public class SystemHealthUpdate
    {
        public string ModuleName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public double Uptime { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class EscrowUpdate
    {
        public string EscrowId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Phase { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    public class SettlementUpdate
    {
        public string SettlementId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string CurrentPhase { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    public class TransactionUpdate
    {
        public string TransactionId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string TransactionType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    public class WorkflowUpdate
    {
        public string WorkflowId { get; set; } = string.Empty;
        public string WorkflowType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string CurrentStep { get; set; } = string.Empty;
        public int Progress { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class AlertNotification
    {
        public string AlertId { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string Title { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string Source { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    public class ModuleStatusChange
    {
        public string ModuleName { get; set; } = string.Empty;
        public string PreviousStatus { get; set; } = string.Empty;
        public string NewStatus { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    public class ULLBroadcastNotification
    {
        public string BroadcastId { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public int TargetCount { get; set; }
        public int DeliveredCount { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class BlockchainEventNotification
    {
        public string Network { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public int Confirmations { get; set; }
        public string Status { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    public class CronjobExecutionNotification
    {
        public string JobId { get; set; } = string.Empty;
        public string JobName { get; set; } = string.Empty;
        public string ExecutionId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
    }
}
