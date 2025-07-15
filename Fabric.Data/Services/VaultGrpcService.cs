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
        private readonly IEncryptionService _encryption;
        private readonly IAuditTrail _auditTrail;
        private readonly ILICKKeyService _lickKeyService;
        private readonly IConfiguration _configuration;

        public VaultGrpcService(
            IVaultRepository vaultRepo, 
            IEncryptionService encryption, 
            IAuditTrail auditTrail,
            ILICKKeyService lickKeyService,
            IConfiguration configuration)
        {
            _vaultRepo = vaultRepo;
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
                    VaultType = VaultType.PayLockX,
                    IsPayLockXVault = true,
                    MultiSigThreshold = req.MultiSigThreshold,
                    AuthorizedSigners = req.AuthorizedSigners.ToArray(),
                    CreatedAt = DateTime.UtcNow,
                    LastModified = DateTime.UtcNow,
                    IsLocked = false
                };

                await _vaultRepo.CreateAsync(vault);
                
                await _auditTrail.LogVaultOperationAsync(vaultId.ToString(), "CreatePayLockXVault", new 
                { 
                    ownerId = req.OwnerId,
                    initialBalance = req.InitialBalance,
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

        public override async Task<CreateInstitutionalVaultResponse> CreateInstitutionalVault(CreateInstitutionalVaultRequest req, ServerCallContext ctx)
        {
            try
            {
                var encryptedOwnerId = await _encryption.EncryptAsync(req.OwnerId);
                var vaultId = Guid.NewGuid();

                var vaultType = Enum.Parse<VaultType>(req.VaultType, true);
                var jurisdiction = Enum.Parse<JurisdictionType>(req.Jurisdiction, true);

                var vault = new VaultRecord
                {
                    Id = vaultId,
                    Balance = req.InitialBalance,
                    EncryptedOwnerId = encryptedOwnerId,
                    VaultType = vaultType,
                    IsPayLockXVault = false,
                    MultiSigThreshold = req.MultiSigThreshold,
                    AuthorizedSigners = req.AuthorizedSigners.ToArray(),
                    WeeklyLimit = req.WeeklyLimit,
                    Jurisdiction = jurisdiction,
                    RegulatoryComplianceLevel = req.RegulatoryComplianceLevel,
                    CreatedAt = DateTime.UtcNow,
                    LastModified = DateTime.UtcNow,
                    AuditTrail = $"Created institutional vault: {vaultType}",
                    IsLocked = false
                };

                await _vaultRepository.CreateAsync(vault);

                await _auditTrail.LogVaultOperationAsync(vaultId.ToString(), "CreateInstitutionalVault", new
                {
                    ownerId = req.OwnerId,
                    vaultType = req.VaultType,
                    jurisdiction = req.Jurisdiction,
                    initialBalance = req.InitialBalance,
                    threshold = req.MultiSigThreshold,
                    weeklyLimit = req.WeeklyLimit,
                    requestedBy = ctx.Peer
                });

                return new CreateInstitutionalVaultResponse
                {
                    Success = true,
                    VaultId = vaultId.ToString()
                };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("CreateInstitutionalVaultError", new { error = ex.Message, request = req });
                return new CreateInstitutionalVaultResponse { Success = false, Error = ex.Message };
            }
        }

        public override async Task<CreateSovereignVaultResponse> CreateSovereignVault(CreateSovereignVaultRequest req, ServerCallContext ctx)
        {
            try
            {
                var encryptedOwnerId = await _encryption.EncryptAsync(req.OwnerId);
                var vaultId = Guid.NewGuid();
                var jurisdiction = Enum.Parse<JurisdictionType>(req.Jurisdiction, true);

                var vault = new VaultRecord
                {
                    Id = vaultId,
                    Balance = req.InitialBalance,
                    EncryptedOwnerId = encryptedOwnerId,
                    VaultType = VaultType.Sovereign,
                    IsPayLockXVault = false,
                    MultiSigThreshold = req.MultiSigThreshold,
                    AuthorizedSigners = req.AuthorizedSigners.ToArray(),
                    WeeklyLimit = req.WeeklyLimit,
                    Jurisdiction = jurisdiction,
                    RegulatoryComplianceLevel = "SOVEREIGN_GRADE",
                    CreatedAt = DateTime.UtcNow,
                    LastModified = DateTime.UtcNow,
                    AuditTrail = "Created sovereign vault",
                    IsLocked = false
                };

                string callableInsuranceBondId = string.Empty;
                if (req.GenerateCallableBond)
                {
                    callableInsuranceBondId = $"CIB-{vaultId:N}-{DateTime.UtcNow:yyyyMMdd}";
                    vault.CallableInsuranceBondId = callableInsuranceBondId;
                }

                await _vaultRepository.CreateAsync(vault);

                await _auditTrail.LogVaultOperationAsync(vaultId.ToString(), "CreateSovereignVault", new
                {
                    ownerId = req.OwnerId,
                    jurisdiction = req.Jurisdiction,
                    initialBalance = req.InitialBalance,
                    threshold = req.MultiSigThreshold,
                    weeklyLimit = req.WeeklyLimit,
                    callableInsuranceBondId,
                    requestedBy = ctx.Peer
                });

                return new CreateSovereignVaultResponse
                {
                    Success = true,
                    VaultId = vaultId.ToString(),
                    CallableInsuranceBondId = callableInsuranceBondId
                };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("CreateSovereignVaultError", new { error = ex.Message, request = req });
                return new CreateSovereignVaultResponse { Success = false, Error = ex.Message };
            }
        }

        public override async Task<GetAllVaultsByTypeResponse> GetAllVaultsByType(GetAllVaultsByTypeRequest req, ServerCallContext ctx)
        {
            try
            {
                var encryptedOwnerId = await _encryption.EncryptAsync(req.OwnerId);
                var vaults = await _vaultRepository.GetByOwnerIdAsync(encryptedOwnerId);

                var vaultGroups = vaults
                    .GroupBy(v => v.VaultType)
                    .Select(g => new VaultTypeGroup
                    {
                        VaultType = g.Key.ToString(),
                        Count = g.Count(),
                        Vaults = { g.Select(v => new VaultInfo
                        {
                            VaultId = v.Id.ToString(),
                            Balance = v.Balance,
                            VaultType = v.VaultType.ToString(),
                            MultiSigThreshold = v.MultiSigThreshold,
                            AuthorizedSigners = { v.AuthorizedSigners },
                            Jurisdiction = v.Jurisdiction?.ToString() ?? "",
                            WeeklyLimit = v.WeeklyLimit,
                            IsLocked = v.IsLocked,
                            CreatedAt = v.CreatedAt.ToString("yyyy-MM-ddTHH:mm:ssZ")
                        }) }
                    })
                    .ToList();

                await _auditTrail.LogVaultOperationAsync("ALL", "GetAllVaultsByType", new
                {
                    ownerId = req.OwnerId,
                    vaultCount = vaults.Count,
                    requestedBy = ctx.Peer
                });

                return new GetAllVaultsByTypeResponse
                {
                    Success = true,
                    VaultGroups = { vaultGroups }
                };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("GetAllVaultsByTypeError", new { error = ex.Message, request = req });
                return new GetAllVaultsByTypeResponse { Success = false, Error = ex.Message };
            }
        }

        public override async Task<RegisterBankAccountResponse> RegisterBankAccount(RegisterBankAccountRequest req, ServerCallContext ctx)
        {
            try
            {
                await _auditTrail.LogVaultOperationAsync(req.VaultId, "RegisterBankAccount", new
                {
                    bankName = req.BankName,
                    swiftCode = req.SwiftCode,
                    jurisdiction = req.Jurisdiction,
                    requestedBy = ctx.Peer
                });

                return new RegisterBankAccountResponse
                {
                    Success = true,
                    PairingId = Guid.NewGuid().ToString()
                };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("RegisterBankAccountError", new { error = ex.Message, request = req });
                return new RegisterBankAccountResponse { Success = false, Error = ex.Message };
            }
        }

        public override async Task<ValidateJurisdictionComplianceResponse> ValidateJurisdictionCompliance(ValidateJurisdictionComplianceRequest req, ServerCallContext ctx)
        {
            try
            {
                var issues = new List<string>();
                var isCompliant = true;

                if (req.Amount > 500000000)
                {
                    issues.Add("Amount exceeds weekly limit");
                    isCompliant = false;
                }

                await _auditTrail.LogComplianceEventAsync($"{req.Jurisdiction}_COMPLIANCE", new
                {
                    vaultId = req.VaultId,
                    jurisdiction = req.Jurisdiction,
                    operationType = req.OperationType,
                    amount = req.Amount,
                    isCompliant,
                    issues,
                    requestedBy = ctx.Peer
                });

                return new ValidateJurisdictionComplianceResponse
                {
                    IsCompliant = isCompliant,
                    ComplianceIssues = { issues }
                };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("ValidateJurisdictionComplianceError", new { error = ex.Message, request = req });
                return new ValidateJurisdictionComplianceResponse { IsCompliant = false, Error = ex.Message };
            }
        }

        public override async Task<GenerateCallableInsuranceBondResponse> GenerateCallableInsuranceBond(GenerateCallableInsuranceBondRequest req, ServerCallContext ctx)
        {
            try
            {
                var bondId = $"CIB-{req.VaultId}-{DateTime.UtcNow:yyyyMMdd}";
                var bondCertificate = $"CALLABLE_INSURANCE_BOND_{bondId}_JURISDICTION_{req.Jurisdiction}_AMOUNT_{req.VaultBalance:F4}_ISSUED_{DateTime.UtcNow:yyyy-MM-ddTHH:mm:ssZ}";

                await _auditTrail.LogComplianceEventAsync($"{req.Jurisdiction}_CALLABLE_BOND", new
                {
                    bondId,
                    vaultId = req.VaultId,
                    jurisdiction = req.Jurisdiction,
                    vaultBalance = req.VaultBalance,
                    bondCertificate,
                    requestedBy = ctx.Peer
                });

                return new GenerateCallableInsuranceBondResponse
                {
                    Success = true,
                    BondId = bondId,
                    BondCertificate = bondCertificate
                };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("GenerateCallableInsuranceBondError", new { error = ex.Message, request = req });
                return new GenerateCallableInsuranceBondResponse { Success = false, Error = ex.Message };
            }
        }
    }
}
