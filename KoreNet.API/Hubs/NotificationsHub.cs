using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.SignalR;

namespace KoreNet.API.Hubs
{
    /// <summary>
    /// Real-time notification hub. Clients connect to <c>/hubs/notifications</c> and join
    /// topic groups (per-vault, per-payment, or broad streams like "approvals"/"payments")
    /// to receive pushes bridged from the Azure messaging control plane.
    /// </summary>
    [Authorize]
    public class NotificationsHub : Hub
    {
        public const string ApprovalsGroup = "approvals";
        public const string PaymentsGroup = "payments";
        public const string SecurityGroup = "security";

        public Task SubscribeToVault(string vaultId) =>
            Groups.AddToGroupAsync(Context.ConnectionId, VaultGroup(vaultId));

        public Task UnsubscribeFromVault(string vaultId) =>
            Groups.RemoveFromGroupAsync(Context.ConnectionId, VaultGroup(vaultId));

        public Task SubscribeToPayment(string paymentId) =>
            Groups.AddToGroupAsync(Context.ConnectionId, PaymentGroup(paymentId));

        public Task UnsubscribeFromPayment(string paymentId) =>
            Groups.RemoveFromGroupAsync(Context.ConnectionId, PaymentGroup(paymentId));

        public Task SubscribeToStream(string streamName) =>
            Groups.AddToGroupAsync(Context.ConnectionId, streamName);

        public Task UnsubscribeFromStream(string streamName) =>
            Groups.RemoveFromGroupAsync(Context.ConnectionId, streamName);

        public static string VaultGroup(string vaultId) => $"vault:{vaultId}";
        public static string PaymentGroup(string paymentId) => $"payment:{paymentId}";
    }
}
