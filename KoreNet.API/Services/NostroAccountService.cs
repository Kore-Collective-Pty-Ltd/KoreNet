extern alias FabricDataRef;

using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models;
using Fabric.Data.Protos;
using Grpc.Core;
using global::Common.Fabric.Compliance;
using global::Common.Fabric.Audit;
using FabricDataClient = FabricDataRef::Fabric.Data.Protos.FabricData.FabricDataClient;
using FabricDataProtos = FabricDataRef::Fabric.Data.Protos;

namespace KoreNet.API.Services
{
    public interface INostroAccountService
    {
        Task<NostroValidateResponse> ValidateNostroAccountAsync(NostroValidateRequest request);
        Task<NostroAssignResponse> AssignNostroAccountAsync(NostroAssignRequest request);
        Task<NostroStatusResponse> GetNostroAccountStatusAsync(string vaultId, string nostroAccountId);
        Task<NostroFundingDepositsResponse> ExecuteNostroFundingDepositAsync(NostroFundingDepositsRequest request);
        Task<PaymentActivateResponse> ActivatePaymentAuthorizationAsync(PaymentActivateRequest request);
    }

    public class NostroAccountService : INostroAccountService
    {
        private readonly FabricDataClient _fabricClient;
        private readonly IRegulatoryComplianceService _complianceService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<NostroAccountService> _logger;
        private readonly ISwiftMessageService _swiftService;
        private readonly IPdfGenerationService _pdfService;

        public NostroAccountService(
            FabricDataClient fabricClient,
            IRegulatoryComplianceService complianceService,
            IAuditTrail auditTrail,
            ILogger<NostroAccountService> logger,
            ISwiftMessageService swiftService,
            IPdfGenerationService pdfService)
        {
            _fabricClient = fabricClient;
            _complianceService = complianceService;
            _auditTrail = auditTrail;
            _logger = logger;
            _swiftService = swiftService;
            _pdfService = pdfService;
        }

        public async Task<NostroValidateResponse> ValidateNostroAccountAsync(NostroValidateRequest request)
        {
            try
            {
                _logger.LogInformation("Validating Nostro account for vault {VaultId}", request.VaultId);

                await _auditTrail.LogAsync("NostroValidationInitiated", new
                {
                    vaultId = request.VaultId,
                    bankName = request.BankName,
                    swiftCode = request.SwiftCode,
                    currency = request.Currency
                });

                var validationIssues = new List<string>();
                var complianceIssues = new List<string>();

                if (string.IsNullOrWhiteSpace(request.VaultId))
                    validationIssues.Add("Vault ID is required");

                if (string.IsNullOrWhiteSpace(request.SwiftCode) || request.SwiftCode.Length < 8)
                    validationIssues.Add("Valid SWIFT code is required (minimum 8 characters)");

                if (string.IsNullOrWhiteSpace(request.AccountNumber))
                    validationIssues.Add("Account number is required");

                if (string.IsNullOrWhiteSpace(request.Currency) || request.Currency.Length != 3)
                    validationIssues.Add("Valid ISO 4217 currency code is required (3 characters)");

                if (request.MinimumBalance < 0)
                    validationIssues.Add("Minimum balance cannot be negative");

                if (request.MaximumBalance > 0 && request.MaximumBalance < request.MinimumBalance)
                    validationIssues.Add("Maximum balance must be greater than minimum balance");

                var vaultResponse = await _fabricClient.GetVaultAsync(new FabricDataProtos.GetVaultRequest
                {
                    VaultId = request.VaultId
                });

                if (!vaultResponse.Found)
                {
                    validationIssues.Add($"Vault {request.VaultId} not found");
                }

                if (!string.IsNullOrWhiteSpace(request.Jurisdiction))
                {
                    var jurisdictionType = Enum.TryParse<global::Common.Fabric.Models.JurisdictionType>(request.Jurisdiction, true, out var parsedJurisdiction)
                        ? parsedJurisdiction
                        : global::Common.Fabric.Models.JurisdictionType.SARB;

                    var complianceValid = await _complianceService.ValidateJurisdictionComplianceAsync(
                        jurisdictionType,
                        "NOSTRO_ACCOUNT_CREATION",
                        (double)request.MinimumBalance,
                        request.VaultId);

                    if (!complianceValid)
                    {
                        var issues = await _complianceService.GetComplianceIssuesAsync(
                            jurisdictionType,
                            "NOSTRO_ACCOUNT_CREATION",
                            (double)request.MinimumBalance,
                            request.VaultId);
                        complianceIssues.AddRange(issues);
                    }
                }

                var grpcRequest = new FabricDataProtos.ValidateNostroAccountRequest
                {
                    VaultId = request.VaultId,
                    BankName = request.BankName,
                    SwiftCode = request.SwiftCode,
                    AccountNumber = request.AccountNumber,
                    Currency = request.Currency,
                    Jurisdiction = request.Jurisdiction ?? "",
                    MinimumBalance = request.MinimumBalance,
                    MaximumBalance = request.MaximumBalance
                };

                var grpcResponse = await _fabricClient.ValidateNostroAccountAsync(grpcRequest);

                var response = new NostroValidateResponse
                {
                    IsValid = validationIssues.Count == 0 && grpcResponse.IsValid,
                    IsCompliant = complianceIssues.Count == 0 && grpcResponse.IsCompliant,
                    ValidationIssues = validationIssues.Concat(grpcResponse.ValidationIssues).ToList(),
                    ComplianceIssues = complianceIssues.Concat(grpcResponse.ComplianceIssues).ToList(),
                    NostroAccountId = grpcResponse.NostroAccountId,
                    Message = grpcResponse.Message
                };

                await _auditTrail.LogAsync("NostroValidationCompleted", new
                {
                    vaultId = request.VaultId,
                    isValid = response.IsValid,
                    isCompliant = response.IsCompliant,
                    validationIssues = response.ValidationIssues,
                    complianceIssues = response.ComplianceIssues
                });

                return response;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating Nostro account for vault {VaultId}", request.VaultId);
                await _auditTrail.LogAsync("NostroValidationError", new { error = ex.Message, request });
                throw;
            }
        }

        public async Task<NostroAssignResponse> AssignNostroAccountAsync(NostroAssignRequest request)
        {
            try
            {
                _logger.LogInformation("Assigning Nostro account to vault {VaultId}", request.VaultId);

                await _auditTrail.LogAsync("NostroAssignmentInitiated", new
                {
                    vaultId = request.VaultId,
                    bankName = request.BankName,
                    swiftCode = request.SwiftCode,
                    currency = request.Currency,
                    initialBalance = request.InitialBalance
                });

                var validationRequest = new NostroValidateRequest
                {
                    VaultId = request.VaultId,
                    BankName = request.BankName,
                    SwiftCode = request.SwiftCode,
                    AccountNumber = request.AccountNumber,
                    Currency = request.Currency,
                    Jurisdiction = request.Jurisdiction,
                    MinimumBalance = request.MinimumBalance,
                    MaximumBalance = request.MaximumBalance
                };

                var validationResponse = await ValidateNostroAccountAsync(validationRequest);

                // If the only compliance issue is that the vault already has a nostro account,
                // treat this as an idempotent success — multi-currency vostro accounts share vault IDs.
                var allIssues = validationResponse.ValidationIssues.Concat(validationResponse.ComplianceIssues).ToList();
                bool alreadyAssigned = !validationResponse.IsCompliant
                    && allIssues.All(i => i.Contains("already has", StringComparison.OrdinalIgnoreCase));

                if (!validationResponse.IsValid || (!validationResponse.IsCompliant && !alreadyAssigned))
                {
                    throw new InvalidOperationException(
                        $"Nostro account validation failed. Issues: {string.Join(", ", allIssues)}");
                }

                var grpcRequest = new FabricDataProtos.AssignNostroAccountRequest
                {
                    VaultId = request.VaultId,
                    BankName = request.BankName,
                    SwiftCode = request.SwiftCode,
                    AccountNumber = request.AccountNumber,
                    Currency = request.Currency,
                    Jurisdiction = request.Jurisdiction ?? "",
                    InitialBalance = request.InitialBalance,
                    MinimumBalance = request.MinimumBalance,
                    MaximumBalance = request.MaximumBalance,
                    IntermediaryBank = request.IntermediaryBank ?? "",
                    IntermediarySwift = request.IntermediarySwift ?? "",
                    EnableAutoReconciliation = request.EnableAutoReconciliation,
                    EnableRealTimeSettlement = request.EnableRealTimeSettlement
                };

                grpcRequest.AuthorizedSigners.AddRange(request.AuthorizedSigners ?? new List<string>());

                var grpcResponse = await _fabricClient.AssignNostroAccountAsync(grpcRequest);

                var response = new NostroAssignResponse
                {
                    Success = grpcResponse.Success,
                    NostroAccountId = grpcResponse.NostroAccountId,
                    VaultId = grpcResponse.VaultId,
                    BankName = grpcResponse.BankName,
                    SwiftCode = grpcResponse.SwiftCode,
                    AccountNumber = grpcResponse.AccountNumber,
                    Currency = grpcResponse.Currency,
                    InitialBalance = grpcResponse.InitialBalance,
                    Status = grpcResponse.Status,
                    Message = grpcResponse.Message,
                    AssignedAt = string.IsNullOrEmpty(grpcResponse.AssignedAt) ? DateTime.UtcNow : DateTime.Parse(grpcResponse.AssignedAt)
                };

                await _auditTrail.LogAsync("NostroAssignmentCompleted", new
                {
                    nostroAccountId = response.NostroAccountId,
                    vaultId = response.VaultId,
                    bankName = response.BankName,
                    swiftCode = response.SwiftCode,
                    currency = response.Currency
                });

                return response;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error assigning Nostro account to vault {VaultId}", request.VaultId);
                await _auditTrail.LogAsync("NostroAssignmentError", new { error = ex.Message, request });
                throw;
            }
        }

        public async Task<NostroStatusResponse> GetNostroAccountStatusAsync(string vaultId, string nostroAccountId)
        {
            try
            {
                _logger.LogInformation("Getting Nostro account status for {NostroAccountId}", nostroAccountId);

                var grpcRequest = new FabricDataProtos.GetNostroAccountStatusRequest
                {
                    VaultId = vaultId,
                    NostroAccountId = nostroAccountId
                };

                var grpcResponse = await _fabricClient.GetNostroAccountStatusAsync(grpcRequest);

                var response = new NostroStatusResponse
                {
                    Success = grpcResponse.Success,
                    NostroAccountId = grpcResponse.NostroAccountId,
                    VaultId = grpcResponse.VaultId,
                    BankName = grpcResponse.BankName,
                    SwiftCode = grpcResponse.SwiftCode,
                    AccountNumber = grpcResponse.AccountNumber,
                    Currency = grpcResponse.Currency,
                    CurrentBalance = grpcResponse.CurrentBalance,
                    MinimumBalance = grpcResponse.MinimumBalance,
                    MaximumBalance = grpcResponse.MaximumBalance,
                    Status = grpcResponse.Status,
                    IsActive = grpcResponse.IsActive,
                    IsReconciled = grpcResponse.IsReconciled,
                    LastReconciliationDate = string.IsNullOrEmpty(grpcResponse.LastReconciliationDate) 
                        ? DateTime.MinValue 
                        : DateTime.Parse(grpcResponse.LastReconciliationDate),
                    LastTransactionDate = string.IsNullOrEmpty(grpcResponse.LastTransactionDate)
                        ? DateTime.MinValue
                        : DateTime.Parse(grpcResponse.LastTransactionDate),
                    PendingTransactions = grpcResponse.PendingTransactions,
                    PendingAmount = grpcResponse.PendingAmount,
                    AuthorizedSigners = grpcResponse.AuthorizedSigners.ToList(),
                    Message = grpcResponse.Message
                };

                return response;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting Nostro account status for {NostroAccountId}", nostroAccountId);
                throw;
            }
        }

        public async Task<NostroFundingDepositsResponse> ExecuteNostroFundingDepositAsync(NostroFundingDepositsRequest request)
        {
            try
            {
                _logger.LogInformation("Executing Nostro funding deposit from vault {SourceVaultId} to {TargetNostroAccountId}", 
                    request.SourceVaultId, request.TargetNostroAccountId);

                await _auditTrail.LogAsync("NostroFundingDepositInitiated", new
                {
                    sourceVaultId = request.SourceVaultId,
                    targetNostroAccountId = request.TargetNostroAccountId,
                    amount = request.Amount,
                    currency = request.Currency,
                    paymentReference = request.PaymentReference
                });

                var grpcRequest = new FabricDataProtos.ExecuteNostroFundingDepositRequest
                {
                    SourceVaultId = request.SourceVaultId,
                    TargetNostroAccountId = request.TargetNostroAccountId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    PaymentReference = request.PaymentReference ?? "",
                    PaymentPurpose = request.PaymentPurpose ?? "",
                    GenerateSwiftMt103 = request.GenerateSwiftMT103,
                    GeneratePacs008 = request.GeneratePACS008,
                    EnableT0Settlement = request.EnableT0Settlement
                };

                grpcRequest.Signers.AddRange(request.Signers ?? new List<string>());

                var grpcResponse = await _fabricClient.ExecuteNostroFundingDepositAsync(grpcRequest);

                var response = new NostroFundingDepositsResponse
                {
                    Success = grpcResponse.Success,
                    TransactionId = grpcResponse.TransactionId,
                    PaymentId = grpcResponse.PaymentId,
                    UETR = grpcResponse.Uetr,
                    SourceVaultId = grpcResponse.SourceVaultId,
                    TargetNostroAccountId = grpcResponse.TargetNostroAccountId,
                    Amount = grpcResponse.Amount,
                    Currency = grpcResponse.Currency,
                    Status = grpcResponse.Status,
                    SwiftMT103 = grpcResponse.SwiftMt103,
                    PACS008Message = grpcResponse.Pacs008Message,
                    ComprehensivePdfPath = grpcResponse.ComprehensivePdfPath,
                    ExecutedAt = DateTime.Parse(grpcResponse.ExecutedAt),
                    SettlementDate = DateTime.Parse(grpcResponse.SettlementDate),
                    BeneficiaryAccountName = grpcResponse.BeneficiaryAccountName,
                    BeneficiaryAccountNumber = grpcResponse.BeneficiaryAccountNumber,
                    Message = grpcResponse.Message
                };

                await _auditTrail.LogAsync("NostroFundingDepositCompleted", new
                {
                    transactionId = response.TransactionId,
                    paymentId = response.PaymentId,
                    uetr = response.UETR,
                    amount = response.Amount,
                    currency = response.Currency,
                    status = response.Status
                });

                return response;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing Nostro funding deposit from vault {SourceVaultId}", request.SourceVaultId);
                await _auditTrail.LogAsync("NostroFundingDepositError", new { error = ex.Message, request });
                throw;
            }
        }

        public async Task<PaymentActivateResponse> ActivatePaymentAuthorizationAsync(PaymentActivateRequest request)
        {
            try
            {
                _logger.LogInformation("Activating payment authorization for vault {VaultId} and Nostro account {NostroAccountId}", 
                    request.VaultId, request.NostroAccountId);

                await _auditTrail.LogAsync("PaymentAuthorizationActivationInitiated", new
                {
                    vaultId = request.VaultId,
                    nostroAccountId = request.NostroAccountId,
                    paymentType = request.PaymentType,
                    dailyLimit = request.DailyLimit,
                    transactionLimit = request.TransactionLimit
                });

                var grpcRequest = new FabricDataProtos.ActivatePaymentAuthorizationRequest
                {
                    VaultId = request.VaultId,
                    NostroAccountId = request.NostroAccountId,
                    PaymentType = request.PaymentType,
                    DailyLimit = request.DailyLimit,
                    TransactionLimit = request.TransactionLimit,
                    RequireMultiSignature = request.RequireMultiSignature,
                    MultiSignatureThreshold = request.MultiSignatureThreshold,
                    EnableAutoApproval = request.EnableAutoApproval,
                    EnableComplianceChecks = request.EnableComplianceChecks
                };

                grpcRequest.AllowedCurrencies.AddRange(request.AllowedCurrencies ?? new List<string>());
                grpcRequest.AllowedRails.AddRange(request.AllowedRails ?? new List<string>());
                grpcRequest.AuthorizedSigners.AddRange(request.AuthorizedSigners ?? new List<string>());

                var grpcResponse = await _fabricClient.ActivatePaymentAuthorizationAsync(grpcRequest);

                var response = new PaymentActivateResponse
                {
                    Success = grpcResponse.Success,
                    AuthorizationId = grpcResponse.AuthorizationId,
                    VaultId = grpcResponse.VaultId,
                    NostroAccountId = grpcResponse.NostroAccountId,
                    PaymentType = grpcResponse.PaymentType,
                    DailyLimit = grpcResponse.DailyLimit,
                    TransactionLimit = grpcResponse.TransactionLimit,
                    AllowedCurrencies = grpcResponse.AllowedCurrencies.ToList(),
                    AllowedRails = grpcResponse.AllowedRails.ToList(),
                    Status = grpcResponse.Status,
                    IsActive = grpcResponse.IsActive,
                    ActivatedAt = DateTime.Parse(grpcResponse.ActivatedAt),
                    ExpiresAt = string.IsNullOrEmpty(grpcResponse.ExpiresAt) 
                        ? DateTime.MaxValue 
                        : DateTime.Parse(grpcResponse.ExpiresAt),
                    Message = grpcResponse.Message
                };

                await _auditTrail.LogAsync("PaymentAuthorizationActivationCompleted", new
                {
                    authorizationId = response.AuthorizationId,
                    vaultId = response.VaultId,
                    nostroAccountId = response.NostroAccountId,
                    paymentType = response.PaymentType,
                    status = response.Status
                });

                return response;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error activating payment authorization for vault {VaultId}", request.VaultId);
                await _auditTrail.LogAsync("PaymentAuthorizationActivationError", new { error = ex.Message, request });
                throw;
            }
        }
    }
}
