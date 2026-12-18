using LICKSovereign.Module.Abstractions;
using LICKSovereign.Module.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;

namespace LICKSovereign.Module.Services
{
    public class DocumentValidationService : IDocumentValidationService
    {
        private readonly ILogger<DocumentValidationService> _logger;
        private readonly IConfiguration _configuration;
        private readonly List<string> _requiredDocuments = new()
        {
            "Articles_of_Incorporation",
            "Sovereign_ID_Registry",
            "Banking_Assurance_Letter",
            "Crypto_Wallet_Proof",
            "Sanctions_Clearance",
            "KYC_Primary",
            "KYC_UltimateBeneficialOwner",
            "AML_Attestation"
        };

        public DocumentValidationService(
            ILogger<DocumentValidationService> logger,
            IConfiguration configuration)
        {
            _logger = logger;
            _configuration = configuration;
        }

        public async Task<bool> ValidateDocumentAsync(SovereignDocument document, string documentType)
        {
            _logger.LogInformation("Validating document: {DocumentType}", documentType);

            try
            {
                if (!_requiredDocuments.Contains(documentType))
                {
                    _logger.LogWarning("Unknown document type: {DocumentType}", documentType);
                    return false;
                }

                if (string.IsNullOrEmpty(document.DocumentId))
                {
                    _logger.LogWarning("Document ID is required");
                    return false;
                }

                if (string.IsNullOrEmpty(document.DocumentHash))
                {
                    _logger.LogWarning("Document hash is required");
                    return false;
                }

                if (document.DocumentHash.Length < 32)
                {
                    _logger.LogWarning("Invalid document hash format");
                    return false;
                }

                var isHashValid = await VerifyDocumentHashAsync(document.DocumentId, document.DocumentHash);
                if (!isHashValid)
                {
                    _logger.LogWarning("Document hash verification failed");
                    return false;
                }

                _logger.LogInformation("Document validated successfully: {DocumentType}", documentType);
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating document: {DocumentType}", documentType);
                return false;
            }
        }

        public async Task<List<string>> GetRequiredDocumentsAsync()
        {
            _logger.LogInformation("Getting required documents list");
            return await Task.FromResult(_requiredDocuments);
        }

        public async Task<bool> VerifyDocumentHashAsync(string documentId, string expectedHash)
        {
            _logger.LogInformation("Verifying document hash: {DocumentId}", documentId);

            try
            {
                var calculatedHash = await CalculateDocumentHashAsync(Encoding.UTF8.GetBytes(documentId));
                var isValid = calculatedHash.Equals(expectedHash, StringComparison.OrdinalIgnoreCase);

                if (!isValid)
                {
                    _logger.LogWarning("Document hash mismatch for: {DocumentId}", documentId);
                }

                return isValid;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error verifying document hash: {DocumentId}", documentId);
                return false;
            }
        }

        public async Task<string> CalculateDocumentHashAsync(byte[] documentData)
        {
            _logger.LogInformation("Calculating document hash");

            try
            {
                using var sha256 = SHA256.Create();
                var hashBytes = sha256.ComputeHash(documentData);
                var hash = BitConverter.ToString(hashBytes).Replace("-", "").ToLowerInvariant();

                _logger.LogInformation("Document hash calculated: {Hash}", hash.Substring(0, 16) + "...");
                return await Task.FromResult(hash);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error calculating document hash");
                throw;
            }
        }
    }
}
