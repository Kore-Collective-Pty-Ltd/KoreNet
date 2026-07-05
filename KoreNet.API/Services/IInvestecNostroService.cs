using KoreNet.API.Controllers;
using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface IInvestecNostroService
    {
        Task<InvestecTransferResult> ExecuteTransferAsync(InvestecTransferRequest request);
        Task<InvestecNostroOperationsResponse> GetNostroStatementAsync(InvestecNostroOperationsRequest request);
    }
}
