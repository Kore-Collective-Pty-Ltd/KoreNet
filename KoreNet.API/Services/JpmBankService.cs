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
    public interface IJpmBankService
    {
        Task<BankVaultCreationResult> CreateVaultAsync(BankVaultCreationRequest request);
        Task<BankLiquidityPullResult> PullLiquidityAsync(BankLiquidityPullRequest request);
        Task<BankPacs008Result> GeneratePacs008MessageAsync(BankPacs008Request request);
        Task<BankBroadcastResult> BroadcastWalletSubmissionAsync(BankBroadcastRequest request);
        Task<BankPaymentResult> SubmitPaymentAsync(BankPaymentSubmissionRequest request);
    }

    public class JpmBankService : IJpmBankService
    {
        private readonly IVaultHandler _vaultHandler;
        private readonly IUniversalLickService _universalLickService;
        private readonly IULLBroadcastService _ullBroadcastService;
        private readonly IWelcomePackGenerator _welcomePackGenerator;
        private readonly ILogger<JpmBankService> _logger;
        private readonly IConfiguration _configuration;

        public JpmBankService(
            IVaultHandler vaultHandler,
            IUniversalLickService universalLickService,
            IULLBroadcastService ullBroadcastService,
            IWelcomePackGenerator welcomePackGenerator,
            IConfiguration configuration,
            ILogger<JpmBankService> logger)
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
                _logger.LogInformation("[JPM-CHASE] Creating vault for JPMorgan Chase with initial balance {InitialBalance}", request.InitialBalance);

                var operationKoreId = Guid.NewGuid().ToString("N").ToUpper();

                var accountDetails = await GetAccountDetailsAsync();

                var vaultResult = await _vaultHandler.CreatePayLockXVaultAsync(
                    ownerId: "JPM_CHASE_INSTITUTIONAL",
                    initialBalance: request.InitialBalance,
                    currency: request.Currency ?? "USD"
                );

                var bankPairingRequest = new BankAccountPairingRequest
                {
                    VaultId = vaultResult.VaultId,
                    BankName = "JPMorgan Chase Bank N.A.",
                    AccountNumber = accountDetails.AccountNumber,
                    RoutingNumber = accountDetails.RoutingNumber,
                    SwiftCode = accountDetails.SwiftCode,
                    AccountHolder = accountDetails.AccountName,
                    AccountType = "institutional"
                };

                var pairingId = await _vaultHandler.PairBankAccountAsync(vaultResult.VaultId, bankPairingRequest);

                var lickSignature = await _universalLickService.GenerateEscrowSignatureAsync(
                    vaultResult.VaultId,
                    "JPM_VAULT_CREATION",
                    "jpm-bank-service"
                );

                var ullBroadcast = await _ullBroadcastService.BroadcastAccountRegistrationAsync(
                    vaultResult.VaultId,
                    "JPM_VAULT_REGISTRATION",
                    new Dictionary<string, object>
                    {
                        ["bank_name"] = "JPMorgan Chase Bank N.A.",
                        ["account_number"] = accountDetails.AccountNumber,
                        ["swift_code"] = accountDetails.SwiftCode,
                        ["vault_id"] = vaultResult.VaultId,
                        ["operation_kore_id"] = operationKoreId,
                        ["lick_signature"] = lickSignature.Signature
                    }
                );

                _logger.LogInformation("[JPM-CHASE] Vault created successfully: {VaultId}", vaultResult.VaultId);

                return new BankVaultCreationResult
                {
                    Success = true,
                    OperationKoreId = operationKoreId,
                    VaultId = vaultResult.VaultId,
                    BankName = "JPMorgan Chase Bank N.A.",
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
                _logger.LogError(ex, "[JPM-CHASE] Error creating vault");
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
                _logger.LogInformation("[JPM-CHASE] Pulling liquidity: {Amount} {Currency}", request.Amount, request.Currency);

                var operationKoreId = Guid.NewGuid().ToString("N").ToUpper();
                var accountDetails = await GetAccountDetailsAsync();

                var currentBalance = await _vaultHandler.GetBalanceAsync(request.VaultId);

                var newBalance = currentBalance + request.Amount;
                await _vaultHandler.UpdateBalanceAsync(request.VaultId, newBalance, request.Currency);

                var lickSignature = await _universalLickService.GenerateEscrowSignatureAsync(
                    request.VaultId,
                    "JPM_LIQUIDITY_PULL",
                    "jpm-bank-service"
                );

                var ullBroadcast = await _ullBroadcastService.BroadcastAccountRegistrationAsync(
                    request.VaultId,
                    "JPM_LIQUIDITY_PULL",
                    new Dictionary<string, object>
                    {
                        ["bank_name"] = "JPMorgan Chase Bank N.A.",
                        ["account_number"] = accountDetails.AccountNumber,
                        ["amount"] = request.Amount,
                        ["currency"] = request.Currency,
                        ["vault_id"] = request.VaultId,
                        ["operation_kore_id"] = operationKoreId,
                        ["lick_signature"] = lickSignature.Signature
                    }
                );

                _logger.LogInformation("[JPM-CHASE] Liquidity pulled successfully: {Amount} {Currency}", request.Amount, request.Currency);

                return new BankLiquidityPullResult
                {
                    Success = true,
                    OperationKoreId = operationKoreId,
                    VaultId = request.VaultId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    PreviousBalance = currentBalance,
                    NewBalance = newBalance,
                    BankName = "JPMorgan Chase Bank N.A.",
                    AccountNumber = accountDetails.AccountNumber,
                    UllBroadcastId = ullBroadcast.BroadcastId,
                    Timestamp = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[JPM-CHASE] Error pulling liquidity");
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
                _logger.LogInformation("[JPM-CHASE] Generating PACS008 message for {Amount} {Currency}", request.Amount, request.Currency);

                var operationKoreId = Guid.NewGuid().ToString("N").ToUpper();
                var accountDetails = await GetAccountDetailsAsync();

                var pacs008Xml = GeneratePacs008Xml(request, accountDetails, operationKoreId);

                _logger.LogInformation("[JPM-CHASE] PACS008 message generated successfully");

                return new BankPacs008Result
                {
                    Success = true,
                    OperationKoreId = operationKoreId,
                    Pacs008Message = pacs008Xml,
                    BankName = "JPMorgan Chase Bank N.A.",
                    DebtorAccount = accountDetails.AccountNumber,
                    CreditorAccount = request.BeneficiaryAccount,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    GeneratedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[JPM-CHASE] Error generating PACS008 message");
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
                _logger.LogInformation("[JPM-CHASE] Broadcasting wallet submission for vault {VaultId}", request.VaultId);

                var operationKoreId = Guid.NewGuid().ToString("N").ToUpper();
                var accountDetails = await GetAccountDetailsAsync();

                var lickSignature = await _universalLickService.GenerateEscrowSignatureAsync(
                    request.VaultId,
                    "JPM_WALLET_BROADCAST",
                    "jpm-bank-service"
                );

                var ullBroadcast = await _ullBroadcastService.BroadcastAccountRegistrationAsync(
                    request.VaultId,
                    "JPM_WALLET_SUBMISSION",
                    new Dictionary<string, object>
                    {
                        ["bank_name"] = "JPMorgan Chase Bank N.A.",
                        ["account_number"] = accountDetails.AccountNumber,
                        ["wallet_address"] = request.WalletAddress,
                        ["blockchain"] = request.Blockchain,
                        ["vault_id"] = request.VaultId,
                        ["operation_kore_id"] = operationKoreId,
                        ["lick_signature"] = lickSignature.Signature
                    }
                );

                _logger.LogInformation("[JPM-CHASE] Wallet submission broadcast successfully");

                return new BankBroadcastResult
                {
                    Success = true,
                    OperationKoreId = operationKoreId,
                    VaultId = request.VaultId,
                    WalletAddress = request.WalletAddress,
                    Blockchain = request.Blockchain,
                    BankName = "JPMorgan Chase Bank N.A.",
                    UllBroadcastId = ullBroadcast.BroadcastId,
                    BroadcastedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[JPM-CHASE] Error broadcasting wallet submission");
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
                _logger.LogInformation("[JPM-CHASE] Submitting payment: {Amount} {Currency} to {BeneficiaryName}", 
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
                    "JPM_PAYMENT_SUBMISSION",
                    "jpm-bank-service"
                );

                var ullBroadcast = await _ullBroadcastService.BroadcastAccountRegistrationAsync(
                    operationKoreId,
                    "JPM_PAYMENT_SUBMISSION",
                    new Dictionary<string, object>
                    {
                        ["bank_name"] = "JPMorgan Chase Bank N.A.",
                        ["debtor_account"] = accountDetails.AccountNumber,
                        ["creditor_account"] = request.BeneficiaryAccount,
                        ["amount"] = request.Amount,
                        ["currency"] = request.Currency,
                        ["operation_kore_id"] = operationKoreId,
                        ["lick_signature"] = lickSignature.Signature
                    }
                );

                _logger.LogInformation("[JPM-CHASE] Payment submitted successfully");

                return new BankPaymentResult
                {
                    Success = true,
                    OperationKoreId = operationKoreId,
                    TransactionReference = operationKoreId,
                    BankName = "JPMorgan Chase Bank N.A.",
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
                _logger.LogError(ex, "[JPM-CHASE] Error submitting payment");
                return new BankPaymentResult
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        private async Task<JpmAccountDetails> GetAccountDetailsAsync()
        {
            var accountNumber = _configuration["JPM_ACCOUNT_NUMBER"] ?? "JPM-INSTITUTIONAL-ACCOUNT";
            var routingNumber = _configuration["JPM_ROUTING_NUMBER"] ?? "021000021";
            var swiftCode = _configuration["JPM_SWIFT_CODE"] ?? "CHASUS33";
            var accountName = _configuration["JPM_ACCOUNT_NAME"] ?? "JPMorgan Chase Institutional Account";

            return await Task.FromResult(new JpmAccountDetails
            {
                AccountNumber = accountNumber,
                RoutingNumber = routingNumber,
                SwiftCode = swiftCode,
                AccountName = accountName
            });
        }

        private string GeneratePacs008Xml(BankPacs008Request request, JpmAccountDetails accountDetails, string operationKoreId)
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
                                new XElement("Ustrd", request.Reference ?? "Payment from JPMorgan Chase")
                            )
                        )
                    )
                )
            );

            return doc.ToString();
        }
    }

    public class JpmAccountDetails
    {
        public string AccountNumber { get; set; } = string.Empty;
        public string RoutingNumber { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string AccountName { get; set; } = string.Empty;
    }
}
