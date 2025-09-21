using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using KoreChain.Validators.Types;
using Microsoft.Extensions.Logging;

namespace KoreChain.Validators.Services
{
    public class ParallelValidator : IBlockValidator
    {
        private readonly IBlockValidator _baseValidator;
        private readonly int _maxDegreeOfParallelism;
        private readonly ILogger<ParallelValidator> _logger;

        public ParallelValidator(IBlockValidator baseValidator, ILogger<ParallelValidator> logger, int maxDegreeOfParallelism = 4)
        {
            _baseValidator = baseValidator;
            _maxDegreeOfParallelism = maxDegreeOfParallelism;
            _logger = logger;
        }

        public async Task<ValidationResult> ValidateBlockAsync(Block block)
        {
<<<<<<< HEAD
            _logger.LogInformation("Starting parallel validation for block {BlockHash} with {TransactionCount} transactions",
                block.BlockHash, block.Transactions?.Count ?? 0);

            var results = new ConcurrentBag<ValidationResult>();

=======
            _logger.LogInformation("Starting parallel validation for block {BlockHash} with {TransactionCount} transactions", 
                block.BlockHash, block.Transactions?.Count ?? 0);

            var results = new ConcurrentBag<ValidationResult>();
            
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
            if (block.Transactions?.Any() == true)
            {
                await Parallel.ForEachAsync(
                    block.Transactions,
                    new ParallelOptions { MaxDegreeOfParallelism = _maxDegreeOfParallelism },
                    async (transaction, ct) =>
                    {
                        if (_baseValidator is ITransactionValidator transactionValidator)
                        {
                            var result = await transactionValidator.ValidateTransactionAsync(transaction);
                            results.Add(result);
                        }
                    });
            }

            var combinedResult = new ValidationResult
            {
                IsValid = results.All(r => r.IsValid),
                ConfidenceScore = results.Any() ? results.Average(r => r.ConfidenceScore) : 1.0
            };
<<<<<<< HEAD

=======
            
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
            foreach (var error in results.SelectMany(r => r.Errors))
            {
                combinedResult.Errors.Add(error);
            }
<<<<<<< HEAD

=======
            
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
            foreach (var warning in results.SelectMany(r => r.Warnings))
            {
                combinedResult.Warnings.Add(warning);
            }

            var blockValidation = await _baseValidator.ValidateBlockAsync(block);
            combinedResult.IsValid &= blockValidation.IsValid;
            combinedResult.Errors.AddRange(blockValidation.Errors);
            combinedResult.Warnings.AddRange(blockValidation.Warnings);
            combinedResult.ConfidenceScore = Math.Min(combinedResult.ConfidenceScore, blockValidation.ConfidenceScore);

<<<<<<< HEAD
            _logger.LogInformation("Parallel validation completed for block {BlockHash}. Valid: {IsValid}, Confidence: {ConfidenceScore}",
=======
            _logger.LogInformation("Parallel validation completed for block {BlockHash}. Valid: {IsValid}, Confidence: {ConfidenceScore}", 
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
                block.BlockHash, combinedResult.IsValid, combinedResult.ConfidenceScore);

            return combinedResult;
        }
    }

    public class ValidatorCompositor : IBlockValidator
    {
        private readonly List<IBlockValidator> _validators;
        private readonly ILogger<ValidatorCompositor> _logger;

        public ValidatorCompositor(IEnumerable<IBlockValidator> validators, ILogger<ValidatorCompositor> logger)
        {
            _validators = validators?.ToList() ?? throw new ArgumentNullException(nameof(validators));
            _logger = logger;
        }

        public async Task<ValidationResult> ValidateBlockAsync(Block block)
        {
<<<<<<< HEAD
            _logger.LogInformation("Starting composite validation for block {BlockHash} using {ValidatorCount} validators",
=======
            _logger.LogInformation("Starting composite validation for block {BlockHash} using {ValidatorCount} validators", 
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
                block.BlockHash, _validators.Count);

            var tasks = _validators.Select(v => v.ValidateBlockAsync(block));
            var results = await Task.WhenAll(tasks);

            var combinedResult = new ValidationResult
            {
                IsValid = results.All(r => r.IsValid),
                ConfidenceScore = results.Any() ? results.Average(r => r.ConfidenceScore) : 1.0
            };
<<<<<<< HEAD

=======
            
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
            foreach (var error in results.SelectMany(r => r.Errors))
            {
                combinedResult.Errors.Add(error);
            }
<<<<<<< HEAD

=======
            
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
            foreach (var warning in results.SelectMany(r => r.Warnings))
            {
                combinedResult.Warnings.Add(warning);
            }

<<<<<<< HEAD
            _logger.LogInformation("Composite validation completed for block {BlockHash}. Valid: {IsValid}, Confidence: {ConfidenceScore}",
=======
            _logger.LogInformation("Composite validation completed for block {BlockHash}. Valid: {IsValid}, Confidence: {ConfidenceScore}", 
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
                block.BlockHash, combinedResult.IsValid, combinedResult.ConfidenceScore);

            return combinedResult;
        }
    }
}
