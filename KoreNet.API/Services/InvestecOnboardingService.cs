using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using KoreNet.API.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface IInvestecOnboardingService
    {
        Task<AccountRegistrationResponse> RegisterAccountAsync(AccountRegistrationRequest request);
    }

    public class InvestecOnboardingService : IInvestecOnboardingService
    {
        private readonly ILogger<InvestecOnboardingService> _logger;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILimitProfileService _limitProfileService;
        private readonly IULLBroadcastService _ullBroadcastService;

        public InvestecOnboardingService(
            ILogger<InvestecOnboardingService> logger,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            ILimitProfileService limitProfileService,
            IULLBroadcastService ullBroadcastService)
        {
            _logger = logger;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _limitProfileService = limitProfileService;
            _ullBroadcastService = ullBroadcastService;
        }

        public async Task<AccountRegistrationResponse> RegisterAccountAsync(AccountRegistrationRequest request)
        {
            var accountId = $"ACCT-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var accountNumber = $"ACC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                _logger.LogInformation("Registering Investec account for {EntityName} ({AccountType})",
                    request.EntityName, request.AccountType);

                var koreId = _koreIdService.GenerateEntityKoreId();
                
                // PRODUCTION: Account ID generation requires real Investec API integration
                _logger.LogError("PRODUCTION: RegisterAccountAsync requires real Investec API integration for account ID and number generation");
                throw new InvalidOperationException($"Investec account registration requires real Investec API integration. No Guid.NewGuid() account ID or Random() account number generation allowed in production. EntityName: {request.EntityName}");

                var isKoreCollective = request.EntityName.Contains("Kore Collective", StringComparison.OrdinalIgnoreCase);

                var limitConfig = await _limitProfileService.GetLimitConfigurationAsync(
                    request.LimitLevel, 
                    request.EntityName,
                    isKoreCollective);

                CreditLineDetails? creditLine = null;
                if (request.CreditLineAmount.HasValue && request.CreditLineAmount.Value > 0)
                {
                    creditLine = await _limitProfileService.CreateCreditLineAsync(
                        accountId,
                        request.CreditLineAmount.Value,
                        request.CreditLineCurrency ?? "ZAR");
                }

                var kycData = new Dictionary<string, object>
                {
                    ["entityName"] = request.EntityName,
                    ["tradingAs"] = request.TradingAs ?? "",
                    ["accountType"] = request.AccountType.ToString(),
                    ["email"] = request.Email,
                    ["phoneNumber"] = request.PhoneNumber ?? "",
                    ["address"] = new
                    {
                        street = request.Address.Street,
                        unit = request.Address.Unit ?? "",
                        city = request.Address.City,
                        province = request.Address.Province ?? "",
                        postalCode = request.Address.PostalCode,
                        country = request.Address.Country
                    },
                    ["kyc"] = new
                    {
                        identificationNumber = request.KYC.IdentificationNumber ?? "",
                        passportNumber = request.KYC.PassportNumber ?? "",
                        dateOfBirth = request.KYC.DateOfBirth?.ToString("yyyy-MM-dd") ?? "",
                        nationality = request.KYC.Nationality ?? "",
                        registrationNumber = request.KYC.RegistrationNumber ?? "",
                        dateOfIncorporation = request.KYC.DateOfIncorporation?.ToString("yyyy-MM-dd") ?? "",
                        taxNumber = request.KYC.TaxNumber ?? "",
                        beneficialOwners = request.KYC.BeneficialOwners.Select(bo => new
                        {
                            fullName = bo.FullName,
                            identificationNumber = bo.IdentificationNumber,
                            ownershipPercentage = bo.OwnershipPercentage,
                            nationality = bo.Nationality,
                            dateOfBirth = bo.DateOfBirth.ToString("yyyy-MM-dd"),
                            politicallyExposed = bo.PoliticallyExposed
                        }).ToList(),
                        directors = request.KYC.Directors.Select(d => new
                        {
                            fullName = d.FullName,
                            identificationNumber = d.IdentificationNumber,
                            nationality = d.Nationality,
                            dateOfBirth = d.DateOfBirth.ToString("yyyy-MM-dd"),
                            role = d.Role
                        }).ToList(),
                        politicallyExposed = request.KYC.PoliticallyExposed,
                        sourceOfFunds = request.KYC.SourceOfFunds ?? "",
                        businessPurpose = request.KYC.BusinessPurpose ?? ""
                    },
                    ["limitLevel"] = request.LimitLevel.ToString(),
                    ["creditLineAmount"] = request.CreditLineAmount ?? 0,
                    ["authorizedSigners"] = request.AuthorizedSigners,
                    ["multiSigThreshold"] = request.MultiSigThreshold,
                    ["supportedCurrencies"] = request.SupportedCurrencies
                };

                var ullBroadcast = await _ullBroadcastService.BroadcastAccountRegistrationAsync(
                    accountId,
                    request.EntityName,
                    kycData);

                if (!ullBroadcast.Success)
                {
                    _logger.LogWarning("ULL broadcast partially failed for account {AccountId}: {FailedRecipients}",
                        accountId, string.Join(", ", ullBroadcast.FailedRecipients));
                }

                await _auditTrail.LogAsync("InvestecAccountRegistration", new
                {
                    accountId,
                    koreId,
                    accountNumber,
                    entityName = request.EntityName,
                    accountType = request.AccountType.ToString(),
                    limitLevel = request.LimitLevel.ToString(),
                    creditLineAmount = request.CreditLineAmount,
                    ullBroadcastId = ullBroadcast.BroadcastId,
                    ullBroadcastSuccess = ullBroadcast.Success
                });

                _logger.LogInformation("Successfully registered Investec account {AccountNumber} for {EntityName}",
                    accountNumber, request.EntityName);

                return new AccountRegistrationResponse
                {
                    Success = true,
                    AccountId = accountId,
                    KoreId = koreId,
                    AccountNumber = accountNumber,
                    SwiftCode = "IVESZAJJ",
                    BankName = "Investec Bank Limited",
                    Status = "ACTIVE",
                    LimitConfiguration = limitConfig,
                    CreditLine = creditLine,
                    IssuedCards = new List<string>(),
                    CreatedAt = DateTime.UtcNow,
                    Metadata = new Dictionary<string, object>
                    {
                        ["ullBroadcastId"] = ullBroadcast.BroadcastId,
                        ["ullBroadcastSuccess"] = ullBroadcast.Success,
                        ["blockchainAnchorHash"] = ullBroadcast.BlockchainAnchorHash ?? "",
                        ["isKoreCollective"] = isKoreCollective
                    }
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error registering Investec account for {EntityName}", request.EntityName);
                return new AccountRegistrationResponse
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        private string GenerateInvestecAccountNumber(AccountType accountType)
        {
            // PRODUCTION: Account number generation requires real Investec API integration
            _logger.LogError("PRODUCTION: GenerateInvestecAccountNumber requires real Investec API for account number generation");
            throw new InvalidOperationException($"Investec account number generation requires real Investec API integration. No Random() account numbers allowed in production. AccountType: {accountType}");
        }
    }
}
