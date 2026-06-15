using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Services.TreasuryCryptoPurchase
{
    public class FabricDataTreasuryCryptoPurchaseRepository : ITreasuryCryptoPurchaseRepository
    {
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly ILogger<FabricDataTreasuryCryptoPurchaseRepository> _logger;
        private const string ClientName = "FabricData";
        private const string BaseUrl = "http://fabric-data.korenet.svc.cluster.local:5000";

        public FabricDataTreasuryCryptoPurchaseRepository(
            IHttpClientFactory httpClientFactory,
            ILogger<FabricDataTreasuryCryptoPurchaseRepository> logger)
        {
            _httpClientFactory = httpClientFactory;
            _logger = logger;
        }

        private HttpClient CreateClient()
        {
            var client = _httpClientFactory.CreateClient(ClientName);
            if (client.BaseAddress == null)
                client.BaseAddress = new Uri(BaseUrl);
            return client;
        }

        public async Task<TreasuryPaymentIntentModel?> FindByIdempotencyKeyAsync(string idempotencyKey, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.GetAsync($"/api/treasury-crypto-purchase/intents/idempotency/{Uri.EscapeDataString(idempotencyKey)}", ct);
            if (response.StatusCode == System.Net.HttpStatusCode.NotFound) return null;
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Fabric.Data API error {StatusCode} for FindByIdempotencyKeyAsync({Key})", (int)response.StatusCode, idempotencyKey);
                response.EnsureSuccessStatusCode();
            }
            return await response.Content.ReadFromJsonAsync<TreasuryPaymentIntentModel>(cancellationToken: ct);
        }

        public async Task<TreasuryPaymentIntentModel?> GetIntentByCorrelationIdAsync(string correlationId, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.GetAsync($"/api/treasury-crypto-purchase/intents/correlation/{Uri.EscapeDataString(correlationId)}", ct);
            if (response.StatusCode == System.Net.HttpStatusCode.NotFound) return null;
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Fabric.Data API error {StatusCode} for GetIntentByCorrelationIdAsync({Id})", (int)response.StatusCode, correlationId);
                response.EnsureSuccessStatusCode();
            }
            return await response.Content.ReadFromJsonAsync<TreasuryPaymentIntentModel>(cancellationToken: ct);
        }

        public async Task<TreasuryPaymentIntentModel?> GetIntentByIdAsync(Guid id, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.GetAsync($"/api/treasury-crypto-purchase/intents/{id}", ct);
            if (response.StatusCode == System.Net.HttpStatusCode.NotFound) return null;
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Fabric.Data API error {StatusCode} for GetIntentByIdAsync({Id})", (int)response.StatusCode, id);
                response.EnsureSuccessStatusCode();
            }
            return await response.Content.ReadFromJsonAsync<TreasuryPaymentIntentModel>(cancellationToken: ct);
        }

        public async Task SaveIntentAsync(TreasuryPaymentIntentModel intent, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.PostAsJsonAsync("/api/treasury-crypto-purchase/intents", intent, ct);
            response.EnsureSuccessStatusCode();
        }

        public async Task UpdateIntentAsync(TreasuryPaymentIntentModel intent, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.PutAsJsonAsync($"/api/treasury-crypto-purchase/intents/{intent.Id}", intent, ct);
            response.EnsureSuccessStatusCode();
        }

        public async Task<List<TreasuryApprovalRecordModel>> GetApprovalsForIntentAsync(Guid intentId, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.GetAsync($"/api/treasury-crypto-purchase/approvals/intent/{intentId}", ct);
            if (response.StatusCode == System.Net.HttpStatusCode.NotFound) return new List<TreasuryApprovalRecordModel>();
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Fabric.Data API error {StatusCode} for GetApprovalsForIntentAsync({Id})", (int)response.StatusCode, intentId);
                response.EnsureSuccessStatusCode();
            }
            return await response.Content.ReadFromJsonAsync<List<TreasuryApprovalRecordModel>>(cancellationToken: ct) ?? new();
        }

        public async Task SaveApprovalAsync(TreasuryApprovalRecordModel approval, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.PostAsJsonAsync("/api/treasury-crypto-purchase/approvals", approval, ct);
            response.EnsureSuccessStatusCode();
        }

        public async Task<FedwireDetailsModel?> GetFedwireDetailsForIntentAsync(Guid intentId, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.GetAsync($"/api/treasury-crypto-purchase/fedwire/intent/{intentId}", ct);
            if (response.StatusCode == System.Net.HttpStatusCode.NotFound) return null;
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Fabric.Data API error {StatusCode} for GetFedwireDetailsForIntentAsync({Id})", (int)response.StatusCode, intentId);
                response.EnsureSuccessStatusCode();
            }
            return await response.Content.ReadFromJsonAsync<FedwireDetailsModel>(cancellationToken: ct);
        }

        public async Task SaveFedwireDetailsAsync(FedwireDetailsModel details, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.PostAsJsonAsync("/api/treasury-crypto-purchase/fedwire", details, ct);
            response.EnsureSuccessStatusCode();
        }

        public async Task UpdateFedwireDetailsAsync(FedwireDetailsModel details, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.PutAsJsonAsync($"/api/treasury-crypto-purchase/fedwire/{details.Id}", details, ct);
            response.EnsureSuccessStatusCode();
        }

        public async Task<TreasuryLiquidityCreditModel?> GetLiquidityCreditForIntentAsync(Guid intentId, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.GetAsync($"/api/treasury-crypto-purchase/liquidity-credits/intent/{intentId}", ct);
            if (response.StatusCode == System.Net.HttpStatusCode.NotFound) return null;
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Fabric.Data API error {StatusCode} for GetLiquidityCreditForIntentAsync({Id})", (int)response.StatusCode, intentId);
                response.EnsureSuccessStatusCode();
            }
            return await response.Content.ReadFromJsonAsync<TreasuryLiquidityCreditModel>(cancellationToken: ct);
        }

        public async Task SaveLiquidityCreditAsync(TreasuryLiquidityCreditModel credit, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.PostAsJsonAsync("/api/treasury-crypto-purchase/liquidity-credits", credit, ct);
            response.EnsureSuccessStatusCode();
        }

        public async Task UpdateLiquidityCreditAsync(TreasuryLiquidityCreditModel credit, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.PutAsJsonAsync($"/api/treasury-crypto-purchase/liquidity-credits/{credit.Id}", credit, ct);
            response.EnsureSuccessStatusCode();
        }

        public async Task<MarketOrderModel?> GetMarketOrderForCreditAsync(Guid creditId, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.GetAsync($"/api/treasury-crypto-purchase/market-orders/credit/{creditId}", ct);
            if (response.StatusCode == System.Net.HttpStatusCode.NotFound) return null;
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Fabric.Data API error {StatusCode} for GetMarketOrderForCreditAsync({Id})", (int)response.StatusCode, creditId);
                response.EnsureSuccessStatusCode();
            }
            return await response.Content.ReadFromJsonAsync<MarketOrderModel>(cancellationToken: ct);
        }

        public async Task SaveMarketOrderAsync(MarketOrderModel order, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.PostAsJsonAsync("/api/treasury-crypto-purchase/market-orders", order, ct);
            response.EnsureSuccessStatusCode();
        }

        public async Task UpdateMarketOrderAsync(MarketOrderModel order, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.PutAsJsonAsync($"/api/treasury-crypto-purchase/market-orders/{order.Id}", order, ct);
            response.EnsureSuccessStatusCode();
        }

        public async Task<TreasuryCryptoWithdrawalModel?> GetWithdrawalForOrderAsync(Guid orderId, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.GetAsync($"/api/treasury-crypto-purchase/withdrawals/order/{orderId}", ct);
            if (response.StatusCode == System.Net.HttpStatusCode.NotFound) return null;
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Fabric.Data API error {StatusCode} for GetWithdrawalForOrderAsync({Id})", (int)response.StatusCode, orderId);
                response.EnsureSuccessStatusCode();
            }
            return await response.Content.ReadFromJsonAsync<TreasuryCryptoWithdrawalModel>(cancellationToken: ct);
        }

        public async Task SaveWithdrawalAsync(TreasuryCryptoWithdrawalModel withdrawal, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.PostAsJsonAsync("/api/treasury-crypto-purchase/withdrawals", withdrawal, ct);
            response.EnsureSuccessStatusCode();
        }

        public async Task UpdateWithdrawalAsync(TreasuryCryptoWithdrawalModel withdrawal, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.PutAsJsonAsync($"/api/treasury-crypto-purchase/withdrawals/{withdrawal.Id}", withdrawal, ct);
            response.EnsureSuccessStatusCode();
        }

        public async Task<string?> GetLastAuditHashAsync(string correlationId, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.GetAsync($"/api/treasury-crypto-purchase/audit/last-hash/{Uri.EscapeDataString(correlationId)}", ct);
            if (response.StatusCode == System.Net.HttpStatusCode.NotFound) return null;
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Fabric.Data API error {StatusCode} for GetLastAuditHashAsync({Id})", (int)response.StatusCode, correlationId);
                response.EnsureSuccessStatusCode();
            }
            return await response.Content.ReadFromJsonAsync<string>(cancellationToken: ct);
        }

        public async Task SaveAuditEventAsync(TreasuryCryptoPurchaseAuditTrailModel auditEvent, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.PostAsJsonAsync("/api/treasury-crypto-purchase/audit", auditEvent, ct);
            response.EnsureSuccessStatusCode();
        }

        public async Task<List<TreasuryCryptoPurchaseAuditTrailModel>> GetAuditEventsAsync(string correlationId, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.GetAsync($"/api/treasury-crypto-purchase/audit/{Uri.EscapeDataString(correlationId)}", ct);
            if (response.StatusCode == System.Net.HttpStatusCode.NotFound) return new List<TreasuryCryptoPurchaseAuditTrailModel>();
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Fabric.Data API error {StatusCode} for GetAuditEventsAsync({Id})", (int)response.StatusCode, correlationId);
                response.EnsureSuccessStatusCode();
            }
            return await response.Content.ReadFromJsonAsync<List<TreasuryCryptoPurchaseAuditTrailModel>>(cancellationToken: ct) ?? new();
        }

        public async Task<WhitelistedWalletModel?> GetWhitelistedWalletAsync(string address, string network, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.GetAsync($"/api/treasury-crypto-purchase/wallets/{Uri.EscapeDataString(address)}/{Uri.EscapeDataString(network)}", ct);
            if (response.StatusCode == System.Net.HttpStatusCode.NotFound) return null;
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Fabric.Data API error {StatusCode} for GetWhitelistedWalletAsync({Addr}, {Net})", (int)response.StatusCode, address, network);
                response.EnsureSuccessStatusCode();
            }
            return await response.Content.ReadFromJsonAsync<WhitelistedWalletModel>(cancellationToken: ct);
        }

        public async Task SaveWhitelistedWalletAsync(WhitelistedWalletModel wallet, CancellationToken ct = default)
        {
            var client = CreateClient();
            var response = await client.PostAsJsonAsync("/api/treasury-crypto-purchase/wallets", wallet, ct);
            response.EnsureSuccessStatusCode();
        }
    }
}
