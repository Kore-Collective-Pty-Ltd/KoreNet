using KoreNet.AccountsOrchestrator.Module.Models;

namespace KoreNet.AccountsOrchestrator.Module.Interfaces;

public interface IPackGenerationService
{
    Task<BankPackage> GeneratePackageAsync(BankCase bankCase, CancellationToken cancellationToken = default);
    Task<AccountOpeningRequest> GenerateAccountOpeningRequestAsync(BankCase bankCase, CancellationToken cancellationToken = default);
    Task<List<MandateLetter>> GenerateMandateLettersAsync(BankCase bankCase, CancellationToken cancellationToken = default);
    Task<SignatoryMatrix> GenerateSignatoryMatrixAsync(BankCase bankCase, CancellationToken cancellationToken = default);
    Task<ProfileCreationPack> GenerateProfileCreationPackAsync(BankCase bankCase, CancellationToken cancellationToken = default);
}

public interface IFacilityRequestService
{
    Task<CreditFacilityRequest> CreateFacilityRequestAsync(BankCase bankCase, string facilityType, decimal requestedLimit, string currency, string linkedAccountId, CancellationToken cancellationToken = default);
    Task<CreditFacilityRequest> UpdateFacilityStateAsync(CreditFacilityRequest facility, FacilityState newState, CancellationToken cancellationToken = default);
    Task<CreditFacilityRequest> MarkAsVerifiedAsync(CreditFacilityRequest facility, string bankFacilityId, string approvalEvidenceHash, CancellationToken cancellationToken = default);
    Task<bool> ValidateFacilityRequestAsync(CreditFacilityRequest facility, CancellationToken cancellationToken = default);
}

public interface ICourtesyCommitmentService
{
    Task<CourtesyCommitment> CreateCommitmentAsync(BankCase bankCase, string sourceAccountId, string targetAccountId, decimal amount, string currency, CancellationToken cancellationToken = default);
    Task<CourtesyCommitment> UpdateCommitmentStateAsync(CourtesyCommitment commitment, CourtesyDepositState newState, CancellationToken cancellationToken = default);
    Task<CourtesyCommitment> MarkAsFundedAsync(CourtesyCommitment commitment, string evidenceHash, CancellationToken cancellationToken = default);
    Task<bool> ValidateCommitmentAsync(CourtesyCommitment commitment, CancellationToken cancellationToken = default);
}

public interface ILiquidityPoolService
{
    Task<LiquidityPool> CreatePoolAsync(LiquidityPoolType poolType, string name, CancellationToken cancellationToken = default);
    Task<LiquidityPool> LinkAccountToPoolAsync(LiquidityPool pool, string accountId, CancellationToken cancellationToken = default);
    Task<LiquidityPool> LinkFacilityToPoolAsync(LiquidityPool pool, string facilityId, CancellationToken cancellationToken = default);
    Task<bool> ValidatePoolLinksAsync(LiquidityPool pool, CancellationToken cancellationToken = default);
    Task<LiquidityPool> UpdatePoolBalanceAsync(LiquidityPool pool, decimal newBalance, CancellationToken cancellationToken = default);
}
