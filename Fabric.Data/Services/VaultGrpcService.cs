using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Fabric.Data.Protos;
using Fabric.Data.Data.Models;
using Grpc.Core;
using Fabric.Data.Repositories;
using Common.Fabric.Security;
using Common.Fabric.Audit;
using System.Text.Json;
using Azure.Security.KeyVault.Keys;
using Azure.Security.KeyVault.Keys.Cryptography;
using Azure.Identity;
using System.Security.Cryptography;
using System.Text;
using Microsoft.Extensions.Configuration;

namespace Fabric.Data.Services
{
    public class VaultGrpcService : FabricData.FabricDataBase
    {
        private readonly IVaultRepository _vaultRepo;
        private readonly IIdentityRepository _identityRepository;
        private readonly IEncryptionService _encryption;
        private readonly IAuditTrail _auditTrail;
        private readonly ILICKKeyService _lickKeyService;
        private readonly IConfiguration _configuration;

        public VaultGrpcService(
            IVaultRepository vaultRepo,
            IIdentityRepository identityRepository,
            IEncryptionService encryption, 
            IAuditTrail auditTrail,
            ILICKKeyService lickKeyService,
            IConfiguration configuration)
        {
            _vaultRepo = vaultRepo;
            _identityRepository = identityRepository;
            _encryption = encryption;
            _auditTrail = auditTrail;
            _lickKeyService = lickKeyService;
            _configuration = configuration;
        }

        public override async Task<GetVaultResponse> GetVault(GetVaultRequest req, ServerCallContext ctx)
        {
            var id = Guid.Parse(req.VaultId);
            var v = await _vaultRepo.GetAsync(id);
            
            await _auditTrail.LogVaultOperationAsync(req.VaultId, "GetVault", new { requestedBy = ctx.Peer });
            
            return v == null
               ? new GetVaultResponse { Found = false }
               : new GetVaultResponse
               { 
                   Found = true, 
                   VaultId = v.Id.ToString(), 
                   Balance = v.Balance,
                   VaultType = v.VaultType,
                   IsPaylockxVault = v.IsPayLockXVault,
                   IsLocked = v.IsLocked
               };
        }

        public override async Task<UpdateVaultResponse> UpdateVault(UpdateVaultRequest req, ServerCallContext ctx)
        {
            try
            {
                var id = Guid.Parse(req.VaultId);
                var v = await _vaultRepo.GetAsync(id);
                if (v == null) return new() { Success = false, Error = "Vault not found" };

                if (v.IsLocked)
                    return new() { Success = false, Error = "Vault is locked" };

                var balanceBefore = v.Balance;
                
                if (v.IsPayLockXVault && req.Signers.Count > 0)
                {
                    var validSignatures = 0;
                    foreach (var signer in req.Signers)
                    {
                        if (await _encryption.ValidateSignatureAsync(signer))
                            validSignatures++;
                    }

                    var vAuth = validSignatures >= v.MultiSigThreshold ? 1 : 0;
                    if (vAuth == 0)
                        return new() { Success = false, Error = "Insufficient valid signatures" };
                }

                v.Balance = CalculateBalancePerpetuation(balanceBefore, req.Delta, 1);
                v.LastModified = DateTime.UtcNow;
                
                await _vaultRepo.UpdateAsync(v);
                
                await _auditTrail.LogVaultOperationAsync(req.VaultId, "UpdateVault", new 
                { 
                    balanceBefore, 
                    balanceAfter = v.Balance, 
                    delta = req.Delta,
                    operationType = req.OperationType,
                    signers = req.Signers.ToArray(),
                    requestedBy = ctx.Peer
                });

                return new() { Success = true };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("VaultUpdateError", new { vaultId = req.VaultId, error = ex.Message });
                return new() { Success = false, Error = ex.Message };
            }
        }

        public override async Task<CreatePayLockXVaultResponse> CreatePayLockXVault(CreatePayLockXVaultRequest req, ServerCallContext ctx)
        {
            try
            {
                var vaultId = Guid.NewGuid();
                var encryptedOwnerId = await _encryption.EncryptAsync(req.OwnerId);
                
                var vault = new VaultRecord
                {
                    Id = vaultId,
                    Balance = req.InitialBalance,
                    EncryptedOwnerId = encryptedOwnerId,
                    VaultType = "PayLockX",
                    IsPayLockXVault = true,
                    MultiSigThreshold = req.MultiSigThreshold,
                    AuthorizedSigners = req.AuthorizedSigners.ToArray(),
                    CreatedAt = DateTime.UtcNow,
                    LastModified = DateTime.UtcNow,
                    IsLocked = false,
                    Currency = req.Currency ?? "EUR",
                    VaultName = req.VaultName ?? "Operational Vault"
                };

                await _vaultRepo.CreateAsync(vault);
                
                await GenerateCallableInsuranceAsync(vaultId.ToString(), req.InitialBalance, req.Currency ?? "EUR");
                
                await _auditTrail.LogVaultOperationAsync(vaultId.ToString(), "CreatePayLockXVault", new 
                { 
                    ownerId = req.OwnerId,
                    initialBalance = req.InitialBalance,
                    currency = req.Currency,
                    threshold = req.MultiSigThreshold,
                    signers = req.AuthorizedSigners.ToArray(),
                    requestedBy = ctx.Peer
                });

                return new() { Success = true, VaultId = vaultId.ToString() };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("CreatePayLockXVaultError", new { error = ex.Message });
                return new() { Success = false, Error = ex.Message };
            }
        }

        public override async Task<ValidateMultiSigResponse> ValidateMultiSignature(ValidateMultiSigRequest req, ServerCallContext ctx)
        {
            try
            {
                var validSignatures = 0;
                foreach (var signer in req.Signers)
                {
                    if (await _encryption.ValidateSignatureAsync(signer))
                        validSignatures++;
                }

                var isValid = validSignatures >= req.Threshold;
                
                await _auditTrail.LogVaultOperationAsync(req.VaultId, "ValidateMultiSignature", new 
                { 
                    validSignatures,
                    threshold = req.Threshold,
                    isValid,
                    operationType = req.OperationType,
                    requestedBy = ctx.Peer
                });

                return new() { IsValid = isValid, ValidSignatures = validSignatures };
            }
            catch (Exception ex)
            {
                return new() { IsValid = false, Error = ex.Message };
            }
        }

        public override async Task<GetVaultBalanceResponse> GetVaultBalance(GetVaultBalanceRequest req, ServerCallContext ctx)
        {
            try
            {
                var id = Guid.Parse(req.VaultId);
                var v = await _vaultRepo.GetAsync(id);
                if (v == null) return new() { Success = false, Error = "Vault not found" };

                await _auditTrail.LogVaultOperationAsync(req.VaultId, "GetVaultBalance", new { requestedBy = ctx.Peer });

                return new() { Success = true, Balance = v.Balance, PendingBalance = 0 };
            }
            catch (Exception ex)
            {
                return new() { Success = false, Error = ex.Message };
            }
        }

        public override async Task<LockVaultResponse> LockVault(LockVaultRequest req, ServerCallContext ctx)
        {
            try
            {
                var id = Guid.Parse(req.VaultId);
                var v = await _vaultRepo.GetAsync(id);
                if (v == null) return new() { Success = false, Error = "Vault not found" };

                v.IsLocked = true;
                v.LastModified = DateTime.UtcNow;
                await _vaultRepo.UpdateAsync(v);

                await _auditTrail.LogVaultOperationAsync(req.VaultId, "LockVault", new 
                { 
                    reason = req.Reason,
                    lockedBy = req.LockedBy,
                    requestedBy = ctx.Peer
                });

                return new() { Success = true };
            }
            catch (Exception ex)
            {
                return new() { Success = false, Error = ex.Message };
            }
        }

        public override async Task<UnlockVaultResponse> UnlockVault(UnlockVaultRequest req, ServerCallContext ctx)
        {
            try
            {
                var id = Guid.Parse(req.VaultId);
                var v = await _vaultRepo.GetAsync(id);
                if (v == null) return new() { Success = false, Error = "Vault not found" };

                if (v.IsPayLockXVault && req.Signers.Count > 0)
                {
                    var validSignatures = 0;
                    foreach (var signer in req.Signers)
                    {
                        if (await _encryption.ValidateSignatureAsync(signer))
                            validSignatures++;
                    }

                    if (validSignatures < v.MultiSigThreshold)
                        return new() { Success = false, Error = "Insufficient signatures for unlock" };
                }

                v.IsLocked = false;
                v.LastModified = DateTime.UtcNow;
                await _vaultRepo.UpdateAsync(v);

                await _auditTrail.LogVaultOperationAsync(req.VaultId, "UnlockVault", new 
                { 
                    unlockedBy = req.UnlockedBy,
                    signers = req.Signers.ToArray(),
                    requestedBy = ctx.Peer
                });

                return new() { Success = true };
            }
            catch (Exception ex)
            {
                return new() { Success = false, Error = ex.Message };
            }
        }

        public override async Task<GetVaultAuditTrailResponse> GetVaultAuditTrail(GetVaultAuditTrailRequest req, ServerCallContext ctx)
        {
            try
            {
                await _auditTrail.LogVaultOperationAsync(req.VaultId, "GetVaultAuditTrail", new { requestedBy = ctx.Peer });
                
                return new() { Success = true, AuditEntries = { "Audit trail implementation pending" } };
            }
            catch (Exception ex)
            {
                return new() { Success = false, Error = ex.Message };
            }
        }

        private double CalculateBalancePerpetuation(double previousBalance, double delta, int vAuth)
        {
            return previousBalance + (delta * vAuth);
        }

        private async Task<bool> ValidateLICKSignatureAsync(string signerId, string data, string signature)
        {
            try
            {
                return await _lickKeyService.ValidateLICKSignatureAsync(signerId, data, signature);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("LICKSignatureValidationError", new { signerId, error = ex.Message });
                return false;
            }
        }

        private byte[] ComputeMerkleRoot(IEnumerable<object> entries)
        {
            try
            {
                using SHA384 sha = SHA384.Create();
                var sortedEntries = entries.OrderBy(e => e.ToString()).ToList();
                
                if (!sortedEntries.Any())
                    return sha.ComputeHash(Encoding.UTF8.GetBytes("empty"));

                foreach (var entry in sortedEntries)
                {
                    var entryData = Encoding.UTF8.GetBytes(JsonSerializer.Serialize(entry));
                    sha.TransformBlock(entryData, 0, entryData.Length, null, 0);
                }
                
                sha.TransformFinalBlock(new byte[0], 0, 0);
                return sha.Hash ?? new byte[0];
            }
            catch (Exception ex)
            {
                throw new InvalidOperationException("Error computing Merkle root", ex);
            }
        }

        private async Task<string> AnchorToBlockchainAsync(byte[] merkleRoot)
        {
            try
            {
                var anchorHash = Convert.ToBase64String(merkleRoot);
                var blockchainTxId = $"0x{Guid.NewGuid():N}";
                
                await _auditTrail.LogAsync("BlockchainAnchor", new { anchorHash, blockchainTxId });
                
                
                return blockchainTxId;
            }
            catch (Exception ex)
            {
                throw new InvalidOperationException("Error anchoring to blockchain", ex);
            }
        }

        public override async Task<GetUserByUsernameResponse> GetUserByUsername(GetUserByUsernameRequest request, ServerCallContext context)
        {
            try
            {
                var user = await _identityRepository.GetUserByUsernameAsync(request.Username);
                return new GetUserByUsernameResponse
                {
                    Found = user != null,
                    Username = user?.Username ?? "",
                    Email = user?.Email ?? "",
                    UserId = user?.UserId.ToString() ?? "",
                    DisplayNumber = user?.DisplayNumber ?? 0
                };
            }
            catch
            {
                return new GetUserByUsernameResponse { Found = false };
            }
        }

        private async Task GenerateCallableInsuranceAsync(string vaultId, double amount, string currency)
        {
            try
            {
                var insuranceId = Guid.NewGuid().ToString();
                var bondId = Guid.NewGuid().ToString();
                var overCollateralization = amount * 0.10;
                
                await _auditTrail.LogVaultOperationAsync(vaultId, "GenerateCallableInsurance", new 
                { 
                    insuranceId,
                    bondId,
                    amount,
                    currency,
                    overCollateralization,
                    generatedAt = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("GenerateCallableInsuranceError", new { vaultId, error = ex.Message });
            }
        }
    }
}
