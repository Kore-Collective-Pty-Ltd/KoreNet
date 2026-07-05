using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

public interface ILICKValidationService
{
    Task<bool> ValidateSignatureAsync(byte[] signature, Guid signerId);
    Task<bool> VerifyComplianceAsync(KrptTrigger trigger);
}
