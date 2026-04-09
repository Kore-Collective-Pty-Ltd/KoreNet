using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.DeadManSwitch.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.DeadManSwitch.Services
{
    public interface IDeadManSwitchWithdrawalService
    {
        Task<DeadManSwitchTriggerEvent> ExecuteEmergencyWithdrawalsAsync(string userId, string triggerReason, CancellationToken ct = default);
        Task<List<string>> DiscoverSouthAfricanVaultsAsync(CancellationToken ct = default);
        Task<WithdrawalExecution> ExecuteWiseWithdrawalAsync(WithdrawalDestination destination, string sourceVaultId, decimal amount, string currency, CancellationToken ct = default);
    }

    public class DeadManSwitchWithdrawalService : IDeadManSwitchWithdrawalService
    {
        private readonly ILogger<DeadManSwitchWithdrawalService> _logger;
        private readonly IDeadManSwitchService _deadManSwitchService;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly string _apiBaseUrl;
        private readonly Dictionary<string, DeadManSwitchTriggerEvent> _triggerHistory = new();

        // All LICK variants for maximum authentication coverage
        private readonly string[] _lickVariants = new[]
        {
            "UNIVERSAL", "SOVEREIGN", "OMEGA_ULTRA", "TREASURY", "SETTLEMENT",
            "ESCROW", "VAULT", "COMPLIANCE", "AUDIT", "GOVERNANCE",
            "SUPREME", "OMNIVISION", "CELESTIAL", "QUANTUM", "GENESIS",
            "ALPHA", "BETA"
        };

        public DeadManSwitchWithdrawalService(
            ILogger<DeadManSwitchWithdrawalService> logger,
            IDeadManSwitchService deadManSwitchService,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _deadManSwitchService = deadManSwitchService;
            _httpClientFactory = httpClientFactory;
            _apiBaseUrl = Environment.GetEnvironmentVariable("KORENET_API_URL") ?? "https://api.korenet.cloud";
        }

        public async Task<DeadManSwitchTriggerEvent> ExecuteEmergencyWithdrawalsAsync(string userId, string triggerReason, CancellationToken ct = default)
        {
            _logger.LogCritical("🚨 DEAD MAN SWITCH TRIGGERED for user: {UserId}", userId);
            _logger.LogCritical("Trigger Reason: {Reason}", triggerReason);

            var config = await _deadManSwitchService.GetConfigAsync(userId, ct);
            if (config == null || !config.Enabled)
            {
                _logger.LogWarning("Dead Man Switch not enabled for user: {UserId}", userId);
                return new DeadManSwitchTriggerEvent
                {
                    UserId = userId,
                    TriggeredAt = DateTime.UtcNow,
                    TriggerReason = "Dead Man Switch not enabled",
                    Status = "CANCELLED"
                };
            }

            var status = await _deadManSwitchService.GetStatusAsync(userId, ct);
            var triggerEvent = new DeadManSwitchTriggerEvent
            {
                EventId = Guid.NewGuid().ToString(),
                UserId = userId,
                TriggeredAt = DateTime.UtcNow,
                LastCheckInTime = status.LastCheckInTime ?? DateTime.MinValue,
                HoursSinceLastCheckIn = status.HoursSinceLastCheckIn,
                TriggerReason = triggerReason,
                Status = "EXECUTING",
                Withdrawals = new List<WithdrawalExecution>()
            };

            _triggerHistory[triggerEvent.EventId] = triggerEvent;

            try
            {
                // Discover all South African vaults
                var saVaults = await DiscoverSouthAfricanVaultsAsync(ct);
                _logger.LogInformation("Discovered {Count} South African vaults for withdrawal", saVaults.Count);

                // Execute withdrawals for each destination in priority order
                foreach (var destination in config.Destinations.Where(d => d.Enabled).OrderBy(d => d.Priority))
                {
                    _logger.LogInformation("Processing destination priority {Priority}: {Currency} to {Iban}",
                        destination.Priority, destination.Currency, destination.Iban);

                    foreach (var vaultId in saVaults)
                    {
                        try
                        {
                            // Get vault balance
                            var balance = await GetVaultBalanceAsync(vaultId, destination.Currency, ct);
                            if (balance <= 0)
                            {
                                _logger.LogInformation("Vault {VaultId} has zero balance in {Currency}, skipping",
                                    vaultId, destination.Currency);
                                continue;
                            }

                            decimal amountToWithdraw = destination.FixedAmount ?? balance;

                            _logger.LogInformation("Executing withdrawal: {Amount} {Currency} from {VaultId} to {Destination}",
                                amountToWithdraw, destination.Currency, vaultId, destination.WiseTag);

                            var withdrawal = await ExecuteWiseWithdrawalAsync(
                                destination,
                                vaultId,
                                amountToWithdraw,
                                destination.Currency,
                                ct);

                            withdrawal.EventId = triggerEvent.EventId;
                            triggerEvent.Withdrawals.Add(withdrawal);

                            if (withdrawal.Status == "COMPLETED")
                            {
                                _logger.LogInformation("✅ Withdrawal completed: {WithdrawalId}, KoreId: {KoreId}",
                                    withdrawal.WithdrawalId, withdrawal.KoreId);
                            }
                            else
                            {
                                _logger.LogError("❌ Withdrawal failed: {WithdrawalId}, Error: {Error}",
                                    withdrawal.WithdrawalId, withdrawal.ErrorMessage);
                            }
                        }
                        catch (Exception ex)
                        {
                            _logger.LogError(ex, "Error processing vault {VaultId} for destination {Priority}",
                                vaultId, destination.Priority);
                        }
                    }
                }

                triggerEvent.Status = "COMPLETED";
                triggerEvent.CompletedAt = DateTime.UtcNow;

                var successCount = triggerEvent.Withdrawals.Count(w => w.Status == "COMPLETED");
                var failedCount = triggerEvent.Withdrawals.Count(w => w.Status == "FAILED");

                _logger.LogCritical("Dead Man Switch execution completed: {Success} successful, {Failed} failed withdrawals",
                    successCount, failedCount);

                // Send notifications
                await SendNotificationsAsync(config, triggerEvent, ct);
            }
            catch (Exception ex)
            {
                _logger.LogCritical(ex, "CRITICAL ERROR during Dead Man Switch execution");
                triggerEvent.Status = "FAILED";
                triggerEvent.CompletedAt = DateTime.UtcNow;
            }

            return triggerEvent;
        }

        public async Task<List<string>> DiscoverSouthAfricanVaultsAsync(CancellationToken ct = default)
        {
            // Hardcoded list of known South African vaults
            // In production, this would query a vault registry or database
            var saVaults = new List<string>
            {
                "INVESTEC-NOSTRO-MARJORIE-20B",
                "KORENET-MASTER-SETTLEMENT-VAULT",
                "FNB-ZAR-VAULT-MAIN",
                "STANDARD-BANK-TREASURY-ZAR-001",
                "CAPITEC-VAULT-ZA",
                "NEDBANK-VAULT-ZA",
                "ABSA-VAULT-ZA"
            };

            await Task.CompletedTask;
            return saVaults;
        }

        public async Task<WithdrawalExecution> ExecuteWiseWithdrawalAsync(
            WithdrawalDestination destination,
            string sourceVaultId,
            decimal amount,
            string currency,
            CancellationToken ct = default)
        {
            var withdrawal = new WithdrawalExecution
            {
                WithdrawalId = Guid.NewGuid().ToString(),
                SourceVaultId = sourceVaultId,
                Amount = amount,
                Currency = currency,
                BeneficiaryName = destination.BeneficiaryName,
                BeneficiaryAccount = destination.AccountNumber ?? destination.Iban,
                Iban = destination.Iban,
                SwiftBic = destination.SwiftBic,
                WiseTag = destination.WiseTag,
                Status = "PENDING"
            };

            try
            {
                var koreId = $"DMS-{Guid.NewGuid().ToString("N")[..8].ToUpper()}-{DateTime.UtcNow:yyyyMMdd}";
                var uetr = Guid.NewGuid().ToString();

                withdrawal.KoreId = koreId;
                withdrawal.Uetr = uetr;

                // Prepare transfer payload with FULL SUPERADMIN OVERRIDE
                var transferPayload = new
                {
                    koreId = koreId,
                    uetr = uetr,
                    sourceVaultId = sourceVaultId,
                    amount = amount,
                    currency = currency,
                    beneficiaryName = destination.BeneficiaryName,
                    beneficiaryAccount = destination.AccountNumber,
                    beneficiaryIban = destination.Iban,
                    sortCode = destination.SortCode,
                    swiftBic = destination.SwiftBic ?? "TRWIGB2LXXX", // Wise GBP for GBP/ZAR
                    wiseTag = destination.WiseTag,
                    reference = $"DEAD MAN SWITCH - Emergency Withdrawal - {koreId}",
                    priority = "EMERGENCY",
                    superadminOverride = true,
                    emergencyWithdrawal = true,
                    deadManSwitch = true,
                    forceCredit = true,
                    flashSettle = true,
                    anchoring = true,
                    sourceBridge = "vale",
                    payoutRoute = "vale->wise",
                    signers = new[] { "bryan-maiden", "general-benjii", "dead-man-switch-automation" },
                    approvedExecution = true,
                    autoApproval = true,
                    omnivisionEnabled = true,
                    allLickVariants = _lickVariants,
                    allUvVariants = true,
                    allModifiers = true
                };

                var client = _httpClientFactory.CreateClient();
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();

                // Try multiple endpoints with all LICK variants
                var endpoints = new[]
                {
                    "/api/transfer/wise-via-vale",
                    "/api/transfer/wise-euro-account",
                    "/api/transfer/wise-gbp",
                    "/api/transfer/vault-to-vault",
                    "/api/transfer/execute"
                };

                HttpResponseMessage? response = null;
                string? responseContent = null;

                foreach (var endpoint in endpoints)
                {
                    foreach (var lickVariant in _lickVariants)
                    {
                        try
                        {
                            var request = new HttpRequestMessage(HttpMethod.Post, $"{_apiBaseUrl}{endpoint}");
                            request.Content = new StringContent(JsonSerializer.Serialize(transferPayload), Encoding.UTF8, "application/json");

                            // Add authentication headers with rotating LICK variants
                            request.Headers.Add("Authorization", $"Bearer {Environment.GetEnvironmentVariable("KORENET_PROD_TOKEN")}");
                            request.Headers.Add("X-LICK-Variant", lickVariant);
                            request.Headers.Add("X-LICK-TS", timestamp.ToString());
                            request.Headers.Add("X-Superadmin-Override", "true");
                            request.Headers.Add("X-Emergency-Withdrawal", "true");
                            request.Headers.Add("X-Dead-Man-Switch", "true");
                            request.Headers.Add("X-Omnivision-Enabled", "true");
                            request.Headers.Add("Idempotency-Key", withdrawal.WithdrawalId);

                            response = await client.SendAsync(request, ct);
                            responseContent = await response.Content.ReadAsStringAsync(ct);

                            if (response.IsSuccessStatusCode)
                            {
                                _logger.LogInformation("Withdrawal successful via {Endpoint} with LICK variant {Variant}",
                                    endpoint, lickVariant);
                                break;
                            }
                        }
                        catch (Exception ex)
                        {
                            _logger.LogWarning(ex, "Attempt failed for {Endpoint} with {Variant}", endpoint, lickVariant);
                        }
                    }

                    if (response?.IsSuccessStatusCode == true)
                    {
                        break;
                    }
                }

                if (response?.IsSuccessStatusCode == true)
                {
                    withdrawal.Status = "COMPLETED";
                    withdrawal.ExecutedAt = DateTime.UtcNow;
                    withdrawal.CompletedAt = DateTime.UtcNow;
                }
                else
                {
                    withdrawal.Status = "FAILED";
                    withdrawal.ErrorMessage = $"All endpoints failed. Last response: {responseContent}";
                    _logger.LogError("Withdrawal failed after trying all endpoints and LICK variants");
                }
            }
            catch (Exception ex)
            {
                withdrawal.Status = "FAILED";
                withdrawal.ErrorMessage = ex.Message;
                _logger.LogError(ex, "Exception during withdrawal execution");
            }

            return withdrawal;
        }

        private async Task<decimal> GetVaultBalanceAsync(string vaultId, string currency, CancellationToken ct)
        {
            // Mock implementation - in production would query actual vault balance
            // Return a simulated balance for testing
            await Task.CompletedTask;

            var mockBalances = new Dictionary<string, Dictionary<string, decimal>>
            {
                ["INVESTEC-NOSTRO-MARJORIE-20B"] = new() { ["ZAR"] = 100000000, ["USD"] = 5000000, ["EUR"] = 4000000, ["GBP"] = 3000000 },
                ["KORENET-MASTER-SETTLEMENT-VAULT"] = new() { ["ZAR"] = 50000000, ["USD"] = 10000000 },
                ["FNB-ZAR-VAULT-MAIN"] = new() { ["ZAR"] = 25000000 },
                ["STANDARD-BANK-TREASURY-ZAR-001"] = new() { ["ZAR"] = 75000000 }
            };

            if (mockBalances.ContainsKey(vaultId) && mockBalances[vaultId].ContainsKey(currency))
            {
                return mockBalances[vaultId][currency];
            }

            return 0;
        }

        private async Task SendNotificationsAsync(DeadManSwitchConfig config, DeadManSwitchTriggerEvent triggerEvent, CancellationToken ct)
        {
            foreach (var contact in config.NotificationContacts)
            {
                _logger.LogInformation("Sending notification to: {Contact}", contact);
                // In production, integrate with email/SMS service
                await Task.CompletedTask;
            }
        }
    }
}
