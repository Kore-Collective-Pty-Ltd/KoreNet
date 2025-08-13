using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Grpc.Net.Client;
using Common.Fabric.Audit;
using Common.Fabric.Configuration;
using Microsoft.Extensions.Logging;
using System.Linq;
using Fabric.Data.Protos;

namespace Fabric.Data.Services
{
    public class PayLockXClient
    {
        private readonly string _paylockxEndpoint;
        private readonly ILogger<PayLockXClient> _logger;
        private readonly IAuditTrail _auditTrail;

        public PayLockXClient(ILogger<PayLockXClient> logger = null, IAuditTrail auditTrail = null)
        {
            _paylockxEndpoint = Environment.GetEnvironmentVariable("PAYLOCKX_GRPC_ENDPOINT") ?? "https://paylockx-grpc.kore-collective.com";
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public async Task<PayLockXPairedWalletBalanceResponse> GetPairedWalletBalancesAsync(PayLockXPairedWalletBalanceRequest request)
        {
            try
            {
                using var channel = GrpcChannel.ForAddress(_paylockxEndpoint);
                var client = new PayLockXVaultService.PayLockXVaultServiceClient(channel);

                var paylockxRequest = new PairedWalletBalanceRequest
                {
                    VaultId = request.VaultId
                };

                if (request.WalletAddresses != null && request.WalletAddresses.Any())
                {
                    paylockxRequest.WalletAddresses.AddRange(request.WalletAddresses);
                }

                var response = await client.GetPairedWalletBalancesAsync(paylockxRequest);

                var result = new PayLockXPairedWalletBalanceResponse
                {
                    Success = response.Success,
                    VaultId = response.VaultId,
                    TotalPairedBalanceUsd = response.TotalPairedBalanceUsd,
                    Error = response.Error,
                    WalletBalances = new Dictionary<string, PayLockXWalletBalance>()
                };

                foreach (var walletBalance in response.WalletBalances)
                {
                    result.WalletBalances[walletBalance.Key] = new PayLockXWalletBalance
                    {
                        WalletAddress = walletBalance.Value.WalletAddress,
                        WalletType = walletBalance.Value.WalletType,
                        Balance = walletBalance.Value.Balance,
                        Currency = walletBalance.Value.Currency,
                        UsdValue = walletBalance.Value.UsdValue,
                        IsAvailable = walletBalance.Value.IsAvailable,
                        ErrorMessage = walletBalance.Value.ErrorMessage
                    };
                }

                _auditTrail?.LogAsync("PayLockXClientGetPairedWalletBalances", new { vaultId = request.VaultId, walletCount = result.WalletBalances.Count });

                return result;
            }
            catch (Exception ex)
            {
                _logger?.LogError(ex, "Error calling PayLockX GetPairedWalletBalances: {Message}", ex.Message);
                _auditTrail?.LogAsync("PayLockXClientError", new { error = ex.Message, vaultId = request.VaultId });

                return new PayLockXPairedWalletBalanceResponse
                {
                    Success = false,
                    Error = $"PayLockX client error: {ex.Message}",
                    WalletBalances = new Dictionary<string, PayLockXWalletBalance>()
                };
            }
        }
    }

    public class PayLockXPairedWalletBalanceRequest
    {
        public string VaultId { get; set; }
        public List<string> WalletAddresses { get; set; } = new List<string>();
    }

    public class PayLockXPairedWalletBalanceResponse
    {
        public bool Success { get; set; }
        public string VaultId { get; set; }
        public Dictionary<string, PayLockXWalletBalance> WalletBalances { get; set; } = new Dictionary<string, PayLockXWalletBalance>();
        public double TotalPairedBalanceUsd { get; set; }
        public string Error { get; set; }
    }

    public class PayLockXWalletBalance
    {
        public string WalletAddress { get; set; }
        public string WalletType { get; set; }
        public double Balance { get; set; }
        public string Currency { get; set; }
        public double UsdValue { get; set; }
        public bool IsAvailable { get; set; }
        public string ErrorMessage { get; set; }
    }
}
