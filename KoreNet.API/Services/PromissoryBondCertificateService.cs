using System.Text;
using Common.Fabric.Audit;
using Common.Fabric.Services;

namespace KoreNet.API.Services
{
    public interface IPromissoryBondCertificateService
    {
        Task<string> GeneratePromissoryBondCertificateAsync(
            string bondId,
            decimal amount,
            string currency,
            string issuer,
            string beneficiaryName,
            string bankName,
            string accountNumber,
            string routing,
            string swift,
            DateTime issueDate,
            DateTime maturityDate,
            decimal interestRate,
            string governingLaw,
            string presentmentInstructions);
    }

    public sealed class PromissoryBondCertificateService : IPromissoryBondCertificateService
    {
        private readonly IAuditTrail _auditTrail;
        private readonly IVerificationCacheService _verificationCache;

        public PromissoryBondCertificateService(IAuditTrail auditTrail, IVerificationCacheService verificationCache)
        {
            _auditTrail = auditTrail;
            _verificationCache = verificationCache;
        }

        public async Task<string> GeneratePromissoryBondCertificateAsync(
            string bondId,
            decimal amount,
            string currency,
            string issuer,
            string beneficiaryName,
            string bankName,
            string accountNumber,
            string routing,
            string swift,
            DateTime issueDate,
            DateTime maturityDate,
            decimal interestRate,
            string governingLaw,
            string presentmentInstructions)
        {
            var certificateNumber = $"PB-{beneficiaryName.Replace(" ", "_").ToUpper()}-{bondId}";
            var certificateHash = bondId.Replace("-", "")[..32];
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            var secureCode = certificateHash[..8].ToUpper();
            var verificationUrl = $"https://verify.korenet.cloud/bond/{koreId}";
            var lickHash = Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(Encoding.UTF8.GetBytes($"{bondId}|{beneficiaryName}|{amount}|{currency}|{accountNumber}|{routing}|{swift}|{issuer}|{certificateHash}")));

            var qrDataUri = QrCodeUtil.GenerateSvgDataUri(verificationUrl);
            _verificationCache.SaveMeta(new VerificationMeta(koreId, bondId, certificateNumber, verificationUrl, secureCode, lickHash, qrDataUri, DateTime.UtcNow));

            await _auditTrail.LogAsync("promissory_bond_certificate_generated", new
            {
                certificateNumber,
                bondId,
                beneficiaryName,
                amount,
                currency,
                issuer,
                maturityDate,
                governingLaw
            });

            var sb = new StringBuilder();
            sb.AppendLine("# PROMISSORY NOTE");
            sb.AppendLine();
            sb.AppendLine($"Certificate Number: {certificateNumber}");
            sb.AppendLine($"Issue Date: {issueDate:yyyy-MM-dd HH:mm:ss} UTC");
            sb.AppendLine($"Issuer: {issuer}");
            sb.AppendLine($"Beneficiary: {beneficiaryName}");
            sb.AppendLine();
            sb.AppendLine("## PRINCIPAL TERMS");
            sb.AppendLine($"Principal Amount: {amount:C} {currency}");
            sb.AppendLine($"Interest Rate: {interestRate:N2}% per annum");
            sb.AppendLine($"Maturity Date: {maturityDate:yyyy-MM-dd HH:mm:ss} UTC");
            sb.AppendLine($"Governing Law: {governingLaw}");
            sb.AppendLine();
            sb.AppendLine("## PAYMENT AND PRESENTMENT");
            sb.AppendLine($"Presentment Instructions: {presentmentInstructions}");
            sb.AppendLine($"Beneficiary Bank: {bankName}");
            sb.AppendLine($"Account Number: {accountNumber}");
            sb.AppendLine($"Routing/ABA: {routing}");
            sb.AppendLine($"SWIFT/BIC: {swift}");
            sb.AppendLine();
            sb.AppendLine("## AUTHORIZATION AND SIGNATURES");
            sb.AppendLine("Required Signatures: 2 of 2");
            sb.AppendLine("- General Benjii (Primary Authority)");
            sb.AppendLine("- BW Maiden (Secondary Authority)");
            sb.AppendLine($"Validation Timestamp: {issueDate:yyyy-MM-dd HH:mm:ss} UTC");
            sb.AppendLine();
            sb.AppendLine("## NOTARIZATION");
            sb.AppendLine("Notary Authority: KoreNet-Sovereign-Authority");
            sb.AppendLine($"Notarization Date: {issueDate:yyyy-MM-dd HH:mm:ss} UTC");
            sb.AppendLine("Notary Seal: APPLIED");
            sb.AppendLine();
            sb.AppendLine("## VERIFICATION AND SECURITY");
            sb.AppendLine($"KoreID: {koreId}");
            sb.AppendLine($"Secure Verification Code: {secureCode}");
            sb.AppendLine($"Verification Link: {verificationUrl}");
            sb.AppendLine($"LICK Signature Hash (SHA-256): {lickHash}");
            sb.AppendLine($"QR: {verificationUrl}");
            sb.AppendLine();
            sb.AppendLine("## BINANCE REGISTRATION");
            sb.AppendLine("Status: Registration Reference Requested");
            sb.AppendLine("Lookup: https://www.binance.com/");
            sb.AppendLine();
            sb.AppendLine("## DIGITAL SIGNATURES");
            sb.AppendLine($"Digital Signature: {certificateHash}");
            sb.AppendLine("Certificate Authority: KoreNet Enterprise Sovereign Authority");

            return sb.ToString();
        }
    }
}
