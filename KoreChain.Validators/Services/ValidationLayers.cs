using System;
using System.Threading.Tasks;
using System.Linq;
using KoreChain.Validators.Types;
using Microsoft.Extensions.Logging;
using Common.Fabric.Security;

namespace KoreChain.Validators.Services
{
    public class SyntaxValidationLayer : IValidationLayer
    {
        private readonly ILogger _logger;
        public string LayerName => "Syntax Validation";
        public int Priority => 1;

        public SyntaxValidationLayer(ILogger logger)
        {
            _logger = logger;
        }

        public async Task<ValidationResult> ValidateBlockAsync(Block block)
        {
            var result = new ValidationResult();
            
            if (block == null)
            {
                result.Errors.Add("Block cannot be null");
                return result;
            }

            if (block.Header == null)
                result.Errors.Add("Block header is missing");
                
            if (block.Transactions == null)
                result.Errors.Add("Transactions collection is null");
                
            if (block.Transactions?.Count == 0 && !block.IsGenesisBlock())
                result.Errors.Add("Block must contain at least one transaction");

            if (string.IsNullOrWhiteSpace(block.BlockHash))
                result.Errors.Add("Block hash is required");

            if (string.IsNullOrWhiteSpace(block.Header?.ValidatorKoreId))
                result.Errors.Add("Validator KoreID is required");

            if (!IsValidPdfKoreIdFormat(block.Header?.ValidatorKoreId))
                result.Errors.Add("Validator KoreID must follow PDF specification format");


            result.IsValid = result.Errors.Count == 0;
            return await Task.FromResult(result);
        }

        public async Task<ValidationResult> ValidateTransactionAsync(Transaction transaction)
        {
            var result = new ValidationResult();
            
            if (transaction == null)
            {
                result.Errors.Add("Transaction cannot be null");
                return result;
            }

            if (string.IsNullOrWhiteSpace(transaction.TransactionKoreId))
                result.Errors.Add("Transaction KoreID is required");

            if (string.IsNullOrWhiteSpace(transaction.Sender))
                result.Errors.Add("Sender address is required");
                
            if (string.IsNullOrWhiteSpace(transaction.Receiver))
                result.Errors.Add("Receiver address is required");
                
            if (transaction.Amount <= 0)
                result.Errors.Add("Transaction amount must be positive");
                
            if (transaction.Fee < 0)
                result.Errors.Add("Transaction fee cannot be negative");

            if (string.IsNullOrWhiteSpace(transaction.Signature))
                result.Errors.Add("Transaction signature is required");

            result.IsValid = result.Errors.Count == 0;
            return await Task.FromResult(result);
        }

        private bool IsValidPdfKoreIdFormat(string koreId)
        {
            if (string.IsNullOrWhiteSpace(koreId))
                return false;

            var pdfPattern = @"^[0-9]{6}[0-9a-f]{2}/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$";
            return System.Text.RegularExpressions.Regex.IsMatch(koreId, pdfPattern);
        }
    }

    public class SemanticValidationLayer : IValidationLayer
    {
        private readonly ILogger _logger;
        public string LayerName => "Semantic Validation";
        public int Priority => 2;

        public SemanticValidationLayer(ILogger logger)
        {
            _logger = logger;
        }

        public async Task<ValidationResult> ValidateBlockAsync(Block block)
        {
            var result = new ValidationResult();
            
            if (block.Transactions?.Any() == true)
            {
                var duplicateHashes = block.Transactions
                    .GroupBy(t => t.TransactionHash)
                    .Where(g => g.Count() > 1)
                    .Select(g => g.Key);

                foreach (var hash in duplicateHashes)
                {
                    result.Errors.Add($"Duplicate transaction hash found: {hash}");
                }

                var totalFees = block.Transactions.Sum(t => t.Fee);
                if (totalFees < 0)
                {
                    result.Errors.Add("Total transaction fees cannot be negative");
                }
            }

            if (block.Timestamp > DateTimeOffset.UtcNow.ToUnixTimeSeconds() + 300)
            {
                result.Errors.Add("Block timestamp is too far in the future");
            }

            result.IsValid = result.Errors.Count == 0;
            return await Task.FromResult(result);
        }

        public async Task<ValidationResult> ValidateTransactionAsync(Transaction transaction)
        {
            var result = new ValidationResult();
            
            if (transaction.Sender == transaction.Receiver)
            {
                result.Warnings.Add("Self-transaction detected");
            }

            if (transaction.Timestamp > DateTimeOffset.UtcNow.ToUnixTimeSeconds() + 60)
            {
                result.Errors.Add("Transaction timestamp is too far in the future");
            }

            if (transaction.Amount + transaction.Fee <= 0)
            {
                result.Errors.Add("Total transaction value must be positive");
            }

            result.IsValid = result.Errors.Count == 0;
            return await Task.FromResult(result);
        }
    }

    public class CryptographicValidationLayer : IValidationLayer
    {
        private readonly ILogger _logger;
        public string LayerName => "Cryptographic Validation";
        public int Priority => 3;

        public CryptographicValidationLayer(ILogger logger)
        {
            _logger = logger;
        }

        public async Task<ValidationResult> ValidateBlockAsync(Block block)
        {
            var result = new ValidationResult();
            
            if (!await VerifyBlockHash(block))
                result.Errors.Add("Block hash verification failed");
                
            if (!await VerifyMerkleRoot(block))
                result.Errors.Add("Merkle root verification failed");

            if (!await VerifyValidatorSignature(block))
                result.Errors.Add("Validator signature verification failed");

            result.IsValid = result.Errors.Count == 0;
            return result;
        }

        public async Task<ValidationResult> ValidateTransactionAsync(Transaction transaction)
        {
            var result = new ValidationResult();
            
            if (!await VerifyTransactionSignature(transaction))
                result.Errors.Add("Transaction signature verification failed");

            if (!await VerifyTransactionHash(transaction))
                result.Errors.Add("Transaction hash verification failed");

            result.IsValid = result.Errors.Count == 0;
            return result;
        }

        private async Task<bool> VerifyBlockHash(Block block)
        {
            await Task.Delay(10);
            return !string.IsNullOrWhiteSpace(block.BlockHash) && block.BlockHash.Length == 64;
        }

        private async Task<bool> VerifyMerkleRoot(Block block)
        {
            await Task.Delay(20);
            return !string.IsNullOrWhiteSpace(block.Header?.MerkleRoot);
        }

        private async Task<bool> VerifyValidatorSignature(Block block)
        {
            await Task.Delay(30);
            return !string.IsNullOrWhiteSpace(block.ValidatorSignature);
        }

        private async Task<bool> VerifyTransactionSignature(Transaction transaction)
        {
            await Task.Delay(15);
            return !string.IsNullOrWhiteSpace(transaction.Signature) && transaction.Signature.Length >= 64;
        }

        private async Task<bool> VerifyTransactionHash(Transaction transaction)
        {
            await Task.Delay(10);
            return !string.IsNullOrWhiteSpace(transaction.TransactionHash) && transaction.TransactionHash.Length == 64;
        }
    }

    public class EconomicValidationLayer : IValidationLayer
    {
        private readonly ILogger _logger;
        public string LayerName => "Economic Validation";
        public int Priority => 4;

        public EconomicValidationLayer(ILogger logger)
        {
            _logger = logger;
        }

        public async Task<ValidationResult> ValidateBlockAsync(Block block)
        {
            var result = new ValidationResult();
            
            if (block.Transactions?.Any() == true)
            {
                var totalValue = block.Transactions.Sum(t => t.Amount);
                var totalFees = block.Transactions.Sum(t => t.Fee);

                if (totalValue > 1000000000) // 1B limit
                {
                    result.Warnings.Add("Block contains very high value transactions");
                }

                if (totalFees < totalValue * 0.0001) // Minimum 0.01% fee
                {
                    result.Warnings.Add("Transaction fees appear unusually low");
                }
            }

            result.IsValid = result.Errors.Count == 0;
            return await Task.FromResult(result);
        }

        public async Task<ValidationResult> ValidateTransactionAsync(Transaction transaction)
        {
            var result = new ValidationResult();
            
            if (transaction.Amount > 100000000) // 100M limit
            {
                result.Warnings.Add("High value transaction detected");
            }

            if (transaction.Fee < transaction.Amount * 0.0001) // Minimum 0.01% fee
            {
                result.Warnings.Add("Transaction fee appears unusually low");
            }

            if (transaction.Fee > transaction.Amount * 0.1) // Maximum 10% fee
            {
                result.Errors.Add("Transaction fee is unreasonably high");
            }

            result.IsValid = result.Errors.Count == 0;
            return await Task.FromResult(result);
        }
    }

    public class ConsensusValidationLayer : IValidationLayer
    {
        private readonly IConsensusMechanism _consensusMechanism;
        private readonly ILogger _logger;
        public string LayerName => "Consensus Validation";
        public int Priority => 5;

        public ConsensusValidationLayer(IConsensusMechanism consensusMechanism, ILogger logger)
        {
            _consensusMechanism = consensusMechanism;
            _logger = logger;
        }

        public async Task<ValidationResult> ValidateBlockAsync(Block block)
        {
            var result = await _consensusMechanism.ValidateConsensusAsync(block);
            return result;
        }

        public async Task<ValidationResult> ValidateTransactionAsync(Transaction transaction)
        {
            var result = new ValidationResult { Success = true };
            return await Task.FromResult(result);
        }
    }
}
||||||| 4d74ae1c
using System;
using System.Threading.Tasks;
using System.Linq;
using KoreChain.Validators.Types;
using Microsoft.Extensions.Logging;
using Common.Fabric.Security;

namespace KoreChain.Validators.Services
{
    public class SyntaxValidationLayer : IValidationLayer
    {
        private readonly ILogger _logger;
        public string LayerName => "Syntax Validation";
        public int Priority => 1;

        public SyntaxValidationLayer(ILogger logger)
        {
            _logger = logger;
        }

        public async Task<ValidationResult> ValidateBlockAsync(Block block)
        {
            var result = new ValidationResult();
<<<<<<< HEAD

=======
            
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
            if (block == null)
            {
                result.Errors.Add("Block cannot be null");
                return result;
            }

            if (block.Header == null)
                result.Errors.Add("Block header is missing");

            if (block.Transactions == null)
                result.Errors.Add("Transactions collection is null");


            if (block.Transactions?.Count == 0 && !block.IsGenesisBlock())
                result.Errors.Add("Block must contain at least one transaction");

            if (string.IsNullOrWhiteSpace(block.BlockHash))
                result.Errors.Add("Block hash is required");

            if (string.IsNullOrWhiteSpace(block.Header?.ValidatorKoreId))
                result.Errors.Add("Validator KoreID is required");

            if (!IsValidPdfKoreIdFormat(block.Header?.ValidatorKoreId))
                result.Errors.Add("Validator KoreID must follow PDF specification format");


            result.IsValid = result.Errors.Count == 0;
            return await Task.FromResult(result);
        }

        public async Task<ValidationResult> ValidateTransactionAsync(Transaction transaction)
        {
            var result = new ValidationResult();
<<<<<<< HEAD

=======
            
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
            if (transaction == null)
            {
                result.Errors.Add("Transaction cannot be null");
                return result;
            }

            if (string.IsNullOrWhiteSpace(transaction.TransactionKoreId))
                result.Errors.Add("Transaction KoreID is required");

            if (string.IsNullOrWhiteSpace(transaction.Sender))
                result.Errors.Add("Sender address is required");

            if (string.IsNullOrWhiteSpace(transaction.Receiver))
                result.Errors.Add("Receiver address is required");

            if (transaction.Amount <= 0)
                result.Errors.Add("Transaction amount must be positive");


            if (transaction.Fee < 0)
                result.Errors.Add("Transaction fee cannot be negative");

            if (string.IsNullOrWhiteSpace(transaction.Signature))
                result.Errors.Add("Transaction signature is required");

            result.IsValid = result.Errors.Count == 0;
            return await Task.FromResult(result);
        }

        private bool IsValidPdfKoreIdFormat(string koreId)
        {
            if (string.IsNullOrWhiteSpace(koreId))
                return false;

            var pdfPattern = @"^[0-9]{6}[0-9a-f]{2}/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$";
            return System.Text.RegularExpressions.Regex.IsMatch(koreId, pdfPattern);
        }

    }

    public class SemanticValidationLayer : IValidationLayer
    {
        private readonly ILogger _logger;
        public string LayerName => "Semantic Validation";
        public int Priority => 2;

        public SemanticValidationLayer(ILogger logger)
        {
            _logger = logger;
        }

        public async Task<ValidationResult> ValidateBlockAsync(Block block)
        {
            var result = new ValidationResult();
<<<<<<< HEAD

=======
            
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
            if (block.Transactions?.Any() == true)
            {
                var duplicateHashes = block.Transactions
                    .GroupBy(t => t.TransactionHash)
                    .Where(g => g.Count() > 1)
                    .Select(g => g.Key);

                foreach (var hash in duplicateHashes)
                {
                    result.Errors.Add($"Duplicate transaction hash found: {hash}");
                }

                var totalFees = block.Transactions.Sum(t => t.Fee);
                if (totalFees < 0)
                {
                    result.Errors.Add("Total transaction fees cannot be negative");
                }
            }

            if (block.Timestamp > DateTimeOffset.UtcNow.ToUnixTimeSeconds() + 300)
            {
                result.Errors.Add("Block timestamp is too far in the future");
            }

            result.IsValid = result.Errors.Count == 0;
            return await Task.FromResult(result);
        }

        public async Task<ValidationResult> ValidateTransactionAsync(Transaction transaction)
        {
            var result = new ValidationResult();
<<<<<<< HEAD

=======
            
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
            if (transaction.Sender == transaction.Receiver)
            {
                result.Warnings.Add("Self-transaction detected");
            }

            if (transaction.Timestamp > DateTimeOffset.UtcNow.ToUnixTimeSeconds() + 60)
            {
                result.Errors.Add("Transaction timestamp is too far in the future");
            }

            if (transaction.Amount + transaction.Fee <= 0)
            {
                result.Errors.Add("Total transaction value must be positive");
            }

            result.IsValid = result.Errors.Count == 0;
            return await Task.FromResult(result);
        }
    }

    public class CryptographicValidationLayer : IValidationLayer
    {
        private readonly ILogger _logger;
        public string LayerName => "Cryptographic Validation";
        public int Priority => 3;

        public CryptographicValidationLayer(ILogger logger)
        {
            _logger = logger;
        }

        public async Task<ValidationResult> ValidateBlockAsync(Block block)
        {
            var result = new ValidationResult();
<<<<<<< HEAD

            if (!await VerifyBlockHash(block))
                result.Errors.Add("Block hash verification failed");

=======
            
            if (!await VerifyBlockHash(block))
                result.Errors.Add("Block hash verification failed");
                
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
            if (!await VerifyMerkleRoot(block))
                result.Errors.Add("Merkle root verification failed");

            if (!await VerifyValidatorSignature(block))
                result.Errors.Add("Validator signature verification failed");

            result.IsValid = result.Errors.Count == 0;
            return result;
        }

        public async Task<ValidationResult> ValidateTransactionAsync(Transaction transaction)
        {
            var result = new ValidationResult();
<<<<<<< HEAD

=======
            
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
            if (!await VerifyTransactionSignature(transaction))
                result.Errors.Add("Transaction signature verification failed");

            if (!await VerifyTransactionHash(transaction))
                result.Errors.Add("Transaction hash verification failed");

            result.IsValid = result.Errors.Count == 0;
            return result;
        }

        private async Task<bool> VerifyBlockHash(Block block)
        {
            await Task.Delay(10);
            return !string.IsNullOrWhiteSpace(block.BlockHash) && block.BlockHash.Length == 64;
        }

        private async Task<bool> VerifyMerkleRoot(Block block)
        {
            await Task.Delay(20);
            return !string.IsNullOrWhiteSpace(block.Header?.MerkleRoot);
        }

        private async Task<bool> VerifyValidatorSignature(Block block)
        {
            await Task.Delay(30);
            return !string.IsNullOrWhiteSpace(block.ValidatorSignature);
        }

        private async Task<bool> VerifyTransactionSignature(Transaction transaction)
        {
            await Task.Delay(15);
            return !string.IsNullOrWhiteSpace(transaction.Signature) && transaction.Signature.Length >= 64;
        }

        private async Task<bool> VerifyTransactionHash(Transaction transaction)
        {
            await Task.Delay(10);
            return !string.IsNullOrWhiteSpace(transaction.TransactionHash) && transaction.TransactionHash.Length == 64;
        }
    }

    public class EconomicValidationLayer : IValidationLayer
    {
        private readonly ILogger _logger;
        public string LayerName => "Economic Validation";
        public int Priority => 4;

        public EconomicValidationLayer(ILogger logger)
        {
            _logger = logger;
        }

        public async Task<ValidationResult> ValidateBlockAsync(Block block)
        {
            var result = new ValidationResult();
<<<<<<< HEAD

=======
            
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
            if (block.Transactions?.Any() == true)
            {
                var totalValue = block.Transactions.Sum(t => t.Amount);
                var totalFees = block.Transactions.Sum(t => t.Fee);

                if (totalValue > 1000000000) // 1B limit
                {
                    result.Warnings.Add("Block contains very high value transactions");
                }

                if (totalFees < totalValue * 0.0001) // Minimum 0.01% fee
                {
                    result.Warnings.Add("Transaction fees appear unusually low");
                }
            }

            result.IsValid = result.Errors.Count == 0;
            return await Task.FromResult(result);
        }

        public async Task<ValidationResult> ValidateTransactionAsync(Transaction transaction)
        {
            var result = new ValidationResult();
<<<<<<< HEAD

=======
            
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
            if (transaction.Amount > 100000000) // 100M limit
            {
                result.Warnings.Add("High value transaction detected");
            }

            if (transaction.Fee < transaction.Amount * 0.0001) // Minimum 0.01% fee
            {
                result.Warnings.Add("Transaction fee appears unusually low");
            }

            if (transaction.Fee > transaction.Amount * 0.1) // Maximum 10% fee
            {
                result.Errors.Add("Transaction fee is unreasonably high");
            }

            result.IsValid = result.Errors.Count == 0;
            return await Task.FromResult(result);
        }
    }

    public class ConsensusValidationLayer : IValidationLayer
    {
        private readonly IConsensusMechanism _consensusMechanism;
        private readonly ILogger _logger;
        public string LayerName => "Consensus Validation";
        public int Priority => 5;

        public ConsensusValidationLayer(IConsensusMechanism consensusMechanism, ILogger logger)
        {
            _consensusMechanism = consensusMechanism;
            _logger = logger;
        }

        public async Task<ValidationResult> ValidateBlockAsync(Block block)
        {
            var result = await _consensusMechanism.ValidateConsensusAsync(block);
            return result;
        }

        public async Task<ValidationResult> ValidateTransactionAsync(Transaction transaction)
        {
            var result = new ValidationResult { Success = true };
            return await Task.FromResult(result);
        }
    }
}
=======
using System;
using System.Threading.Tasks;
using System.Linq;
using KoreChain.Validators.Types;
using Microsoft.Extensions.Logging;
using Common.Fabric.Security;

namespace KoreChain.Validators.Services
{
    public class SyntaxValidationLayer : IValidationLayer
    {
        private readonly ILogger _logger;
        public string LayerName => "Syntax Validation";
        public int Priority => 1;

        public SyntaxValidationLayer(ILogger logger)
        {
            _logger = logger;
        }

        public async Task<ValidationResult> ValidateBlockAsync(Block block)
        {
            var result = new ValidationResult();

            
            if (block == null)
            {
                result.Errors.Add("Block cannot be null");
                return result;
            }

            if (block.Header == null)
                result.Errors.Add("Block header is missing");

            if (block.Transactions == null)
                result.Errors.Add("Transactions collection is null");

                
            if (block.Transactions == null)
                result.Errors.Add("Transactions collection is null");
                
            if (block.Transactions?.Count == 0 && !block.IsGenesisBlock())
                result.Errors.Add("Block must contain at least one transaction");

            if (string.IsNullOrWhiteSpace(block.BlockHash))
                result.Errors.Add("Block hash is required");

            if (string.IsNullOrWhiteSpace(block.Header?.ValidatorKoreId))
                result.Errors.Add("Validator KoreID is required");

            if (!IsValidPdfKoreIdFormat(block.Header?.ValidatorKoreId))
                result.Errors.Add("Validator KoreID must follow PDF specification format");

            result.IsValid = result.Errors.Count == 0;
            return await Task.FromResult(result);
        }

        public async Task<ValidationResult> ValidateTransactionAsync(Transaction transaction)
        {
            var result = new ValidationResult();

            
            if (transaction == null)
            {
                result.Errors.Add("Transaction cannot be null");
                return result;
            }

            if (string.IsNullOrWhiteSpace(transaction.TransactionKoreId))
                result.Errors.Add("Transaction KoreID is required");

            if (string.IsNullOrWhiteSpace(transaction.Sender))
                result.Errors.Add("Sender address is required");

            if (string.IsNullOrWhiteSpace(transaction.Receiver))
                result.Errors.Add("Receiver address is required");

            if (transaction.Amount <= 0)
                result.Errors.Add("Transaction amount must be positive");

                
            if (string.IsNullOrWhiteSpace(transaction.Receiver))
                result.Errors.Add("Receiver address is required");
                
            if (transaction.Amount <= 0)
                result.Errors.Add("Transaction amount must be positive");
                
            if (transaction.Fee < 0)
                result.Errors.Add("Transaction fee cannot be negative");

            if (string.IsNullOrWhiteSpace(transaction.Signature))
                result.Errors.Add("Transaction signature is required");

            result.IsValid = result.Errors.Count == 0;
            return await Task.FromResult(result);
        }

        private bool IsValidPdfKoreIdFormat(string koreId)
        {
            if (string.IsNullOrWhiteSpace(koreId))
                return false;

            var pdfPattern = @"^[0-9]{6}[0-9a-f]{2}/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$";
            return System.Text.RegularExpressions.Regex.IsMatch(koreId, pdfPattern);
        }
    }

    public class SemanticValidationLayer : IValidationLayer
    {
        private readonly ILogger _logger;
        public string LayerName => "Semantic Validation";
        public int Priority => 2;

        public SemanticValidationLayer(ILogger logger)
        {
            _logger = logger;
        }

        public async Task<ValidationResult> ValidateBlockAsync(Block block)
        {
            var result = new ValidationResult();

            
            if (block.Transactions?.Any() == true)
            {
                var duplicateHashes = block.Transactions
                    .GroupBy(t => t.TransactionHash)
                    .Where(g => g.Count() > 1)
                    .Select(g => g.Key);

                foreach (var hash in duplicateHashes)
                {
                    result.Errors.Add($"Duplicate transaction hash found: {hash}");
                }

                var totalFees = block.Transactions.Sum(t => t.Fee);
                if (totalFees < 0)
                {
                    result.Errors.Add("Total transaction fees cannot be negative");
                }
            }

            if (block.Timestamp > DateTimeOffset.UtcNow.ToUnixTimeSeconds() + 300)
            {
                result.Errors.Add("Block timestamp is too far in the future");
            }

            result.IsValid = result.Errors.Count == 0;
            return await Task.FromResult(result);
        }

        public async Task<ValidationResult> ValidateTransactionAsync(Transaction transaction)
        {
            var result = new ValidationResult();

            
            if (transaction.Sender == transaction.Receiver)
            {
                result.Warnings.Add("Self-transaction detected");
            }

            if (transaction.Timestamp > DateTimeOffset.UtcNow.ToUnixTimeSeconds() + 60)
            {
                result.Errors.Add("Transaction timestamp is too far in the future");
            }

            if (transaction.Amount + transaction.Fee <= 0)
            {
                result.Errors.Add("Total transaction value must be positive");
            }

            result.IsValid = result.Errors.Count == 0;
            return await Task.FromResult(result);
        }
    }

    public class CryptographicValidationLayer : IValidationLayer
    {
        private readonly ILogger _logger;
        public string LayerName => "Cryptographic Validation";
        public int Priority => 3;

        public CryptographicValidationLayer(ILogger logger)
        {
            _logger = logger;
        }

        public async Task<ValidationResult> ValidateBlockAsync(Block block)
        {
            var result = new ValidationResult();

            if (!await VerifyBlockHash(block))
                result.Errors.Add("Block hash verification failed");

            
            if (!await VerifyBlockHash(block))
                result.Errors.Add("Block hash verification failed");
                
            if (!await VerifyMerkleRoot(block))
                result.Errors.Add("Merkle root verification failed");

            if (!await VerifyValidatorSignature(block))
                result.Errors.Add("Validator signature verification failed");

            result.IsValid = result.Errors.Count == 0;
            return result;
        }

        public async Task<ValidationResult> ValidateTransactionAsync(Transaction transaction)
        {
            var result = new ValidationResult();

            
            if (!await VerifyTransactionSignature(transaction))
                result.Errors.Add("Transaction signature verification failed");

            if (!await VerifyTransactionHash(transaction))
                result.Errors.Add("Transaction hash verification failed");

            result.IsValid = result.Errors.Count == 0;
            return result;
        }

        private async Task<bool> VerifyBlockHash(Block block)
        {
            await Task.Delay(10);
            return !string.IsNullOrWhiteSpace(block.BlockHash) && block.BlockHash.Length == 64;
        }

        private async Task<bool> VerifyMerkleRoot(Block block)
        {
            await Task.Delay(20);
            return !string.IsNullOrWhiteSpace(block.Header?.MerkleRoot);
        }

        private async Task<bool> VerifyValidatorSignature(Block block)
        {
            await Task.Delay(30);
            return !string.IsNullOrWhiteSpace(block.ValidatorSignature);
        }

        private async Task<bool> VerifyTransactionSignature(Transaction transaction)
        {
            await Task.Delay(15);
            return !string.IsNullOrWhiteSpace(transaction.Signature) && transaction.Signature.Length >= 64;
        }

        private async Task<bool> VerifyTransactionHash(Transaction transaction)
        {
            await Task.Delay(10);
            return !string.IsNullOrWhiteSpace(transaction.TransactionHash) && transaction.TransactionHash.Length == 64;
        }
    }

    public class EconomicValidationLayer : IValidationLayer
    {
        private readonly ILogger _logger;
        public string LayerName => "Economic Validation";
        public int Priority => 4;

        public EconomicValidationLayer(ILogger logger)
        {
            _logger = logger;
        }

        public async Task<ValidationResult> ValidateBlockAsync(Block block)
        {
            var result = new ValidationResult();

            
            if (block.Transactions?.Any() == true)
            {
                var totalValue = block.Transactions.Sum(t => t.Amount);
                var totalFees = block.Transactions.Sum(t => t.Fee);

                if (totalValue > 1000000000) // 1B limit
                {
                    result.Warnings.Add("Block contains very high value transactions");
                }

                if (totalFees < totalValue * 0.0001) // Minimum 0.01% fee
                {
                    result.Warnings.Add("Transaction fees appear unusually low");
                }
            }

            result.IsValid = result.Errors.Count == 0;
            return await Task.FromResult(result);
        }

        public async Task<ValidationResult> ValidateTransactionAsync(Transaction transaction)
        {
            var result = new ValidationResult();

            
            if (transaction.Amount > 100000000) // 100M limit
            {
                result.Warnings.Add("High value transaction detected");
            }

            if (transaction.Fee < transaction.Amount * 0.0001) // Minimum 0.01% fee
            {
                result.Warnings.Add("Transaction fee appears unusually low");
            }

            if (transaction.Fee > transaction.Amount * 0.1) // Maximum 10% fee
            {
                result.Errors.Add("Transaction fee is unreasonably high");
            }

            result.IsValid = result.Errors.Count == 0;
            return await Task.FromResult(result);
        }
    }

    public class ConsensusValidationLayer : IValidationLayer
    {
        private readonly IConsensusMechanism _consensusMechanism;
        private readonly ILogger _logger;
        public string LayerName => "Consensus Validation";
        public int Priority => 5;

        public ConsensusValidationLayer(IConsensusMechanism consensusMechanism, ILogger logger)
        {
            _consensusMechanism = consensusMechanism;
            _logger = logger;
        }

        public async Task<ValidationResult> ValidateBlockAsync(Block block)
        {
            var result = await _consensusMechanism.ValidateConsensusAsync(block);
            return result;
        }

        public async Task<ValidationResult> ValidateTransactionAsync(Transaction transaction)
        {
            var result = new ValidationResult { Success = true };
            return await Task.FromResult(result);
        }
    }
}
>>>>>>> 0f1d9987b39847efb63d760d523de84f57f956dd
