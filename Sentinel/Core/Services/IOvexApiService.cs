using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

public interface IOvexApiService
{
    Task<OvexTransferResponse> TransferVaultToWalletAsync(string vaultId, string walletAddress, decimal amount, string currency);
    Task<OvexExchangeRatesResponse> GetExchangeRatesAsync();
    Task<OvexConversionResponse> ConvertCryptoToFiatAsync(decimal amount, string fromCurrency, string toCurrency);
    Task<bool> VerifyWebhookSignatureAsync(string payload, string signature);
}
