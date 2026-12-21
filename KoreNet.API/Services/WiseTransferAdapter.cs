using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Payments;
using KoreNet.API.Handlers;
using KoreNet.API.Models;
using FabricWiseBeneficiaryRequest = global::Common.Fabric.Payments.WiseBeneficiaryRequest;
using FabricWiseTransferResult = global::Common.Fabric.Payments.WiseTransferResult;

namespace KoreNet.API.Services
{
    public class WiseTransferAdapter : IWiseTransferService
    {
        private readonly ITransferHandler _handler;

        public WiseTransferAdapter(ITransferHandler handler)
        {
            _handler = handler;
        }

        public async Task<FabricWiseTransferResult> ExecuteGbpAsync(FabricWiseBeneficiaryRequest req, CancellationToken ct = default)
        {
            var request = new KoreNet.API.Models.WiseBeneficiaryRequest
            {
                AccountHolder = req.AccountHolder,
                Iban = req.Iban,
                SwiftBic = req.SwiftBic,
                AccountNumber = req.AccountNumber,
                SortCode = req.SortCode,
                BankName = req.BankName,
                BankAddress = req.BankAddress,
                Currency = req.Currency,
                Amount = req.Amount,
                Reference = req.Reference,
                FlashSettle = req.FlashSettle,
                Anchoring = req.Anchoring,
                SourceBridge = req.SourceBridge,
                PayoutRoute = req.PayoutRoute,
                Signers = req.Signers?.ToArray() ?? System.Array.Empty<string>(),
                ApprovedExecution = req.ApprovedExecution,
                DryRun = req.DryRun
            };

            var result = await _handler.ProcessWiseBusinessTransferAsync(request);
            return new FabricWiseTransferResult
            {
                TransferId = result.TransferId,
                Status = result.Status,
                KoreId = "",
                Mt103PdfPath = result.PdfPath ?? "",
                Mt103Base64 = ""
            };
        }
    }
}
