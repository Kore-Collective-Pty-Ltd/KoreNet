using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface IZimbabweNostroService
    {
        Task<ZimbabweTransferResult> ExecuteTransferAsync(ZimbabweTransferRequest request);
        Task<ZimbabweNostroResult> ProcessNostroOperationAsync(ZimbabweNostroRequest request);
        Task<ZimbabweSystemStatus> GetSystemStatusAsync();
    }
}
