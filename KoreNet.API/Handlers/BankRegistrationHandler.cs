using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Compliance;
using Common.Fabric.Services;
using Fabric.Data.Data.Models;
using Fabric.Data.Repositories;

namespace KoreNet.API.Handlers
{
    public class BankRegistrationHandler : IBankRegistrationHandler
    {
        private readonly Fabric.Data.Protos.FabricData.FabricDataClient _client;
        private readonly IBankAccountPairingRepository _bankAccountRepository;
        private readonly IRegulatoryComplianceService _complianceService;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;

        public BankRegistrationHandler(
            Fabric.Data.Protos.FabricData.FabricDataClient client,
            IBankAccountPairingRepository bankAccountRepository,
            IRegulatoryComplianceService complianceService,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService)
        {
            _client = client;
            _bankAccountRepository = bankAccountRepository;
            _complianceService = complianceService;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
        }

        public async Task<string> CreateInstitutionalVaultAsync(string ownerId, double initialBalance, string vaultType, string jurisdiction, int multiSigThreshold, string[] authorizedSigners, double weeklyLimit, string regulatoryComplianceLevel)
        {
            await _auditTrail.LogAsync("CreateInstitutionalVault", new { ownerId, vaultType, jurisdiction, initialBalance, multiSigThreshold, weeklyLimit });

            var request = new Fabric.Data.Protos.CreateInstitutionalVaultRequest
            {
                OwnerId = ownerId,
                InitialBalance = initialBalance,
                VaultType = vaultType,
                Jurisdiction = jurisdiction,
                MultiSigThreshold = multiSigThreshold,
                WeeklyLimit = weeklyLimit,
                RegulatoryComplianceLevel = regulatoryComplianceLevel
            };
            request.AuthorizedSigners.AddRange(authorizedSigners);

            var response = await _client.CreateInstitutionalVaultAsync(request);
            if (!response.Success)
                throw new Exception(response.Error);

            return response.VaultId;
        }

        public async Task<object> CreateSovereignVaultAsync(string ownerId, double initialBalance, string jurisdiction, int multiSigThreshold, string[] authorizedSigners, double weeklyLimit, bool generateCallableBond)
        {
            await _auditTrail.LogAsync("CreateSovereignVault", new { ownerId, jurisdiction, initialBalance, multiSigThreshold, weeklyLimit, generateCallableBond });

            var request = new Fabric.Data.Protos.CreateSovereignVaultRequest
            {
                OwnerId = ownerId,
                InitialBalance = initialBalance,
                Jurisdiction = jurisdiction,
                MultiSigThreshold = multiSigThreshold,
                WeeklyLimit = weeklyLimit,
                GenerateCallableBond = generateCallableBond
            };
            request.AuthorizedSigners.AddRange(authorizedSigners);

            var response = await _client.CreateSovereignVaultAsync(request);
            if (!response.Success)
                throw new Exception(response.Error);

            return new
            {
                success = true,
                vaultId = response.VaultId,
                callableInsuranceBondId = response.CallableInsuranceBondId
            };
        }

        public async Task<string> RegisterBankAccountAsync(Guid vaultId, string bankName, string swiftCode, string routingNumber, string iban, string accountNumber, string[] authorizedSigners, string jurisdiction)
        {
            await _auditTrail.LogAsync("RegisterBankAccount", new { vaultId, bankName, swiftCode, jurisdiction });

            if (!await _bankAccountRepository.ValidateSwiftCodeAsync(swiftCode))
                throw new Exception("Invalid SWIFT code format");

            if (!string.IsNullOrEmpty(routingNumber) && !await _bankAccountRepository.ValidateRoutingNumberAsync(routingNumber))
                throw new Exception("Invalid routing number format");

            var jurisdictionEnum = Enum.Parse<JurisdictionType>(jurisdiction, true);

            var pairing = new BankAccountPairing
            {
                Id = Guid.NewGuid().ToString(),
                VaultId = vaultId.ToString(),
                BankName = bankName,
                SwiftCode = swiftCode,
                RoutingNumber = routingNumber,
                IBAN = iban,
                AccountNumber = accountNumber,
                AuthorizedSigners = authorizedSigners,
                Jurisdiction = jurisdictionEnum,
                IsActive = true,
                CreatedAt = DateTime.UtcNow,
                LastModified = DateTime.UtcNow
            };

            var createdPairing = await _bankAccountRepository.CreateAsync(pairing);
            return createdPairing.Id.ToString();
        }

        public async Task<object> ValidateJurisdictionComplianceAsync(Guid vaultId, string jurisdiction, string operationType, double amount)
        {
            await _auditTrail.LogAsync("ValidateJurisdictionCompliance", new { vaultId, jurisdiction, operationType, amount });

            var jurisdictionEnum = Enum.Parse<Fabric.Data.Data.Models.JurisdictionType>(jurisdiction, true);
            var commonJurisdictionEnum = (Common.Fabric.Models.JurisdictionType)(int)jurisdictionEnum;
            var isCompliant = await _complianceService.ValidateJurisdictionComplianceAsync(commonJurisdictionEnum, operationType, amount, vaultId.ToString());
            var issues = await _complianceService.GetComplianceIssuesAsync(commonJurisdictionEnum, operationType, amount, vaultId.ToString());

            return new
            {
                isCompliant,
                complianceIssues = issues
            };
        }

        public async Task<object> GenerateCallableInsuranceBondAsync(Guid vaultId, string jurisdiction, double vaultBalance)
        {
            await _auditTrail.LogAsync("GenerateCallableInsuranceBond", new { vaultId, jurisdiction, vaultBalance });

            var bondId = $"CIB-{vaultId:N}-{DateTime.UtcNow:yyyyMMdd}";
            var bondCertificate = $"CALLABLE_INSURANCE_BOND_{bondId}_JURISDICTION_{jurisdiction}_AMOUNT_{vaultBalance:F4}_ISSUED_{DateTime.UtcNow:yyyy-MM-ddTHH:mm:ssZ}";

            await _auditTrail.LogComplianceEventAsync($"{jurisdiction}_CALLABLE_BOND", new
            {
                bondId,
                vaultId,
                jurisdiction,
                vaultBalance,
                bondCertificate,
                timestamp = DateTime.UtcNow
            });

            return new
            {
                success = true,
                bondId,
                bondCertificate
            };
        }

        public async Task<string> RegisterGlobalCollateralAccountAsync(string vaultId, string accountHolderName, string accountNumber, string collateralType, bool enableInfinityFeatures, bool enableMoneyCreation, bool enableGoldCertificates)
        {
            try
            {
                await _auditTrail.LogAsync("RegisterGlobalCollateralAccount", new
                {
                    vaultId,
                    accountHolderName,
                    accountNumber,
                    collateralType,
                    infinityFeatures = enableInfinityFeatures
                });

                var pairing = new BankAccountPairing
                {
                    Id = Guid.NewGuid().ToString(),
                    VaultId = Guid.TryParse(vaultId, out var parsedVaultId) ? parsedVaultId.ToString() : Guid.NewGuid().ToString(),
                    BankName = "Global Collateral Bank",
                    AccountNumber = accountNumber,
                    SwiftCode = "GLBLZAJJ",
                    Jurisdiction = JurisdictionType.SARB,
                    IsActive = true,
                    IsGlobalCollateralAccount = true,
                    IsInfinityAccount = enableInfinityFeatures,
                    CollateralAccountType = collateralType,
                    EscrowEnabled = true,
                    LedgerSyncEnabled = true,
                    STPEnabled = true,
                    MoneyCreationEnabled = enableMoneyCreation,
                    GoldCertificatesEnabled = enableGoldCertificates,
                    AuthorizedSigners = new[] { accountHolderName, "Sovereign Authority", "Global Collateral Manager" },
                    CreatedAt = DateTime.UtcNow,
                    LastModified = DateTime.UtcNow
                };

                var result = await _bankAccountRepository.CreateAsync(pairing);

                await _auditTrail.LogAsync("GlobalCollateralAccountRegistered", new
                {
                    pairingId = result.Id,
                    vaultId,
                    accountHolderName,
                    accountNumber,
                    collateralType
                });

                return result.Id.ToString();
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("RegisterGlobalCollateralAccountError", new { error = ex.Message });
                throw;
            }
        }

        public async Task<string> RegisterBankAccountAsync(string vaultId, string bankName, string swiftCode, string routingNumber, string iban, string accountNumber, string[] authorizedSigners, string jurisdiction)
        {
            var parsedVaultId = Guid.TryParse(vaultId, out var guid) ? guid : Guid.NewGuid();
            return await RegisterBankAccountAsync(parsedVaultId, bankName, swiftCode, routingNumber, iban, accountNumber, authorizedSigners, jurisdiction);
        }

        public async Task<object> ValidateJurisdictionComplianceAsync(string vaultId, string jurisdiction, string operationType, double amount)
        {
            var parsedVaultId = Guid.TryParse(vaultId, out var guid) ? guid : Guid.NewGuid();
            return await ValidateJurisdictionComplianceAsync(parsedVaultId, jurisdiction, operationType, amount);
        }

        public async Task<object> GenerateCallableInsuranceBondAsync(string vaultId, string jurisdiction, double vaultBalance)
        {
            var parsedVaultId = Guid.TryParse(vaultId, out var guid) ? guid : Guid.NewGuid();
            return await GenerateCallableInsuranceBondAsync(parsedVaultId, jurisdiction, vaultBalance);
        }

        public async Task<string> RegisterNostroAccountAsync(string vaultId, string bankName, string nostroAccountNumber, string swiftCode, string correspondentBank, bool enableSTP, bool enableLedgerSync)
        {
            try
            {
                await _auditTrail.LogAsync("RegisterNostroAccount", new
                {
                    vaultId,
                    bankName,
                    nostroAccountNumber,
                    correspondentBank,
                    enableSTP,
                    enableLedgerSync
                });

                var pairing = new BankAccountPairing
                {
                    Id = Guid.NewGuid().ToString(),
                    VaultId = Guid.TryParse(vaultId, out var parsedVaultId) ? parsedVaultId.ToString() : Guid.NewGuid().ToString(),
                    BankName = bankName,
                    AccountNumber = nostroAccountNumber,
                    SwiftCode = swiftCode,
                    Jurisdiction = JurisdictionType.SARB,
                    IsActive = true,
                    IsNostroAccount = true,
                    NostroAccountReference = $"{bankName}-{correspondentBank}-NOSTRO",
                    EscrowEnabled = true,
                    LedgerSyncEnabled = enableLedgerSync,
                    STPEnabled = enableSTP,
                    MoneyCreationEnabled = true,
                    GoldCertificatesEnabled = true,
                    AuthorizedSigners = new[] { "Nostro Manager", "Correspondent Bank Authority", "Sovereign Authority" },
                    CreatedAt = DateTime.UtcNow,
                    LastModified = DateTime.UtcNow
                };

                var result = await _bankAccountRepository.CreateAsync(pairing);

                await _auditTrail.LogAsync("NostroAccountRegistered", new
                {
                    pairingId = result.Id,
                    vaultId,
                    nostroAccountNumber,
                    bankName,
                    correspondentBank
                });

                return result.Id.ToString();
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("RegisterNostroAccountError", new { error = ex.Message });
                throw;
            }
        }
    }
}
