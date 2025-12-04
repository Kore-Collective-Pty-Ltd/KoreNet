using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using OmniView.Module.Interfaces;
using OmniView.Module.Models;

namespace OmniView.Module.Services
{
    public class OmniViewBankConnectorService : IOmniViewBankConnectorService
    {
        private readonly ILogger<OmniViewBankConnectorService> _logger;
        private readonly IConfiguration _configuration;
        private readonly HttpClient _httpClient;
        private readonly ConcurrentDictionary<string, BankConnectionDetail> _bankConnections;
        private readonly ConcurrentDictionary<string, List<BankEvent>> _bankEvents;
        private readonly string _fabricDataEndpoint;
        private readonly string _korePayEndpoint;

        public OmniViewBankConnectorService(
            ILogger<OmniViewBankConnectorService> logger,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _configuration = configuration;
            _httpClient = httpClientFactory.CreateClient("OmniView");
            _bankConnections = new ConcurrentDictionary<string, BankConnectionDetail>();
            _bankEvents = new ConcurrentDictionary<string, List<BankEvent>>();
            
            _fabricDataEndpoint = _configuration["OmniView:FabricDataEndpoint"] ?? "https://fabric-data.korenet.cloud";
            _korePayEndpoint = _configuration["OmniView:KorePayEndpoint"] ?? "https://pay.korenet.cloud";

            InitializeDefaultBankConnections();
        }

        private void InitializeDefaultBankConnections()
        {
            var defaultBanks = new List<BankConnectionDetail>
            {
                new BankConnectionDetail
                {
                    BankCode = "JPMCUS33",
                    BankName = "JPMorgan Chase",
                    SwiftCode = "JPMCUS33",
                    ConnectionStatus = "ACTIVE",
                    LastActivityAt = DateTime.UtcNow,
                    SuccessRate = 99.5
                },
                new BankConnectionDetail
                {
                    BankCode = "WISE",
                    BankName = "Wise (TransferWise)",
                    SwiftCode = "TRWIGB2L",
                    ConnectionStatus = "ACTIVE",
                    LastActivityAt = DateTime.UtcNow,
                    SuccessRate = 99.8
                },
                new BankConnectionDetail
                {
                    BankCode = "VXFIN",
                    BankName = "VX Financial",
                    SwiftCode = "VXFINUS33",
                    ConnectionStatus = "ACTIVE",
                    LastActivityAt = DateTime.UtcNow,
                    SuccessRate = 98.5
                },
                new BankConnectionDetail
                {
                    BankCode = "CAPITEC",
                    BankName = "Capitec Bank",
                    SwiftCode = "CABORWJX",
                    ConnectionStatus = "ACTIVE",
                    LastActivityAt = DateTime.UtcNow,
                    SuccessRate = 99.2
                },
                new BankConnectionDetail
                {
                    BankCode = "STDBANK",
                    BankName = "Standard Bank",
                    SwiftCode = "SBZAZAJJ",
                    ConnectionStatus = "ACTIVE",
                    LastActivityAt = DateTime.UtcNow,
                    SuccessRate = 99.0
                },
                new BankConnectionDetail
                {
                    BankCode = "FNB",
                    BankName = "First National Bank",
                    SwiftCode = "FIRNZAJJ",
                    ConnectionStatus = "ACTIVE",
                    LastActivityAt = DateTime.UtcNow,
                    SuccessRate = 98.8
                },
                new BankConnectionDetail
                {
                    BankCode = "ABSA",
                    BankName = "ABSA Bank",
                    SwiftCode = "ABSAZAJJ",
                    ConnectionStatus = "ACTIVE",
                    LastActivityAt = DateTime.UtcNow,
                    SuccessRate = 99.1
                },
                new BankConnectionDetail
                {
                    BankCode = "INVESTEC",
                    BankName = "Investec Bank",
                    SwiftCode = "LOLOAEAD",
                    ConnectionStatus = "ACTIVE",
                    LastActivityAt = DateTime.UtcNow,
                    SuccessRate = 99.5
                },
                new BankConnectionDetail
                {
                    BankCode = "HSBC",
                    BankName = "HSBC Holdings",
                    SwiftCode = "HSBCGB2L",
                    ConnectionStatus = "ACTIVE",
                    LastActivityAt = DateTime.UtcNow,
                    SuccessRate = 99.7
                },
                new BankConnectionDetail
                {
                    BankCode = "CITI",
                    BankName = "Citibank",
                    SwiftCode = "CITIUS33",
                    ConnectionStatus = "ACTIVE",
                    LastActivityAt = DateTime.UtcNow,
                    SuccessRate = 99.6
                },
                new BankConnectionDetail
                {
                    BankCode = "BPER",
                    BankName = "BPER Banca",
                    SwiftCode = "BPMOIT22",
                    ConnectionStatus = "ACTIVE",
                    LastActivityAt = DateTime.UtcNow,
                    SuccessRate = 98.9
                },
                new BankConnectionDetail
                {
                    BankCode = "EMIRATESNBD",
                    BankName = "Emirates NBD",
                    SwiftCode = "EABORWJX",
                    ConnectionStatus = "ACTIVE",
                    LastActivityAt = DateTime.UtcNow,
                    SuccessRate = 99.3
                },
                new BankConnectionDetail
                {
                    BankCode = "WELLSFARGO",
                    BankName = "Wells Fargo",
                    SwiftCode = "WFBIUS6S",
                    ConnectionStatus = "ACTIVE",
                    LastActivityAt = DateTime.UtcNow,
                    SuccessRate = 99.4
                }
            };

            foreach (var bank in defaultBanks)
            {
                _bankConnections.TryAdd(bank.BankCode, bank);
            }
        }

        public async Task<List<BankConnectionDetail>> GetAllBankConnectionsAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Fetching all bank connections");

            var connections = _bankConnections.Values.ToList();

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_fabricDataEndpoint}/api/v1/banks/connections", ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var remoteConnections = System.Text.Json.JsonSerializer.Deserialize<List<BankConnectionDetail>>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                    if (remoteConnections != null)
                    {
                        foreach (var conn in remoteConnections)
                        {
                            _bankConnections.AddOrUpdate(conn.BankCode, conn, (key, existing) => conn);
                        }
                        connections = _bankConnections.Values.ToList();
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching bank connections from FabricData");
            }

            _logger.LogInformation("Retrieved {Count} bank connections", connections.Count);
            return connections;
        }

        public async Task<BankConnectionDetail> GetBankConnectionAsync(string bankCode, CancellationToken ct = default)
        {
            _logger.LogInformation("Fetching bank connection for {BankCode}", bankCode);

            if (_bankConnections.TryGetValue(bankCode, out var connection))
            {
                return connection;
            }

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_fabricDataEndpoint}/api/v1/banks/{bankCode}", ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var fetchedConnection = System.Text.Json.JsonSerializer.Deserialize<BankConnectionDetail>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                    if (fetchedConnection != null)
                    {
                        _bankConnections.TryAdd(fetchedConnection.BankCode, fetchedConnection);
                        return fetchedConnection;
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching bank connection for {BankCode}", bankCode);
            }

            return new BankConnectionDetail
            {
                BankCode = bankCode,
                ConnectionStatus = "UNKNOWN"
            };
        }

        public async Task<bool> TestBankConnectionAsync(string bankCode, CancellationToken ct = default)
        {
            _logger.LogInformation("Testing bank connection for {BankCode}", bankCode);

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_korePayEndpoint}/api/v1/banks/{bankCode}/health", ct);

                var isHealthy = response.IsSuccessStatusCode;

                if (_bankConnections.TryGetValue(bankCode, out var connection))
                {
                    connection.ConnectionStatus = isHealthy ? "ACTIVE" : "DEGRADED";
                    connection.LastActivityAt = DateTime.UtcNow;
                    _bankConnections[bankCode] = connection;
                }

                _logger.LogInformation("Bank connection test for {BankCode}: {Status}",
                    bankCode, isHealthy ? "HEALTHY" : "UNHEALTHY");

                return isHealthy;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error testing bank connection for {BankCode}", bankCode);

                if (_bankConnections.TryGetValue(bankCode, out var connection))
                {
                    connection.ConnectionStatus = "ERROR";
                    connection.Issues.Add($"Connection test failed: {ex.Message}");
                    _bankConnections[bankCode] = connection;
                }

                return false;
            }
        }

        public async Task<List<BankEvent>> GetBankEventsAsync(
            string bankCode, 
            DateTime fromDate, 
            DateTime toDate, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Fetching bank events for {BankCode} from {FromDate} to {ToDate}",
                bankCode, fromDate, toDate);

            var events = new List<BankEvent>();

            if (_bankEvents.TryGetValue(bankCode, out var cachedEvents))
            {
                events = cachedEvents
                    .Where(e => e.Timestamp >= fromDate && e.Timestamp <= toDate)
                    .ToList();
            }

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_fabricDataEndpoint}/api/v1/banks/{bankCode}/events?from={fromDate:O}&to={toDate:O}", ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var fetchedEvents = System.Text.Json.JsonSerializer.Deserialize<List<BankEvent>>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                    if (fetchedEvents != null)
                    {
                        foreach (var evt in fetchedEvents)
                        {
                            evt.BankCode = bankCode;
                            if (!events.Any(e => e.EventId == evt.EventId))
                            {
                                events.Add(evt);
                            }
                        }

                        _bankEvents.AddOrUpdate(bankCode, events, (key, existing) =>
                        {
                            var merged = existing.ToList();
                            foreach (var evt in events)
                            {
                                if (!merged.Any(e => e.EventId == evt.EventId))
                                {
                                    merged.Add(evt);
                                }
                            }
                            return merged;
                        });
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching bank events for {BankCode}", bankCode);
            }

            events = events.OrderByDescending(e => e.Timestamp).ToList();

            _logger.LogInformation("Retrieved {Count} bank events for {BankCode}", events.Count, bankCode);
            return events;
        }

        public async Task<BankVisibilitySummary> GetBankVisibilitySummaryAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Generating bank visibility summary");

            var connections = await GetAllBankConnectionsAsync(ct);

            var summary = new BankVisibilitySummary
            {
                TotalConnectedBanks = connections.Count,
                ActiveConnections = connections.Count(c => c.ConnectionStatus == "ACTIVE"),
                ConnectionsWithIssues = connections.Count(c => c.Issues.Count > 0 || c.ConnectionStatus != "ACTIVE"),
                BankConnections = connections.ToDictionary(c => c.BankCode, c => c)
            };

            foreach (var connection in connections)
            {
                if (connection.ConnectionStatus != "ACTIVE")
                {
                    var testResult = await TestBankConnectionAsync(connection.BankCode, ct);
                    if (testResult)
                    {
                        summary.ActiveConnections++;
                        summary.ConnectionsWithIssues--;
                    }
                }
            }

            _logger.LogInformation("Bank visibility summary: {Total} total, {Active} active, {Issues} with issues",
                summary.TotalConnectedBanks, summary.ActiveConnections, summary.ConnectionsWithIssues);

            return summary;
        }

        public async Task<bool> RefreshBankConnectionAsync(string bankCode, CancellationToken ct = default)
        {
            _logger.LogInformation("Refreshing bank connection for {BankCode}", bankCode);

            try
            {
                var response = await _httpClient.PostAsync(
                    $"{_korePayEndpoint}/api/v1/banks/{bankCode}/refresh",
                    new StringContent("{}", System.Text.Encoding.UTF8, "application/json"),
                    ct);

                if (response.IsSuccessStatusCode)
                {
                    if (_bankConnections.TryGetValue(bankCode, out var connection))
                    {
                        connection.ConnectionStatus = "ACTIVE";
                        connection.LastActivityAt = DateTime.UtcNow;
                        connection.Issues.Clear();
                        _bankConnections[bankCode] = connection;
                    }

                    _logger.LogInformation("Bank connection refreshed successfully for {BankCode}", bankCode);
                    return true;
                }
                else
                {
                    _logger.LogWarning("Failed to refresh bank connection for {BankCode}: {StatusCode}",
                        bankCode, response.StatusCode);
                    return false;
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error refreshing bank connection for {BankCode}", bankCode);
                return false;
            }
        }
    }
}
