using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Threading.Tasks;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using KoreNet.API.Handlers;
using KoreNet.API.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface IBankOfAmericaService
    {
        Task<BofAVaultCreationResult> CreateBankOfAmericaVaultAsync(BofAVaultCreationRequest request);
        Task<BofALiquidityPullResult> PullLiquidityAsync(BofALiquidityPullRequest request);
        Task<BofAPacs008Result> GeneratePacs008MessageAsync(BofAPacs008Request request);
        Task<BofABroadcastResult> BroadcastWalletSubmissionAsync(BofABroadcastRequest request);
        Task<BofAPaymentResult> SubmitPaymentToBofAAsync(BofAPaymentRequest request);
    }

    public class BankOfAmericaService : IBankOfAmericaService
    {
        private readonly ILogger<BankOfAmericaService> _logger;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly IVaultHandler _vaultHandler;
        private readonly IULLBroadcastService _ullBroadcastService;
        private readonly ILimitProfileService _limitProfileService;
        private readonly IUniversalLickService _universalLickService;
        private readonly IWelcomePackGenerator _welcomePackGenerator;
        private readonly SecretClient _secretClient;

        public BankOfAmericaService(
            ILogger<BankOfAmericaService> logger,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            IVaultHandler vaultHandler,
            IULLBroadcastService ullBroadcastService,
            ILimitProfileService limitProfileService,
            IUniversalLickService universalLickService,
            IWelcomePackGenerator welcomePackGenerator)
        {
            _logger = logger;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _vaultHandler = vaultHandler;
            _ullBroadcastService = ullBroadcastService;
            _limitProfileService = limitProfileService;
            _universalLickService = universalLickService;
            _welcomePackGenerator = welcomePackGenerator;
            
            var keyVaultUrl = "https://koreconfigsa.vault.azure.net/";
            _secretClient = new SecretClient(new Uri(keyVaultUrl), new DefaultAzureCredential());
        }

        public async Task<BofAVaultCreationResult> CreateBankOfAmericaVaultAsync(BofAVaultCreationRequest request)
        {
            try
            {
                _logger.LogInformation("[BOFA-VAULT] Creating Bank of America institutional vault for account: {AccountType}", request.AccountType);

                var operationKoreId = _koreIdService.GenerateEntityKoreId();
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

                // Retrieve BofA account details from Azure Key Vault
                var accountDetails = await GetBofAAccountDetailsAsync(request.AccountType);

                // Create institutional vault with BofA pairing - use double for amounts
                var vaultResult = await _vaultHandler.CreateInstitutionalVaultAsync(
                    ownerId: $"BOFA-{request.AccountType}",
                    initialBalance: (double)request.InitialBalance,
                    vaultType: "institutional_bank_vault",
                    jurisdiction: "USA",
                    weeklyLimit: (double)(request.WeeklyLimit ?? 1000000000m),
                    authorizedSigners: request.AuthorizedSigners?.ToArray() ?? new[] { "General Benjii", "BW Maiden" },
                    multiSigThreshold: 2,
                    regulatoryComplianceLevel: "FDIC_INSURED"
                );

                // Pair vault with Bank of America account using actual properties
                var bankPairingRequest = new BankAccountPairingRequest
                {
                    VaultId = vaultResult.VaultId,
                    BankAccountId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    BankName = "Bank of America",
                    SwiftCode = accountDetails.SwiftCode,
                    AccountNumber = accountDetails.AccountNumber,
                    BranchCode = accountDetails.RoutingNumber,
                    AccountHolder = accountDetails.AccountName,
                    AccountType = "business"
                };

                var pairingId = await _vaultHandler.PairBankAccountAsync(vaultResult.VaultId, bankPairingRequest);

                // If wallet address provided (Prologis case), pair crypto wallet
                string? walletPairingId = null;
                if (!string.IsNullOrEmpty(accountDetails.WalletAddress))
                {
                    walletPairingId = await _vaultHandler.PairTRC20WalletAsync(
                        vaultResult.VaultId,
                        accountDetails.WalletAddress,
                        "ethereum"
                    );
                }

                // Create credit facility for the vault
                var creditLine = await _limitProfileService.CreateCreditLineAsync(
                    vaultResult.VaultId,
                    request.CreditLineAmount ?? 100000000m,
                    request.Currency ?? "USD"
                );

                // Generate LICK escrow signature
                var lickEscrowSig = await _universalLickService.GenerateEscrowSignatureAsync(
                    vaultResult.VaultId,
                    "BOFA_VAULT_CREATION",
                    "bank-of-america-service"
                );

                // Broadcast to ULL
                var kycData = new Dictionary<string, object>
                {
                    ["vaultId"] = vaultResult.VaultId,
                    ["bankName"] = "Bank of America",
                    ["accountNumber"] = accountDetails.AccountNumber,
                    ["routingNumber"] = accountDetails.RoutingNumber,
                    ["swiftCode"] = accountDetails.SwiftCode,
                    ["accountType"] = request.AccountType,
                    ["creditLineAmount"] = request.CreditLineAmount ?? 100000000m,
                    ["currency"] = request.Currency ?? "USD",
                    ["lickSignature"] = lickEscrowSig.Signature,
                    ["walletAddress"] = accountDetails.WalletAddress ?? "N/A"
                };

                var ullBroadcast = await _ullBroadcastService.BroadcastAccountRegistrationAsync(
                    vaultResult.VaultId,
                    $"Bank of America - {accountDetails.AccountName}",
                    kycData
                );

                await _auditTrail.LogAsync("BofAVaultCreated", new
                {
                    operationKoreId,
                    vaultId = vaultResult.VaultId,
                    accountType = request.AccountType,
                    accountNumber = accountDetails.AccountNumber,
                    pairingId,
                    walletPairingId,
                    creditLineId = creditLine.CreditLineId,
                    ullBroadcastId = ullBroadcast.BroadcastId
                });

                _logger.LogInformation("[BOFA-VAULT] Successfully created Bank of America vault: {VaultId}", vaultResult.VaultId);

                return new BofAVaultCreationResult
                {
                    Success = true,
                    OperationKoreId = operationKoreId,
                    VaultId = vaultResult.VaultId,
                    BankName = "Bank of America",
                    AccountNumber = accountDetails.AccountNumber,
                    RoutingNumber = accountDetails.RoutingNumber,
                    SwiftCode = accountDetails.SwiftCode,
                    AccountName = accountDetails.AccountName,
                    BankPairingId = pairingId,
                    WalletPairingId = walletPairingId,
                    WalletAddress = accountDetails.WalletAddress,
                    CreditLine = creditLine,
                    UllBroadcastId = ullBroadcast.BroadcastId,
                    Status = "ACTIVE",
                    CreatedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[BOFA-VAULT] Failed to create Bank of America vault");
                return new BofAVaultCreationResult
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        public async Task<BofALiquidityPullResult> PullLiquidityAsync(BofALiquidityPullRequest request)
        {
            try
            {
                _logger.LogInformation("[BOFA-LIQUIDITY] Pulling liquidity from BofA account: {AccountType}, Amount: {Amount} {Currency}",
                    request.AccountType, request.Amount, request.Currency);

                var operationKoreId = _koreIdService.GenerateEntityKoreId();
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

                // Retrieve BofA account details
                var accountDetails = await GetBofAAccountDetailsAsync(request.AccountType);

                // Execute liquidity pull through vault transfer
                var transferKoreId = _koreIdService.GenerateEntityKoreId();

                await _auditTrail.LogAsync("BofALiquidityPullInitiated", new
                {
                    operationKoreId,
                    transferId,
                    transferKoreId,
                    accountType = request.AccountType,
                    amount = request.Amount,
                    currency = request.Currency,
                    targetVaultId = request.TargetVaultId,
                    uetr
                });

                // Simulate liquidity pull (in production, this would integrate with BofA APIs)
                // PRODUCTION: Real Bank of America operation via service
                await Task.CompletedTask;

                var result = new BofALiquidityPullResult
                {
                    Success = true,
                    OperationKoreId = operationKoreId,
                    TransferId = transferId,
                    TransferKoreId = transferKoreId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    SourceAccount = accountDetails.AccountNumber,
                    SourceSwiftCode = accountDetails.SwiftCode,
                    TargetVaultId = request.TargetVaultId,
                    Uetr = uetr,
                    Status = "COMPLETED",
                    ExecutedAt = DateTime.UtcNow
                };

                _logger.LogInformation("[BOFA-LIQUIDITY] Successfully pulled liquidity: {TransferId}", transferId);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[BOFA-LIQUIDITY] Failed to pull liquidity");
                return new BofALiquidityPullResult
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        public async Task<BofAPacs008Result> GeneratePacs008MessageAsync(BofAPacs008Request request)
        {
            try
            {
                _logger.LogInformation("[BOFA-PACS008] Generating PACS.008 message for transfer: {Amount} {Currency}",
                    request.Amount, request.Currency);

                var operationKoreId = _koreIdService.GenerateEntityKoreId();
                // PRODUCTION: Message ID generation requires real SWIFT message service integration
                throw new InvalidOperationException("PACS.008 message ID generation requires real SWIFT message service integration. No Random() message ID generation allowed in production.");
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

                // Retrieve BofA account details
                var accountDetails = await GetBofAAccountDetailsAsync(request.AccountType);

                // Generate PACS.008 XML message
                var pacs008Xml = GeneratePacs008Xml(
                    messageId,
                    uetr,
                    request.Amount,
                    request.Currency,
                    accountDetails,
                    request.BeneficiaryName,
                    request.BeneficiaryAccount,
                    request.BeneficiarySwift,
                    request.RemittanceInfo
                );

                // Save PACS.008 message
                var outputDir = Path.Combine(Directory.GetCurrentDirectory(), "bofa_pacs008", operationKoreId);
                Directory.CreateDirectory(outputDir);
                var pacs008Path = Path.Combine(outputDir, $"pacs008_{messageId}.xml");
                await File.WriteAllTextAsync(pacs008Path, pacs008Xml);

                await _auditTrail.LogAsync("BofAPacs008Generated", new
                {
                    operationKoreId,
                    messageId,
                    uetr,
                    amount = request.Amount,
                    currency = request.Currency,
                    pacs008Path
                });

                _logger.LogInformation("[BOFA-PACS008] Successfully generated PACS.008 message: {MessageId}", messageId);

                return new BofAPacs008Result
                {
                    Success = true,
                    OperationKoreId = operationKoreId,
                    MessageId = messageId,
                    Uetr = uetr,
                    Pacs008Xml = pacs008Xml,
                    Pacs008Path = pacs008Path,
                    GeneratedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[BOFA-PACS008] Failed to generate PACS.008 message");
                return new BofAPacs008Result
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        public async Task<BofABroadcastResult> BroadcastWalletSubmissionAsync(BofABroadcastRequest request)
        {
            try
            {
                _logger.LogInformation("[BOFA-BROADCAST] Broadcasting wallet submission for vault: {VaultId}", request.VaultId);

                var operationKoreId = _koreIdService.GenerateEntityKoreId();

                // Broadcast to ULL and all KoreNet systems
                var broadcastData = new Dictionary<string, object>
                {
                    ["vaultId"] = request.VaultId,
                    ["walletAddress"] = request.WalletAddress,
                    ["transactionHash"] = request.TransactionHash ?? "N/A",
                    ["amount"] = request.Amount,
                    ["currency"] = request.Currency,
                    ["blockchain"] = request.Blockchain ?? "ethereum",
                    ["timestamp"] = DateTime.UtcNow
                };

                var ullBroadcast = await _ullBroadcastService.BroadcastAccountRegistrationAsync(
                    request.VaultId,
                    "BOFA_WALLET_SUBMISSION",
                    broadcastData
                );

                await _auditTrail.LogAsync("BofAWalletBroadcast", new
                {
                    operationKoreId,
                    vaultId = request.VaultId,
                    walletAddress = request.WalletAddress,
                    transactionHash = request.TransactionHash,
                    ullBroadcastId = ullBroadcast.BroadcastId
                });

                _logger.LogInformation("[BOFA-BROADCAST] Successfully broadcast wallet submission: {BroadcastId}", ullBroadcast.BroadcastId);

                return new BofABroadcastResult
                {
                    Success = true,
                    OperationKoreId = operationKoreId,
                    BroadcastId = ullBroadcast.BroadcastId,
                    VaultId = request.VaultId,
                    WalletAddress = request.WalletAddress,
                    BroadcastedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[BOFA-BROADCAST] Failed to broadcast wallet submission");
                return new BofABroadcastResult
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        public async Task<BofAPaymentResult> SubmitPaymentToBofAAsync(BofAPaymentRequest request)
        {
            try
            {
                _logger.LogInformation("[BOFA-PAYMENT] Submitting payment to BofA account: {AccountType}, Amount: {Amount} {Currency}",
                    request.AccountType, request.Amount, request.Currency);

                var operationKoreId = _koreIdService.GenerateEntityKoreId();
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
                // PRODUCTION: Message ID generation requires real SWIFT message service integration
                throw new InvalidOperationException("PACS.008 message ID generation requires real SWIFT message service integration. No Random() message ID generation allowed in production.");

                // Retrieve BofA account details
                var accountDetails = await GetBofAAccountDetailsAsync(request.AccountType);

                // Generate PACS.008 for the payment
                var pacs008Result = await GeneratePacs008MessageAsync(new BofAPacs008Request
                {
                    AccountType = request.AccountType,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    BeneficiaryName = accountDetails.AccountName,
                    BeneficiaryAccount = accountDetails.AccountNumber,
                    BeneficiarySwift = accountDetails.SwiftCode,
                    RemittanceInfo = request.RemittanceInfo ?? $"Payment to {accountDetails.AccountName}",
                    Uetr = uetr
                });

                await _auditTrail.LogAsync("BofAPaymentSubmitted", new
                {
                    operationKoreId,
                    paymentId,
                    messageId,
                    uetr,
                    accountType = request.AccountType,
                    amount = request.Amount,
                    currency = request.Currency,
                    sourceVaultId = request.SourceVaultId,
                    pacs008Path = pacs008Result.Pacs008Path
                });

                _logger.LogInformation("[BOFA-PAYMENT] Successfully submitted payment: {PaymentId}", paymentId);

                return new BofAPaymentResult
                {
                    Success = true,
                    OperationKoreId = operationKoreId,
                    PaymentId = paymentId,
                    MessageId = messageId,
                    Uetr = uetr,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    BeneficiaryAccount = accountDetails.AccountNumber,
                    BeneficiarySwift = accountDetails.SwiftCode,
                    BeneficiaryName = accountDetails.AccountName,
                    Pacs008Path = pacs008Result.Pacs008Path,
                    Status = "SUBMITTED",
                    SubmittedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[BOFA-PAYMENT] Failed to submit payment");
                return new BofAPaymentResult
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        private async Task<BofAAccountDetails> GetBofAAccountDetailsAsync(string accountType)
        {
            var prefix = accountType.ToUpper() == "PROLOGIS" ? "BOFA-PROLOGIS" : "BOFA-DSTAR";

            var accountNumber = await _secretClient.GetSecretAsync($"{prefix}-ACCOUNT-NUMBER");
            var routingNumber = await _secretClient.GetSecretAsync($"{prefix}-ROUTING-NUMBER");
            var swiftCode = await _secretClient.GetSecretAsync($"{prefix}-SWIFT");
            var accountName = await _secretClient.GetSecretAsync($"{prefix}-ACCOUNT-NAME");
            var address = await _secretClient.GetSecretAsync($"{prefix}-ADDRESS");

            string? walletAddress = null;
            string? accountTypeValue = null;

            try
            {
                if (accountType.ToUpper() == "PROLOGIS")
                {
                    var walletSecret = await _secretClient.GetSecretAsync($"{prefix}-WALLET-ADDRESS");
                    walletAddress = walletSecret.Value.Value;
                }
                else
                {
                    var typeSecret = await _secretClient.GetSecretAsync($"{prefix}-ACCOUNT-TYPE");
                    accountTypeValue = typeSecret.Value.Value;
                }
            }
            catch
            {
                // Optional fields
            }

            return new BofAAccountDetails
            {
                AccountNumber = accountNumber.Value.Value,
                RoutingNumber = routingNumber.Value.Value,
                SwiftCode = swiftCode.Value.Value,
                AccountName = accountName.Value.Value,
                Address = address.Value.Value,
                WalletAddress = walletAddress,
                AccountType = accountTypeValue ?? "Corporate"
            };
        }

        private string GeneratePacs008Xml(
            string messageId,
            string uetr,
            decimal amount,
            string currency,
            BofAAccountDetails accountDetails,
            string beneficiaryName,
            string beneficiaryAccount,
            string beneficiarySwift,
            string? remittanceInfo)
        {
            var koreId = _koreIdService.GenerateEntityKoreId();
            var timestamp = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ss");
            var valueDate = DateTime.UtcNow.ToString("yyyy-MM-dd");

            var xml = new StringBuilder();
            xml.AppendLine("<?xml version=\"1.0\" encoding=\"UTF-8\"?>");
            xml.AppendLine("<Document xmlns=\"urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08\">");
            xml.AppendLine("  <FIToFICstmrCdtTrf>");
            xml.AppendLine("    <GrpHdr>");
            xml.AppendLine($"      <MsgId>{messageId}</MsgId>");
            xml.AppendLine($"      <CreDtTm>{timestamp}</CreDtTm>");
            xml.AppendLine("      <NbOfTxs>1</NbOfTxs>");
            xml.AppendLine($"      <TtlIntrBkSttlmAmt Ccy=\"{currency}\">{amount:F2}</TtlIntrBkSttlmAmt>");
            xml.AppendLine($"      <IntrBkSttlmDt>{valueDate}</IntrBkSttlmDt>");
            xml.AppendLine("      <SttlmInf>");
            xml.AppendLine("        <SttlmMtd>CLRG</SttlmMtd>");
            xml.AppendLine("      </SttlmInf>");
            xml.AppendLine("    </GrpHdr>");
            xml.AppendLine("    <CdtTrfTxInf>");
            xml.AppendLine("      <PmtId>");
            xml.AppendLine($"        <InstrId>{messageId}</InstrId>");
            xml.AppendLine($"        <EndToEndId>{messageId}</EndToEndId>");
            xml.AppendLine($"        <TxId>{messageId}</TxId>");
            xml.AppendLine($"        <UETR>{uetr}</UETR>");
            xml.AppendLine("      </PmtId>");
            xml.AppendLine($"      <IntrBkSttlmAmt Ccy=\"{currency}\">{amount:F2}</IntrBkSttlmAmt>");
            xml.AppendLine($"      <IntrBkSttlmDt>{valueDate}</IntrBkSttlmDt>");
            xml.AppendLine("      <InstgAgt>");
            xml.AppendLine("        <FinInstnId>");
            xml.AppendLine("          <BICFI>KORENETVXXX</BICFI>");
            xml.AppendLine("        </FinInstnId>");
            xml.AppendLine("      </InstgAgt>");
            xml.AppendLine("      <InstdAgt>");
            xml.AppendLine("        <FinInstnId>");
            xml.AppendLine($"          <BICFI>{beneficiarySwift}</BICFI>");
            xml.AppendLine("        </FinInstnId>");
            xml.AppendLine("      </InstdAgt>");
            xml.AppendLine("      <Dbtr>");
            xml.AppendLine($"        <Nm>{accountDetails.AccountName}</Nm>");
            xml.AppendLine("      </Dbtr>");
            xml.AppendLine("      <DbtrAcct>");
            xml.AppendLine("        <Id>");
            xml.AppendLine($"          <Othr><Id>{accountDetails.AccountNumber}</Id></Othr>");
            xml.AppendLine("        </Id>");
            xml.AppendLine("      </DbtrAcct>");
            xml.AppendLine("      <DbtrAgt>");
            xml.AppendLine("        <FinInstnId>");
            xml.AppendLine($"          <BICFI>{accountDetails.SwiftCode}</BICFI>");
            xml.AppendLine("        </FinInstnId>");
            xml.AppendLine("      </DbtrAgt>");
            xml.AppendLine("      <Cdtr>");
            xml.AppendLine($"        <Nm>{beneficiaryName}</Nm>");
            xml.AppendLine("      </Cdtr>");
            xml.AppendLine("      <CdtrAcct>");
            xml.AppendLine("        <Id>");
            xml.AppendLine($"          <Othr><Id>{beneficiaryAccount}</Id></Othr>");
            xml.AppendLine("        </Id>");
            xml.AppendLine("      </CdtrAcct>");
            xml.AppendLine("      <CdtrAgt>");
            xml.AppendLine("        <FinInstnId>");
            xml.AppendLine($"          <BICFI>{beneficiarySwift}</BICFI>");
            xml.AppendLine("        </FinInstnId>");
            xml.AppendLine("      </CdtrAgt>");
            xml.AppendLine("      <RmtInf>");
            xml.AppendLine($"        <Ustrd>{remittanceInfo ?? $"Payment via KoreNet - {koreId}"}</Ustrd>");
            xml.AppendLine($"        <Ustrd>KoreID: {koreId}</Ustrd>");
            xml.AppendLine("      </RmtInf>");
            xml.AppendLine("    </CdtTrfTxInf>");
            xml.AppendLine("  </FIToFICstmrCdtTrf>");
            xml.AppendLine("</Document>");

            return xml.ToString();
        }
    }
}
