using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using Common.Fabric.Services;
using KoreNet.API.Handlers;
using KoreNet.API.Models;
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

        public BhbBankService(
            IVaultHandler vaultHandler,
            IUniversalLickService universalLickService,
            IULLBroadcastService ullBroadcastService,
            IWelcomePackGenerator welcomePackGenerator,
            ILogger<BhbBankService> logger)
        {
            _vaultHandler = vaultHandler;
            _universalLickService = universalLickService;
            _ullBroadcastService = ullBroadcastService;
            _welcomePackGenerator = welcomePackGenerator;
            _logger = logger;
        }

        public async Task<BankVaultCreationResult> CreateVaultAsync(BankVaultCreationRequest request)
        {
            try
            {
                _logger.LogInformation("[BHB-BANK] Creating institutional vault for Beautifuler Heavens Bank");

                var accountDetails = await GetAccountDetailsAsync();
                
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

                // Create institutional vault with Beautifuler Heavens Bank pairing - use double for amounts
                var vaultResult = await _vaultHandler.CreateInstitutionalVaultAsync(
                    ownerId: "BHB-BANK",
                    initialBalance: (double)request.InitialBalance,
                    vaultType: "institutional_bank_vault",
                    jurisdiction: "USA",
                    weeklyLimit: (double)(request.WeeklyLimit ?? 1000000000m),
                    authorizedSigners: request.AuthorizedSigners?.ToArray() ?? new[] { "General Benjii", "BW Maiden" },
                    multiSigThreshold: 2,
                    regulatoryComplianceLevel: "FDIC_INSURED"
                );

                // Pair vault with Beautifuler Heavens Bank account using actual properties
                var bankPairingRequest = new BankAccountPairingRequest
                {
                    VaultId = vaultResult.VaultId,
                    BankAccountId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    BankName = "Beautifuler Heavens Bank",
                    SwiftCode = accountDetails.SwiftCode,
                    AccountNumber = accountDetails.AccountNumber,
                    BranchCode = accountDetails.RoutingNumber,
                    AccountHolder = accountDetails.AccountName,
                    AccountType = "business"
                };

                var pairingId = await _vaultHandler.PairBankAccountAsync(vaultResult.VaultId, bankPairingRequest);

                // Generate LICK signature for vault operation
                var lickSignature = await _universalLickService.GenerateEscrowSignatureAsync(
                    vaultResult.VaultId,
                    "NVC_VAULT_CREATION",
                    "nvc-trust-bank-service"
                );

                // Broadcast vault creation to ULL
                var ullBroadcast = await _ullBroadcastService.BroadcastAccountRegistrationAsync(
                    vaultResult.VaultId,
                    "NVC_VAULT_REGISTRATION",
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

                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

                // Update vault balance
                await _vaultHandler.UpdateBalanceAsync(request.VaultId, (double)request.Amount);

                // Generate LICK signature
                var lickSignature = await _universalLickService.GenerateEscrowSignatureAsync(
                    request.VaultId,
                    "NVC_LIQUIDITY_PULL",
                    "nvc-trust-bank-service"
                );

                // Broadcast to ULL
                await _ullBroadcastService.BroadcastAccountRegistrationAsync(
                    request.VaultId,
                    "NVC_LIQUIDITY_OPERATION",
                    new Dictionary<string, object>
                    {
                        ["operation_type"] = "PULL",
                        ["amount"] = request.Amount,
                        ["currency"] = request.Currency,
                        ["operation_kore_id"] = operationKoreId
                    }
                );

                _logger.LogInformation("[BHB-BANK] Liquidity pull completed: {OperationKoreId}", operationKoreId);

                return new BankLiquidityPullResult
                {
                    Success = true,
                    OperationKoreId = operationKoreId,
                    VaultId = request.VaultId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    TransactionId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    Status = "COMPLETED",
                    CompletedAt = DateTime.UtcNow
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
                _logger.LogInformation("[BHB-BANK] Generating PACS.008 message");

                var accountDetails = await GetAccountDetailsAsync();
                var messageId = $"NVC{DateTime.UtcNow:yyyyMMddHHmmss}";
                var pacs008Xml = GeneratePacs008Xml(request, accountDetails, messageId);

                return new BankPacs008Result
                {
                    Success = true,
                    MessageId = messageId,
                    Pacs008Xml = pacs008Xml,
                    GeneratedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[BHB-BANK] Error generating PACS.008");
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
                _logger.LogInformation("[BHB-BANK] Broadcasting wallet submission");

                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

                var broadcastData = new Dictionary<string, object>
                {
                    ["vault_id"] = request.VaultId,
                    ["wallet_address"] = request.WalletAddress,
                    ["blockchain"] = request.Blockchain ?? "ethereum",
                    ["timestamp"] = DateTime.UtcNow
                };

                var ullBroadcast = await _ullBroadcastService.BroadcastAccountRegistrationAsync(
                    request.VaultId,
                    "NVC_WALLET_SUBMISSION",
                    broadcastData
                );

                return new BankBroadcastResult
                {
                    Success = true,
                    OperationKoreId = operationKoreId,
                    BroadcastId = ullBroadcast.BroadcastId,
                    Status = "BROADCASTED",
                    BroadcastedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[BHB-BANK] Error broadcasting wallet");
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
                _logger.LogInformation("[BHB-BANK] Submitting payment: {Amount} {Currency}", request.Amount, request.Currency);

                var accountDetails = await GetAccountDetailsAsync();
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

                // Generate PACS.008 for payment
                var pacs008 = await GeneratePacs008MessageAsync(new BankPacs008Request
                {
                    Amount = request.Amount,
                    Currency = request.Currency,
                    BeneficiaryName = request.BeneficiaryName,
                    BeneficiaryAccount = request.BeneficiaryAccount,
                    BeneficiaryBank = request.BeneficiaryBank,
                    Reference = request.Reference
                });

                // Generate LICK signature
                var lickSignature = await _universalLickService.GenerateEscrowSignatureAsync(
                    operationKoreId,
                    "NVC_PAYMENT_SUBMISSION",
                    "nvc-trust-bank-service"
                );

                // Broadcast to ULL
                await _ullBroadcastService.BroadcastAccountRegistrationAsync(
                    operationKoreId,
                    "NVC_PAYMENT_EXECUTION",
                    new Dictionary<string, object>
                    {
                        ["amount"] = request.Amount,
                        ["currency"] = request.Currency,
                        ["beneficiary_account"] = request.BeneficiaryAccount,
                        ["pacs008_message_id"] = pacs008.MessageId
                    }
                );

                return new BankPaymentResult
                {
                    Success = true,
                    OperationKoreId = operationKoreId,
                    PaymentId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    Pacs008MessageId = pacs008.MessageId,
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
            try
            {
                var keyVaultUrl = "https://koreconfigsa.vault.azure.net/";
                var credential = new DefaultAzureCredential();
                var client = new SecretClient(new Uri(keyVaultUrl), credential);

                // Fetch Beautifuler Heavens Bank account details from Azure Key Vault
                var accountNumber = await client.GetSecretAsync("BHB-ACCOUNT-NUMBER");
                var routingNumber = await client.GetSecretAsync("BHB-ROUTING-NUMBER");
                var swiftCode = await client.GetSecretAsync("BHB-SWIFT-CODE");
                var accountName = await client.GetSecretAsync("BHB-ACCOUNT-NAME");

                return new BhbAccountDetails
                {
                    AccountNumber = accountNumber.Value.Value,
                    RoutingNumber = routingNumber.Value.Value,
                    SwiftCode = swiftCode.Value.Value,
                    AccountName = accountName.Value.Value,
                    AccountType = "Business Checking"
                };
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "[BHB-BANK] Could not fetch account details from Key Vault, using defaults");
                
                // Fallback to environment variables or defaults
                return new BhbAccountDetails
                {
                    AccountNumber = Environment.GetEnvironmentVariable("BHB_ACCOUNT_NUMBER") ?? "BHB-ACCOUNT-PENDING",
                    RoutingNumber = Environment.GetEnvironmentVariable("BHB_ROUTING_NUMBER") ?? "BHB-ROUTING-PENDING",
                    SwiftCode = Environment.GetEnvironmentVariable("BHB_SWIFT_CODE") ?? "NVCBUS33",
                    AccountName = Environment.GetEnvironmentVariable("BHB_ACCOUNT_NAME") ?? "Beautifuler Heavens Bank Corporate Account",
                    AccountType = "Business Checking"
                };
            }
        }

        private string GeneratePacs008Xml(BankPacs008Request request, BhbAccountDetails accountDetails, string messageId)
        {
            return $@"<?xml version=""1.0"" encoding=""UTF-8""?>
<Document xmlns=""urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08"">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{messageId}</MsgId>
      <CreDtTm>{DateTime.UtcNow:yyyy-MM-ddTHH:mm:ss}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf>
        <SttlmMtd>CLRG</SttlmMtd>
      </SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{messageId}-001</InstrId>
        <EndToEndId>{request.Reference ?? messageId}</EndToEndId>
      </PmtId>
      <IntrBkSttlmAmt Ccy=""{request.Currency}"">{request.Amount}</IntrBkSttlmAmt>
      <Dbtr>
        <Nm>{accountDetails.AccountName}</Nm>
      </Dbtr>
      <DbtrAcct>
        <Id>
          <Othr>
            <Id>{accountDetails.AccountNumber}</Id>
          </Othr>
        </Id>
      </DbtrAcct>
      <DbtrAgt>
        <FinInstnId>
          <BIC>{accountDetails.SwiftCode}</BIC>
        </FinInstnId>
      </DbtrAgt>
      <CdtrAgt>
        <FinInstnId>
          <BIC>{request.BeneficiaryBank}</BIC>
        </FinInstnId>
      </CdtrAgt>
      <Cdtr>
        <Nm>{request.BeneficiaryName}</Nm>
      </Cdtr>
      <CdtrAcct>
        <Id>
          <Othr>
            <Id>{request.BeneficiaryAccount}</Id>
          </Othr>
        </Id>
      </CdtrAcct>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>";
        }
    }

    public class BhbAccountDetails
    {
        public string AccountNumber { get; set; } = string.Empty;
        public string RoutingNumber { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string AccountName { get; set; } = string.Empty;
        public string AccountType { get; set; } = string.Empty;
    }
}
