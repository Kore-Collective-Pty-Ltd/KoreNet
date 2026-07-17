using System;
using System.Threading.Tasks;
using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

public interface IKoreIDValidationService
{
    Task<string> GenerateKoreIDAsync();

    Task<string> GenerateKoreIDAsync(string currency);
    Task<string> GenerateField52KoreIDAsync();
    Task<string> GenerateField50KoreIDAsync();
    Task<bool> ValidateKoreIDAsync(string koreId);
    Task<bool> ValidateField52FormatAsync(string field52Value);
    Task<bool> ValidateField50FormatAsync(string field50Value);
    Task<bool> ValidateSignatureAsync(byte[] signature, Guid vaultId);
    Task<string> EmbedKoreIDInBICFieldAsync(string mt103Message, string koreId);
    Task<bool> IsValidKoreIDFormatAsync(string koreId);
    string GetMandatoryFooterTags();
    Task<UCC1UCC3ValidationResult> ValidateUCCFilingAsync(KoreConXUCCFilingRequest request);
    Task<bool> ValidateTripleAuthenticationAsync(string koreId, byte[] signature, string biometricHash);
}
