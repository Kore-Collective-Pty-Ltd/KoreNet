using Fabric.Data.Data.Models;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface ITreasuryReservationService
    {
        Task<TreasuryReservation> CreateReservationAsync(string vaultId, decimal amount, string currency, string purpose, string reference, string metadata, string initiatedBy);
        Task<TreasuryReservation?> GetReservationAsync(string reservationId);
        Task<TreasuryReservation> CommitReservationAsync(string reservationId);
        Task<TreasuryReservation> RollbackReservationAsync(string reservationId);
    }
}
