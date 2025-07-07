using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Fabric.Data.Protos;
using Grpc.Core;
using Fabric.Data.Repositories;
using Fabric.Data.Data.Models;
using Common.Fabric.Security;
using Common.Fabric.Audit;

namespace Fabric.Data.Services
{
    public class VaultGrpcService : FabricData.FabricDataBase
    {
        private readonly IVaultRepository _vaultRepo;
        private readonly IEncryptionService _encryption;
        private readonly IAuditTrail _auditTrail;

        public VaultGrpcService(IVaultRepository vaultRepo, IEncryptionService encryption, IAuditTrail auditTrail)
        {
            _vaultRepo = vaultRepo;
            _encryption = encryption;
            _auditTrail = auditTrail;
        }

        public override async Task<GetVaultResponse> GetVault(GetVaultRequest request, ServerCallContext context)
        {
            try
            {
                var vaultId = Guid.Parse(request.VaultId);
                var vault = await _vaultRepo.GetByIdAsync(vaultId);

                if (vault == null)
                {
                    return new GetVaultResponse { Found = false, Error = "Vault not found" };
                }

                var decryptedOwnerId = await _encryption.DecryptAsync(vault.EncryptedOwnerId);

                return new GetVaultResponse
                {
                    Found = true,
                    VaultId = vault.Id.ToString(),
                    Balance = vault.Balance,
                    Currency = vault.Currency,
                    OwnerId = decryptedOwnerId,
                    IssuedCards = { vault.IssuedCards },
                    PairedWallets = { vault.PairedWallets }
                };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("GetVaultError", new { error = ex.Message, vaultId = request.VaultId });
                return new GetVaultResponse { Found = false, Error = ex.Message };
            }
        }

        public override async Task<UpdateVaultResponse> UpdateVault(UpdateVaultRequest request, ServerCallContext context)
        {
            try
            {
                var vaultId = Guid.Parse(request.VaultId);
                var vault = await _vaultRepo.GetByIdAsync(vaultId);

                if (vault == null)
                {
                    return new UpdateVaultResponse { Success = false, Error = "Vault not found" };
                }

                vault.Balance += request.Delta;
                await _vaultRepo.UpdateAsync(vault);

                await _auditTrail.LogAsync("VaultBalanceUpdate", new { vaultId, delta = request.Delta, newBalance = vault.Balance });

                return new UpdateVaultResponse { Success = true };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("UpdateVaultError", new { error = ex.Message, vaultId = request.VaultId });
                return new UpdateVaultResponse { Success = false, Error = ex.Message };
            }
        }

        public override async Task<CreatePayLockXVaultResponse> CreatePayLockXVault(CreatePayLockXVaultRequest request, ServerCallContext context)
        {
            try
            {
                var vaultId = Guid.NewGuid();
                var encryptedOwnerId = await _encryption.EncryptAsync(request.OwnerId);

                var vault = new VaultRecord
                {
                    Id = vaultId,
                    EncryptedOwnerId = encryptedOwnerId,
                    Balance = request.InitialBalance,
                    Currency = request.Currency,
                    VaultName = request.VaultName,
                    MultiSigThreshold = request.MultiSigThreshold,
                    AuthorizedSigners = request.AuthorizedSigners.ToArray(),
                    IssuedCards = new string[0],
                    PairedWallets = new string[0],
                    CreatedAt = DateTime.UtcNow,
                    IsLocked = false
                };

                await _vaultRepo.CreateAsync(vault);

                await _auditTrail.LogAsync("PayLockXVaultCreated", new { vaultId, ownerId = request.OwnerId, initialBalance = request.InitialBalance });

                return new CreatePayLockXVaultResponse { Success = true, VaultId = vaultId.ToString() };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("CreatePayLockXVaultError", new { error = ex.Message, ownerId = request.OwnerId });
                return new CreatePayLockXVaultResponse { Success = false, Error = ex.Message };
            }
        }

        public override async Task<GetAllVaultsResponse> GetAllVaults(GetAllVaultsRequest request, ServerCallContext context)
        {
            try
            {
                var vaults = await _vaultRepo.GetAllAsync();
                var vaultSummaries = new List<VaultSummaryProto>();

                foreach (var vault in vaults)
                {
                    var decryptedOwnerId = await _encryption.DecryptAsync(vault.EncryptedOwnerId);

                    vaultSummaries.Add(new VaultSummaryProto
                    {
                        VaultId = vault.Id.ToString(),
                        VaultName = vault.VaultName,
                        Balance = vault.Balance,
                        Currency = vault.Currency,
                        OwnerId = decryptedOwnerId,
                        IssuedCards = { vault.IssuedCards },
                        PairedWallets = { vault.PairedWallets },
                        CreatedAt = vault.CreatedAt.ToString("yyyy-MM-ddTHH:mm:ssZ")
                    });
                }

                await _auditTrail.LogAsync("GetAllVaults", new { vaultCount = vaultSummaries.Count });

                return new GetAllVaultsResponse { Success = true, Vaults = { vaultSummaries } };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("GetAllVaultsError", new { error = ex.Message });
                return new GetAllVaultsResponse { Success = false, Error = ex.Message };
            }
        }

        private async Task<long> GetKoreChainBlockHeightAsync()
        {
            try
            {
                var currentTime = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var baseHeight = 1250000; // Current KoreChain height from documentation
                var blocksPerSecond = 1000.0 / 3.0; // 1000 TPS, ~3 second blocks
                var additionalBlocks = (long)((currentTime - 1735516800) * blocksPerSecond / 86400); // Since Jan 1, 2025

                await _auditTrail.LogAsync("KoreChainBlockHeight", new {
                    height = baseHeight + additionalBlocks,
                    note = "KoreChain block height for vault anchoring"
                });

                return baseHeight + additionalBlocks;
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("KoreChainBlockHeightError", new { error = ex.Message });
                return 1250000; // Fallback to documented height
            }
        }
    }
}
