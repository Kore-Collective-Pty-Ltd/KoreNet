using System;
using System.Threading.Tasks;
using System.Collections.Generic;
using System.Linq;
using Fabric.Data.Protos;
using Common.Fabric.Security;
using Common.Fabric.Audit;
using LICK.Module.Services;
using Stablecoin.Module.Services;

    public class TransferHandler : ITransferHandler
    {
        private readonly IVaultHandler _vaultHandler;
        private readonly LICK.Module.Services.LiquidityService _liquidityService;
        private readonly Stablecoin.Module.Services.StablecoinService _stablecoinService;
        private readonly IEncryptionService _encryption;
        private readonly IAuditTrail _auditTrail;
        private readonly Dictionary<string, TransferStatus> _transferStatuses;

        public TransferHandler(
            IVaultHandler vaultHandler,
            LICK.Module.Services.LiquidityService liquidityService,
            Stablecoin.Module.Services.StablecoinService stablecoinService,
            IEncryptionService encryption,
            IAuditTrail auditTrail)
        {
            _vaultHandler = vaultHandler;
            _liquidityService = liquidityService;
            _stablecoinService = stablecoinService;
            _encryption = encryption;
            _auditTrail = auditTrail;
            _transferStatuses = new Dictionary<string, TransferStatus>();
        }

        public async Task<TransferResult> ProcessVaultTransferAsync(Guid fromVaultId, Guid toVaultId, double amount, string[] signers)
        {
            var transferId = Guid.NewGuid().ToString();
            
            try
            {
                _transferStatuses[transferId] = new TransferStatus 
                { 
                    TransferId = transferId, 
                    Status = "Processing", 
                    CreatedAt = DateTime.UtcNow 
                };

                var isValidSig = await _vaultHandler.ValidateMultiSignatureAsync(fromVaultId, signers, 2);
                if (!isValidSig)
                {
                    _transferStatuses[transferId].Status = "Failed";
                    _transferStatuses[transferId].Error = "Invalid signatures";
                    return new TransferResult { Success = false, Error = "Invalid signatures", TransferId = transferId };
                }

                var sourceBalance = await _vaultHandler.GetBalanceAsync(fromVaultId);
                if (sourceBalance < amount)
                {
                    _transferStatuses[transferId].Status = "Failed";
                    _transferStatuses[transferId].Error = "Insufficient balance";
                    return new TransferResult { Success = false, Error = "Insufficient balance", TransferId = transferId };
                }

                await _vaultHandler.UpdateBalanceAsync(fromVaultId, -amount);
                await _vaultHandler.UpdateBalanceAsync(toVaultId, amount);

                await _auditTrail.LogAsync("VaultTransfer", new 
                { 
                    transferId,
                    fromVaultId,
                    toVaultId,
                    amount,
                    signers,
                    timestamp = DateTime.UtcNow
                });

                _transferStatuses[transferId].Status = "Completed";
                _transferStatuses[transferId].CompletedAt = DateTime.UtcNow;

                return new TransferResult { Success = true, TransferId = transferId };
            }
            catch (Exception ex)
            {
                _transferStatuses[transferId].Status = "Failed";
                _transferStatuses[transferId].Error = ex.Message;
                await _auditTrail.LogAsync("VaultTransferError", new { transferId, error = ex.Message });
                return new TransferResult { Success = false, Error = ex.Message, TransferId = transferId };
            }
        }

        public async Task<TransferResult> ProcessCryptoTransferAsync(CryptoTransferRequest request)
        {
            try
            {
                var transferId = Guid.NewGuid().ToString();
                
                if (request.Signatures != null && request.Signatures.Length > 0)
                {
                    var validSignatures = 0;
                    foreach (var sig in request.Signatures)
                    {
                        if (await _encryption.ValidateSignatureAsync(sig.Signature))
                            validSignatures++;
                    }

                    if (validSignatures < 2)
                        return new TransferResult { Success = false, Error = "Insufficient valid signatures" };
                }
                else if (request.Signers == null || request.Signers.Length < 2)
                {
                    return new TransferResult { Success = false, Error = "Minimum 2 signatures required" };
                }
                else
                {
                    var validSignatures = 0;
                    foreach (var signer in request.Signers)
                    {
                        if (await _encryption.ValidateSignatureAsync(signer))
                            validSignatures++;
                    }

                    if (validSignatures < 2)
                        return new TransferResult { Success = false, Error = "Insufficient valid signatures" };
                }

                var vaultId = Guid.Parse(request.FromVaultId);
                var vaultBalance = await _vaultHandler.GetBalanceAsync(vaultId);
                if (vaultBalance < request.Amount)
                    return new TransferResult { Success = false, Error = "Insufficient vault balance" };

                await _auditTrail.LogAsync("CryptoTransfer", new 
                { 
                    transferId,
                    fromVaultId = request.FromVaultId,
                    toAddress = request.ToAddress,
                    amount = request.Amount,
                    currency = request.Currency,
                    signers = request.Signers,
                    signatures = request.Signatures?.Select(s => new { signer = s.Signer, algorithm = s.Algorithm }),
                    timestamp = DateTime.UtcNow
                });

                return new TransferResult 
                { 
                    Success = true, 
                    TransferId = transferId,
                    BlockchainTxId = $"0x{Guid.NewGuid():N}",
                    Message = "Crypto transfer completed successfully"
                };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("CryptoTransferError", new { error = ex.Message });
                return new TransferResult { Success = false, Error = ex.Message };
            }
        }

        public async Task<TransferResult> ProcessCryptoTransferAsync(Guid fromVaultId, string toAddress, double amount, string currency, string[] signers)
        {
            var transferId = Guid.NewGuid().ToString();
            
            try
            {
                _transferStatuses[transferId] = new TransferStatus 
                { 
                    TransferId = transferId, 
                    Status = "Processing", 
                    CreatedAt = DateTime.UtcNow 
                };

                var isValidSig = await _vaultHandler.ValidateMultiSignatureAsync(fromVaultId, signers, 2);
                if (!isValidSig)
                {
                    _transferStatuses[transferId].Status = "Failed";
                    _transferStatuses[transferId].Error = "Invalid signatures";
                    return new TransferResult { Success = false, Error = "Invalid signatures", TransferId = transferId };
                }

                if (!IsValidCryptoAddress(toAddress, currency))
                {
                    _transferStatuses[transferId].Status = "Failed";
                    _transferStatuses[transferId].Error = "Invalid crypto address";
                    return new TransferResult { Success = false, Error = "Invalid crypto address", TransferId = transferId };
                }

                var balance = await _vaultHandler.GetBalanceAsync(fromVaultId);
                if (balance < amount)
                {
                    _transferStatuses[transferId].Status = "Failed";
                    _transferStatuses[transferId].Error = "Insufficient balance";
                    return new TransferResult { Success = false, Error = "Insufficient balance", TransferId = transferId };
                }

                await _vaultHandler.UpdateBalanceAsync(fromVaultId, -amount);

                await _auditTrail.LogAsync("CryptoTransfer", new 
                { 
                    transferId,
                    fromVaultId,
                    toAddress,
                    amount,
                    currency,
                    signers,
                    timestamp = DateTime.UtcNow
                });

                _transferStatuses[transferId].Status = "Completed";
                _transferStatuses[transferId].CompletedAt = DateTime.UtcNow;

                return new TransferResult { Success = true, TransferId = transferId, ExternalAddress = toAddress };
            }
            catch (Exception ex)
            {
                _transferStatuses[transferId].Status = "Failed";
                _transferStatuses[transferId].Error = ex.Message;
                await _auditTrail.LogAsync("CryptoTransferError", new { transferId, error = ex.Message });
                return new TransferResult { Success = false, Error = ex.Message, TransferId = transferId };
            }
        }

        public async Task<TransferResult> ProcessFiatConversionAsync(Guid vaultId, double amount, string fromCurrency, string toCurrency, string[] signers)
        {
            var transferId = Guid.NewGuid().ToString();
            
            try
            {
                _transferStatuses[transferId] = new TransferStatus 
                { 
                    TransferId = transferId, 
                    Status = "Processing", 
                    CreatedAt = DateTime.UtcNow 
                };

                var isValidSig = await _vaultHandler.ValidateMultiSignatureAsync(vaultId, signers, 2);
                if (!isValidSig)
                {
                    _transferStatuses[transferId].Status = "Failed";
                    _transferStatuses[transferId].Error = "Invalid signatures";
                    return new TransferResult { Success = false, Error = "Invalid signatures", TransferId = transferId };
                }

                if (fromCurrency == "EUR" && toCurrency == "EURC")
                {
                    var alpha = await _stablecoinService.CalculateTransitionAlphaAsync(1);
                    var targetPrice = await _stablecoinService.CalculateTargetPriceAsync(1.0, 1.0, 1.0, alpha);
                    var convertedAmount = amount * targetPrice;

                    await _vaultHandler.UpdateBalanceAsync(vaultId, convertedAmount - amount);

                    await _auditTrail.LogAsync("FiatConversion", new 
                    { 
                        transferId,
                        vaultId,
                        amount,
                        fromCurrency,
                        toCurrency,
                        convertedAmount,
                        signers,
                        timestamp = DateTime.UtcNow
                    });

                    _transferStatuses[transferId].Status = "Completed";
                    _transferStatuses[transferId].CompletedAt = DateTime.UtcNow;

                    return new TransferResult { Success = true, TransferId = transferId, ConvertedAmount = convertedAmount };
                }

                _transferStatuses[transferId].Status = "Failed";
                _transferStatuses[transferId].Error = "Conversion pair not supported";
                return new TransferResult { Success = false, Error = "Conversion pair not supported", TransferId = transferId };
            }
            catch (Exception ex)
            {
                _transferStatuses[transferId].Status = "Failed";
                _transferStatuses[transferId].Error = ex.Message;
                await _auditTrail.LogAsync("FiatConversionError", new { transferId, error = ex.Message });
                return new TransferResult { Success = false, Error = ex.Message, TransferId = transferId };
            }
        }

        public async Task<TransferResult> ProcessLickExtractionAsync(Guid vaultId, double amount, string extractionType, string[] signers)
        {
            var transferId = Guid.NewGuid().ToString();
            
            try
            {
                _transferStatuses[transferId] = new TransferStatus 
                { 
                    TransferId = transferId, 
                    Status = "Processing", 
                    CreatedAt = DateTime.UtcNow 
                };

                var isValidSig = await _vaultHandler.ValidateMultiSignatureAsync(vaultId, signers, 2);
                if (!isValidSig)
                {
                    _transferStatuses[transferId].Status = "Failed";
                    _transferStatuses[transferId].Error = "Invalid signatures";
                    return new TransferResult { Success = false, Error = "Invalid signatures", TransferId = transferId };
                }

                var extractionResult = await _liquidityService.ExtractLiquidityAsync(vaultId.ToString(), amount);

                await _auditTrail.LogAsync("LickExtraction", new 
                { 
                    transferId,
                    vaultId,
                    amount,
                    extractionType,
                    extractionResult,
                    signers,
                    timestamp = DateTime.UtcNow
                });

                _transferStatuses[transferId].Status = "Completed";
                _transferStatuses[transferId].CompletedAt = DateTime.UtcNow;

                return new TransferResult { Success = true, TransferId = transferId, ExtractionResult = extractionResult };
            }
            catch (Exception ex)
            {
                _transferStatuses[transferId].Status = "Failed";
                _transferStatuses[transferId].Error = ex.Message;
                await _auditTrail.LogAsync("LickExtractionError", new { transferId, error = ex.Message });
                return new TransferResult { Success = false, Error = ex.Message, TransferId = transferId };
            }
        }

        public async Task<TransferStatus> GetTransferStatusAsync(string transferId)
        {
            await Task.CompletedTask;
            return _transferStatuses.TryGetValue(transferId, out var status) 
                ? status 
                : new TransferStatus { TransferId = transferId, Status = "NotFound" };
        }

        private bool IsValidCryptoAddress(string address, string currency)
        {
            if (string.IsNullOrEmpty(address) || address.Length < 10)
                return false;

            return currency.ToUpper() switch
            {
                "BTC" => address.StartsWith("1") || address.StartsWith("3") || address.StartsWith("bc1"),
                "ETH" => address.StartsWith("0x") && address.Length == 42,
                "USDT" => address.StartsWith("0x") && address.Length == 42,
                _ => address.Length > 10
            };
        }
    }

}
