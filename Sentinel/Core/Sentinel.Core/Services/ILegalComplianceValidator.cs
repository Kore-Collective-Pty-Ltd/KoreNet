using Sentinel.Core.Models;

namespace Sentinel.Core.Services
{
    public interface ILegalComplianceValidator
    {
        Task<ComplianceValidationResult> ValidateTransferAsync(string fromVault, string toAccount, decimal amount, string currency);
        Task<ComplianceValidationResult> ValidatePhilippineTransferAsync(PhilippineBankTransferRequest request);
        Task<ComplianceValidationResult> ValidateSouthAfricanTransferAsync(SouthAfricanBankTransferRequest request);
        Task<ComplianceValidationResult> ValidateABNAMROTransferAsync(ABNAMROTransferRequest request);
    }
}
