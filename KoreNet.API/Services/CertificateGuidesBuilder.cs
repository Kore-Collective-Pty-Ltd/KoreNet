using System.Text;

namespace KoreNet.API.Services
{
    public interface ICertificateGuidesBuilder
    {
        string BuildCallGuide(string instrumentTitle, string koreId, string verificationUrl, string secureCode, string? mt103Ref);
        string BuildVerifyGuide(string instrumentTitle, string koreId, string verificationUrl, string secureCode, string lickHash, string? sha256Hex);
    }

    public sealed class CertificateGuidesBuilder : ICertificateGuidesBuilder
    {
        public string BuildCallGuide(string instrumentTitle, string koreId, string verificationUrl, string secureCode, string? mt103Ref)
        {
            var sb = new StringBuilder();
            sb.AppendLine("# How to Call the Bond");
            sb.AppendLine();
            sb.AppendLine($"Instrument: {instrumentTitle}");
            sb.AppendLine($"KoreID: {koreId}");
            sb.AppendLine($"Verification Link: {verificationUrl}");
            sb.AppendLine($"Secure Code: {secureCode}");
            if (!string.IsNullOrWhiteSpace(mt103Ref))
                sb.AppendLine($"MT103 Reference: {mt103Ref}");
            sb.AppendLine();
            sb.AppendLine("## Step-by-step");
            sb.AppendLine("1. Prepare the Secure Verification Code and KoreID.");
            sb.AppendLine("2. Submit a call request via the authorized portal or issuer email, quoting KoreID and Secure Code.");
            sb.AppendLine("3. Ensure both required signers (General Benjii and BW Maiden) approve the call.");
            sb.AppendLine("4. The issuer will execute immediate drawdown and produce payment confirmation (e.g., MT103).");
            sb.AppendLine("5. Track settlement via the verification portal.");
            sb.AppendLine();
            sb.AppendLine("## Notes");
            sb.AppendLine("- Calls may require compliance checks.");
            sb.AppendLine("- International beneficiary classification applies.");
            return sb.ToString();
        }

        public string BuildVerifyGuide(string instrumentTitle, string koreId, string verificationUrl, string secureCode, string lickHash, string? sha256Hex)
        {
            var sb = new StringBuilder();
            sb.AppendLine("# How to Verify the Bond, Funds, and Insurance Wrap");
            sb.AppendLine();
            sb.AppendLine($"Instrument: {instrumentTitle}");
            sb.AppendLine($"KoreID: {koreId}");
            sb.AppendLine($"Verification Link: {verificationUrl}");
            sb.AppendLine($"Secure Code: {secureCode}");
            sb.AppendLine($"LICK Signature Hash (SHA-256): {lickHash}");
            if (!string.IsNullOrWhiteSpace(sha256Hex))
                sb.AppendLine($"PDF Bytes SHA-256: {sha256Hex}");
            sb.AppendLine();
            sb.AppendLine("## Step-by-step");
            sb.AppendLine("1. Scan the QR code or open the verification link.");
            sb.AppendLine("2. Enter the KoreID and Secure Code.");
            sb.AppendLine("3. Confirm the LICK Signature Hash matches exactly.");
            sb.AppendLine("4. Confirm the PDF Bytes SHA-256 hash if provided.");
            sb.AppendLine("5. Cross-check the Lloyd’s verification-format reference on the insurance certificate page.");
            sb.AppendLine();
            sb.AppendLine("## Notes");
            sb.AppendLine("- Lloyd’s page is a verification-format reference; live underwriting references are separate.");
            return sb.ToString();
        }
    }
}
