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
    public interface IBarclaysBankService
    {
        Task<BankVaultCreationResult> CreateVaultAsync(BankVaultCreationRequest request);
        Task<BankLiquidityPullResult> PullLiquidityAsync(BankLiquidityPullRequest request);
        Task<BankPacs008Result> GeneratePacs008MessageAsync(BankPacs008Request request);
        Task<BankBroadcastResult> BroadcastWalletSubmissionAsync(BankBroadcastRequest request);
        Task<BankPaymentResult> SubmitPaymentAsync(BankPaymentSubmissionRequest request);
    }

    public class BarclaysBankService : IBarclaysBankService
    {
        private readonly IVaultHandler _vaultHandler;
        private readonly IUniversalLickService _universalLickService;
        private readonly IULLBroadcastService _ullBroadcastService;
        private readonly IWelcomePackGenerator _welcomePackGenerator;
        private readonly ILogger<BarclaysBankService> _logger;
        private readonly IConfiguration _configuration;

        public BarclaysBankService(
            IVaultHandler vaultHandler,
            IUniversalLickService universalLickService,
            IULLBroadcastService ullBroadcastService,
            IWelcomePackGenerator welcomePackGenerator,
            IConfiguration configuration,
            ILogger<BarclaysBankService> logger)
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
                _logger.LogInformation("[BARCLAYS] Creating vault for Barclays Bank with initial balance {InitialBalance}", request.InitialBalance);

                var operationKoreId = Guid.NewGuid().ToString("N").ToUpper();

                var accountDetails = await GetAccountDetailsAsync();

                var vaultResult = await _vaultHandler.CreatePayLockXVaultAsync(
                    ownerId: "BARCLAYS_INSTITUTIONAL",
                    initialBalance: request.InitialBalance,
                    currency: request.Currency ?? "GBP"
                );

                var bankPairingRequest = new BankAccountPairingRequest
                {
                    VaultId = vaultResult.VaultId,
                    BankName = "Barclays Bank PLC",
                    AccountNumber = accountDetails.AccountNumber,
                    RoutingNumber = accountDetails.SortCode,
                    SwiftCode = accountDetails.SwiftCode,
                    AccountHolder = accountDetails.AccountName,
                    AccountType = "institutional"
                };

                var pairingId = await _vaultHandler.PairBankAccountAsync(vaultResult.VaultId, bankPairingRequest);

                var lickSignature = await _universalLickService.GenerateEscrowSignatureAsync(
                    vaultResult.VaultId,
                    "BARCLAYS_VAULT_CREATION",
                    "barclays-bank-service"
                );

                var ullBroadcast = await _ullBroadcastService.BroadcastAccountRegistrationAsync(
                    vaultResult.VaultId,
                    "BARCLAYS_VAULT_REGISTRATION",
                    new Dictionary<string, object>
                    {
                        ["bank_name"] = "Barclays Bank PLC",
                        ["account_number"] = accountDetails.AccountNumber,
                        ["swift_code"] = accountDetails.SwiftCode,
                        ["vault_id"] = vaultResult.VaultId,
                        ["operation_kore_id"] = operationKoreId,
                        ["lick_signature"] = lickSignature.Signature
                    }
                );

                _logger.LogInformation("[BARCLAYS] Vault created successfully: {VaultId}", vaultResult.VaultId);

                return new BankVaultCreationResult
                {
                    Success = true,
                    OperationKoreId = operationKoreId,
                    VaultId = vaultResult.VaultId,
                    BankName = "Barclays Bank PLC",
                    AccountNumber = accountDetails.AccountNumber,
                    RoutingNumber = accountDetails.SortCode,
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
                _logger.LogError(ex, "[BARCLAYS] Error creating vault");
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
                _logger.LogInformation("[BARCLAYS] Pulling liquidity: {Amount} {Currency}", request.Amount, request.Currency);

                var operationKoreId = Guid.NewGuid().ToString("N").ToUpper();
                var accountDetails = await GetAccountDetailsAsync();

                var currentBalance = await _vaultHandler.GetBalanceAsync(request.VaultId);

                var newBalance = currentBalance + request.Amount;
                await _vaultHandler.UpdateBalanceAsync(request.VaultId, newBalance, request.Currency);

                var lickSignature = await _universalLickService.GenerateEscrowSignatureAsync(
                    request.VaultId,
                    "BARCLAYS_LIQUIDITY_PULL",
                    "barclays-bank-service"
                );

                var ullBroadcast = await _ullBroadcastService.BroadcastAccountRegistrationAsync(
                    request.VaultId,
                    "BARCLAYS_LIQUIDITY_PULL",
                    new Dictionary<string, object>
                    {
                        ["bank_name"] = "Barclays Bank PLC",
                        ["account_number"] = accountDetails.AccountNumber,
                        ["amount"] = request.Amount,
                        ["currency"] = request.Currency,
                        ["vault_id"] = request.VaultId,
                        ["operation_kore_id"] = operationKoreId,
                        ["lick_signature"] = lickSignature.Signature
                    }
                );

                _logger.LogInformation("[BARCLAYS] Liquidity pulled successfully: {Amount} {Currency}", request.Amount, request.Currency);

                return new BankLiquidityPullResult
                {
                    Success = true,
                    OperationKoreId = operationKoreId,
                    VaultId = request.VaultId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    PreviousBalance = currentBalance,
                    NewBalance = newBalance,
                    BankName = "Barclays Bank PLC",
                    AccountNumber = accountDetails.AccountNumber,
                    UllBroadcastId = ullBroadcast.BroadcastId,
                    Timestamp = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[BARCLAYS] Error pulling liquidity");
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
                _logger.LogInformation("[BARCLAYS] Generating PACS008 message for {Amount} {Currency}", request.Amount, request.Currency);

                var operationKoreId = Guid.NewGuid().ToString("N").ToUpper();
                var accountDetails = await GetAccountDetailsAsync();

                var pacs008Xml = GeneratePacs008Xml(request, accountDetails, operationKoreId);

                _logger.LogInformation("[BARCLAYS] PACS008 message generated successfully");

                return new BankPacs008Result
                {
                    Success = true,
                    OperationKoreId = operationKoreId,
                    Pacs008Message = pacs008Xml,
                    BankName = "Barclays Bank PLC",
                    DebtorAccount = accountDetails.AccountNumber,
                    CreditorAccount = request.BeneficiaryAccount,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    GeneratedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[BARCLAYS] Error generating PACS008 message");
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
                _logger.LogInformation("[BARCLAYS] Broadcasting wallet submission for vault {VaultId}", request.VaultId);

                var operationKoreId = Guid.NewGuid().ToString("N").ToUpper();
                var accountDetails = await GetAccountDetailsAsync();

                var lickSignature = await _universalLickService.GenerateEscrowSignatureAsync(
                    request.VaultId,
                    "BARCLAYS_WALLET_BROADCAST",
                    "barclays-bank-service"
                );

                var ullBroadcast = await _ullBroadcastService.BroadcastAccountRegistrationAsync(
                    request.VaultId,
                    "BARCLAYS_WALLET_SUBMISSION",
                    new Dictionary<string, object>
                    {
                        ["bank_name"] = "Barclays Bank PLC",
                        ["account_number"] = accountDetails.AccountNumber,
                        ["wallet_address"] = request.WalletAddress,
                        ["blockchain"] = request.Blockchain,
                        ["vault_id"] = request.VaultId,
                        ["operation_kore_id"] = operationKoreId,
                        ["lick_signature"] = lickSignature.Signature
                    }
                );

                _logger.LogInformation("[BARCLAYS] Wallet submission broadcast successfully");

                return new BankBroadcastResult
                {
                    Success = true,
                    OperationKoreId = operationKoreId,
                    VaultId = request.VaultId,
                    WalletAddress = request.WalletAddress,
                    Blockchain = request.Blockchain,
                    BankName = "Barclays Bank PLC",
                    UllBroadcastId = ullBroadcast.BroadcastId,
                    BroadcastedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[BARCLAYS] Error broadcasting wallet submission");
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
                _logger.LogInformation("[BARCLAYS] Submitting payment: {Amount} {Currency} to {BeneficiaryName}", 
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
                    "BARCLAYS_PAYMENT_SUBMISSION",
                    "barclays-bank-service"
                );

                var ullBroadcast = await _ullBroadcastService.BroadcastAccountRegistrationAsync(
                    operationKoreId,
                    "BARCLAYS_PAYMENT_SUBMISSION",
                    new Dictionary<string, object>
                    {
                        ["bank_name"] = "Barclays Bank PLC",
                        ["debtor_account"] = accountDetails.AccountNumber,
                        ["creditor_account"] = request.BeneficiaryAccount,
                        ["amount"] = request.Amount,
                        ["currency"] = request.Currency,
                        ["operation_kore_id"] = operationKoreId,
                        ["lick_signature"] = lickSignature.Signature
                    }
                );

                _logger.LogInformation("[BARCLAYS] Payment submitted successfully");

                return new BankPaymentResult
                {
                    Success = true,
                    OperationKoreId = operationKoreId,
                    TransactionReference = operationKoreId,
                    BankName = "Barclays Bank PLC",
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
                _logger.LogError(ex, "[BARCLAYS] Error submitting payment");
                return new BankPaymentResult
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        private async Task<BarclaysAccountDetails> GetAccountDetailsAsync()
        {
            var accountNumber = _configuration["BARCLAYS_ACCOUNT_NUMBER"] ?? "BARCLAYS-INSTITUTIONAL-ACCOUNT";
            var sortCode = _configuration["BARCLAYS_SORT_CODE"] ?? "20-00-00";
            var swiftCode = _configuration["BARCLAYS_SWIFT_CODE"] ?? "BARCGB22";
            var accountName = _configuration["BARCLAYS_ACCOUNT_NAME"] ?? "Barclays Bank Institutional Account";

            return await Task.FromResult(new BarclaysAccountDetails
            {
                AccountNumber = accountNumber,
                SortCode = sortCode,
                SwiftCode = swiftCode,
                AccountName = accountName
            });
        }

        private string GeneratePacs008Xml(BankPacs008Request request, BarclaysAccountDetails accountDetails, string operationKoreId)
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
                                new XElement("Ustrd", request.Reference ?? "Payment from Barclays Bank")
                            )
                        )
                    )
                )
            );

            return doc.ToString();
        }
    }

    public class BarclaysAccountDetails
    {
        public string AccountNumber { get; set; } = string.Empty;
        public string SortCode { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string AccountName { get; set; } = string.Empty;
    }
}
