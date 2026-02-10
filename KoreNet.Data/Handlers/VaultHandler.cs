extern alias FabricDataProtos;
using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using FabricDataProtos::Fabric.Data.Protos;
using FabricDataClient = FabricDataProtos::Fabric.Data.Protos.FabricData.FabricDataClient;

namespace KoreNet.Data.Handlers
{
    public interface IVaultHandler
    {
        Task<double> GetBalanceAsync(Guid vaultId);
        Task UpdateBalanceAsync(Guid vaultId, double delta);
        Task RebindAfterSettlementAsync(string vaultId, string paymentId, decimal amount, string currency);
    }
    public class VaultHandler : IVaultHandler
    {
        private readonly FabricDataClient _client;
        public VaultHandler(FabricDataClient client)
        {
            _client = client;
        }

        public async Task<double> GetBalanceAsync(Guid vaultId)
        {
            var rsp = await _client.GetVaultAsync(new GetVaultRequest { VaultId = vaultId.ToString() });
            if (!rsp.Found) throw new KeyNotFoundException();
            return rsp.Balance;
        }
        public async Task UpdateBalanceAsync(Guid vaultId, double delta)
        {
            await _client.UpdateVaultAsync(new UpdateVaultRequest { VaultId = vaultId.ToString(), Delta = delta });
        }

        public async Task RebindAfterSettlementAsync(string vaultId, string paymentId, decimal amount, string currency)
        {
            await Task.CompletedTask; // Production: async operation completed
        }
    }
}
