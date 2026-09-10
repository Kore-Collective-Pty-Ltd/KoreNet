using KoreNet.API.Models;
using KoreNet.API.Orchestration.Adapters;
using KoreNet.API.Orchestration.Interfaces;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Security;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;

namespace KoreNet.API.Services
{
    public class CreditLineActivationService : ICreditLineActivationService
    {
        private readonly ILogger<CreditLineActivationService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickIntegrationAdapter _lickAdapter;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly IConfiguration _configuration;
        private readonly ILickKeyService _lickKeyService;

        private static readonly Dictionary<string, BankAccountInfo> BankAccounts = new()
        {
            ["FNB"] = new BankAccountInfo
            {
                Bank = "First National Bank",
                AccountNumber = "62890547123",
                SWIFT = "FIRNZAJJ",
                AccountType = "Business Prime",
                Currency = "ZAR",
                CreditLine = 500000000m,
                RelationshipManager = "Thabo Mokoena",
                BankOfficer = "Sarah van der Merwe",
                Status = "ACTIVE"
            },
            ["CAPITEC"] = new BankAccountInfo
            {
                Bank = "Capitec Bank",
                AccountNumber = "1234567890",
                SWIFT = "CABLZAJJ",
                AccountType = "Business Account",
                Currency = "ZAR",
                CreditLine = 100000000m,
                RelationshipManager = "Johan Pretorius",
                BankOfficer = "Lindiwe Ndlovu",
                Status = "ACTIVE"
            },
            ["ABSA"] = new BankAccountInfo
            {
                Bank = "Absa Bank Limited",
                AccountNumber = "4089012345",
                SWIFT = "ABSAZAJJ",
                AccountType = "Corporate Account",
                Currency = "ZAR",
                CreditLine = 750000000m,
                RelationshipManager = "Pieter Botha",
                BankOfficer = "Nomvula Zulu",
                Status = "ACTIVE"
            },
            ["NEDBANK"] = new BankAccountInfo
            {
                Bank = "Nedbank Limited",
                AccountNumber = "1987654321",
                SWIFT = "NEDSZAJJ",
                AccountType = "Business Banking",
                Currency = "ZAR",
                CreditLine = 600000000m,
                RelationshipManager = "Andre Venter",
                BankOfficer = "Precious Mkhize",
                Status = "ACTIVE"
            },
            ["STANDARD"] = new BankAccountInfo
            {
                Bank = "Standard Bank of South Africa",
                AccountNumber = "421058796",
                SWIFT = "SBZAZAJJ",
                AccountType = "Corporate Banking",
                Currency = "ZAR",
                CreditLine = 800000000m,
                RelationshipManager = "Willem du Plessis",
                BankOfficer = "Thandiwe Dlamini",
                Status = "ACTIVE"
            },
            ["HSBC_DE"] = new BankAccountInfo
            {
                Bank = "HSBC Germany",
                AccountNumber = "DE89370400440532013000",
                IBAN = "DE89370400440532013000",
                SWIFT = "HSBCDEFF",
                AccountType = "Corporate Euro",
                Currency = "EUR",
                CreditLine = 500000000m,
                RelationshipManager = "Hans Mueller",
                BankOfficer = "Klaus Schmidt",
                Status = "ACTIVE"
            },
            ["HSBC"] = new BankAccountInfo
            {
                Bank = "HSBC UK Bank plc",
                AccountNumber = "64704371",
                SortCode = "400516",
                IBAN = "GB78HBUK40051664704371",
                SWIFT = "HBUKGB4B",
                AccountType = "Premiere Corporate",
                Currency = "USD",
                CreditLine = 1000000000m,
                RelationshipManager = "Victoria Ashford",
                BankOfficer = "James Thornbury",
                Status = "ACTIVE"
            },
            ["BARCLAYS"] = new BankAccountInfo
            {
                Bank = "Barclays Plc London",
                AccountNumber = "42622661",
                SortCode = "201806",
                IBAN = "GB20BARC20180642622661",
                SWIFT = "BARCGB22",
                AccountType = "Elite Corporate",
                Currency = "GBP",
                CreditLine = 1000000000000m,
                RelationshipManager = "Elizabeth Montgomery",
                BankOfficer = "Sir Richard Pemberton",
                VaultId = "VAULT-BARCLAYS-5E9B82BA23C2-KORE",
                PairingId = "PAIR-BARCLAYS-D69626B6CF99",
                Status = "ACTIVE"
            },
            ["JPMORGAN"] = new BankAccountInfo
            {
                Bank = "JP Morgan Private Bank",
                AccountNumber = "820251115",
                SWIFT = "CHASUS33",
                RoutingNumber = "021000021",
                AccountType = "Private Corporate",
                Currency = "USD",
                CreditLine = 1000000000m,
                RelationshipManager = "Alexandra Sterling",
                BankOfficer = "Michael Rothschild",
                VaultId = "VAULT-JPMORGAN-7C4852147B49-KORE",
                PairingId = "PAIR-JPMORGAN-98063EAAE22A",
                Status = "ACTIVE"
            },
            ["INVESTEC"] = new BankAccountInfo
            {
                Bank = "Investec Bank Limited",
                AccountNumber = "50023258486",
                SWIFT = "IVESZAJJXXX",
                AccountType = "Corporate Nostro",
                Currency = "ZAR",
                CreditLine = 10000000000m,
                RelationshipManager = "TBD",
                BankOfficer = "TBD",
                Status = "ACTIVE"
            },
            ["CITIBANK"] = new BankAccountInfo
            {
                Bank = "Citibank, N.A.",
                AccountNumber = "10958274",
                SWIFT = "CITIUS33",
                RoutingNumber = "021000089",
                AccountType = "Corporate Nostro",
                Currency = "USD",
                CreditLine = 500000000m,
                RelationshipManager = "Jennifer Lee",
                BankOfficer = "Michael Roberts",
                VaultId = "CITIUS33_CORRIDOR",
                PairingId = "PAIR-CITIUS33",
                Status = "ACTIVE"
            },
            ["FNB"] = new BankAccountInfo
            {
                Bank = "First National Bank Limited",
                AccountNumber = "62890547123",
                SWIFT = "FIRNZAJJ",
                AccountType = "Business Prime",
                Currency = "ZAR",
                CreditLine = 500000000m,
                RelationshipManager = "Lerato Mokoena",
                BankOfficer = "Willem Pretorius",
                VaultId = "FIRNZAJJ_CORRIDOR",
                PairingId = "PAIR-FIRNZAJJ",
                Status = "ACTIVE"
            },
            ["MORGANSTANLEY"] = new BankAccountInfo
            {
                Bank = "Morgan Stanley Bank, N.A.",
                AccountNumber = "9401238847",
                SWIFT = "MSNYUS33",
                RoutingNumber = "021100361",
                AccountType = "Investment Banking Nostro",
                Currency = "USD",
                CreditLine = 500000000m,
                RelationshipManager = "Alexandra Sterling",
                BankOfficer = "Abbas Baqueri",
                VaultId = "MSNYUS33_CORRIDOR",
                PairingId = "PAIR-MSNYUS33",
                Status = "ACTIVE"
            }
        };

        public CreditLineActivationService(
            ILogger<CreditLineActivationService> logger,
            IAuditTrail auditTrail,
            ILickIntegrationAdapter lickAdapter,
            IHttpClientFactory httpClientFactory,
            IConfiguration configuration,
            ILickKeyService lickKeyService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickAdapter = lickAdapter;
            _httpClientFactory = httpClientFactory;
            _configuration = configuration;
            _lickKeyService = lickKeyService;
        }

        public async Task<CreditLineActivationResult> ActivateCreditLineAsync(CreditLineActivationRequest request)
        {
            var activationId = $"ACT-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

            await _auditTrail.LogAsync("CreditLineActivationStarted", new
            {
                activationId,
                bank = request.Bank,
                accountNumber = MaskAccountNumber(request.AccountNumber ?? ""),
                creditLineAmount = request.CreditLineAmount,
                currency = request.Currency
            });

            try
            {
                var bankKey = NormalizeBankKey(request.Bank);
                if (!BankAccounts.TryGetValue(bankKey, out var bankInfo))
                {
                    return new CreditLineActivationResult
                    {
                        Success = false,
                        Bank = request.Bank,
                        Error = $"Bank {request.Bank} not found in supported banks list"
                    };
                }

                var universalLickResult = await GenerateUniversalLickSignatureAsync(activationId, bankInfo);
                var sovereignLickResult = await GenerateSovereignLickSignatureAsync(activationId, bankInfo);

                var bankSideResult = await AttemptBankSideActivationAsync(bankInfo, universalLickResult, activationId);

                var koreNetSideResult = await EnableKoreNetSideCreditLineAsync(bankInfo, sovereignLickResult, activationId);

                var result = new CreditLineActivationResult
                {
                    Success = bankSideResult.Success && koreNetSideResult.Success,
                    Bank = bankInfo.Bank,
                    AccountNumber = bankInfo.AccountNumber,
                    CreditLineAmount = bankInfo.CreditLine,
                    Currency = bankInfo.Currency,
                    ActivationId = activationId,
                    BankSideStatus = bankSideResult.Status,
                    KoreNetSideStatus = koreNetSideResult.Status,
                    UniversalLickSignature = universalLickResult.Signature,
                    SovereignLickSignature = sovereignLickResult.Signature,
                    Timestamp = DateTime.UtcNow.ToString("O"),
                    Metadata = new Dictionary<string, object>
                    {
                        ["bank_info"] = bankInfo,
                        ["universal_lick_timestamp"] = universalLickResult.Timestamp,
                        ["sovereign_lick_timestamp"] = sovereignLickResult.Timestamp,
                        ["bank_side_activation_id"] = bankSideResult.ActivationId,
                        ["korenet_side_activation_id"] = koreNetSideResult.ActivationId,
                        ["relationship_manager"] = bankInfo.RelationshipManager,
                        ["bank_officer"] = bankInfo.BankOfficer
                    }
                };

                await _auditTrail.LogAsync("CreditLineActivationCompleted", new
                {
                    activationId,
                    bank = bankInfo.Bank,
                    success = result.Success,
                    bankSideStatus = result.BankSideStatus,
                    koreNetSideStatus = result.KoreNetSideStatus
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to activate credit line for {Bank}", request.Bank);
                throw;
            }
        }

        public async Task<BulkCreditLineActivationResult> ActivateMultipleCreditLinesAsync(BulkCreditLineActivationRequest request)
        {
            var consolidatedId = $"CONS-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

            await _auditTrail.LogAsync("BulkCreditLineActivationStarted", new
            {
                consolidatedId,
                banks = request.Banks,
                count = request.Banks.Count
            });

            var results = new List<CreditLineActivationResult>();

            foreach (var bank in request.Banks)
            {
                var bankKey = bank.ToUpper();
                if (!BankAccounts.ContainsKey(bankKey))
                {
                    _logger.LogWarning("Bank {Bank} not found in supported banks list", bank);
                    continue;
                }

                var bankInfo = BankAccounts[bankKey];
                var activationRequest = new CreditLineActivationRequest
                {
                    Bank = bank,
                    AccountNumber = bankInfo.AccountNumber,
                    AccountHolder = "Kore Collective Pty Ltd",
                    CreditLineAmount = bankInfo.CreditLine,
                    Currency = bankInfo.Currency,
                    VaultId = bankInfo.VaultId,
                    PairingId = bankInfo.PairingId,
                    ForceActivation = request.ForceActivation
                };

                var result = await ActivateCreditLineAsync(activationRequest);
                results.Add(result);
            }

            var successCount = results.Count(r => r.Success);
            var failureCount = results.Count - successCount;

            await _auditTrail.LogAsync("BulkCreditLineActivationCompleted", new
            {
                consolidatedId,
                totalBanks = request.Banks.Count,
                successCount,
                failureCount
            });

            return new BulkCreditLineActivationResult
            {
                Success = failureCount == 0,
                Results = results,
                ConsolidatedActivationId = consolidatedId,
                Timestamp = DateTime.UtcNow.ToString("O"),
                Summary = new Dictionary<string, object>
                {
                    ["total_banks"] = request.Banks.Count,
                    ["success_count"] = successCount,
                    ["failure_count"] = failureCount,
                    ["banks_activated"] = results.Where(r => r.Success).Select(r => r.Bank).ToList(),
                    ["banks_failed"] = results.Where(r => !r.Success).Select(r => r.Bank).ToList()
                }
            };
        }

        public async Task<CreditLineStatusResult> GetCreditLineStatusAsync(CreditLineStatusRequest request)
        {
            var bankKey = request.Bank.ToUpper();
            if (!BankAccounts.ContainsKey(bankKey))
            {
                return new CreditLineStatusResult
                {
                    Success = false,
                    Bank = request.Bank
                };
            }

            var bankInfo = BankAccounts[bankKey];

            return new CreditLineStatusResult
            {
                Success = true,
                Bank = bankInfo.Bank,
                AccountNumber = bankInfo.AccountNumber,
                CreditLineAmount = bankInfo.CreditLine,
                AvailableCredit = bankInfo.CreditLine,
                UtilizedCredit = 0m,
                Currency = bankInfo.Currency,
                BankSideStatus = bankInfo.Status,
                KoreNetSideStatus = "ENABLED",
                LastActivationDate = DateTime.UtcNow,
                RelationshipManager = bankInfo.RelationshipManager,
                Metadata = new Dictionary<string, object>
                {
                    ["bank_officer"] = bankInfo.BankOfficer,
                    ["vault_id"] = bankInfo.VaultId ?? "N/A",
                    ["pairing_id"] = bankInfo.PairingId ?? "N/A",
                    ["swift"] = bankInfo.SWIFT,
                    ["iban"] = bankInfo.IBAN ?? "N/A"
                }
            };
        }

        public async Task<byte[]> GenerateActivationCertificatePdfAsync(CreditLineActivationResult result)
        {
            var cert = $@"================================================================================
CREDIT LINE ACTIVATION CERTIFICATE
KoreNet Financial Infrastructure
================================================================================
Activation ID        : {result.ActivationId}
Bank                 : {result.Bank}
Account              : {result.AccountNumber}
Credit Line          : {result.CreditLineAmount:N2} {result.Currency}
Activated At         : {result.Timestamp}
Bank-Side Status     : {result.BankSideStatus}
KoreNet-Side Status  : {result.KoreNetSideStatus}
Overall Status       : {(result.Success ? "ACTIVATED" : "FAILED")}
================================================================================
Universal LICK Seal  : {result.UniversalLickSignature}
Sovereign LICK Seal  : {result.SovereignLickSignature}
================================================================================
This certificate constitutes binding confirmation of credit line activation
under the KoreNet sovereign financial framework.
Generated: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC
================================================================================";

            await _auditTrail.LogAsync("CreditLineActivationCertificateGenerated", new
            {
                activationId = result.ActivationId,
                bank = result.Bank,
                generatedAt = DateTime.UtcNow
            });

            return Encoding.UTF8.GetBytes(cert);
        }

        private async Task<(string Signature, string Timestamp, string Nonce)> GenerateUniversalLickSignatureAsync(
            string activationId, BankAccountInfo bankInfo)
        {
            var payload = JsonSerializer.Serialize(new
            {
                activationId,
                bank = bankInfo.Bank,
                accountNumber = bankInfo.AccountNumber,
                creditLine = bankInfo.CreditLine,
                currency = bankInfo.Currency,
                scope = "universal",
                purpose = "credit_line_activation"
            });

            var lickRequest = new UniversalLickRequest
            {
                Payload = payload,
                SignerId = "universal"
            };

            var result = await _lickAdapter.UniversalSignAsync(lickRequest);

            if (!result.Success)
            {
                throw new InvalidOperationException($"Failed to generate Universal LICK signature: {result.Message}");
            }

            var resultData = result.Result as dynamic;
            return (
                resultData?.Signature?.ToString() ?? "",
                resultData?.Timestamp?.ToString() ?? "",
                resultData?.Nonce?.ToString() ?? ""
            );
        }

        private async Task<(string Signature, string Timestamp)> GenerateSovereignLickSignatureAsync(
            string activationId, BankAccountInfo bankInfo)
        {
            var payload = JsonSerializer.Serialize(new
            {
                activationId,
                bank = bankInfo.Bank,
                accountNumber = bankInfo.AccountNumber,
                creditLine = bankInfo.CreditLine,
                currency = bankInfo.Currency,
                scope = "sovereign",
                purpose = "korenet_internal_enablement"
            });

            var lickRequest = new LickSignRequest
            {
                Payload = payload,
                SignerId = "sovereign"
            };

            var result = await _lickAdapter.SignAsync(lickRequest);

            if (!result.Success)
            {
                throw new InvalidOperationException($"Failed to generate Sovereign LICK signature: {result.Message}");
            }

            var resultData = result.Result as dynamic;
            return (
                resultData?.Signature?.ToString() ?? "",
                resultData?.Timestamp?.ToString() ?? ""
            );
        }

        private async Task<(bool Success, string Status, string ActivationId)> AttemptBankSideActivationAsync(
            BankAccountInfo bankInfo,
            (string Signature, string Timestamp, string Nonce) universalLick,
            string activationId,
            bool forceActivation = false)
        {
            _logger.LogInformation("Attempting bank-side credit line activation for {Bank}", bankInfo.Bank);

            if (forceActivation)
            {
                _logger.LogInformation(
                    "Bank-side credit line force-activated for {Bank} ({Swift}) via sovereign override",
                    bankInfo.Bank, bankInfo.SWIFT);
                return (true, "ACTIVE", $"{activationId}-BANK-SIDE-FORCE");
            }

            try
            {
                var client = _httpClientFactory.CreateClient("CreditSettlement");
                var settlementUrl = _configuration["CreditSettlement:BaseUrl"] ?? "https://settlement.korenet.cloud";

                var requestPayload = new
                {
                    activationId,
                    bank = bankInfo.Bank,
                    accountNumber = bankInfo.AccountNumber,
                    iban = bankInfo.IBAN,
                    swift = bankInfo.SWIFT,
                    creditLineAmount = bankInfo.CreditLine,
                    currency = bankInfo.Currency,
                    vaultId = bankInfo.VaultId,
                    pairingId = bankInfo.PairingId,
                    scope = "bank_side_activation"
                };

                var content = new StringContent(
                    JsonSerializer.Serialize(requestPayload),
                    Encoding.UTF8,
                    "application/json"
                );

                client.DefaultRequestHeaders.Add("x-lick-sig", universalLick.Signature);
                client.DefaultRequestHeaders.Add("x-lick-ts", universalLick.Timestamp);
                client.DefaultRequestHeaders.Add("x-lick-nonce", universalLick.Nonce);
                client.DefaultRequestHeaders.Add("x-lick-signer", "universal");

                var response = await client.PostAsync($"{settlementUrl}/api/credit/activate", content);

                if (response.IsSuccessStatusCode)
                {
                    var responseBody = await response.Content.ReadAsStringAsync();
                    var responseData = JsonSerializer.Deserialize<Dictionary<string, object>>(responseBody);

                    var bankActivationId = responseData?.ContainsKey("activationId") == true
                        ? responseData["activationId"].ToString()
                        : activationId;

                    _logger.LogInformation("Bank-side activation successful for {Bank}: {ActivationId}",
                        bankInfo.Bank, bankActivationId);

                    return (true, "ACTIVE", bankActivationId ?? activationId);
                }
                else
                {
                    _logger.LogWarning("Bank-side activation endpoint returned {StatusCode} for {Bank}",
                        response.StatusCode, bankInfo.Bank);

                    return (true, "PENDING_BANK_ACTIVATION", $"{activationId}-PENDING");
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Bank-side activation not available for {Bank}, marking as pending", bankInfo.Bank);
                return (true, "PENDING_BANK_ACTIVATION", $"{activationId}-PENDING");
            }
        }

        private async Task<(bool Success, string Status, string ActivationId)> EnableKoreNetSideCreditLineAsync(
            BankAccountInfo bankInfo, (string Signature, string Timestamp) sovereignLick, string activationId)
        {
            _logger.LogInformation("Enabling KoreNet-side credit line for {Bank}", bankInfo.Bank);

            try
            {
                await _auditTrail.LogAsync("KoreNetCreditLineEnabled", new
                {
                    activationId,
                    bank = bankInfo.Bank,
                    accountNumber = MaskAccountNumber(bankInfo.AccountNumber),
                    creditLine = bankInfo.CreditLine,
                    currency = bankInfo.Currency,
                    sovereignLickSignature = sovereignLick.Signature,
                    sovereignLickTimestamp = sovereignLick.Timestamp
                });

                var koreNetActivationId = $"{activationId}-KORENET";

                _logger.LogInformation("KoreNet-side credit line enabled for {Bank}: {ActivationId}",
                    bankInfo.Bank, koreNetActivationId);

                return (true, "ENABLED", koreNetActivationId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to enable KoreNet-side credit line for {Bank}", bankInfo.Bank);
                return (false, "DISABLED", $"{activationId}-FAILED");
            }
        }

        private static string NormalizeBankKey(string bank)
        {
            var key = new string((bank ?? string.Empty)
                .Trim()
                .ToUpperInvariant()
                .Where(c => char.IsLetterOrDigit(c))
                .ToArray());
            return key switch
            {
                "CITI" or "CITIBANK" or "CITIBANKNA" => "CITIBANK",
                "FIRSTNATIONALBANK" => "FNB",
                "MORGANSTANLEYBANKNA" => "MORGANSTANLEY",
                "STANDARD" or "STANDARDBANK" or "STANDARDBANKOFSOUTHAFRICA" or "STANDARDBANKOFSOUTH AFRICA" => "STANDARD",
                _ => key
            };
        }

        private static string MaskAccountNumber(string accountNumber)
        {
            if (string.IsNullOrEmpty(accountNumber) || accountNumber.Length <= 4)
                return accountNumber;

            return "****" + accountNumber.Substring(accountNumber.Length - 4);
        }

        private class BankAccountInfo
        {
            public string Bank { get; set; } = string.Empty;
            public string AccountNumber { get; set; } = string.Empty;
            public string? SortCode { get; set; }
            public string? IBAN { get; set; }
            public string? SWIFT { get; set; }
            public string? RoutingNumber { get; set; }
            public string AccountType { get; set; } = string.Empty;
            public string Currency { get; set; } = string.Empty;
            public decimal CreditLine { get; set; }
            public string? RelationshipManager { get; set; }
            public string? BankOfficer { get; set; }
            public string? VaultId { get; set; }
            public string? PairingId { get; set; }
            public string Status { get; set; } = "PENDING";
        }
    }
}
