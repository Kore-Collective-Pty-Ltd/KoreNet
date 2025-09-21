using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using KoreChain.Validators.Types;
using KoreChain.Validators.Exceptions;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace KoreChain.Validators.Services
{
    public class AdvancedValidator : IBlockValidator, ITransactionValidator
    {
        private readonly List<IValidationLayer> _validationLayers;
        private readonly IConsensusMechanism _consensusMechanism;
        private readonly ValidatorConfiguration _config;
        private readonly ILogger<AdvancedValidator> _logger;
        private readonly IAuditTrail _auditTrail;

        public AdvancedValidator(
            ValidatorConfiguration config,
            ValidatorConfiguration config, 
            IConsensusMechanism consensusMechanism,
            ILogger<AdvancedValidator> logger,
            IAuditTrail auditTrail)
        {
            _config = config ?? throw new ValidatorConfigurationException("Configuration cannot be null");
            _consensusMechanism = consensusMechanism ?? throw new ValidatorConfigurationException("Consensus mechanism cannot be null");
            _logger = logger;
            _auditTrail = auditTrail;

            
            _validationLayers = new List<IValidationLayer>
            {
                new SyntaxValidationLayer(_logger),
                new SemanticValidationLayer(_logger),
                new CryptographicValidationLayer(_logger),
                new EconomicValidationLayer(_logger),
                new ConsensusValidationLayer(_consensusMechanism, _logger)
            };
        }

        public async Task<ValidationResult> ValidateBlockAsync(Block block)
        {
            _logger.LogInformation("Starting block validation for block {BlockHash}", block?.BlockHash);

            var overallResult = new ValidationResult { Success = true };

            try
            {
                await _auditTrail.LogAsync("BlockValidationStarted", new
                {
            
            var overallResult = new ValidationResult { Success = true };
            
            try
            {
                await _auditTrail.LogAsync("BlockValidationStarted", new 
                { 
                    BlockHash = block?.BlockHash,
                    TransactionCount = block?.Transactions?.Count ?? 0,
                    ValidatorKoreId = block?.Header?.ValidatorKoreId
                });

                foreach (var layer in _validationLayers.OrderBy(l => l.Priority))
                {
                    _logger.LogDebug("Executing validation layer: {LayerName}", layer.LayerName);

                    
                    var layerResult = await layer.ValidateBlockAsync(block);
                    if (!layerResult.Success)
                    {
                        overallResult.Success = false;
                        overallResult.Errors.AddRange(layerResult.Errors);
                        overallResult.Warnings.AddRange(layerResult.Warnings);
                        overallResult.ConfidenceScore = Math.Min(overallResult.ConfidenceScore, layerResult.ConfidenceScore);

                        _logger.LogWarning("Validation layer {LayerName} failed with {ErrorCount} errors",
                            layer.LayerName, layerResult.Errors.Count);

                        
                        _logger.LogWarning("Validation layer {LayerName} failed with {ErrorCount} errors", 
                            layer.LayerName, layerResult.Errors.Count);
                        
                        if (_config.FailFast) break;
                    }
                }

                await _auditTrail.LogAsync("BlockValidationCompleted", new
                {
                await _auditTrail.LogAsync("BlockValidationCompleted", new 
                { 
                    BlockHash = block?.BlockHash,
                    IsValid = overallResult.Success,
                    ErrorCount = overallResult.Errors.Count,
                    ConfidenceScore = overallResult.ConfidenceScore
                });

                return overallResult;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Block validation failed for block {BlockHash}", block?.BlockHash);
                throw new ValidatorOperationException("Block validation failed", ex);
            }
        }

        public async Task<ValidationResult> ValidateTransactionAsync(Transaction transaction)
        {
            _logger.LogInformation("Starting transaction validation for {TransactionKoreId}", transaction?.TransactionKoreId);

            var overallResult = new ValidationResult { Success = true };

            try
            {
                await _auditTrail.LogAsync("TransactionValidationStarted", new
                {
            
            var overallResult = new ValidationResult { Success = true };
            
            try
            {
                await _auditTrail.LogAsync("TransactionValidationStarted", new 
                { 
                    TransactionKoreId = transaction?.TransactionKoreId,
                    Amount = transaction?.Amount,
                    Sender = transaction?.Sender,
                    Receiver = transaction?.Receiver
                });

                foreach (var layer in _validationLayers.OrderBy(l => l.Priority))
                {
                    var layerResult = await layer.ValidateTransactionAsync(transaction);
                    if (!layerResult.Success)
                    {
                        overallResult.Success = false;
                        overallResult.Errors.AddRange(layerResult.Errors);
                        overallResult.Warnings.AddRange(layerResult.Warnings);
                        overallResult.ConfidenceScore = Math.Min(overallResult.ConfidenceScore, layerResult.ConfidenceScore);

                        
                        if (_config.FailFast) break;
                    }
                }

                await _auditTrail.LogAsync("TransactionValidationCompleted", new
                {
                await _auditTrail.LogAsync("TransactionValidationCompleted", new 
                { 
                    TransactionKoreId = transaction?.TransactionKoreId,
                    IsValid = overallResult.Success,
                    ErrorCount = overallResult.Errors.Count,
                    ConfidenceScore = overallResult.ConfidenceScore
                });

                return overallResult;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Transaction validation failed for {TransactionKoreId}", transaction?.TransactionKoreId);
                throw new ValidatorOperationException("Transaction validation failed", ex);
            }
        }

        public void AddCustomValidationLayer(IValidationLayer customLayer)
        {
            if (customLayer == null)
                throw new ValidatorConfigurationException("Custom layer cannot be null");

                
            _validationLayers.Add(customLayer);
            _logger.LogInformation("Added custom validation layer: {LayerName}", customLayer.LayerName);
        }

        public void InsertValidationLayer(int index, IValidationLayer layer)
        {
            if (index < 0 || index > _validationLayers.Count)
                throw new ValidatorConfigurationException("Invalid layer index");

                
            _validationLayers.Insert(index, layer);
            _logger.LogInformation("Inserted validation layer {LayerName} at index {Index}", layer.LayerName, index);
        }
    }
}
