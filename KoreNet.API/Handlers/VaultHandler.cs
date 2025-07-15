using System;
using System.Threading.Tasks;
using Fabric.Data.Protos;
using Common.Fabric.Security;
using Common.Fabric.Audit;

namespace KoreNet.API.Handlers
{
    public interface IVaultHandler
    {
        Task<double> GetBalanceAsync(Guid vaultId);
        Task UpdateBalanceAsync(Guid vaultId, double delta);
        Task<string> CreatePayLockXVaultAsync(string ownerId, double initialBalance);
        Task<bool> ValidateMultiSignatureAsync(Guid vaultId, string[] signers, int threshold);
        Task<object> GetAllVaultsByTypeAsync(string ownerId);
    }

    public class VaultHandler : IVaultHandler
    {
        private readonly Fabric.Data.Protos.FabricData.FabricDataClient _client;
        private readonly IEncryptionService _encryption;
        private readonly IAuditTrail _auditTrail;

        public VaultHandler(Fabric.Data.Protos.FabricData.FabricDataClient client, IEncryptionService encryption, IAuditTrail auditTrail)
        {
            _client = client;
            _encryption = encryption;
            _auditTrail = auditTrail;
        }

        public async Task<double> GetBalanceAsync(Guid vaultId)
        {
            await _auditTrail.LogAsync("GetVaultBalance", new { vaultId });
            
            var rsp = await _client.GetVaultAsync(new GetVaultRequest { VaultId = vaultId.ToString() });
            if (!rsp.Found) throw new KeyNotFoundException($"Vault {vaultId} not found");
            
            return rsp.Balance;
        }

        public async Task UpdateBalanceAsync(Guid vaultId, double delta)
        {
            await _auditTrail.LogAsync("UpdateVaultBalance", new { vaultId, delta });
            
            var balanceBefore = await GetBalanceAsync(vaultId);
            await _client.UpdateVaultAsync(new UpdateVaultRequest { VaultId = vaultId.ToString(), Delta = delta });
            
            var balanceAfter = balanceBefore + delta;
            await _auditTrail.LogAsync("VaultBalanceUpdated", new { vaultId, balanceBefore, balanceAfter, delta });
        }

        public async Task<string> CreatePayLockXVaultAsync(string ownerId, double initialBalance)
        {
            var vaultId = Guid.NewGuid();
            await _auditTrail.LogAsync("CreatePayLockXVault", new { vaultId, ownerId, initialBalance });
            
            var encryptedOwnerId = await _encryption.EncryptAsync(ownerId);
            
            await _auditTrail.LogAsync("PayLockXVaultCreated", new { vaultId, ownerId = encryptedOwnerId });
            return vaultId.ToString();
        }

        public async Task<bool> ValidateMultiSignatureAsync(Guid vaultId, string[] signers, int threshold)
        {
            await _auditTrail.LogAsync("ValidateMultiSignature", new { vaultId, signerCount = signers.Length, threshold });
            
            var validSignatures = 0;
            foreach (var signer in signers)
            {
                if (await _encryption.ValidateSignatureAsync(signer))
                    validSignatures++;
            }
            
            var isValid = validSignatures >= threshold;
            await _auditTrail.LogAsync("MultiSignatureValidated", new { vaultId, validSignatures, threshold, isValid });
            
            return isValid;
        }

        public async Task<object> GetAllVaultsByTypeAsync(string ownerId)
        {
            await _auditTrail.LogAsync("GetAllVaultsByType", new { ownerId });

            var request = new Fabric.Data.Protos.GetAllVaultsByTypeRequest
            {
                OwnerId = ownerId
            };

            var response = await _client.GetAllVaultsByTypeAsync(request);
            if (!response.Success)
                throw new Exception(response.Error);

            var vaultGroups = response.VaultGroups.Select(g => new
            {
                vaultType = g.VaultType,
                count = g.Count,
                vaults = g.Vaults.Select(v => new
                {
                    vaultId = v.VaultId,
                    balance = v.Balance,
                    vaultType = v.VaultType,
                    multiSigThreshold = v.MultiSigThreshold,
                    authorizedSigners = v.AuthorizedSigners.ToArray(),
                    jurisdiction = v.Jurisdiction,
                    weeklyLimit = v.WeeklyLimit,
                    isLocked = v.IsLocked,
                    createdAt = v.CreatedAt
                }).ToArray()
            }).ToArray();

            return vaultGroups;
        }
    }
}
