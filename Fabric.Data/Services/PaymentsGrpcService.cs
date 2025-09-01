using System.Threading.Tasks;
using Grpc.Core;
using Microsoft.Extensions.Logging;
using Fabric.Data.Protos.Payments;

namespace Fabric.Data.Services
{
    public class PaymentsGrpcService : Payments.PaymentsBase
    {
        private readonly ILogger<PaymentsGrpcService> _logger;

        public PaymentsGrpcService(ILogger<PaymentsGrpcService> logger)
        {
            _logger = logger;
        }

        public override Task<ExecuteWiseGbpTransferResponse> ExecuteWiseGbpTransfer(ExecuteWiseGbpTransferRequest request, ServerCallContext context)
        {
            _logger.LogInformation("ExecuteWiseGbpTransfer called: {Amount} {Currency} for {Holder}", request.Amount, request.Currency, request.AccountHolder);
            throw new RpcException(new Status(StatusCode.Unimplemented, "ExecuteWiseGbpTransfer wiring pending to Wise flow"));
        }
    }
}
