using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using System.Security.Cryptography;
using System.Text;

namespace KoreNet.Services
{
    public class LickFundDissolutionService
    {
        private readonly ILogger<LickFundDissolutionService> _logger;
        private readonly ITransactionService _transactionService;
        private readonly ILickSignatureService _signatureService;

        public LickFundDissolutionService(
            ILogger<LickFundDissolutionService> logger,
            ITransactionService transactionService,
            ILickSignatureService signatureService)
        {
            _logger = logger;
            _transactionService = transactionService;
            _signatureService = signatureService;
        }

        public async Task<LickDissolutionResult> ExecuteLickDissolution(LickDissolutionCommand command)
        {
            _logger.LogInformation($"Initiating LICK dissolution for transactions: {string.Join(", ", command.TransactionIds)}");

            try
            {
                // Verify LICK signature
                if (!await _signatureService.VerifyLickSignature(command.LickSignature, command.AuthorizedBy))
                {
                    throw new UnauthorizedAccessException("Invalid LICK signature");
                }

                var results = new List<TransactionRollbackResult>();

                // Process each transaction rollback
                foreach (var transactionId in command.TransactionIds)
                {
                    var rollbackResult = await ProcessTransactionRollback(transactionId, command);
                    results.Add(rollbackResult);
                }

                // Reconstitute funds in BofA Treasury account
                var reconstitutionResult = await ReconstituteFundsInBofATreasury(results, command);

                var dissolutionResult = new LickDissolutionResult
                {
                    Status = "Completed",
                    ProcessedTransactions = results,
                    ReconstitutionDetails = reconstitutionResult,
                    ExecutionTimestamp = DateTime.UtcNow,
                    AuthorizedBy = command.AuthorizedBy,
                    LickSignatureVerified = true
                };

                _logger.LogInformation($"LICK dissolution completed successfully. Reconstituted {reconstitutionResult.TotalAmount:C} in BofA Treasury");

                return dissolutionResult;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error during LICK fund dissolution");
                throw;
            }
        }

        private async Task<TransactionRollbackResult> ProcessTransactionRollback(string transactionId, LickDissolutionCommand command)
        {
            _logger.LogInformation($"Rolling back transaction: {transactionId}");

            var transaction = await _transactionService.GetTransactionById(transactionId);
            if (transaction == null)
            {
                throw new ArgumentException($"Transaction {transactionId} not found");
            }

            // Extract funds from DB Common Account
            await _transactionService.RollbackFromDbCommonAccount(transactionId);

            return new TransactionRollbackResult
            {
                TransactionId = transactionId,
                OriginalAmount = transaction.Amount,
                Currency = transaction.Currency,
                RollbackTimestamp = DateTime.UtcNow,
                Status = "Rolled Back",
                SourceAccount = "DB_COMMON_ACCOUNT"
            };
        }

        private async Task<FundReconstitutionResult> ReconstituteFundsInBofATreasury(
            List<TransactionRollbackResult> rollbackResults, 
            LickDissolutionCommand command)
        {
            decimal totalAmount = 0;
            var currencies = new Dictionary<string, decimal>();

            // Calculate total amounts by currency
            foreach (var result in rollbackResults)
            {
                if (currencies.ContainsKey(result.Currency))
                    currencies[result.Currency] += result.OriginalAmount;
                else
                    currencies[result.Currency] = result.OriginalAmount;
                
                totalAmount += result.OriginalAmount;
            }

            // Transfer to BofA Treasury Account
            var transferIds = new List<string>();
            foreach (var currencyAmount in currencies)
            {
                var transferId = await _transactionService.TransferToBofATreasury(
                    currencyAmount.Value,
                    currencyAmount.Key,
                    $"LICK Fund Reconstitution - Dissolution of transactions: {string.Join(", ", command.TransactionIds)}",
                    command.LickSignature
                );
                transferIds.Add(transferId);
                
                _logger.LogInformation($"Transferred {currencyAmount.Value:C} {currencyAmount.Key} to BofA Treasury - Transfer ID: {transferId}");
            }

            return new FundReconstitutionResult
            {
                DestinationAccount = "BOFA_TREASURY_ACCOUNT",
                TotalAmount = totalAmount,
                CurrencyBreakdown = currencies,
                TransferIds = transferIds,
                ReconstitutionTimestamp = DateTime.UtcNow
            };
        }
    }

    public class LickDissolutionCommand
    {
        public List<string> TransactionIds { get; set; } = new List<string>();
        public string AuthorizedBy { get; set; }
        public string LickSignature { get; set; }
        public string Reason { get; set; }
    }

    public class LickDissolutionResult
    {
        public string Status { get; set; }
        public List<TransactionRollbackResult> ProcessedTransactions { get; set; }
        public FundReconstitutionResult ReconstitutionDetails { get; set; }
        public DateTime ExecutionTimestamp { get; set; }
        public string AuthorizedBy { get; set; }
        public bool LickSignatureVerified { get; set; }
    }

    public class TransactionRollbackResult
    {
        public string TransactionId { get; set; }
        public decimal OriginalAmount { get; set; }
        public string Currency { get; set; }
        public DateTime RollbackTimestamp { get; set; }
        public string Status { get; set; }
        public string SourceAccount { get; set; }
    }

    public class FundReconstitutionResult
    {
        public string DestinationAccount { get; set; }
        public decimal TotalAmount { get; set; }
        public Dictionary<string, decimal> CurrencyBreakdown { get; set; }
        public List<string> TransferIds { get; set; }
        public DateTime ReconstitutionTimestamp { get; set; }
    }
}