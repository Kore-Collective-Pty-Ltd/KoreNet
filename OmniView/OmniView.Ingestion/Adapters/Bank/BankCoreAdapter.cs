using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Dapper;
using Microsoft.Extensions.Logging;
using Npgsql;
using OmniView.Core.Configuration;
using OmniView.Core.Interfaces;
using OmniView.Core.Models;
using Renci.SshNet;

namespace OmniView.Ingestion.Adapters.Bank
{
    public class BankCoreAdapter : IBankCoreSourceAdapter
    {
        private readonly ILogger<BankCoreAdapter> _logger;
        private readonly BankCoreSystemConfig _config;
        private readonly HttpClient _httpClient;

        public string SourceName => $"Bank_{_config.Name}";
        public string SourceType => "BankCore";
        public string BankName => _config.Name;
        public bool IsEnabled => _config.Enabled;

        public BankCoreAdapter(
            ILogger<BankCoreAdapter> logger,
            BankCoreSystemConfig config,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _config = config;
            _httpClient = httpClientFactory.CreateClient($"Bank_{config.Name}");

            if (!string.IsNullOrEmpty(_config.BaseUrl))
            {
                _httpClient.BaseAddress = new Uri(_config.BaseUrl);
            }
        }

        public async Task<bool> TestConnectionAsync(CancellationToken ct = default)
        {
            if (!IsEnabled || string.IsNullOrEmpty(_config.BaseUrl))
            {
                _logger.LogWarning("Bank adapter {Bank} is disabled or base URL is empty", BankName);
                return false;
            }

            try
            {
                await AuthenticateAsync(ct);
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to test connection to {Bank} API", BankName);
                return false;
            }
        }

        public async Task<SourceIngestionResult> IngestTransactionsAsync(
            DateTime dateFrom,
            DateTime dateTo,
            List<string>? accountFilter = null,
            CancellationToken ct = default)
        {
            var result = new SourceIngestionResult
            {
                SourceName = SourceName
            };

            if (!IsEnabled)
            {
                result.Success = false;
                result.ErrorMessage = $"Bank adapter {BankName} is disabled";
                return result;
            }

            var startTime = DateTime.UtcNow;

            try
            {
                _logger.LogInformation(
                    "Ingesting transactions from {Bank}. DateFrom: {DateFrom}, DateTo: {DateTo}",
                    BankName, dateFrom, dateTo);

                var bankTxs = await GetBankTransactionsAsync(dateFrom, dateTo, null, ct);

                foreach (var btx in bankTxs)
                {
                    if (accountFilter != null && accountFilter.Count > 0 &&
                        !accountFilter.Contains(btx.AccountId) &&
                        !accountFilter.Contains(btx.Iban ?? ""))
                    {
                        continue;
                    }

                    var transaction = MapToTransactionUnified(btx);
                    result.Transactions.Add(transaction);
                }

                if (_config.StatementSftp?.Enabled == true)
                {
                    var sftpTxs = await GetSftpStatementTransactionsAsync(dateFrom, dateTo, ct);
                    foreach (var stx in sftpTxs)
                    {
                        if (!result.Transactions.Exists(t => t.Reference == stx.Reference))
                        {
                            var transaction = MapToTransactionUnified(stx);
                            result.Transactions.Add(transaction);
                        }
                    }
                }

                result.Success = true;
                result.RecordsIngested = result.Transactions.Count;
                result.Duration = DateTime.UtcNow - startTime;

                _logger.LogInformation(
                    "Successfully ingested {Count} transactions from {Bank} in {Duration}ms",
                    result.RecordsIngested, BankName, result.Duration.TotalMilliseconds);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to ingest transactions from {Bank}", BankName);
                result.Success = false;
                result.ErrorMessage = ex.Message;
                result.Duration = DateTime.UtcNow - startTime;
            }

            return result;
        }

        public async Task<List<BankTransaction>> GetBankTransactionsAsync(
            DateTime dateFrom,
            DateTime dateTo,
            string? accountId = null,
            CancellationToken ct = default)
        {
            var transactions = new List<BankTransaction>();

            if (!IsEnabled || string.IsNullOrEmpty(_config.BaseUrl))
            {
                return transactions;
            }

            try
            {
                var token = await AuthenticateAsync(ct);
                if (string.IsNullOrEmpty(token))
                {
                    _logger.LogWarning("Failed to authenticate with {Bank}", BankName);
                    return transactions;
                }

                _httpClient.DefaultRequestHeaders.Authorization =
                    new AuthenticationHeaderValue("Bearer", token);

                var url = $"transactions?from={dateFrom:yyyy-MM-dd}&to={dateTo:yyyy-MM-dd}";
                if (!string.IsNullOrEmpty(accountId))
                {
                    url += $"&accountId={accountId}";
                }

                var response = await _httpClient.GetAsync(url, ct);
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var apiResponse = JsonSerializer.Deserialize<BankApiResponse>(content);

                    if (apiResponse?.transactions != null)
                    {
                        foreach (var tx in apiResponse.transactions)
                        {
                            transactions.Add(new BankTransaction
                            {
                                TransactionId = tx.transactionId ?? string.Empty,
                                AccountId = tx.accountId ?? string.Empty,
                                Iban = tx.iban,
                                Amount = tx.amount ?? 0,
                                Currency = tx.currency ?? "USD",
                                Type = tx.type ?? "UNKNOWN",
                                Status = tx.status ?? "UNKNOWN",
                                BookingDate = tx.bookingDate ?? DateTime.UtcNow,
                                ValueDate = tx.valueDate,
                                Reference = tx.reference,
                                EndToEndId = tx.endToEndId,
                                CounterpartyName = tx.counterpartyName,
                                CounterpartyAccount = tx.counterpartyAccount,
                                CounterpartyBic = tx.counterpartyBic,
                                RemittanceInfo = tx.remittanceInfo,
                                BankReference = tx.bankReference
                            });
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get transactions from {Bank} API", BankName);
            }

            return transactions;
        }

        public async Task<BankAccountBalance> GetAccountBalanceAsync(
            string accountId,
            CancellationToken ct = default)
        {
            var balance = new BankAccountBalance { AccountId = accountId };

            if (!IsEnabled || string.IsNullOrEmpty(_config.BaseUrl))
            {
                return balance;
            }

            try
            {
                var token = await AuthenticateAsync(ct);
                if (string.IsNullOrEmpty(token))
                {
                    return balance;
                }

                _httpClient.DefaultRequestHeaders.Authorization =
                    new AuthenticationHeaderValue("Bearer", token);

                var response = await _httpClient.GetAsync($"accounts/{accountId}/balance", ct);
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var apiResponse = JsonSerializer.Deserialize<BankBalanceResponse>(content);

                    if (apiResponse != null)
                    {
                        balance.AvailableBalance = apiResponse.availableBalance ?? 0;
                        balance.BookedBalance = apiResponse.bookedBalance ?? 0;
                        balance.PendingBalance = apiResponse.pendingBalance ?? 0;
                        balance.Currency = apiResponse.currency ?? "USD";
                        balance.AsOf = apiResponse.asOf ?? DateTime.UtcNow;
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get balance from {Bank} for {AccountId}", BankName, accountId);
            }

            return balance;
        }

        public async Task<List<BankStatement>> GetStatementsAsync(
            string accountId,
            DateTime dateFrom,
            DateTime dateTo,
            CancellationToken ct = default)
        {
            var statements = new List<BankStatement>();

            if (!IsEnabled)
            {
                return statements;
            }

            try
            {
                if (_config.StatementSftp?.Enabled == true)
                {
                    statements = await GetSftpStatementsAsync(accountId, dateFrom, dateTo, ct);
                }
                else if (!string.IsNullOrEmpty(_config.BaseUrl))
                {
                    var token = await AuthenticateAsync(ct);
                    if (!string.IsNullOrEmpty(token))
                    {
                        _httpClient.DefaultRequestHeaders.Authorization =
                            new AuthenticationHeaderValue("Bearer", token);

                        var url = $"accounts/{accountId}/statements?from={dateFrom:yyyy-MM-dd}&to={dateTo:yyyy-MM-dd}";
                        var response = await _httpClient.GetAsync(url, ct);

                        if (response.IsSuccessStatusCode)
                        {
                            var content = await response.Content.ReadAsStringAsync(ct);
                            var apiResponse = JsonSerializer.Deserialize<BankStatementListResponse>(content);

                            if (apiResponse?.statements != null)
                            {
                                foreach (var stmt in apiResponse.statements)
                                {
                                    statements.Add(new BankStatement
                                    {
                                        StatementId = stmt.statementId ?? string.Empty,
                                        AccountId = accountId,
                                        PeriodStart = stmt.periodStart ?? dateFrom,
                                        PeriodEnd = stmt.periodEnd ?? dateTo,
                                        OpeningBalance = stmt.openingBalance ?? 0,
                                        ClosingBalance = stmt.closingBalance ?? 0,
                                        Currency = stmt.currency ?? "USD"
                                    });
                                }
                            }
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get statements from {Bank} for {AccountId}", BankName, accountId);
            }

            return statements;
        }

        private async Task<string?> AuthenticateAsync(CancellationToken ct = default)
        {
            if (_config.AuthType?.ToUpper() != "OAUTH2")
            {
                return _config.ApiKey;
            }

            try
            {
                var tokenUrl = $"{_config.BaseUrl}/oauth/token";
                var content = new FormUrlEncodedContent(new Dictionary<string, string>
                {
                    ["grant_type"] = "client_credentials",
                    ["client_id"] = _config.ClientId ?? string.Empty,
                    ["client_secret"] = _config.ClientSecret ?? string.Empty,
                    ["scope"] = _config.Scope ?? "read_transactions read_balances"
                });

                var response = await _httpClient.PostAsync(tokenUrl, content, ct);
                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync(ct);
                    var tokenResponse = JsonSerializer.Deserialize<OAuthTokenResponse>(responseContent);
                    return tokenResponse?.access_token;
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to authenticate with {Bank}", BankName);
            }

            return null;
        }

        private async Task<List<BankTransaction>> GetSftpStatementTransactionsAsync(
            DateTime dateFrom,
            DateTime dateTo,
            CancellationToken ct = default)
        {
            var transactions = new List<BankTransaction>();

            if (_config.StatementSftp == null || !_config.StatementSftp.Enabled)
            {
                return transactions;
            }

            try
            {
                using var client = new SftpClient(
                    _config.StatementSftp.Host,
                    _config.StatementSftp.User,
                    new PrivateKeyFile(_config.StatementSftp.KeyPath));

                client.Connect();

                var files = client.ListDirectory(_config.StatementSftp.RemoteDir);
                foreach (var file in files)
                {
                    if (file.IsDirectory || !file.Name.EndsWith(".csv"))
                        continue;

                    var fileDate = ParseDateFromFilename(file.Name);
                    if (fileDate < dateFrom || fileDate > dateTo)
                        continue;

                    using var stream = new System.IO.MemoryStream();
                    client.DownloadFile($"{_config.StatementSftp.RemoteDir}/{file.Name}", stream);
                    stream.Position = 0;

                    using var reader = new System.IO.StreamReader(stream);
                    var csvContent = await reader.ReadToEndAsync(ct);
                    var parsedTxs = ParseCsvStatements(csvContent);
                    transactions.AddRange(parsedTxs);
                }

                client.Disconnect();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get SFTP statements from {Bank}", BankName);
            }

            return transactions;
        }

        private async Task<List<BankStatement>> GetSftpStatementsAsync(
            string accountId,
            DateTime dateFrom,
            DateTime dateTo,
            CancellationToken ct = default)
        {
            var statements = new List<BankStatement>();
            return statements;
        }

        private DateTime ParseDateFromFilename(string filename)
        {
            var match = System.Text.RegularExpressions.Regex.Match(filename, @"(\d{4})[-_]?(\d{2})[-_]?(\d{2})");
            if (match.Success)
            {
                return new DateTime(
                    int.Parse(match.Groups[1].Value),
                    int.Parse(match.Groups[2].Value),
                    int.Parse(match.Groups[3].Value));
            }
            return DateTime.MinValue;
        }

        private List<BankTransaction> ParseCsvStatements(string csvContent)
        {
            var transactions = new List<BankTransaction>();
            var lines = csvContent.Split('\n');

            for (int i = 1; i < lines.Length; i++)
            {
                var line = lines[i].Trim();
                if (string.IsNullOrEmpty(line)) continue;

                var parts = line.Split(',');
                if (parts.Length >= 6)
                {
                    transactions.Add(new BankTransaction
                    {
                        TransactionId = parts[0],
                        AccountId = parts[1],
                        Amount = decimal.TryParse(parts[2], out var amt) ? amt : 0,
                        Currency = parts[3],
                        Type = parts[4],
                        BookingDate = DateTime.TryParse(parts[5], out var dt) ? dt : DateTime.UtcNow,
                        Reference = parts.Length > 6 ? parts[6] : null
                    });
                }
            }

            return transactions;
        }

        private TransactionUnified MapToTransactionUnified(BankTransaction btx)
        {
            var isCredit = btx.Type?.ToUpper().Contains("CREDIT") == true || btx.Amount > 0;

            var transaction = new TransactionUnified
            {
                TransactionId = btx.TransactionId,
                Uetr = btx.EndToEndId,
                Reference = btx.Reference,
                Amount = Math.Abs(btx.Amount),
                Currency = btx.Currency,
                Type = TransactionType.BankTransfer,
                Direction = isCredit ? TransactionDirection.Inbound : TransactionDirection.Outbound,
                Status = MapStatus(btx.Status),
                VisibilityState = MapVisibilityState(btx.Status),
                CreatedAt = btx.BookingDate,
                ProcessedAt = btx.BookingDate,
                SettledAt = btx.ValueDate,
                SenderAccountId = isCredit ? btx.CounterpartyAccount : btx.AccountId,
                SenderIban = isCredit ? null : btx.Iban,
                SenderBic = isCredit ? btx.CounterpartyBic : null,
                SenderName = isCredit ? btx.CounterpartyName : null,
                ReceiverAccountId = isCredit ? btx.AccountId : btx.CounterpartyAccount,
                ReceiverIban = isCredit ? btx.Iban : null,
                ReceiverBic = isCredit ? null : btx.CounterpartyBic,
                ReceiverName = isCredit ? null : btx.CounterpartyName,
                Narrative = btx.RemittanceInfo
            };

            transaction.SourceSystems.Add(SourceName);

            var koreIdMatch = System.Text.RegularExpressions.Regex.Match(
                btx.RemittanceInfo ?? "", @"KOREID[:\s]*([A-Z0-9\-]+)", System.Text.RegularExpressions.RegexOptions.IgnoreCase);
            if (koreIdMatch.Success)
            {
                transaction.KoreId = koreIdMatch.Groups[1].Value;
            }

            return transaction;
        }

        private TransactionStatus MapStatus(string? status) => status?.ToUpper() switch
        {
            "BOOKED" => TransactionStatus.Completed,
            "PENDING" => TransactionStatus.Pending,
            "SETTLED" => TransactionStatus.Settled,
            "FAILED" => TransactionStatus.Failed,
            "REJECTED" => TransactionStatus.Rejected,
            _ => TransactionStatus.Unknown
        };

        private VisibilityState MapVisibilityState(string? status) => status?.ToUpper() switch
        {
            "BOOKED" => VisibilityState.Available,
            "SETTLED" => VisibilityState.Spendable,
            "PENDING" => VisibilityState.Visible,
            _ => VisibilityState.NotVisible
        };

        private class BankApiResponse
        {
            public List<BankApiTransaction>? transactions { get; set; }
        }

        private class BankApiTransaction
        {
            public string? transactionId { get; set; }
            public string? accountId { get; set; }
            public string? iban { get; set; }
            public decimal? amount { get; set; }
            public string? currency { get; set; }
            public string? type { get; set; }
            public string? status { get; set; }
            public DateTime? bookingDate { get; set; }
            public DateTime? valueDate { get; set; }
            public string? reference { get; set; }
            public string? endToEndId { get; set; }
            public string? counterpartyName { get; set; }
            public string? counterpartyAccount { get; set; }
            public string? counterpartyBic { get; set; }
            public string? remittanceInfo { get; set; }
            public string? bankReference { get; set; }
        }

        private class BankBalanceResponse
        {
            public decimal? availableBalance { get; set; }
            public decimal? bookedBalance { get; set; }
            public decimal? pendingBalance { get; set; }
            public string? currency { get; set; }
            public DateTime? asOf { get; set; }
        }

        private class BankStatementListResponse
        {
            public List<BankStatementResponse>? statements { get; set; }
        }

        private class BankStatementResponse
        {
            public string? statementId { get; set; }
            public DateTime? periodStart { get; set; }
            public DateTime? periodEnd { get; set; }
            public decimal? openingBalance { get; set; }
            public decimal? closingBalance { get; set; }
            public string? currency { get; set; }
        }

        private class OAuthTokenResponse
        {
            public string? access_token { get; set; }
            public string? token_type { get; set; }
            public int? expires_in { get; set; }
        }
    }
}
