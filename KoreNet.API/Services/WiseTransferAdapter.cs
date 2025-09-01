using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Payments;
using KoreNet.API.Handlers;
using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public class WiseTransferAdapter : IWiseTransferService
    {
        private readonly ITransferHandler _handler;

        public WiseTransferAdapter(ITransferHandler handler)
        {
            _handler = handler;
        }

        public async Task<WiseTransferResult> ExecuteGbpAsync(WiseBeneficiaryRequest req, CancellationToken ct = default)
        {
            var request = new WiseBusinessTransferRequest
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

            var result = await _handler.ProcessWiseBusinessTransferAsync(request, ct);
            return new WiseTransferResult
            {
                TransferId = result.TransferId,
                Status = result.Status,
                KoreId = result.KoreId,
                Mt103PdfPath = result.Mt103PdfPath
            };
        }
    }
}
