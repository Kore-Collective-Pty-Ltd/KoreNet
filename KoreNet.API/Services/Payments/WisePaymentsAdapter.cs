using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Payments;
using Common.Fabric.Payments.Adapters.Wise;
using KoreNet.API.Services;
using KoreNet.API.Models;

namespace KoreNet.API.Services.Payments
{
    public sealed class WisePaymentsAdapter : IWisePaymentsPort
    {
        private readonly IWiseBusinessService _wiseBusinessService;

        public WisePaymentsAdapter(IWiseBusinessService wiseBusinessService)
        {
            _wiseBusinessService = wiseBusinessService;
        }

        public async Task<PaymentResult> ExecuteWiseAsync(PaymentRequest request, CancellationToken ct = default)
        {
            if (request.Method == PaymentMethod.WiseGbp)
            {
                var wiseReq = new WiseBeneficiaryRequest
                {
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Signers = new List<string> { "system" }
                };

                var res = await _wiseBusinessService.ProcessWiseBusinessTransferAsync(wiseReq);
                if (res.Success)
                {
                    return new PaymentResult(true, res.TransferId ?? string.Empty, res.Message ?? "Wise GBP transfer initiated", "Wise", res.TransferId);
                }
                return new PaymentResult(false, string.Empty, res.Error ?? "Wise GBP transfer failed", "Wise");
            }

            if (request.Method == PaymentMethod.WiseEuroAccount)
            {
                var euroReq = new WiseBusinessTransferRequest
                {
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Signers = new List<string> { "system" }
                };

                var res = await _wiseBusinessService.ProcessWiseBusinessTransferAsync(euroReq);
                if (res.Success)
                {
                    return new PaymentResult(true, res.TransferId ?? string.Empty, res.Message ?? "Wise Euro transfer initiated", "Wise", res.TransferId);
                }
                return new PaymentResult(false, string.Empty, res.Error ?? "Wise Euro transfer failed", "Wise");
            }

            return new PaymentResult(false, string.Empty, "Unsupported Wise method", "Wise");
        }
    }
}
