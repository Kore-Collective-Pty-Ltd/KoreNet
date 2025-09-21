using Microsoft.Extensions.Logging;
using Common.Fabric.Services;
using KoreNet.API.Models;
using System;
using System.Threading.Tasks;
using System.Text;

namespace KoreNet.API.Services
{
    public interface ICallableBondCertificateService
    {
        Task<CallableBondResult> GenerateCallableBondCertificateAsync(CallableBondRequest request);
        Task<string> GenerateBondCertificateDocumentAsync(string bondId, decimal bondAmount, string currency, string beneficiaryName);
        Task<CallableBondResult> GenerateLWDixonFormatCertificateAsync(CallableBondRequest request);
        Task<CallableBondResult> GenerateNonLloydsFormatCertificateAsync(CallableBondRequest request);
        Task<CallableBondResult> GenerateLWDixonFormatCertificateAsync(string bondId, decimal bondAmount, string currency, string beneficiaryName, string bankName, string accountNumber, string routingNumber, string swiftCode);
        Task<CallableBondResult> GenerateNonLloydsFormatCertificateAsync(string bondId, decimal bondAmount, string currency, string beneficiaryName, string bankName, string accountNumber, string routingNumber, string swiftCode);
    }

    public class CallableBondCertificateService : ICallableBondCertificateService
    {
        private readonly ILogger<CallableBondCertificateService> _logger;
        private readonly IKoreIdService _koreIdService;

        public CallableBondCertificateService(ILogger<CallableBondCertificateService> logger, IKoreIdService koreIdService)
        {
            _logger = logger;
            _koreIdService = koreIdService;
        }

        public async Task<CallableBondResult> GenerateCallableBondCertificateAsync(CallableBondRequest request)
        {
            try
            {
                _logger.LogInformation("Generating callable bond certificate for {BeneficiaryName} - {Amount} {Currency}", 
                    request.BeneficiaryName, request.BondAmount, request.Currency);

                var bondId = _koreIdService.GenerateTransactionKoreId();
                var certificateDocument = await GenerateBondCertificateDocumentAsync(bondId, request.BondAmount, request.Currency, request.BeneficiaryName);

                return new CallableBondResult
                {
                    Success = true,
                    BondId = bondId,
                    CertificateDocument = certificateDocument,
                    BondAmount = request.BondAmount,
                    Currency = request.Currency,
                    BeneficiaryName = request.BeneficiaryName,
                    IssueDate = DateTime.UtcNow,
                    Status = "ISSUED"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate callable bond certificate");
                return new CallableBondResult
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        public async Task<string> GenerateBondCertificateDocumentAsync(string bondId, decimal bondAmount, string currency, string beneficiaryName)
        {
            var issueDate = DateTime.UtcNow;
            var document = new StringBuilder();

            document.AppendLine("# CALLABLE SURETY BOND CERTIFICATE");
            document.AppendLine();
            document.AppendLine($"**Certificate Number:** {bondId}");
            document.AppendLine($"**Issue Date:** {issueDate:yyyy-MM-dd HH:mm:ss} UTC");
            document.AppendLine($"**Issuing Authority:** KoreNet-Sovereign-Authority");
            document.AppendLine($"**Bond Type:** Immediately Callable Surety Bond");
            document.AppendLine();
            document.AppendLine("---");
            document.AppendLine();
            document.AppendLine("## BOND CREATION DETAILS");
            document.AppendLine($"**Bond ID:** {bondId}");
            document.AppendLine($"**Bond Amount:** {bondAmount:C} {currency}");
            document.AppendLine($"**Bond Type:** Callable Surety Bond");
            document.AppendLine($"**Beneficiary:** {beneficiaryName}");
            document.AppendLine($"**Custodian:** Kore Collective Custodian");
            document.AppendLine($"**Reference:** Kore Collective");
            document.AppendLine();
            document.AppendLine("## BENEFICIARY INFORMATION");
            document.AppendLine($"**Legal Entity:** {beneficiaryName}");
            document.AppendLine($"**Bond Holder:** {beneficiaryName}");
            document.AppendLine($"**Jurisdiction:** International");
            document.AppendLine();
            document.AppendLine("## TERMS AND CONDITIONS");
            document.AppendLine("- This bond is immediately callable upon demand");
            document.AppendLine("- No maturity date - callable at any time");
            document.AppendLine("- Backed by Kore Collective sovereign guarantee");
            document.AppendLine("- Transferable with proper endorsement");
            document.AppendLine();
            document.AppendLine("## AUTHORIZATION");
            document.AppendLine("This certificate is issued under the authority of KoreNet Sovereign Bond System");
            document.AppendLine($"and is valid from {issueDate:yyyy-MM-dd} until called or transferred.");
            document.AppendLine();
            document.AppendLine("---");
            document.AppendLine($"*Generated on {issueDate:yyyy-MM-dd HH:mm:ss} UTC by KoreNet Bond Certificate Service*");

            _logger.LogInformation("Generated bond certificate document for bond {BondId}", bondId);
            return await Task.FromResult(document.ToString());
        }

        public async Task<CallableBondResult> GenerateLWDixonFormatCertificateAsync(CallableBondRequest request)
        {
            try
            {
                _logger.LogInformation("Generating LW Dixon format callable bond certificate for {BeneficiaryName} - {Amount} {Currency}", 
                    request.BeneficiaryName, request.BondAmount, request.Currency);

                var bondId = _koreIdService.GenerateTransactionKoreId();
                var certificateDocument = await GenerateLWDixonBondDocumentAsync(bondId, request.BondAmount, request.Currency, request.BeneficiaryName);

                return new CallableBondResult
                {
                    Success = true,
                    BondId = bondId,
                    CertificateDocument = certificateDocument,
                    BondAmount = request.BondAmount,
                    Currency = request.Currency,
                    BeneficiaryName = request.BeneficiaryName,
                    IssueDate = DateTime.UtcNow,
                    Status = "ISSUED"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate LW Dixon format callable bond certificate");
                return new CallableBondResult
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        public async Task<CallableBondResult> GenerateNonLloydsFormatCertificateAsync(CallableBondRequest request)
        {
            try
            {
                _logger.LogInformation("Generating Non-Lloyds format callable bond certificate for {BeneficiaryName} - {Amount} {Currency}", 
                    request.BeneficiaryName, request.BondAmount, request.Currency);

                var bondId = _koreIdService.GenerateTransactionKoreId();
                var certificateDocument = await GenerateNonLloydsFormatBondDocumentAsync(bondId, request.BondAmount, request.Currency, request.BeneficiaryName, "", "", "", "");

                return new CallableBondResult
                {
                    Success = true,
                    BondId = bondId,
                    CertificateDocument = certificateDocument,
                    BondAmount = request.BondAmount,
                    Currency = request.Currency,
                    BeneficiaryName = request.BeneficiaryName,
                    IssueDate = DateTime.UtcNow,
                    Status = "ISSUED"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate Non-Lloyds format callable bond certificate");
                return new CallableBondResult
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        private async Task<string> GenerateLWDixonBondDocumentAsync(string bondId, decimal bondAmount, string currency, string beneficiaryName)
        {
            var issueDate = DateTime.UtcNow;
            var document = new StringBuilder();

            document.AppendLine("# LW DIXON FORMAT CALLABLE SURETY BOND");
            document.AppendLine();
            document.AppendLine($"**Certificate Number:** {bondId}");
            document.AppendLine($"**Issue Date:** {issueDate:yyyy-MM-dd HH:mm:ss} UTC");
            document.AppendLine($"**Format:** LW Dixon Compliant");
            document.AppendLine($"**Issuing Authority:** KoreNet-Sovereign-Authority");
            document.AppendLine();
            document.AppendLine("---");
            document.AppendLine();
            document.AppendLine("## LW DIXON BOND SPECIFICATIONS");
            document.AppendLine($"**Bond ID:** {bondId}");
            document.AppendLine($"**Principal Amount:** {bondAmount:C} {currency}");
            document.AppendLine($"**Beneficiary:** {beneficiaryName}");
            document.AppendLine($"**Format Compliance:** LW Dixon Standards");
            document.AppendLine($"**Jurisdiction:** International Commercial Law");
            document.AppendLine();
            document.AppendLine("## DIXON FORMAT TERMS");
            document.AppendLine("- Immediately callable upon beneficiary demand");
            document.AppendLine("- LW Dixon format compliance certified");
            document.AppendLine("- International commercial law jurisdiction");
            document.AppendLine("- Transferable with proper endorsement");
            document.AppendLine();
            document.AppendLine("---");
            document.AppendLine($"*LW Dixon Format Certificate generated on {issueDate:yyyy-MM-dd HH:mm:ss} UTC*");

            return await Task.FromResult(document.ToString());
        }

        public async Task<CallableBondResult> GenerateLWDixonFormatCertificateAsync(string bondId, decimal bondAmount, string currency, string beneficiaryName, string bankName, string accountNumber, string routingNumber, string swiftCode)
        {
            try
            {
                _logger.LogInformation("Generating LW Dixon format callable bond certificate for {BeneficiaryName} - {Amount} {Currency} via {BankName}", 
                    beneficiaryName, bondAmount, currency, bankName);

                var certificateDocument = await GenerateLWDixonBondDocumentAsync(bondId, bondAmount, currency, beneficiaryName, bankName, accountNumber, routingNumber, swiftCode);

                return new CallableBondResult
                {
                    Success = true,
                    BondId = bondId,
                    CertificateDocument = certificateDocument,
                    BondAmount = bondAmount,
                    Currency = currency,
                    BeneficiaryName = beneficiaryName,
                    IssueDate = DateTime.UtcNow,
                    Status = "ISSUED"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate LW Dixon format callable bond certificate");
                return new CallableBondResult
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        public async Task<CallableBondResult> GenerateNonLloydsFormatCertificateAsync(string bondId, decimal bondAmount, string currency, string beneficiaryName, string bankName, string accountNumber, string routingNumber, string swiftCode)
        {
            try
            {
                _logger.LogInformation("Generating Non-Lloyds format callable bond certificate for {BeneficiaryName} - {Amount} {Currency} via {BankName}", 
                    beneficiaryName, bondAmount, currency, bankName);

                var certificateDocument = await GenerateNonLloydsFormatBondDocumentAsync(bondId, bondAmount, currency, beneficiaryName, bankName, accountNumber, routingNumber, swiftCode);

                return new CallableBondResult
                {
                    Success = true,
                    BondId = bondId,
                    CertificateDocument = certificateDocument,
                    BondAmount = bondAmount,
                    Currency = currency,
                    BeneficiaryName = beneficiaryName,
                    IssueDate = DateTime.UtcNow,
                    Status = "ISSUED"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate Non-Lloyds format callable bond certificate");
                return new CallableBondResult
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        private async Task<string> GenerateLWDixonBondDocumentAsync(string bondId, decimal bondAmount, string currency, string beneficiaryName, string bankName, string accountNumber, string routingNumber, string swiftCode)
        {
            var issueDate = DateTime.UtcNow;
            var document = new StringBuilder();

            document.AppendLine("# LW DIXON FORMAT CALLABLE SURETY BOND");
            document.AppendLine();
            document.AppendLine($"**Certificate Number:** {bondId}");
            document.AppendLine($"**Issue Date:** {issueDate:yyyy-MM-dd HH:mm:ss} UTC");
            document.AppendLine($"**Format:** LW Dixon Compliant");
            document.AppendLine($"**Issuing Authority:** KoreNet-Sovereign-Authority");
            document.AppendLine();
            document.AppendLine("---");
            document.AppendLine();
            document.AppendLine("## LW DIXON BOND SPECIFICATIONS");
            document.AppendLine($"**Bond ID:** {bondId}");
            document.AppendLine($"**Principal Amount:** {bondAmount:C} {currency}");
            document.AppendLine($"**Beneficiary:** {beneficiaryName}");
            document.AppendLine($"**Bank:** {bankName}");
            document.AppendLine($"**Account Number:** {accountNumber}");
            document.AppendLine($"**Routing Number:** {routingNumber}");
            document.AppendLine($"**SWIFT Code:** {swiftCode}");
            document.AppendLine($"**Format Compliance:** LW Dixon Standards");
            document.AppendLine($"**Jurisdiction:** International Commercial Law");
            document.AppendLine();
            document.AppendLine("## DIXON FORMAT TERMS");
            document.AppendLine("- Immediately callable upon beneficiary demand");
            document.AppendLine("- LW Dixon format compliance certified");
            document.AppendLine("- International commercial law jurisdiction");
            document.AppendLine("- Transferable with proper endorsement");
            document.AppendLine();
            document.AppendLine("---");
            document.AppendLine($"*LW Dixon Format Certificate generated on {issueDate:yyyy-MM-dd HH:mm:ss} UTC*");

            return await Task.FromResult(document.ToString());
        }

        private async Task<string> GenerateNonLloydsFormatBondDocumentAsync(string bondId, decimal bondAmount, string currency, string beneficiaryName, string bankName, string accountNumber, string routingNumber, string swiftCode)
        {
            var issueDate = DateTime.UtcNow;
            var document = new StringBuilder();

            document.AppendLine("# NON-LLOYDS FORMAT CALLABLE SURETY BOND");
            document.AppendLine();
            document.AppendLine($"**Certificate Number:** {bondId}");
            document.AppendLine($"**Issue Date:** {issueDate:yyyy-MM-dd HH:mm:ss} UTC");
            document.AppendLine($"**Format:** Non-Lloyds Compliant");
            document.AppendLine($"**Issuing Authority:** KoreNet-Sovereign-Authority");
            document.AppendLine();
            document.AppendLine("---");
            document.AppendLine();
            document.AppendLine("## NON-LLOYDS BOND SPECIFICATIONS");
            document.AppendLine($"**Bond ID:** {bondId}");
            document.AppendLine($"**Principal Amount:** {bondAmount:C} {currency}");
            document.AppendLine($"**Beneficiary:** {beneficiaryName}");
            document.AppendLine($"**Bank:** {bankName}");
            document.AppendLine($"**Account Number:** {accountNumber}");
            document.AppendLine($"**Routing Number:** {routingNumber}");
            document.AppendLine($"**SWIFT Code:** {swiftCode}");
            document.AppendLine($"**Format Compliance:** Non-Lloyds Standards");
            document.AppendLine($"**Alternative Format:** Independent Surety Bond");
            document.AppendLine();
            document.AppendLine("## NON-LLOYDS FORMAT TERMS");
            document.AppendLine("- Immediately callable upon beneficiary demand");
            document.AppendLine("- Non-Lloyds format compliance certified");
            document.AppendLine("- Independent surety bond structure");
            document.AppendLine("- Alternative to traditional Lloyds format");
            document.AppendLine();
            document.AppendLine("---");
            document.AppendLine($"*Non-Lloyds Format Certificate generated on {issueDate:yyyy-MM-dd HH:mm:ss} UTC*");

            return await Task.FromResult(document.ToString());
        }
    }

    public class CallableBondRequest
    {
        public decimal BondAmount { get; set; }
        public string Currency { get; set; } = "USD";
        public string BeneficiaryName { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
    }

    public class CallableBondResult
    {
        public bool Success { get; set; }
        public string BondId { get; set; } = string.Empty;
        public string CertificateDocument { get; set; } = string.Empty;
        public decimal BondAmount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public DateTime IssueDate { get; set; }
        public string Status { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }
}
