using System;
using System.Globalization;

namespace KoreNet.API.Services
{
    internal sealed class SwiftMt103Service
    {
        public (string Reference, string Message) GenerateMt103(
            string currency,
            decimal amount,
            string koreId,
            string beneficiaryAccount,
            string beneficiaryName,
            string beneficiaryBankBic,
            DateTime utcNow,
            string referenceText,
            bool isDomestic)
        {
            var refId = $"PAY-{utcNow:yyyyMMdd}-{SanitizeRef(koreId)}";
            var valueDate = utcNow.ToString("yyMMdd");
            var amt = amount.ToString("F2", CultureInfo.InvariantCulture);

            var field20 = $":20:{refId}";
            var field23B = ":23B:CRED";
            var field32A = $":32A:{valueDate}{currency}{amt}";
            var field50K = ":50K:KoreNet INF-01-SOV Vault Custody\nKoreNet Primary Settlement Node";
            var field52A = ":52A:KORENETVXXX";
            var bic = string.IsNullOrWhiteSpace(beneficiaryBankBic) ? "BENEFBANKXXXX" : beneficiaryBankBic;
            var field57A = $":57A:{bic}";
            var acct = string.IsNullOrWhiteSpace(beneficiaryAccount) ? "BENEFICIARY-ACCOUNT" : beneficiaryAccount;
            var name = string.IsNullOrWhiteSpace(beneficiaryName) ? "BENEFICIARY" : beneficiaryName;
            var field59 = $":59:/{acct}\n{name}";
            var refLine = string.IsNullOrWhiteSpace(referenceText) ? "Nostro Transfer" : referenceText;
            var classification = isDomestic ? "DOMESTIC" : "INTERNATIONAL";
            var field70 = $":70:{refLine}\nKoreID: {koreId}\n{classification}";
            var field71A = ":71A:OUR";

            var message = string.Join("\n",
                field20,
                field23B,
                field32A,
                field50K,
                field52A,
                field57A,
                field59,
                field70,
                field71A
            );

            return (refId, message);
        }

        private static string SanitizeRef(string koreId)
        {
            if (string.IsNullOrWhiteSpace(koreId))
            {
                return "REF" + Guid.NewGuid().ToString("N")[..8].ToUpperInvariant();
            }

            var compact = koreId.Replace("/", "").Replace("-", "").Replace(" ", "");
            return compact.Length >= 8 ? compact[..8].ToUpperInvariant() : compact.ToUpperInvariant().PadRight(8, 'X');
        }
    }
}
