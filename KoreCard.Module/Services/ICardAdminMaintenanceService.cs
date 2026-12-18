using KoreCard.Module.Models;
using System.Threading.Tasks;

namespace KoreCard.Module.Services
{
    public interface ICardAdminMaintenanceService
    {
        Task<GlobalResyncResult> GlobalResyncPairedCardsAsync(GlobalResyncRequest request);
        Task<ForceReleaseLoadsResult> ForceReleaseLoadsAsync(ForceReleaseLoadsRequest request);
    }
}
