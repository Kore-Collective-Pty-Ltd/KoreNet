using System;
using System.Globalization;
using global::Common.Fabric.Compliance;

namespace KoreNet.API.Services
{
    internal sealed class SwiftMt103Service
    {
        private readonly IRegulatoryComplianceService _complianceService;

        public SwiftMt103Service(IRegulatoryComplianceService complianceService)
        {
            _complianceService = complianceService;
        }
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
            var (reference, message, _) = GenerateMt103WithDoc(currency, amount, koreId, beneficiaryAccount, beneficiaryName, beneficiaryBankBic, utcNow, referenceText, isDomestic);
            return (reference, message);
        }

        public (string Reference, string Message, Mt103Document Doc) GenerateMt103WithDoc(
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
            var bic = string.IsNullOrWhiteSpace(beneficiaryBankBic) ? "BENEFBANKXXXX" : beneficiaryBankBic;
            var acct = string.IsNullOrWhiteSpace(beneficiaryAccount) ? "BENEFICIARY-ACCOUNT" : beneficiaryAccount;
            var name = string.IsNullOrWhiteSpace(beneficiaryName) ? "BENEFICIARY" : beneficiaryName;
            var refLine = string.IsNullOrWhiteSpace(referenceText) ? "Nostro Transfer" : referenceText;
            var certificateSection = _complianceService.GetMt103CertificateSection();

            var doc = new Mt103Document
            {
                Reference20 = refId,
                Field23B = "CRED",
                ValueDate32A = valueDate,
                Currency = currency,
                Amount = amount,
                Field50K_Line1 = "KoreNet INF-01-SOV Vault Custody",
                Field50K_Line2 = "KoreNet Primary Settlement Node",
                Field52A = "KORENETVXXX",
                Field57A = bic,
                BeneficiaryAccount = acct,
                BeneficiaryName = name,
                ReferenceText = refLine,
                KoreId = koreId,
                IsDomestic = isDomestic,
                RegulatoryComplianceCertificates = certificateSection
            };

            var field20 = $":20:{doc.Reference20}";
            var field23B = ":23B:CRED";
            var field32A = $":32A:{doc.ValueDate32A}{doc.Currency}{amt}";
            var field50K = $":50K:{doc.Field50K_Line1}\n{doc.Field50K_Line2}";
            var field52A = $":52A:{doc.Field52A}";
            var field57A = $":57A:{doc.Field57A}";
            var field59 = $":59:/{doc.BeneficiaryAccount}\n{doc.BeneficiaryName}";
            var classification = doc.IsDomestic ? "DOMESTIC" : "INTERNATIONAL";
            var field70 = $":70:{doc.ReferenceText}\nKoreID: {doc.KoreId}\n{classification}";
            var field71A = ":71A:OUR";
            var field72 = ":72:/ACK/REQUEST ACKNOWLEDGMENT";
            var field77B = $":77B:{doc.RegulatoryComplianceCertificates}";

            var message = string.Join("\n",
                field20,
                field23B,
                field32A,
                field50K,
                field52A,
                field57A,
                field59,
                field70,
                field71A,
                field72,
                field77B
            );

            return (refId, message, doc);
        }

        private static string SanitizeRef(string koreId)
        {
            if (string.IsNullOrWhiteSpace(koreId))
            {
                return $"REF{DateTime.UtcNow:yyyyMMddHHmmssffff}"[..16].ToUpperInvariant();
            }

            var compact = koreId.Replace("/", "").Replace("-", "").Replace(" ", "");
            return compact.Length >= 8 ? compact[..8].ToUpperInvariant() : compact.ToUpperInvariant().PadRight(8, 'X');
        }
    }
}
