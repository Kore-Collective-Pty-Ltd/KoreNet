using System;
using System.Collections.Generic;
using System.Text.RegularExpressions;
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

        // IBAN: starts with 2 alpha + 2 digits + up to 30 alphanum (ISO 13616)
        private static readonly Regex IbanRegex = new(@"^[A-Z]{2}[0-9]{2}[A-Z0-9]{4,30}$", RegexOptions.Compiled | RegexOptions.IgnoreCase);
        // UK inline format: "XXXXXX:XXXXXXXX" (sortcode:accountnumber) or "XX-XX-XX:XXXXXXXX"
        private static readonly Regex UkInlineRegex = new(@"^([0-9\-]{6,8}):([0-9]{6,10})$", RegexOptions.Compiled);

        public WisePaymentsAdapter(IWiseBusinessService wiseBusinessService)
        {
            _wiseBusinessService = wiseBusinessService;
        }

        public async Task<PaymentResult> ExecuteWiseAsync(PaymentRequest request, CancellationToken ct = default)
        {
            if (request.Method == PaymentMethod.WiseGbp)
            {
                // Resolve beneficiary details from ToAccount field:
                //   - IBAN: "GB29NWBK60161331926819" (or any ISO 13616 IBAN)
                //   - UK inline: "sort-code:account-number" e.g. "20-12-34:12345678"
                //   - Fallback: treat as raw account number with empty sort code
                var toAccount = request.ToAccount?.Trim().Replace(" ", "") ?? "";
                string resolvedIban = string.Empty;
                string resolvedSortCode = string.Empty;
                string resolvedAccountNumber = string.Empty;

                var ukMatch = UkInlineRegex.Match(toAccount);
                if (ukMatch.Success)
                {
                    resolvedSortCode = ukMatch.Groups[1].Value.Replace("-", "");
                    resolvedAccountNumber = ukMatch.Groups[2].Value;
                }
                else if (IbanRegex.IsMatch(toAccount))
                {
                    resolvedIban = toAccount.ToUpper();
                }
                else if (toAccount.Length >= 6)
                {
                    // Treat the whole ToAccount as an IBAN as last resort
                    resolvedIban = toAccount;
                }

                var wiseBeneficiaryReq = new WiseBeneficiaryRequest
                {
                    AccountHolder = request.CustomerEmail ?? request.Description ?? "Unknown",
                    Iban = resolvedIban,
                    SortCode = resolvedSortCode,
                    AccountNumber = resolvedAccountNumber,
                    Currency = request.Currency,
                    Amount = request.Amount,
                    Reference = request.Uetr ?? request.Trn ?? request.Description ?? "Wise GBP transfer",
                    FlashSettle = true,
                    Anchoring = true,
                    SourceBridge = "vale",
                    PayoutRoute = "boc->wise-gbp",
                    ApprovedExecution = true
                };

                var res = await _wiseBusinessService.TransferToBeneficiaryAsync(wiseBeneficiaryReq, ct);
                if (res.Success)
                    return new PaymentResult(true, res.TransferId ?? string.Empty, "Wise GBP transfer initiated", "Wise", res.TransferId);

                return new PaymentResult(false, string.Empty, res.Error ?? "Wise GBP transfer failed", "Wise");
            }

            if (request.Method == PaymentMethod.WiseEuroAccount)
            {
                var euroReq = new WiseBusinessTransferRequest
                {
                    Amount = request.Amount,
                    Currency = request.Currency,
                    VaultId = request.FromAccount,
                    TransactionId = request.Uetr ?? request.Trn ?? $"ID-{DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()}",
                    Reference = request.Description ?? "Wise Euro transfer"
                };

                var res = await _wiseBusinessService.TransferFromVaultToEuroAccountAsync(euroReq);
                if (res.Success)
                    return new PaymentResult(true, res.TransferId ?? string.Empty, "Wise Euro transfer initiated", "Wise", res.TransferId);

                return new PaymentResult(false, string.Empty, res.Error ?? "Wise Euro transfer failed", "Wise");
            }

            return new PaymentResult(false, string.Empty, "Unsupported Wise method", "Wise");
        }
    }
}
