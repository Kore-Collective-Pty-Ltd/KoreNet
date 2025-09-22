using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Payments;
using KoreNet.API.Handlers;
using KoreNet.API.Models;
using FabricWiseBeneficiaryRequest = Common.Fabric.Payments.WiseBeneficiaryRequest;

namespace KoreNet.API.Services
{
    public class WiseTransferAdapter : IWiseTransferService
    {
        private readonly ITransferHandler _handler;

        public WiseTransferAdapter(ITransferHandler handler)
        {
            _handler = handler;
        }

        public async Task<WiseTransferResult> ExecuteGbpAsync(FabricWiseBeneficiaryRequest req, CancellationToken ct = default)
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
                // ApprovedExecution = req.ApprovedExecution, // Property not available in WiseBusinessTransferRequest
                DryRun = req.DryRun
            };

            var businessRequest = new KoreNet.API.Models.WiseBusinessTransferRequest
            {
                VaultId = "", // Default empty vault ID
                Amount = request.Amount,
                Currency = request.Currency,
                Reference = request.Reference,
                Signers = request.Signers
            };

            var result = await _handler.ProcessWiseBusinessTransferAsync(businessRequest);
            return new WiseTransferResult
            {
                TransferId = result.TransferId,
                Status = result.Success ? "SUCCESS" : "FAILED",
                KoreId = "",
                Mt103PdfPath = "",
                Mt103Base64 = ""
            };
        }
    }
}
