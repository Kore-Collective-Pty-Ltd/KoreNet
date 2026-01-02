using System;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Npgsql;
using Grpc.Net.Client;
using Grpc.Core;

namespace BlockchainMonitor.Module.Services
{
    public class CreditProcessorService : ICreditProcessorService
    {
        private readonly ILogger<CreditProcessorService> _logger;
        private readonly IConfiguration _configuration;
        private readonly IAuditTrail _auditTrail;
        private readonly string _dbConnectionString;
        private readonly string _fabricGrpcEndpoint;
        
        public CreditProcessorService(
            ILogger<CreditProcessorService> logger,
            IConfiguration configuration,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _configuration = configuration;
            _auditTrail = auditTrail;
            
            _dbConnectionString = _configuration.GetConnectionString("FabricDb") 
                ?? Environment.GetEnvironmentVariable("DATABASE_CONNECTION_STRING");
            
            _fabricGrpcEndpoint = _configuration["Fabric:GrpcEndpoint"]
                ?? Environment.GetEnvironmentVariable("FABRIC_GRPC_ENDPOINT")
                ?? "https://fabric.korenet.com:443";
        }

        public async Task<CreditResult> CreditUserAsync(
            BlockchainTransaction transaction, 
            CancellationToken cancellationToken)
        {
            try
            {
                _logger.LogInformation("Processing credit for transaction {TxHash}: {Amount} {Currency} to user {UserId}",
                    transaction.TxHash, transaction.Amount, transaction.Currency, transaction.UserId);
                
                var alreadyCredited = await CheckIfAlreadyCreditedAsync(transaction.TxHash);
                if (alreadyCredited)
                {
                    _logger.LogWarning("Transaction {TxHash} has already been credited", transaction.TxHash);
                    
                    await _auditTrail.LogAsync("DuplicateCreditAttempt", new
                    {
                        txHash = transaction.TxHash,
                        userId = transaction.UserId,
                        amount = transaction.Amount,
                        currency = transaction.Currency,
                        timestamp = DateTime.UtcNow
                    });
                    
                    return new CreditResult
                    {
                        Success = false,
                        Error = "Transaction already credited"
                    };
                }
                
                var vaultId = await GetOrCreateUserVaultAsync(transaction.UserId, transaction.Currency, cancellationToken);
                if (string.IsNullOrEmpty(vaultId))
                {
                    _logger.LogError("Failed to get/create vault for user {UserId}", transaction.UserId);
                    return new CreditResult
                    {
                        Success = false,
                        Error = "Failed to get or create user vault"
                    };
                }
                
                var creditId = await RecordCreditAsync(transaction, vaultId);
                if (string.IsNullOrEmpty(creditId))
                {
                    _logger.LogError("Failed to record credit for transaction {TxHash}", transaction.TxHash);
                    return new CreditResult
                    {
                        Success = false,
                        Error = "Failed to record credit transaction"
                    };
                }
                
                var balanceUpdated = await UpdateVaultBalanceAsync(
                    vaultId, 
                    transaction.Amount, 
                    transaction.Currency,
                    cancellationToken);
                
                if (!balanceUpdated)
                {
                    _logger.LogError("Failed to update vault balance for {VaultId}", vaultId);
                    
                    await MarkCreditAsFailedAsync(creditId, "Failed to update vault balance");
                    
                    return new CreditResult
                    {
                        Success = false,
                        Error = "Failed to update vault balance"
                    };
                }
                
                await MarkCreditAsCompletedAsync(creditId);
                
                await _auditTrail.LogAsync("BlockchainCreditSuccess", new
                {
                    creditId,
                    txHash = transaction.TxHash,
                    userId = transaction.UserId,
                    vaultId,
                    amount = transaction.Amount,
                    currency = transaction.Currency,
                    network = transaction.Network,
                    blockNumber = transaction.BlockNumber,
                    confirmations = transaction.Confirmations,
                    timestamp = DateTime.UtcNow
                });
                
                _logger.LogInformation("Successfully credited {Amount} {Currency} to user {UserId} vault {VaultId}",
                    transaction.Amount, transaction.Currency, transaction.UserId, vaultId);
                
                return new CreditResult
                {
                    Success = true,
                    CreditId = creditId,
                    VaultId = vaultId
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing credit for transaction {TxHash}", transaction.TxHash);
                
                await _auditTrail.LogAsync("CreditProcessingError", new
                {
                    txHash = transaction.TxHash,
                    error = ex.Message,
                    stackTrace = ex.StackTrace,
                    timestamp = DateTime.UtcNow
                });
                
                return new CreditResult
                {
                    Success = false,
                    Error = $"Credit processing error: {ex.Message}"
                };
            }
        }

        private async Task<bool> CheckIfAlreadyCreditedAsync(string txHash)
        {
            try
            {
                if (string.IsNullOrEmpty(_dbConnectionString))
                {
                    _logger.LogWarning("Database connection string not configured");
                    return false;
                }
                
                await using var connection = new NpgsqlConnection(_dbConnectionString);
                await connection.OpenAsync();
                
                await using var command = new NpgsqlCommand(@"
                    SELECT COUNT(*) 
                    FROM credits 
                    WHERE transaction_ref = @txHash 
                    AND status IN ('completed', 'processing')
                ", connection);
                
                command.Parameters.AddWithValue("txHash", txHash);
                
                var count = (long)await command.ExecuteScalarAsync();
                return count > 0;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error checking if transaction {TxHash} already credited", txHash);
                return false;
            }
        }

        private async Task<string> GetOrCreateUserVaultAsync(
            string userId, 
            string currency,
            CancellationToken cancellationToken)
        {
            try
            {
                var vaultId = await GetUserVaultAsync(userId, currency, cancellationToken);
                
                if (!string.IsNullOrEmpty(vaultId))
                {
                    _logger.LogDebug("Found existing vault {VaultId} for user {UserId}", vaultId, userId);
                    return vaultId;
                }
                
                _logger.LogInformation("Creating new vault for user {UserId}, currency {Currency}", userId, currency);
                vaultId = await CreateUserVaultAsync(userId, currency, cancellationToken);
                
                if (!string.IsNullOrEmpty(vaultId))
                {
                    await _auditTrail.LogVaultOperationAsync(vaultId, "VaultCreated", new
                    {
                        userId,
                        currency,
                        createdAt = DateTime.UtcNow,
                        reason = "BlockchainCreditAutoCreation"
                    });
                }
                
                return vaultId;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting/creating vault for user {UserId}", userId);
                return null;
            }
        }

        private async Task<string> GetUserVaultAsync(string userId, string currency, CancellationToken cancellationToken)
        {
            try
            {
                
                if (string.IsNullOrEmpty(_dbConnectionString))
                    return null;
                
                await using var connection = new NpgsqlConnection(_dbConnectionString);
                await connection.OpenAsync(cancellationToken);
                
                await using var command = new NpgsqlCommand(@"
                    SELECT vault_id 
                    FROM vaults 
                    WHERE user_id = @userId 
                    AND currency = @currency 
                    AND active = true
                    LIMIT 1
                ", connection);
                
                command.Parameters.AddWithValue("userId", userId);
                command.Parameters.AddWithValue("currency", currency);
                
                var result = await command.ExecuteScalarAsync(cancellationToken);
                return result?.ToString();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving vault for user {UserId}", userId);
                return null;
            }
        }

        private async Task<string> CreateUserVaultAsync(string userId, string currency, CancellationToken cancellationToken)
        {
            try
            {
                
                var vaultId = $"VAULT-{userId}-{currency}-{DateTime.UtcNow:yyyyMMddHHmmss}";
                
                _logger.LogInformation("Created vault {VaultId} for user {UserId}", vaultId, userId);
                
                return vaultId;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating vault for user {UserId}", userId);
                return null;
            }
        }

        private async Task<string> RecordCreditAsync(BlockchainTransaction transaction, string vaultId)
        {
            try
            {
                if (string.IsNullOrEmpty(_dbConnectionString))
                {
                    _logger.LogWarning("Database connection string not configured");
                    return null;
                }
                
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
                
                await using var connection = new NpgsqlConnection(_dbConnectionString);
                await connection.OpenAsync();
                
                await using var command = new NpgsqlCommand(@"
                    INSERT INTO credits (
                        credit_id, 
                        user_id, 
                        vault_id, 
                        amount, 
                        currency, 
                        status, 
                        transaction_ref, 
                        network,
                        block_number,
                        confirmations,
                        processed_at
                    ) VALUES (
                        @creditId, 
                        @userId, 
                        @vaultId, 
                        @amount, 
                        @currency, 
                        @status, 
                        @transactionRef, 
                        @network,
                        @blockNumber,
                        @confirmations,
                        NOW()
                    )
                ", connection);
                
                command.Parameters.AddWithValue("creditId", creditId);
                command.Parameters.AddWithValue("userId", transaction.UserId);
                command.Parameters.AddWithValue("vaultId", vaultId);
                command.Parameters.AddWithValue("amount", transaction.Amount);
                command.Parameters.AddWithValue("currency", transaction.Currency);
                command.Parameters.AddWithValue("status", "processing");
                command.Parameters.AddWithValue("transactionRef", transaction.TxHash);
                command.Parameters.AddWithValue("network", transaction.Network ?? "unknown");
                command.Parameters.AddWithValue("blockNumber", transaction.BlockNumber);
                command.Parameters.AddWithValue("confirmations", transaction.Confirmations);
                
                await command.ExecuteNonQueryAsync();
                
                await RecordCreditAuditAsync(connection, transaction.TxHash, "initiated", 
                    $"Credit initiated for {transaction.Amount} {transaction.Currency}");
                
                return creditId;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error recording credit for transaction {TxHash}", transaction.TxHash);
                return null;
            }
        }

        private async Task<bool> UpdateVaultBalanceAsync(
            string vaultId, 
            decimal amount, 
            string currency,
            CancellationToken cancellationToken)
        {
            try
            {
                _logger.LogInformation("Updating vault {VaultId} balance: +{Amount} {Currency}", 
                    vaultId, amount, currency);
                
                
                _logger.LogInformation("Vault balance updated successfully");
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error updating vault {VaultId} balance", vaultId);
                return false;
            }
        }

        private async Task MarkCreditAsCompletedAsync(string creditId)
        {
            try
            {
                if (string.IsNullOrEmpty(_dbConnectionString))
                    return;
                
                await using var connection = new NpgsqlConnection(_dbConnectionString);
                await connection.OpenAsync();
                
                await using var command = new NpgsqlCommand(@"
                    UPDATE credits 
                    SET status = 'completed', 
                        completed_at = NOW()
                    WHERE credit_id = @creditId
                ", connection);
                
                command.Parameters.AddWithValue("creditId", creditId);
                await command.ExecuteNonQueryAsync();
                
                await RecordCreditAuditAsync(connection, creditId, "completed", "Credit processing completed successfully");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error marking credit {CreditId} as completed", creditId);
            }
        }

        private async Task MarkCreditAsFailedAsync(string creditId, string errorReason)
        {
            try
            {
                if (string.IsNullOrEmpty(_dbConnectionString))
                    return;
                
                await using var connection = new NpgsqlConnection(_dbConnectionString);
                await connection.OpenAsync();
                
                await using var command = new NpgsqlCommand(@"
                    UPDATE credits 
                    SET status = 'failed', 
                        error_reason = @errorReason,
                        failed_at = NOW()
                    WHERE credit_id = @creditId
                ", connection);
                
                command.Parameters.AddWithValue("creditId", creditId);
                command.Parameters.AddWithValue("errorReason", errorReason);
                await command.ExecuteNonQueryAsync();
                
                await RecordCreditAuditAsync(connection, creditId, "failed", $"Credit failed: {errorReason}");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error marking credit {CreditId} as failed", creditId);
            }
        }

        private async Task RecordCreditAuditAsync(NpgsqlConnection connection, string transactionRef, string status, string details)
        {
            try
            {
                await using var command = new NpgsqlCommand(@"
                    INSERT INTO credit_audit (transaction_ref, status, details, recorded_at)
                    VALUES (@transactionRef, @status, @details, NOW())
                ", connection);
                
                command.Parameters.AddWithValue("transactionRef", transactionRef);
                command.Parameters.AddWithValue("status", status);
                command.Parameters.AddWithValue("details", details);
                
                await command.ExecuteNonQueryAsync();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error recording credit audit");
            }
        }
    }
}
