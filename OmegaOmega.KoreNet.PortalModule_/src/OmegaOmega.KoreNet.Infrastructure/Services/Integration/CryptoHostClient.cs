using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.Config.Options;

namespace OmegaOmega.KoreNet.Infrastructure.Services.Integration
{
    public class CryptoHostClient : BaseKoreNetClient, ICryptoHostClient
    {
        public CryptoHostClient(
            HttpClient httpClient,
            ILogger<CryptoHostClient> logger,
            IOptions<KoreNetOptions> options) : base(httpClient, logger, options)
        {
        }

        public async Task<CryptoHostDashboard> GetDashboardAsync(CancellationToken ct = default)
        {
            Logger.LogInformation("Getting CryptoHost dashboard");
            var result = await GetAsync<CryptoHostDashboard>("/crypto/dashboard", ct);
            return result ?? new CryptoHostDashboard { LastUpdated = DateTime.UtcNow };
        }

        public async Task<List<BlockchainNetwork>> GetSupportedNetworksAsync(CancellationToken ct = default)
        {
            Logger.LogInformation("Getting supported blockchain networks");
            var result = await GetAsync<List<BlockchainNetwork>>("/crypto/networks", ct);
            return result ?? new List<BlockchainNetwork>();
        }

        public async Task<BlockchainNetwork> GetNetworkStatusAsync(string networkId, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting network status for {NetworkId}", networkId);
            var result = await GetAsync<BlockchainNetwork>($"/crypto/networks/{networkId}", ct);
            return result ?? new BlockchainNetwork { NetworkId = networkId, Status = "UNKNOWN" };
        }

        public async Task<WalletInfo> GetWalletAsync(string walletId, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting wallet {WalletId}", walletId);
            var result = await GetAsync<WalletInfo>($"/crypto/wallets/{walletId}", ct);
            return result ?? new WalletInfo { WalletId = walletId, Status = "UNKNOWN" };
        }

        public async Task<WalletInfo> CreateWalletAsync(CreateWalletRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Creating wallet on {Network}", request.Network);
            var result = await PostAsync<CreateWalletRequest, WalletInfo>("/crypto/wallets", request, ct);
            return result ?? new WalletInfo { Network = request.Network, Status = "FAILED" };
        }

        public async Task<List<WalletInfo>> ListWalletsAsync(WalletListFilter? filter = null, CancellationToken ct = default)
        {
            Logger.LogInformation("Listing wallets");
            var queryParams = new List<string>();
            if (filter != null)
            {
                if (!string.IsNullOrEmpty(filter.Network)) queryParams.Add($"network={filter.Network}");
                if (!string.IsNullOrEmpty(filter.OwnerId)) queryParams.Add($"ownerId={filter.OwnerId}");
                if (!string.IsNullOrEmpty(filter.WalletType)) queryParams.Add($"walletType={filter.WalletType}");
                if (!string.IsNullOrEmpty(filter.Status)) queryParams.Add($"status={filter.Status}");
                queryParams.Add($"pageSize={filter.PageSize}");
                queryParams.Add($"pageNumber={filter.PageNumber}");
            }
            
            var queryString = queryParams.Count > 0 ? "?" + string.Join("&", queryParams) : "";
            var result = await GetAsync<List<WalletInfo>>($"/crypto/wallets{queryString}", ct);
            return result ?? new List<WalletInfo>();
        }

        public async Task<BlockchainTransactionResult> SendTransactionAsync(SendTransactionRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Sending {Amount} {Token} on {Network}", request.Amount, request.Token, request.Network);
            var result = await PostAsync<SendTransactionRequest, BlockchainTransactionResult>("/crypto/transactions", request, ct);
            return result ?? new BlockchainTransactionResult { Success = false, ErrorMessage = "Failed to send transaction" };
        }

        public async Task<BlockchainTransactionStatus> GetTransactionStatusAsync(string transactionHash, string network, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting transaction status for {TransactionHash} on {Network}", transactionHash, network);
            var result = await GetAsync<BlockchainTransactionStatus>($"/crypto/transactions/{network}/{transactionHash}", ct);
            return result ?? new BlockchainTransactionStatus { TransactionHash = transactionHash, Status = "UNKNOWN" };
        }

        public async Task<WalletBalance> GetBalanceAsync(string address, string network, string? token = null, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting balance for {Address} on {Network}", address, network);
            var path = $"/crypto/balances/{network}/{address}";
            if (!string.IsNullOrEmpty(token)) path += $"?token={token}";
            var result = await GetAsync<WalletBalance>(path, ct);
            return result ?? new WalletBalance { Address = address, Network = network, LastUpdated = DateTime.UtcNow };
        }

        public async Task<GasEstimate> EstimateGasAsync(GasEstimateRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Estimating gas for transaction on {Network}", request.Network);
            var result = await PostAsync<GasEstimateRequest, GasEstimate>("/crypto/gas/estimate", request, ct);
            return result ?? new GasEstimate { EstimatedAt = DateTime.UtcNow };
        }

        public async Task<List<BlockchainTransaction>> GetTransactionHistoryAsync(TransactionHistoryQuery query, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting transaction history");
            var queryParams = new List<string>();
            if (!string.IsNullOrEmpty(query.Address)) queryParams.Add($"address={query.Address}");
            if (!string.IsNullOrEmpty(query.Network)) queryParams.Add($"network={query.Network}");
            if (!string.IsNullOrEmpty(query.Token)) queryParams.Add($"token={query.Token}");
            if (!string.IsNullOrEmpty(query.Status)) queryParams.Add($"status={query.Status}");
            queryParams.Add($"pageSize={query.PageSize}");
            queryParams.Add($"pageNumber={query.PageNumber}");
            
            var queryString = queryParams.Count > 0 ? "?" + string.Join("&", queryParams) : "";
            var result = await GetAsync<List<BlockchainTransaction>>($"/crypto/transactions{queryString}", ct);
            return result ?? new List<BlockchainTransaction>();
        }

        public async Task<BridgeResult> BridgeAssetsAsync(BridgeRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Bridging {Amount} {Token} from {Source} to {Dest}", 
                request.Amount, request.Token, request.SourceNetwork, request.DestinationNetwork);
            var result = await PostAsync<BridgeRequest, BridgeResult>("/crypto/bridge", request, ct);
            return result ?? new BridgeResult { Success = false, ErrorMessage = "Failed to bridge assets" };
        }

        public async Task<List<BridgeOperation>> GetBridgeOperationsAsync(BridgeOperationQuery query, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting bridge operations");
            var queryParams = new List<string>();
            if (!string.IsNullOrEmpty(query.SourceNetwork)) queryParams.Add($"sourceNetwork={query.SourceNetwork}");
            if (!string.IsNullOrEmpty(query.DestinationNetwork)) queryParams.Add($"destinationNetwork={query.DestinationNetwork}");
            if (!string.IsNullOrEmpty(query.Address)) queryParams.Add($"address={query.Address}");
            if (!string.IsNullOrEmpty(query.Status)) queryParams.Add($"status={query.Status}");
            queryParams.Add($"pageSize={query.PageSize}");
            queryParams.Add($"pageNumber={query.PageNumber}");
            
            var queryString = queryParams.Count > 0 ? "?" + string.Join("&", queryParams) : "";
            var result = await GetAsync<List<BridgeOperation>>($"/crypto/bridge/operations{queryString}", ct);
            return result ?? new List<BridgeOperation>();
        }

        public async Task<ValidatorStatus> GetValidatorStatusAsync(string network, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting validator status for {Network}", network);
            var result = await GetAsync<ValidatorStatus>($"/crypto/validators/{network}", ct);
            return result ?? new ValidatorStatus { Network = network, Status = "UNKNOWN" };
        }
    }
}
