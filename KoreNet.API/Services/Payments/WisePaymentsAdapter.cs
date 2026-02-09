using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Payments;
using global::Common.Fabric.Payments.Adapters.Wise;
using KoreNet.API.Services;
using KoreNet.API.Models;
using WiseBeneficiaryRequest = global::Common.Fabric.Payments.WiseBeneficiaryRequest;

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
                // var wiseReq = new KoreNet.API.Models.WiseBeneficiaryRequest
                var wiseReq = new WiseBusinessTransferRequest
                {
                    Amount = (decimal)request.Amount,
                    Currency = request.Currency,
                    Reference = request.Description ?? "Wise GBP transfer"
                };

                var wiseBeneficiaryReq = new WiseBeneficiaryRequest
                {
                    Amount = wiseReq.Amount,
                    Currency = wiseReq.Currency,
                    Reference = wiseReq.Reference
                };
                var res = await _wiseBusinessService.TransferToBeneficiaryAsync(wiseBeneficiaryReq, ct);
                if (res.Success)
                {
                    return new PaymentResult(true, res.TransferId ?? string.Empty, "Wise GBP transfer initiated", "Wise", res.TransferId);
                }
                return new PaymentResult(false, string.Empty, res.Error ?? "Wise GBP transfer failed", "Wise");
            }

            if (request.Method == PaymentMethod.WiseEuroAccount)
            {
                var euroReq = new WiseBusinessTransferRequest
                {
                    Amount = (decimal)request.Amount,
                    Currency = request.Currency,
                    VaultId = request.FromAccount,
                    TransactionId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    Reference = request.Description ?? "Wise Euro transfer"
                };

                var res = await _wiseBusinessService.TransferFromVaultToEuroAccountAsync(euroReq);
                if (res.Success)
                {
                    return new PaymentResult(true, res.TransferId ?? string.Empty, "Wise Euro transfer initiated", "Wise", res.TransferId);
                }
                return new PaymentResult(false, string.Empty, res.Error ?? "Wise Euro transfer failed", "Wise");
            }

            return new PaymentResult(false, string.Empty, "Unsupported Wise method", "Wise");
        }
    }
}
