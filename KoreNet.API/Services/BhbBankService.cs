using System;
using System.Collections.Generic;
using System.Text;
using System.Threading.Tasks;
using System.Xml.Linq;
using KoreNet.API.Handlers;
using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface IBhbBankService
    {
        Task<BankVaultCreationResult> CreateVaultAsync(BankVaultCreationRequest request);
        Task<BankLiquidityPullResult> PullLiquidityAsync(BankLiquidityPullRequest request);
        Task<BankPacs008Result> GeneratePacs008MessageAsync(BankPacs008Request request);
        Task<BankBroadcastResult> BroadcastWalletSubmissionAsync(BankBroadcastRequest request);
        Task<BankPaymentResult> SubmitPaymentAsync(BankPaymentSubmissionRequest request);
    }

    public class BhbBankService : IBhbBankService
    {
        private readonly IVaultHandler _vaultHandler;
        private readonly IUniversalLickService _universalLickService;
        private readonly IULLBroadcastService _ullBroadcastService;
        private readonly IWelcomePackGenerator _welcomePackGenerator;
        private readonly ILogger<BhbBankService> _logger;
        private readonly IConfiguration _configuration;

        public BhbBankService(
            IVaultHandler vaultHandler,
            IUniversalLickService universalLickService,
            IULLBroadcastService ullBroadcastService,
            IWelcomePackGenerator welcomePackGenerator,
            IConfiguration configuration,
            ILogger<BhbBankService> logger)
        {
            _vaultHandler = vaultHandler;
            _universalLickService = universalLickService;
            _ullBroadcastService = ullBroadcastService;
            _welcomePackGenerator = welcomePackGenerator;
            _configuration = configuration;
            _logger = logger;
        }

        public async Task<BankVaultCreationResult> CreateVaultAsync(BankVaultCreationRequest request)
        {
            try
            {
                _logger.LogInformation("[BHB-BANK] Creating vault for Beautifuler Heavens Bank with initial balance {InitialBalance}", request.InitialBalance);

                var operationKoreId = Guid.NewGuid().ToString("N").ToUpper();

                var accountDetails = await GetAccountDetailsAsync();

                var vaultResult = await _vaultHandler.CreatePayLockXVaultAsync(
                    ownerId: "BHB_BANK_INSTITUTIONAL",
                    initialBalance: request.InitialBalance,
                    currency: request.Currency ?? "USD"
                );

                var bankPairingRequest = new BankAccountPairingRequest
                {
                    VaultId = vaultResult.VaultId,
                    BankName = "Beautifuler Heavens Bank",
                    AccountNumber = accountDetails.AccountNumber,
                    RoutingNumber = accountDetails.RoutingNumber,
                    SwiftCode = accountDetails.SwiftCode,
                    AccountHolder = accountDetails.AccountName,
                    AccountType = "institutional"
                };

                var pairingId = await _vaultHandler.PairBankAccountAsync(vaultResult.VaultId, bankPairingRequest);

                var lickSignature = await _universalLickService.GenerateEscrowSignatureAsync(
                    vaultResult.VaultId,
                    "BHB_VAULT_CREATION",
                    "bhb-bank-service"
                );

                var ullBroadcast = await _ullBroadcastService.BroadcastAccountRegistrationAsync(
                    vaultResult.VaultId,
                    "BHB_VAULT_REGISTRATION",
                    new Dictionary<string, object>
                    {
                        ["bank_name"] = "Beautifuler Heavens Bank",
                        ["account_number"] = accountDetails.AccountNumber,
                        ["swift_code"] = accountDetails.SwiftCode,
                        ["vault_id"] = vaultResult.VaultId,
                        ["operation_kore_id"] = operationKoreId,
                        ["lick_signature"] = lickSignature.Signature
                    }
                );

                _logger.LogInformation("[BHB-BANK] Vault created successfully: {VaultId}", vaultResult.VaultId);

                return new BankVaultCreationResult
                {
                    Success = true,
                    OperationKoreId = operationKoreId,
                    VaultId = vaultResult.VaultId,
                    BankName = "Beautifuler Heavens Bank",
                    AccountNumber = accountDetails.AccountNumber,
                    RoutingNumber = accountDetails.RoutingNumber,
                    SwiftCode = accountDetails.SwiftCode,
                    AccountName = accountDetails.AccountName,
                    BankPairingId = pairingId,
                    CreditLine = null,
                    UllBroadcastId = ullBroadcast.BroadcastId,
                    Status = "ACTIVE",
                    CreatedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[BHB-BANK] Error creating vault");
                return new BankVaultCreationResult
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        public async Task<BankLiquidityPullResult> PullLiquidityAsync(BankLiquidityPullRequest request)
        {
            try
            {
                _logger.LogInformation("[BHB-BANK] Pulling liquidity: {Amount} {Currency}", request.Amount, request.Currency);

                var operationKoreId = Guid.NewGuid().ToString("N").ToUpper();
                var accountDetails = await GetAccountDetailsAsync();

                var currentBalance = await _vaultHandler.GetBalanceAsync(request.VaultId);

                var newBalance = currentBalance + request.Amount;
                await _vaultHandler.UpdateBalanceAsync(request.VaultId, newBalance, request.Currency);

                var lickSignature = await _universalLickService.GenerateEscrowSignatureAsync(
                    request.VaultId,
                    "BHB_LIQUIDITY_PULL",
                    "bhb-bank-service"
                );

                var ullBroadcast = await _ullBroadcastService.BroadcastAccountRegistrationAsync(
                    request.VaultId,
                    "BHB_LIQUIDITY_PULL",
                    new Dictionary<string, object>
                    {
                        ["bank_name"] = "Beautifuler Heavens Bank",
                        ["account_number"] = accountDetails.AccountNumber,
                        ["amount"] = request.Amount,
                        ["currency"] = request.Currency,
                        ["vault_id"] = request.VaultId,
                        ["operation_kore_id"] = operationKoreId,
                        ["lick_signature"] = lickSignature.Signature
                    }
                );

                _logger.LogInformation("[BHB-BANK] Liquidity pulled successfully: {Amount} {Currency}", request.Amount, request.Currency);

                return new BankLiquidityPullResult
                {
                    Success = true,
                    OperationKoreId = operationKoreId,
                    VaultId = request.VaultId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    PreviousBalance = currentBalance,
                    NewBalance = newBalance,
                    BankName = "Beautifuler Heavens Bank",
                    AccountNumber = accountDetails.AccountNumber,
                    UllBroadcastId = ullBroadcast.BroadcastId,
                    Timestamp = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[BHB-BANK] Error pulling liquidity");
                return new BankLiquidityPullResult
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        public async Task<BankPacs008Result> GeneratePacs008MessageAsync(BankPacs008Request request)
        {
            try
            {
                _logger.LogInformation("[BHB-BANK] Generating PACS008 message for {Amount} {Currency}", request.Amount, request.Currency);

                var operationKoreId = Guid.NewGuid().ToString("N").ToUpper();
                var accountDetails = await GetAccountDetailsAsync();

                var pacs008Xml = GeneratePacs008Xml(request, accountDetails, operationKoreId);

                _logger.LogInformation("[BHB-BANK] PACS008 message generated successfully");

                return new BankPacs008Result
                {
                    Success = true,
                    OperationKoreId = operationKoreId,
                    Pacs008Message = pacs008Xml,
                    BankName = "Beautifuler Heavens Bank",
                    DebtorAccount = accountDetails.AccountNumber,
                    CreditorAccount = request.BeneficiaryAccount,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    GeneratedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[BHB-BANK] Error generating PACS008 message");
                return new BankPacs008Result
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        public async Task<BankBroadcastResult> BroadcastWalletSubmissionAsync(BankBroadcastRequest request)
        {
            try
            {
                _logger.LogInformation("[BHB-BANK] Broadcasting wallet submission for vault {VaultId}", request.VaultId);

                var operationKoreId = Guid.NewGuid().ToString("N").ToUpper();
                var accountDetails = await GetAccountDetailsAsync();

                var lickSignature = await _universalLickService.GenerateEscrowSignatureAsync(
                    request.VaultId,
                    "BHB_WALLET_BROADCAST",
                    "bhb-bank-service"
                );

                var ullBroadcast = await _ullBroadcastService.BroadcastAccountRegistrationAsync(
                    request.VaultId,
                    "BHB_WALLET_SUBMISSION",
                    new Dictionary<string, object>
                    {
                        ["bank_name"] = "Beautifuler Heavens Bank",
                        ["account_number"] = accountDetails.AccountNumber,
                        ["wallet_address"] = request.WalletAddress,
                        ["blockchain"] = request.Blockchain,
                        ["vault_id"] = request.VaultId,
                        ["operation_kore_id"] = operationKoreId,
                        ["lick_signature"] = lickSignature.Signature
                    }
                );

                _logger.LogInformation("[BHB-BANK] Wallet submission broadcast successfully");

                return new BankBroadcastResult
                {
                    Success = true,
                    OperationKoreId = operationKoreId,
                    VaultId = request.VaultId,
                    WalletAddress = request.WalletAddress,
                    Blockchain = request.Blockchain,
                    BankName = "Beautifuler Heavens Bank",
                    UllBroadcastId = ullBroadcast.BroadcastId,
                    BroadcastedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[BHB-BANK] Error broadcasting wallet submission");
                return new BankBroadcastResult
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        public async Task<BankPaymentResult> SubmitPaymentAsync(BankPaymentSubmissionRequest request)
        {
            try
            {
                _logger.LogInformation("[BHB-BANK] Submitting payment: {Amount} {Currency} to {BeneficiaryName}", 
                    request.Amount, request.Currency, request.BeneficiaryName);

                var operationKoreId = Guid.NewGuid().ToString("N").ToUpper();
                var accountDetails = await GetAccountDetailsAsync();

                var pacs008Xml = GeneratePacs008Xml(new BankPacs008Request
                {
                    Amount = request.Amount,
                    Currency = request.Currency,
                    BeneficiaryName = request.BeneficiaryName,
                    BeneficiaryAccount = request.BeneficiaryAccount,
                    BeneficiaryBank = request.BeneficiaryBank,
                    Reference = request.Reference
                }, accountDetails, operationKoreId);

                var lickSignature = await _universalLickService.GenerateEscrowSignatureAsync(
                    operationKoreId,
                    "BHB_PAYMENT_SUBMISSION",
                    "bhb-bank-service"
                );

                var ullBroadcast = await _ullBroadcastService.BroadcastAccountRegistrationAsync(
                    operationKoreId,
                    "BHB_PAYMENT_SUBMISSION",
                    new Dictionary<string, object>
                    {
                        ["bank_name"] = "Beautifuler Heavens Bank",
                        ["debtor_account"] = accountDetails.AccountNumber,
                        ["creditor_account"] = request.BeneficiaryAccount,
                        ["amount"] = request.Amount,
                        ["currency"] = request.Currency,
                        ["operation_kore_id"] = operationKoreId,
                        ["lick_signature"] = lickSignature.Signature
                    }
                );

                _logger.LogInformation("[BHB-BANK] Payment submitted successfully");

                return new BankPaymentResult
                {
                    Success = true,
                    OperationKoreId = operationKoreId,
                    TransactionReference = operationKoreId,
                    BankName = "Beautifuler Heavens Bank",
                    DebtorAccount = accountDetails.AccountNumber,
                    CreditorAccount = request.BeneficiaryAccount,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Pacs008Message = pacs008Xml,
                    UllBroadcastId = ullBroadcast.BroadcastId,
                    Status = "SUBMITTED",
                    SubmittedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[BHB-BANK] Error submitting payment");
                return new BankPaymentResult
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        private async Task<BhbAccountDetails> GetAccountDetailsAsync()
        {
            var accountNumber = _configuration["BHB_ACCOUNT_NUMBER"] ?? "BHB-INSTITUTIONAL-ACCOUNT";
            var routingNumber = _configuration["BHB_ROUTING_NUMBER"] ?? "BHB-ROUTING";
            var swiftCode = _configuration["BHB_SWIFT_CODE"] ?? "BHBBUS33";
            var accountName = _configuration["BHB_ACCOUNT_NAME"] ?? "Beautifuler Heavens Bank Institutional Account";

            return await Task.FromResult(new BhbAccountDetails
            {
                AccountNumber = accountNumber,
                RoutingNumber = routingNumber,
                SwiftCode = swiftCode,
                AccountName = accountName
            });
        }

        private string GeneratePacs008Xml(BankPacs008Request request, BhbAccountDetails accountDetails, string operationKoreId)
        {
            var doc = new XDocument(
                new XElement("Document",
                    new XAttribute("xmlns", "urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08"),
                    new XElement("FIToFICstmrCdtTrf",
                        new XElement("GrpHdr",
                            new XElement("MsgId", operationKoreId),
                            new XElement("CreDtTm", DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ss")),
                            new XElement("NbOfTxs", "1"),
                            new XElement("SttlmInf",
                                new XElement("SttlmMtd", "CLRG")
                            )
                        ),
                        new XElement("CdtTrfTxInf",
                            new XElement("PmtId",
                                new XElement("InstrId", operationKoreId),
                                new XElement("EndToEndId", operationKoreId)
                            ),
                            new XElement("IntrBkSttlmAmt",
                                new XAttribute("Ccy", request.Currency),
                                request.Amount.ToString("F2")
                            ),
                            new XElement("Dbtr",
                                new XElement("Nm", accountDetails.AccountName)
                            ),
                            new XElement("DbtrAcct",
                                new XElement("Id",
                                    new XElement("Othr",
                                        new XElement("Id", accountDetails.AccountNumber)
                                    )
                                )
                            ),
                            new XElement("DbtrAgt",
                                new XElement("FinInstnId",
                                    new XElement("BICFI", accountDetails.SwiftCode)
                                )
                            ),
                            new XElement("Cdtr",
                                new XElement("Nm", request.BeneficiaryName)
                            ),
                            new XElement("CdtrAcct",
                                new XElement("Id",
                                    new XElement("Othr",
                                        new XElement("Id", request.BeneficiaryAccount)
                                    )
                                )
                            ),
                            new XElement("RmtInf",
                                new XElement("Ustrd", request.Reference ?? "Payment from Beautifuler Heavens Bank")
                            )
                        )
                    )
                )
            );

            return doc.ToString();
        }
    }

    public class BhbAccountDetails
    {
        public string AccountNumber { get; set; } = string.Empty;
        public string RoutingNumber { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string AccountName { get; set; } = string.Empty;
    }
}
