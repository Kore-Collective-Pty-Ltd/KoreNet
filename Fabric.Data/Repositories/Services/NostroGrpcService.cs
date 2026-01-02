using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Fabric.Data.Protos;
using Grpc.Core;
using Fabric.Data.Repositories;
using Fabric.Data.Entities;
using Common.Fabric.Audit;
using Microsoft.Extensions.Logging;
using Common.Fabric.Services;
using KoreIdType = Common.Fabric.Services.KoreIdType;

namespace Fabric.Data.Services
{
    public class NostroGrpcService : FabricData.FabricDataBase
    {
        private readonly INostroRepository _nostroRepository;
        private readonly IVaultRepository _vaultRepository;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<NostroGrpcService> _logger;
        private readonly IKoreIdService _koreIdService;

        public NostroGrpcService(
            INostroRepository nostroRepository,
            IVaultRepository vaultRepository,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            ILogger<NostroGrpcService> logger)
        {
            _nostroRepository = nostroRepository;
            _vaultRepository = vaultRepository;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _logger = logger;
        }

        public override async Task<ValidateNostroAccountResponse> ValidateNostroAccount(ValidateNostroAccountRequest request, ServerCallContext context)
        {
            try
            {
                _logger.LogInformation("Validating Nostro account for vault {VaultId}", request.VaultId);

                var validationIssues = new List<string>();
                var complianceIssues = new List<string>();

                if (string.IsNullOrWhiteSpace(request.SwiftCode) || request.SwiftCode.Length < 8 || request.SwiftCode.Length > 11)
                {
                    validationIssues.Add("SWIFT code must be 8-11 characters");
                }

                if (string.IsNullOrWhiteSpace(request.AccountNumber))
                {
                    validationIssues.Add("Account number is required");
                }

                if (string.IsNullOrWhiteSpace(request.Currency) || request.Currency.Length != 3)
                {
                    validationIssues.Add("Currency must be a valid 3-character ISO 4217 code");
                }

                if (request.MinimumBalance < 0)
                {
                    validationIssues.Add("Minimum balance cannot be negative");
                }

                if (request.MaximumBalance > 0 && request.MaximumBalance < request.MinimumBalance)
                {
                    validationIssues.Add("Maximum balance must be greater than minimum balance");
                }

                var vaultExists = await _vaultRepository.ExistsAsync(request.VaultId);
                if (!vaultExists)
                {
                    validationIssues.Add($"Vault {request.VaultId} not found");
                }

                var existingAccount = await _nostroRepository.GetByVaultIdAsync(request.VaultId);
                if (existingAccount != null)
                {
                    complianceIssues.Add($"Vault {request.VaultId} already has a Nostro account assigned");
                }

                if (!string.IsNullOrWhiteSpace(request.Jurisdiction))
                {
                    var supportedJurisdictions = new[] { "SARB", "FATF", "BASEL_III", "OFAC", "FCA", "MAS", "FINMA", "BIS" };
                    if (!supportedJurisdictions.Contains(request.Jurisdiction.ToUpper()))
                    {
                        complianceIssues.Add($"Jurisdiction {request.Jurisdiction} is not in the supported list");
                    }
                }


                var nostroAccountId = _koreIdService.GenerateKoreId(KoreIdType.Entity);

                await _auditTrail.LogAsync("NostroAccountValidation", new
                {
                    vaultId = request.VaultId,
                    swiftCode = request.SwiftCode,
                    currency = request.Currency,
                    isValid = validationIssues.Count == 0,
                    isCompliant = complianceIssues.Count == 0
                });

                var response = new ValidateNostroAccountResponse
                {
                    IsValid = validationIssues.Count == 0,
                    IsCompliant = complianceIssues.Count == 0,
                    NostroAccountId = nostroAccountId,
                    Message = validationIssues.Count == 0 && complianceIssues.Count == 0 
                        ? "Nostro account validation successful" 
                        : "Validation failed with issues"
                };

                response.ValidationIssues.AddRange(validationIssues);
                response.ComplianceIssues.AddRange(complianceIssues);

                return response;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating Nostro account for vault {VaultId}", request.VaultId);
                await _auditTrail.LogAsync("NostroAccountValidationError", new { error = ex.Message, vaultId = request.VaultId });
                
                return new ValidateNostroAccountResponse
                {
                    IsValid = false,
                    IsCompliant = false,
                    Message = $"Validation error: {ex.Message}"
                };
            }
        }

        public override async Task<AssignNostroAccountResponse> AssignNostroAccount(AssignNostroAccountRequest request, ServerCallContext context)
        {
            try
            {
                _logger.LogInformation("Assigning Nostro account to vault {VaultId}", request.VaultId);

                var vault = await _vaultRepository.GetByIdAsync(request.VaultId);
                if (vault == null)
                {
                    return new AssignNostroAccountResponse
                    {
                        Success = false,
                        Message = $"Vault {request.VaultId} not found"
                    };
                }

                var existingAccount = await _nostroRepository.GetByVaultIdAsync(request.VaultId);
                if (existingAccount != null)
                {
                    return new AssignNostroAccountResponse
                    {
                        Success = false,
                        Message = $"Vault {request.VaultId} already has a Nostro account assigned"
                    };
                }


                var nostroAccountId = _koreIdService.GenerateKoreId(KoreIdType.Entity);

                var nostroAccount = new NostroAccountEntity
                {
                    NostroAccountId = nostroAccountId,
                    VaultId = request.VaultId,
                    BankName = request.BankName,
                    SwiftCode = request.SwiftCode,
                    AccountNumber = request.AccountNumber,
                    Currency = request.Currency,
                    Jurisdiction = request.Jurisdiction,
                    CurrentBalance = request.InitialBalance,
                    MinimumBalance = request.MinimumBalance,
                    MaximumBalance = request.MaximumBalance,
                    IntermediaryBank = request.IntermediaryBank,
                    IntermediarySwift = request.IntermediarySwift,
                    Status = "ACTIVE",
                    IsActive = true,
                    IsReconciled = true,
                    EnableAutoReconciliation = request.EnableAutoReconciliation,
                    EnableRealTimeSettlement = request.EnableRealTimeSettlement,
                    AuthorizedSigners = string.Join(",", request.AuthorizedSigners),
                    PendingTransactions = 0,
                    PendingAmount = 0,
                    LastReconciliationDate = DateTime.UtcNow,
                    LastTransactionDate = null,
                    CreatedBy = "system"
                };

                await _nostroRepository.CreateAsync(nostroAccount);

                await _auditTrail.LogAsync("NostroAccountAssigned", new
                {
                    nostroAccountId,
                    vaultId = request.VaultId,
                    bankName = request.BankName,
                    swiftCode = request.SwiftCode,
                    currency = request.Currency,
                    initialBalance = request.InitialBalance
                });

                return new AssignNostroAccountResponse
                {
                    Success = true,
                    NostroAccountId = nostroAccountId,
                    VaultId = request.VaultId,
                    BankName = request.BankName,
                    SwiftCode = request.SwiftCode,
                    AccountNumber = request.AccountNumber,
                    Currency = request.Currency,
                    InitialBalance = request.InitialBalance,
                    Status = "ACTIVE",
                    AssignedAt = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ"),
                    Message = "Nostro account assigned successfully"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error assigning Nostro account to vault {VaultId}", request.VaultId);
                await _auditTrail.LogAsync("NostroAccountAssignmentError", new { error = ex.Message, vaultId = request.VaultId });
                
                return new AssignNostroAccountResponse
                {
                    Success = false,
                    Message = $"Assignment error: {ex.Message}"
                };
            }
        }

        public override async Task<GetNostroAccountStatusResponse> GetNostroAccountStatus(GetNostroAccountStatusRequest request, ServerCallContext context)
        {
            try
            {
                _logger.LogInformation("Getting Nostro account status for {NostroAccountId}", request.NostroAccountId);

                NostroAccountEntity account = null;

                if (!string.IsNullOrWhiteSpace(request.NostroAccountId))
                {
                    account = await _nostroRepository.GetByIdAsync(request.NostroAccountId);
                }
                else if (!string.IsNullOrWhiteSpace(request.VaultId))
                {
                    account = await _nostroRepository.GetByVaultIdAsync(request.VaultId);
                }

                if (account == null)
                {
                    return new GetNostroAccountStatusResponse
                    {
                        Success = false,
                        Message = "Nostro account not found"
                    };
                }

                var authorizedSigners = !string.IsNullOrWhiteSpace(account.AuthorizedSigners)
                    ? account.AuthorizedSigners.Split(',', StringSplitOptions.RemoveEmptyEntries)
                    : Array.Empty<string>();

                await _auditTrail.LogAsync("NostroAccountStatusRetrieved", new
                {
                    nostroAccountId = account.NostroAccountId,
                    vaultId = account.VaultId
                });

                var response = new GetNostroAccountStatusResponse
                {
                    Success = true,
                    NostroAccountId = account.NostroAccountId,
                    VaultId = account.VaultId,
                    BankName = account.BankName,
                    SwiftCode = account.SwiftCode,
                    AccountNumber = account.AccountNumber,
                    Currency = account.Currency,
                    CurrentBalance = account.CurrentBalance,
                    MinimumBalance = account.MinimumBalance,
                    MaximumBalance = account.MaximumBalance,
                    Status = account.Status,
                    IsActive = account.IsActive,
                    IsReconciled = account.IsReconciled,
                    LastReconciliationDate = account.LastReconciliationDate?.ToString("yyyy-MM-ddTHH:mm:ssZ") ?? "",
                    LastTransactionDate = account.LastTransactionDate?.ToString("yyyy-MM-ddTHH:mm:ssZ") ?? "",
                    PendingTransactions = account.PendingTransactions,
                    PendingAmount = account.PendingAmount,
                    Message = "Nostro account status retrieved successfully"
                };

                response.AuthorizedSigners.AddRange(authorizedSigners);

                return response;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting Nostro account status for {NostroAccountId}", request.NostroAccountId);
                await _auditTrail.LogAsync("NostroAccountStatusError", new { error = ex.Message, nostroAccountId = request.NostroAccountId });
                
                return new GetNostroAccountStatusResponse
                {
                    Success = false,
                    Message = $"Status retrieval error: {ex.Message}"
                };
            }
        }

        public override async Task<ExecuteNostroFundingDepositResponse> ExecuteNostroFundingDeposit(ExecuteNostroFundingDepositRequest request, ServerCallContext context)
        {
            try
            {
                _logger.LogInformation("Executing Nostro funding deposit from vault {SourceVaultId} to {TargetNostroAccountId}", 
                    request.SourceVaultId, request.TargetNostroAccountId);

                var sourceVault = await _vaultRepository.GetByIdAsync(request.SourceVaultId);
                if (sourceVault == null)
                {
                    return new ExecuteNostroFundingDepositResponse
                    {
                        Success = false,
                        Message = $"Source vault {request.SourceVaultId} not found"
                    };
                }

                var nostroAccount = await _nostroRepository.GetByIdAsync(request.TargetNostroAccountId);
                if (nostroAccount == null)
                {
                    return new ExecuteNostroFundingDepositResponse
                    {
                        Success = false,
                        Message = $"Target Nostro account {request.TargetNostroAccountId} not found"
                    };
                }

                if (sourceVault.Balance < request.Amount)
                {
                    return new ExecuteNostroFundingDepositResponse
                    {
                        Success = false,
                        Message = $"Insufficient balance in vault {request.SourceVaultId}"
                    };
                }
                var transactionId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
                var paymentId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

                var transaction = new NostroTransactionEntity
                {
                    TransactionId = transactionId,
                    PaymentId = paymentId,
                    UETR = uetr,
                    SourceVaultId = request.SourceVaultId,
                    TargetNostroAccountId = request.TargetNostroAccountId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    PaymentReference = request.PaymentReference,
                    PaymentPurpose = request.PaymentPurpose,
                    Status = "COMPLETED",
                    SwiftMT103 = request.GenerateSwiftMt103 ? GenerateMT103Message(request, transactionId, uetr, nostroAccount) : "",
                    PACS008Message = request.GeneratePacs008 ? GeneratePACS008Message(request, transactionId, uetr, nostroAccount) : "",
                    ComprehensivePdfPath = $"/documents/nostro/{transactionId}-comprehensive.pdf",
                    ExecutedAt = DateTime.UtcNow,
                    SettlementDate = request.EnableT0Settlement ? DateTime.UtcNow : DateTime.UtcNow.AddDays(1),
                    Signers = string.Join(",", request.Signers),
                    EnableT0Settlement = request.EnableT0Settlement
                };

                await _nostroRepository.CreateTransactionAsync(transaction);

                sourceVault.Balance -= request.Amount;
                await _vaultRepository.UpdateAsync(sourceVault);

                nostroAccount.CurrentBalance += request.Amount;
                nostroAccount.LastTransactionDate = DateTime.UtcNow;
                await _nostroRepository.UpdateAsync(nostroAccount);

                await _auditTrail.LogAsync("NostroFundingDepositExecuted", new
                {
                    transactionId,
                    paymentId,
                    uetr,
                    sourceVaultId = request.SourceVaultId,
                    targetNostroAccountId = request.TargetNostroAccountId,
                    amount = request.Amount,
                    currency = request.Currency,
                    enableT0Settlement = request.EnableT0Settlement
                });

                return new ExecuteNostroFundingDepositResponse
                {
                    Success = true,
                    TransactionId = transactionId,
                    PaymentId = paymentId,
                    Uetr = uetr,
                    SourceVaultId = request.SourceVaultId,
                    TargetNostroAccountId = request.TargetNostroAccountId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Status = "COMPLETED",
                    SwiftMt103 = transaction.SwiftMT103,
                    Pacs008Message = transaction.PACS008Message,
                    ComprehensivePdfPath = transaction.ComprehensivePdfPath,
                    ExecutedAt = transaction.ExecutedAt.ToString("yyyy-MM-ddTHH:mm:ssZ"),
                    SettlementDate = transaction.SettlementDate.ToString("yyyy-MM-ddTHH:mm:ssZ"),
                    BeneficiaryAccountName = $"{nostroAccount.BankName} Nostro Account",
                    BeneficiaryAccountNumber = nostroAccount.AccountNumber,
                    Message = "Nostro funding deposit executed successfully"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing Nostro funding deposit from vault {SourceVaultId}", request.SourceVaultId);
                await _auditTrail.LogAsync("NostroFundingDepositError", new { error = ex.Message, sourceVaultId = request.SourceVaultId });
                
                return new ExecuteNostroFundingDepositResponse
                {
                    Success = false,
                    Message = $"Funding deposit error: {ex.Message}"
                };
            }
        }

        public override async Task<ActivatePaymentAuthorizationResponse> ActivatePaymentAuthorization(ActivatePaymentAuthorizationRequest request, ServerCallContext context)
        {
            try
            {
                _logger.LogInformation("Activating payment authorization for vault {VaultId} and Nostro account {NostroAccountId}", 
                    request.VaultId, request.NostroAccountId);

                var vaultExists = await _vaultRepository.ExistsAsync(request.VaultId);
                if (!vaultExists)
                {
                    return new ActivatePaymentAuthorizationResponse
                    {
                        Success = false,
                        Message = $"Vault {request.VaultId} not found"
                    };
                }

                var nostroAccount = await _nostroRepository.GetByIdAsync(request.NostroAccountId);
                if (nostroAccount == null)
                {
                    return new ActivatePaymentAuthorizationResponse
                    {
                        Success = false,
                        Message = $"Nostro account {request.NostroAccountId} not found"
                    };
                }

                var existingAuth = await _nostroRepository.GetAuthorizationByVaultIdAsync(request.VaultId, request.NostroAccountId);
                if (existingAuth != null && existingAuth.IsActive)
                {
                    return new ActivatePaymentAuthorizationResponse
                    {
                        Success = false,
                        Message = "Active payment authorization already exists for this vault and Nostro account"
                    };
                }

                var authorizationId = _koreIdService.GenerateKoreId(KoreIdType.Message);

                var authorization = new NostroPaymentAuthorizationEntity
                {
                    AuthorizationId = authorizationId,
                    VaultId = request.VaultId,
                    NostroAccountId = request.NostroAccountId,
                    PaymentType = request.PaymentType,
                    DailyLimit = request.DailyLimit,
                    TransactionLimit = request.TransactionLimit,
                    AllowedCurrencies = string.Join(",", request.AllowedCurrencies),
                    AllowedRails = string.Join(",", request.AllowedRails),
                    RequireMultiSignature = request.RequireMultiSignature,
                    MultiSignatureThreshold = request.MultiSignatureThreshold,
                    AuthorizedSigners = string.Join(",", request.AuthorizedSigners),
                    EnableAutoApproval = request.EnableAutoApproval,
                    EnableComplianceChecks = request.EnableComplianceChecks,
                    Status = "ACTIVE",
                    IsActive = true,
                    ActivatedAt = DateTime.UtcNow,
                    ExpiresAt = DateTime.UtcNow.AddYears(1)
                };

                await _nostroRepository.CreateAuthorizationAsync(authorization);

                await _auditTrail.LogAsync("PaymentAuthorizationActivated", new
                {
                    authorizationId,
                    vaultId = request.VaultId,
                    nostroAccountId = request.NostroAccountId,
                    paymentType = request.PaymentType,
                    dailyLimit = request.DailyLimit,
                    transactionLimit = request.TransactionLimit
                });

                var response = new ActivatePaymentAuthorizationResponse
                {
                    Success = true,
                    AuthorizationId = authorizationId,
                    VaultId = request.VaultId,
                    NostroAccountId = request.NostroAccountId,
                    PaymentType = request.PaymentType,
                    DailyLimit = request.DailyLimit,
                    TransactionLimit = request.TransactionLimit,
                    Status = "ACTIVE",
                    IsActive = true,
                    ActivatedAt = authorization.ActivatedAt.ToString("yyyy-MM-ddTHH:mm:ssZ"),
                    ExpiresAt = authorization.ExpiresAt?.ToString("yyyy-MM-ddTHH:mm:ssZ") ?? "",
                    Message = "Payment authorization activated successfully"
                };

                response.AllowedCurrencies.AddRange(request.AllowedCurrencies);
                response.AllowedRails.AddRange(request.AllowedRails);

                return response;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error activating payment authorization for vault {VaultId}", request.VaultId);
                await _auditTrail.LogAsync("PaymentAuthorizationActivationError", new { error = ex.Message, vaultId = request.VaultId });
                
                return new ActivatePaymentAuthorizationResponse
                {
                    Success = false,
                    Message = $"Authorization activation error: {ex.Message}"
                };
            }
        }

        private string GenerateMT103Message(ExecuteNostroFundingDepositRequest request, string transactionId, string uetr, NostroAccountEntity nostroAccount)
        {
            var timestamp = DateTime.UtcNow;

            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);

            return $@"SWIFT MT103 - Single Customer Credit Transfer
================================================================================

Message Type:           MT103
Message Reference:      {transactionId}
KoreID:                {koreId}
UETR:                  {uetr}
Date/Time:             {timestamp:yyyy-MM-dd HH:mm:ss} UTC

================================================================================
TRANSACTION DETAILS
================================================================================

:20:  Transaction Reference
      {transactionId}

:23B: Bank Operation Code
      CRED

:32A: Value Date/Currency/Amount
      {timestamp:yyMMdd}{request.Currency}{request.Amount:F2}

:50K: Ordering Customer
      {request.SourceVaultId}
      KoreNet Vault

:52A: Ordering Institution
      KORENETVXXX
      KoreNet Financial Services

:57A: Account With Institution
      {nostroAccount.SwiftCode}
      {nostroAccount.BankName}
      Account: {nostroAccount.AccountNumber}

:59:  Beneficiary
      {nostroAccount.BankName}
      Account Name: {nostroAccount.BankName} Nostro Account
      Account Number: {nostroAccount.AccountNumber}

:70:  Remittance Information
      {request.PaymentReference}
      {request.PaymentPurpose}
      KoreID: {koreId}

:71A: Details of Charges
      OUR

:72:  Sender to Receiver Information
      /ACK/REQUEST ACKNOWLEDGMENT
      /T0SETTLE/{(request.EnableT0Settlement ? "TRUE" : "FALSE")}
      /SIGNERS/{string.Join(",", request.Signers)}

================================================================================
COMPLIANCE & AUTHORIZATION
================================================================================

Payment Purpose:       {request.PaymentPurpose}
T0 Settlement:         {(request.EnableT0Settlement ? "ENABLED" : "DISABLED")}
Authorized Signers:    {string.Join(", ", request.Signers)}

================================================================================
END OF MT103 MESSAGE
================================================================================

Generated by: KoreNet Fabric.Data Nostro Service
Timestamp: {DateTime.UtcNow:o}
Transaction ID: {transactionId}
";
        }

        private string GeneratePACS008Message(ExecuteNostroFundingDepositRequest request, string transactionId, string uetr, NostroAccountEntity nostroAccount)
        {
            var timestamp = DateTime.UtcNow;

            return $@"<?xml version=""1.0"" encoding=""UTF-8""?>
<Document xmlns=""urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08"">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{transactionId}</MsgId>
      <CreDtTm>{timestamp:yyyy-MM-ddTHH:mm:ss}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf>
        <SttlmMtd>CLRG</SttlmMtd>
      </SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{transactionId}</InstrId>
        <EndToEndId>{uetr}</EndToEndId>
        <UETR>{uetr}</UETR>
      </PmtId>
      <IntrBkSttlmAmt Ccy=""{request.Currency}"">{request.Amount:F2}</IntrBkSttlmAmt>
      <IntrBkSttlmDt>{timestamp:yyyy-MM-dd}</IntrBkSttlmDt>
      <Dbtr>
        <Nm>KoreNet Vault</Nm>
        <Id>
          <OrgId>
            <Othr>
              <Id>{request.SourceVaultId}</Id>
            </Othr>
          </OrgId>
        </Id>
      </Dbtr>
      <CdtrAgt>
        <FinInstnId>
          <BICFI>{nostroAccount.SwiftCode}</BICFI>
          <Nm>{nostroAccount.BankName}</Nm>
        </FinInstnId>
      </CdtrAgt>
      <Cdtr>
        <Nm>{nostroAccount.BankName} Nostro Account</Nm>
      </Cdtr>
      <CdtrAcct>
        <Id>
          <Othr>
            <Id>{nostroAccount.AccountNumber}</Id>
          </Othr>
        </Id>
      </CdtrAcct>
      <RmtInf>
        <Ustrd>{request.PaymentReference}</Ustrd>
        <Ustrd>{request.PaymentPurpose}</Ustrd>
      </RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>";
        }
    }
}
