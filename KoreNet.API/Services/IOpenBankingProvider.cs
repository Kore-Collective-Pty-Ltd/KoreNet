using KoreNet.API.Models;
using KoreNet.API.Models.OpenBanking;

namespace KoreNet.API.Services
{
    public interface IOpenBankingProvider
    {
        string ProviderName { get; }
        Task<ConsentAuthorizationResult> CreateConsentAsync(BankConsent consent, string[] permissions);
        Task<TokenExchangeResult> ExchangeCodeForTokenAsync(string code, string state);
        Task<IEnumerable<Models.OpenBanking.LinkedBankAccount>> FetchAccountsAsync(string accessToken);
        Task<IEnumerable<Transaction>> FetchTransactionsAsync(string accessToken, string accountId, DateTime? fromDate, DateTime? toDate);
        Task<BalanceInformation> FetchBalanceAsync(string accessToken, string accountId);
        Task<TokenRefreshResult> RefreshTokenAsync(string refreshToken);
        Task<bool> RevokeConsentAsync(string accessToken);
    }

    public class TokenExchangeResult
    {
        public bool Success { get; set; }
        public string? AccessToken { get; set; }
        public string? RefreshToken { get; set; }
        public DateTime? ExpiresAt { get; set; }
        public string? Error { get; set; }
    }

    public class TokenRefreshResult
    {
        public bool Success { get; set; }
        public string? AccessToken { get; set; }
        public string? RefreshToken { get; set; }
        public DateTime? ExpiresAt { get; set; }
        public string? Error { get; set; }
    }
}
