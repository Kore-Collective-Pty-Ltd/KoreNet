using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace Common.Fabric.Services
{
    public interface IDualLayerValidatorService
    {
        Task<DualValidationResult> ValidateBothLayersAsync(DualValidationRequest request);
        Task<BitcoinValidationResult> ValidateBitcoinLayerAsync(string txid, int requiredConfirmations = 3);
        Task<SwiftValidationResult> ValidateSwiftLayerAsync(string uetr, string swiftReference);
        Task<SharedLedgerEntry> WriteToSharedLedgerAsync(string txid, string uetr, string merkleProof, string swiftAckHash);
        Task<SharedLedgerEntry> GetSharedLedgerEntryAsync(string txid, string uetr);
        Task<List<SharedLedgerEntry>> GetPendingValidationsAsync();
    }

    public class DualLayerValidatorService : IDualLayerValidatorService
    {
        private readonly ILogger<DualLayerValidatorService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        
        private readonly Dictionary<string, SharedLedgerEntry> _sharedLedger;
        
        private readonly Dictionary<string, BitcoinTransaction> _bitcoinTransactions;
        private readonly Dictionary<string, SwiftAcknowledgment> _swiftAcknowledgments;

        public DualLayerValidatorService(
            ILogger<DualLayerValidatorService> logger,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _sharedLedger = new Dictionary<string, SharedLedgerEntry>();
            _bitcoinTransactions = new Dictionary<string, BitcoinTransaction>();
            _swiftAcknowledgments = new Dictionary<string, SwiftAcknowledgment>();
        }

        public async Task<DualValidationResult> ValidateBothLayersAsync(DualValidationRequest request)
        {
            var validationId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            var startTime = DateTime.UtcNow;

            await _auditTrail.LogAsync("DualLayerValidationStarted", new
            {
                validationId,
                bitcoinTxId = request.BitcoinTxId,
                uetr = request.Uetr,
                swiftReference = request.SwiftReference
            });

            try
            {
                var bitcoinResult = await ValidateBitcoinLayerAsync(request.BitcoinTxId, request.RequiredConfirmations);
                
                _logger.LogInformation(
                    "Bitcoin Layer validation for {TxId}: {Status} ({Confirmations} confirmations)",
                    request.BitcoinTxId, bitcoinResult.IsValid ? "VALID" : "INVALID", bitcoinResult.Confirmations);

                var swiftResult = await ValidateSwiftLayerAsync(request.Uetr, request.SwiftReference);
                
                _logger.LogInformation(
                    "SWIFT Layer validation for UETR {Uetr}: {Status}",
                    request.Uetr, swiftResult.IsValid ? "VALID" : "INVALID");

                var bothValid = bitcoinResult.IsValid && swiftResult.IsValid;
                var state = bothValid ? ValidationState.ConfirmedBoth : ValidationState.PartiallyConfirmed;

                if (bothValid)
                {
                    var ledgerEntry = await WriteToSharedLedgerAsync(
                        request.BitcoinTxId,
                        request.Uetr,
                        bitcoinResult.MerkleProof,
                        swiftResult.AckHash);

                    await _auditTrail.LogAsync("DualLayerValidationCompleted", new
                    {
                        validationId,
                        bitcoinTxId = request.BitcoinTxId,
                        uetr = request.Uetr,
                        state = "confirmed_both",
                        ledgerEntryId = ledgerEntry.LedgerEntryId,
                        processingTimeMs = (DateTime.UtcNow - startTime).TotalMilliseconds
                    });

                    _logger.LogInformation(
                        "Dual-layer validation SUCCESSFUL for Bitcoin TX {TxId} and UETR {Uetr}. Ledger entry: {LedgerEntryId}",
                        request.BitcoinTxId, request.Uetr, ledgerEntry.LedgerEntryId);

                    return new DualValidationResult
                    {
                        ValidationId = validationId,
                        IsValid = true,
                        State = state,
                        BitcoinResult = bitcoinResult,
                        SwiftResult = swiftResult,
                        SharedLedgerEntry = ledgerEntry,
                        Message = "Both layers validated successfully",
                        ProcessingTimeMs = (DateTime.UtcNow - startTime).TotalMilliseconds
                    };
                }
                else
                {
                    var message = new StringBuilder("Validation incomplete: ");
                    if (!bitcoinResult.IsValid)
                        message.Append($"Bitcoin layer failed ({bitcoinResult.Message}). ");
                    if (!swiftResult.IsValid)
                        message.Append($"SWIFT layer failed ({swiftResult.Message}). ");

                    _logger.LogWarning(
                        "Dual-layer validation INCOMPLETE for Bitcoin TX {TxId} and UETR {Uetr}: {Message}",
                        request.BitcoinTxId, request.Uetr, message.ToString());

                    return new DualValidationResult
                    {
                        ValidationId = validationId,
                        IsValid = false,
                        State = state,
                        BitcoinResult = bitcoinResult,
                        SwiftResult = swiftResult,
                        Message = message.ToString(),
                        ProcessingTimeMs = (DateTime.UtcNow - startTime).TotalMilliseconds
                    };
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, 
                    "Error during dual-layer validation for Bitcoin TX {TxId} and UETR {Uetr}",
                    request.BitcoinTxId, request.Uetr);

                await _auditTrail.LogAsync("DualLayerValidationFailed", new
                {
                    validationId,
                    bitcoinTxId = request.BitcoinTxId,
                    uetr = request.Uetr,
                    error = ex.Message,
                    processingTimeMs = (DateTime.UtcNow - startTime).TotalMilliseconds
                });

                return new DualValidationResult
                {
                    ValidationId = validationId,
                    IsValid = false,
                    State = ValidationState.Failed,
                    Message = $"Validation failed: {ex.Message}",
                    ProcessingTimeMs = (DateTime.UtcNow - startTime).TotalMilliseconds
                };
            }
        }

        public async Task<BitcoinValidationResult> ValidateBitcoinLayerAsync(string txid, int requiredConfirmations = 3)
        {
            await Task.Delay(10); // Simulate blockchain query

            if (!_bitcoinTransactions.TryGetValue(txid, out var btcTx))
            {
                btcTx = new BitcoinTransaction
                {
                    TxId = txid,
                    Confirmations = new Random().Next(0, 6),
                    BlockHash = $"0000000000000000000{Guid.NewGuid():N}".Substring(0, 64),
                    BlockHeight = 800000 + new Random().Next(0, 10000),
                    Timestamp = DateTime.UtcNow.AddMinutes(-30)
                };
                _bitcoinTransactions[txid] = btcTx;
            }

            var isValid = btcTx.Confirmations >= requiredConfirmations;
            var merkleProof = isValid ? GenerateMerkleProof(txid, btcTx.BlockHash) : string.Empty;

            await _auditTrail.LogAsync("BitcoinLayerValidated", new
            {
                txid,
                confirmations = btcTx.Confirmations,
                requiredConfirmations,
                isValid,
                blockHash = btcTx.BlockHash
            });

            return new BitcoinValidationResult
            {
                TxId = txid,
                IsValid = isValid,
                Confirmations = btcTx.Confirmations,
                RequiredConfirmations = requiredConfirmations,
                BlockHash = btcTx.BlockHash,
                BlockHeight = btcTx.BlockHeight,
                MerkleProof = merkleProof,
                Message = isValid 
                    ? $"Transaction confirmed with {btcTx.Confirmations} confirmations" 
                    : $"Insufficient confirmations: {btcTx.Confirmations}/{requiredConfirmations}",
                ValidatedAt = DateTime.UtcNow
            };
        }

        public async Task<SwiftValidationResult> ValidateSwiftLayerAsync(string uetr, string swiftReference)
        {
            await Task.Delay(10); // Simulate SWIFT network query

            var key = $"{uetr}:{swiftReference}";
            if (!_swiftAcknowledgments.TryGetValue(key, out var swiftAck))
            {
                swiftAck = new SwiftAcknowledgment
                {
                    Uetr = uetr,
                    SwiftReference = swiftReference,
                    Status = new Random().Next(0, 10) > 2 ? "ACCP" : "PENDING", // 80% success rate
                    AckTimestamp = DateTime.UtcNow.AddMinutes(-15),
                    CorrespondentBank = "FIATBANKXXX"
                };
                _swiftAcknowledgments[key] = swiftAck;
            }

            var isValid = swiftAck.Status == "ACCP"; // Accepted
            var ackHash = isValid ? GenerateSwiftAckHash(uetr, swiftReference, swiftAck.Status) : string.Empty;

            await _auditTrail.LogAsync("SwiftLayerValidated", new
            {
                uetr,
                swiftReference,
                status = swiftAck.Status,
                isValid,
                correspondentBank = swiftAck.CorrespondentBank
            });

            return new SwiftValidationResult
            {
                Uetr = uetr,
                SwiftReference = swiftReference,
                IsValid = isValid,
                Status = swiftAck.Status,
                AckHash = ackHash,
                CorrespondentBank = swiftAck.CorrespondentBank,
                Message = isValid 
                    ? "SWIFT settlement acknowledged" 
                    : $"SWIFT settlement status: {swiftAck.Status}",
                ValidatedAt = DateTime.UtcNow
            };
        }

        public async Task<SharedLedgerEntry> WriteToSharedLedgerAsync(
            string txid, 
            string uetr, 
            string merkleProof, 
            string swiftAckHash)
        {
            var ledgerEntryId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            var key = $"{txid}:{uetr}";

            var entry = new SharedLedgerEntry
            {
                LedgerEntryId = ledgerEntryId,
                BitcoinTxId = txid,
                Uetr = uetr,
                State = "confirmed_both",
                MerkleTxIdProof = merkleProof,
                SwiftAckHash = swiftAckHash,
                CreatedAt = DateTime.UtcNow,
                LastUpdated = DateTime.UtcNow
            };

            _sharedLedger[key] = entry;

            await _auditTrail.LogAsync("SharedLedgerEntryCreated", new
            {
                ledgerEntryId,
                bitcoinTxId = txid,
                uetr,
                state = "confirmed_both"
            });

            _logger.LogInformation(
                "Created shared ledger entry {LedgerEntryId} for Bitcoin TX {TxId} and UETR {Uetr}",
                ledgerEntryId, txid, uetr);

            return entry;
        }

        public async Task<SharedLedgerEntry> GetSharedLedgerEntryAsync(string txid, string uetr)
        {
            await Task.Delay(1); // Simulate async operation
            var key = $"{txid}:{uetr}";
            return _sharedLedger.TryGetValue(key, out var entry) ? entry : null;
        }

        public async Task<List<SharedLedgerEntry>> GetPendingValidationsAsync()
        {
            await Task.Delay(1); // Simulate async operation
            return _sharedLedger.Values
                .Where(e => e.State != "confirmed_both")
                .ToList();
        }

        private string GenerateMerkleProof(string txid, string blockHash)
        {
            var data = $"{txid}:{blockHash}:{DateTime.UtcNow.Ticks}";
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return BitConverter.ToString(hash).Replace("-", "").ToLower();
        }

        private string GenerateSwiftAckHash(string uetr, string swiftReference, string status)
        {
            var data = $"{uetr}:{swiftReference}:{status}:{DateTime.UtcNow.Ticks}";
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return BitConverter.ToString(hash).Replace("-", "").ToLower();
        }
    }

    public class DualValidationRequest
    {
        public string BitcoinTxId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string SwiftReference { get; set; } = string.Empty;
        public int RequiredConfirmations { get; set; } = 3;
    }

    public class DualValidationResult
    {
        public string ValidationId { get; set; } = string.Empty;
        public bool IsValid { get; set; }
        public ValidationState State { get; set; }
        public BitcoinValidationResult BitcoinResult { get; set; }
        public SwiftValidationResult SwiftResult { get; set; }
        public SharedLedgerEntry SharedLedgerEntry { get; set; }
        public string Message { get; set; } = string.Empty;
        public double ProcessingTimeMs { get; set; }
    }

    public class BitcoinValidationResult
    {
        public string TxId { get; set; } = string.Empty;
        public bool IsValid { get; set; }
        public int Confirmations { get; set; }
        public int RequiredConfirmations { get; set; }
        public string BlockHash { get; set; } = string.Empty;
        public long BlockHeight { get; set; }
        public string MerkleProof { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public DateTime ValidatedAt { get; set; }
    }

    public class SwiftValidationResult
    {
        public string Uetr { get; set; } = string.Empty;
        public string SwiftReference { get; set; } = string.Empty;
        public bool IsValid { get; set; }
        public string Status { get; set; } = string.Empty;
        public string AckHash { get; set; } = string.Empty;
        public string CorrespondentBank { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public DateTime ValidatedAt { get; set; }
    }

    public class SharedLedgerEntry
    {
        public string LedgerEntryId { get; set; } = string.Empty;
        public string BitcoinTxId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string State { get; set; } = string.Empty; // confirmed_both, pending_bitcoin, pending_swift, failed
        public string MerkleTxIdProof { get; set; } = string.Empty;
        public string SwiftAckHash { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public DateTime LastUpdated { get; set; }
    }

    public class BitcoinTransaction
    {
        public string TxId { get; set; } = string.Empty;
        public int Confirmations { get; set; }
        public string BlockHash { get; set; } = string.Empty;
        public long BlockHeight { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class SwiftAcknowledgment
    {
        public string Uetr { get; set; } = string.Empty;
        public string SwiftReference { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty; // ACCP, RJCT, PENDING
        public DateTime AckTimestamp { get; set; }
        public string CorrespondentBank { get; set; } = string.Empty;
    }

    public enum ValidationState
    {
        PendingBitcoin,
        PendingSwift,
        PartiallyConfirmed,
        ConfirmedBoth,
        Failed
    }
}
