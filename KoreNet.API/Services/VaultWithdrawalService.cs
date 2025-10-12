using System;
using System.Threading.Tasks;
using KoreNet.API.Models;
using KoreNet.API.Handlers;
using Common.Fabric.Audit;
using Common.Fabric.Services;

namespace KoreNet.API.Services
{
    public class VaultWithdrawalService : IVaultWithdrawalService
    {
        private readonly IVaultHandler _vaultHandler;
        private readonly IPdfConfirmationService _pdfService;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;

        public VaultWithdrawalService(
            IVaultHandler vaultHandler,
            IPdfConfirmationService pdfService,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService)
        {
            _vaultHandler = vaultHandler;
            _pdfService = pdfService;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
        }

        public async Task<VaultWithdrawalResult> ExecuteWithdrawalAsync(
            string vaultId, 
            decimal amount, 
            string currency, 
            string beneficiaryAccount, 
            string beneficiaryName,
            string reference)
        {
            var transactionId = _koreIdService.GenerateTransactionKoreId();
            var timestamp = DateTime.UtcNow;

            try
            {
                await _auditTrail.LogAsync("VaultWithdrawalInitiated", new
                {
                    transactionId,
                    vaultId,
                    amount,
                    currency,
                    beneficiaryAccount,
                    beneficiaryName,
                    reference,
                    timestamp
                });

                var currentBalance = await _vaultHandler.GetBalanceAsync(vaultId);
                
                if (currentBalance < (double)amount)
                {
                    await _auditTrail.LogAsync("VaultWithdrawalFailed", new
                    {
                        transactionId,
                        vaultId,
                        amount,
                        currentBalance,
                        reason = "Insufficient balance"
                    });

                    return new VaultWithdrawalResult
                    {
                        Success = false,
                        TransactionId = transactionId,
                        VaultId = vaultId,
                        Amount = amount,
                        Currency = currency,
                        Error = "Insufficient vault balance",
                        Timestamp = timestamp
                    };
                }

                await _vaultHandler.UpdateBalanceAsync(vaultId, -(double)amount);

                await _auditTrail.LogAsync("VaultWithdrawalExecuted", new
                {
                    transactionId,
                    vaultId,
                    amount,
                    currency,
                    beneficiaryAccount,
                    beneficiaryName,
                    previousBalance = currentBalance,
                    newBalance = currentBalance - (double)amount
                });

                var mt103Doc = new Mt103Document
                {
                    Reference20 = transactionId,
                    Field23B = "CRED",
                    ValueDate32A = timestamp.ToString("yyMMdd"),
                    Currency = currency,
                    Amount = amount,
                    Field50K_Line1 = $"Vault {vaultId}",
                    Field50K_Line2 = "KoreNet Settlement System",
                    Field52A = "KORENETVXXX",
                    Field57A = "CABLZAJJ",
                    BeneficiaryAccount = beneficiaryAccount,
                    BeneficiaryName = beneficiaryName,
                    ReferenceText = reference,
                    KoreId = transactionId,
                    IsDomestic = true,
                    RegulatoryComplianceCertificates = "STRIPE_SETTLEMENT"
                };

                var pdfPath = await _pdfService.GenerateMt103PdfAsync(mt103Doc, transactionId, timestamp);

                await _auditTrail.LogAsync("VaultWithdrawalCompleted", new
                {
                    transactionId,
                    vaultId,
                    amount,
                    currency,
                    pdfPath,
                    timestamp
                });

                return new VaultWithdrawalResult
                {
                    Success = true,
                    TransactionId = transactionId,
                    VaultId = vaultId,
                    Amount = amount,
                    Currency = currency,
                    PdfPath = pdfPath,
                    Timestamp = timestamp
                };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("VaultWithdrawalError", new
                {
                    transactionId,
                    vaultId,
                    amount,
                    error = ex.Message,
                    stackTrace = ex.StackTrace
                });

                return new VaultWithdrawalResult
                {
                    Success = false,
                    TransactionId = transactionId,
                    VaultId = vaultId,
                    Amount = amount,
                    Currency = currency,
                    Error = ex.Message,
                    Timestamp = timestamp
                };
            }
        }
    }
}
