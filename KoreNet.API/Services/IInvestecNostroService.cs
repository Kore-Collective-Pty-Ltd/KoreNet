using KoreNet.API.Controllers;

namespace KoreNet.API.Services
{
    public interface IInvestecNostroService
    {
        Task<InvestecTransferResult> ExecuteTransferAsync(InvestecTransferRequest request);
    }
}
