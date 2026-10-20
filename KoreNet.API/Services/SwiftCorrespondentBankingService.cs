using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using KoreNet.API.Models.ISO20022;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface ISwiftCorrespondentBankingService
    {
        Task<SwiftCorrespondentTransferResult> ExecuteCorrespondentTransferAsync(
            SwiftCorrespondentTransferRequest request,
            CancellationToken ct = default);
        
        Task<SwiftGpiTrackingResult> TrackPaymentAsync(string uetr, CancellationToken ct = default);
        
        Task<SwiftAllianceStatus> GetAllianceStatusAsync(CancellationToken ct = default);
        
        Task<AllLickAuthResult> AuthenticateWithAllLickVariantsAsync(
            string payload,
            decimal amount,
            string currency,
            CancellationToken ct = default);
    }

    public class SwiftCorrespondentBankingService : ISwiftCorrespondentBankingService
    {
        private readonly HttpClient _httpClient;
        private readonly IConfiguration _configuration;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<SwiftCorrespondentBankingService> _logger;
        private readonly IKoreIdService _koreIdService;
        private readonly ISwiftGpiTrackerService _gpiTrackerService;
        
        private readonly string _swiftAllianceEndpoint;
        private readonly string _swiftGpiEndpoint;
        private readonly string _lickHmacKey;

        private static readonly Dictionary<string, string> CorrespondentBanks = new()
        {
            ["ABNANL2A"] = "DEUTDEFF", // ABN AMRO -> Deutsche Bank Frankfurt
            ["BKCHHKHH"] = "CITIUS33", // Bank of China HK -> Citibank NY
            ["HABOROBU"] = "CHASUS33", // Habib Bank -> JPMorgan Chase
            ["FILOKLKI"] = "BABOROBU", // First Bank Lagos -> Barclays
            ["LOABOROBU"] = "SCBLGB2L", // Standard Chartered
        };

        private static readonly string[] AllLickVariants = new[]
        {
            "any", "uv", "omni-view", "omega-celestial", 
            "omega-ultra-sovereign-universal", "omega-celestial-sovereign-quantum",
            "omega-ultra-prime-infinity+++", "primeval-grandmaster",
            "totality-imax-global-audit-korenation-koreiso", "novision",
            "celestial-sovereign-quantum", "prime-infinity+++"
        };

        public SwiftCorrespondentBankingService(
            HttpClient httpClient,
            IConfiguration configuration,
            IAuditTrail auditTrail,
            ILogger<SwiftCorrespondentBankingService> logger,
            IKoreIdService koreIdService,
            ISwiftGpiTrackerService gpiTrackerService)
        {
            _httpClient = httpClient;
            _configuration = configuration;
            _auditTrail = auditTrail;
            _logger = logger;
            _koreIdService = koreIdService;
            _gpiTrackerService = gpiTrackerService;

            _swiftAllianceEndpoint = _configuration["SwiftAlliance:Endpoint"] 
                ?? "https://swift.korenet.cloud/alliance/v1";
            _swiftGpiEndpoint = _configuration["SwiftAlliance:GpiEndpoint"] 
                ?? "https://swift.korenet.cloud/gpi/v4";
            _lickHmacKey = _configuration["Lick:HmacKey"] 
                ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") 
                ?? "";
        }

        public async Task<SwiftCorrespondentTransferResult> ExecuteCorrespondentTransferAsync(
            SwiftCorrespondentTransferRequest request,
            CancellationToken ct = default)
        {
            var uetr = _koreIdService.GenerateSpecialKoreId("INT-UETR", $"{DateTime.UtcNow:yyyyMMddHHmmssffff}");
            var result = new SwiftCorrespondentTransferResult
            {
                RequestId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                Timestamp = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "Executing SWIFT correspondent transfer: {Amount} {Currency} to {BeneficiaryBic}",
                    request.Amount, request.Currency, request.BeneficiaryBic);

                var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
                result.KoreId = koreId;

                var allLickAuth = await AuthenticateWithAllLickVariantsAsync(
                    JsonSerializer.Serialize(request),
                    request.Amount,
                    request.Currency,
                    ct);

                result.LickAuthentication = allLickAuth;

                if (!allLickAuth.Success || !allLickAuth.AllVariantsAuthenticated)
                {
                    _logger.LogError(
                        "Required LICK variants not all authenticated ({Count} of {Total}); aborting SWIFT submission (fail-closed)",
                        allLickAuth.AuthenticatedVariants.Count, AllLickVariants.Length);
                    result.Success = false;
                    result.Status = "LICK_AUTH_FAILED";
                    result.Error = allLickAuth.Error
                        ?? "Not all required LICK variants authenticated; SWIFT submission aborted (fail-closed).";
                    return result;
                }

                result.Uetr = uetr;

                var correspondentBic = GetCorrespondentBank(request.BeneficiaryBic);
                result.CorrespondentBic = correspondentBic;

                var mt103 = BuildMT103Message(request, koreId, uetr, correspondentBic);
                result.Mt103Message = mt103;

                var pacs008 = BuildPacs008Message(request, koreId, uetr, correspondentBic);
                result.Pacs008Message = pacs008;

                var allianceResult = await SendToSwiftAllianceAsync(mt103, pacs008, uetr, ct);
                result.AllianceSubmissionResult = allianceResult;

                if (allianceResult.Success && !string.IsNullOrWhiteSpace(allianceResult.NetworkAck))
                {
                    result.Success = true;
                    result.Status = "SUBMITTED_TO_SWIFT";
                    result.SwiftNetworkAck = allianceResult.NetworkAck;
                    result.TransactionReference = $"PAY-{DateTime.UtcNow:yyyyMMdd}-{koreId.Substring(0, 12)}";

                    await _auditTrail.LogAsync("SwiftCorrespondentTransferSubmitted", new
                    {
                        koreId,
                        uetr,
                        amount = request.Amount,
                        currency = request.Currency,
                        beneficiaryBic = request.BeneficiaryBic,
                        correspondentBic,
                        lickVariantsUsed = allLickAuth.AuthenticatedVariants,
                        timestamp = DateTime.UtcNow
                    });
                }
                else
                {
                    result.Success = false;
                    result.Status = "SUBMISSION_FAILED";
                    result.Error = allianceResult.Error;
                }

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing SWIFT correspondent transfer");
                throw;
            }
        }

        public async Task<AllLickAuthResult> AuthenticateWithAllLickVariantsAsync(
            string payload,
            decimal amount,
            string currency,
            CancellationToken ct = default)
        {
            var result = new AllLickAuthResult
            {
                Timestamp = DateTime.UtcNow,
                AuthenticatedVariants = new List<LickVariantAuth>()
            };

            try
            {
                var lickLevel = DetermineLickLevel(amount, currency);
                result.DeterminedLevel = lickLevel;
                result.LevelDisplayName = GetLickLevelDisplayName(lickLevel);

                foreach (var variant in AllLickVariants)
                {
                    var variantAuth = await GenerateLickVariantSignatureAsync(payload, variant, lickLevel, ct);
                    result.AuthenticatedVariants.Add(variantAuth);
                }

                var uvAuth = await GenerateUniversalVisibilityAuthAsync(payload, amount, currency, ct);
                result.UniversalVisibilityAuth = uvAuth;

                var omniViewAuth = await GenerateOmniViewAuthAsync(payload, ct);
                result.OmniViewAuth = omniViewAuth;

                var primevalAuth = await GeneratePrimevalGrandmasterAuthAsync(payload, ct);
                result.PrimevalGrandmasterAuth = primevalAuth;

                var celestialAuth = await GenerateCelestialSovereignQuantumAuthAsync(payload, ct);
                result.CelestialSovereignQuantumAuth = celestialAuth;

                var totalityAuth = await GenerateTotalityImaxGlobalAuditAuthAsync(payload, ct);
                result.TotalityImaxGlobalAuditAuth = totalityAuth;

                result.AllVariantsAuthenticated = result.AuthenticatedVariants.TrueForAll(v => v.Success);
                result.Success = true;

                await _auditTrail.LogAsync("AllLickVariantsAuthenticated", new
                {
                    variantCount = result.AuthenticatedVariants.Count,
                    level = lickLevel,
                    levelName = result.LevelDisplayName,
                    allAuthenticated = result.AllVariantsAuthenticated,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error authenticating with all LICK variants");
                result.Success = false;
                result.Error = ex.Message;
            }

            return result;
        }

        private async Task<LickVariantAuth> GenerateLickVariantSignatureAsync(
            string payload,
            string variant,
            LickLevel level,
            CancellationToken ct)
        {
            var auth = new LickVariantAuth
            {
                Variant = variant,
                Level = level,
                Timestamp = DateTime.UtcNow
            };

            try
            {
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
                var message = $"{(int)level}|{variant}|{timestamp}|{payload}";
                
                var key = DeriveKeyForVariant(variant, level);
                using var hmac = new HMACSHA256(key);
                var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(message));
                var signature = Convert.ToBase64String(hash);

                auth.Signature = $"LICK-{GetLevelPrefix(level)}-{variant.ToUpperInvariant()}-{signature}";
                auth.TimestampHeader = timestamp;
                auth.Success = true;
                auth.ExpiresAt = DateTime.UtcNow.Add(GetExpirationForLevel(level));
            }
            catch (Exception ex)
            {
                auth.Success = false;
                auth.Error = ex.Message;
            }

            return auth;
        }

        private async Task<UniversalVisibilityAuth> GenerateUniversalVisibilityAuthAsync(
            string payload,
            decimal amount,
            string currency,
            CancellationToken ct)
        {
            var auth = new UniversalVisibilityAuth
            {
                Timestamp = DateTime.UtcNow
            };

            try
            {
                var uvPayload = new
                {
                    payload,
                    amount,
                    currency,
                    visibility = "FULL",
                    domains = new[] { "escrow", "settlement", "payment-gateway", "visibility", "ledger", "chain", "sentinel", "omniview" }
                };

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
                var message = JsonSerializer.Serialize(uvPayload) + timestamp;
                
                var key = DeriveKeyForVariant("uv", LickLevel.Universal);
                using var hmac = new HMACSHA256(key);
                var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(message));

                auth.Signature = $"UV-LICK-{Convert.ToBase64String(hash)}";
                auth.TimestampHeader = timestamp;
                auth.Domains = uvPayload.domains;
                auth.Success = true;
            }
            catch (Exception ex)
            {
                auth.Success = false;
                auth.Error = ex.Message;
            }

            return auth;
        }

        private async Task<OmniViewAuth> GenerateOmniViewAuthAsync(string payload, CancellationToken ct)
        {
            var auth = new OmniViewAuth
            {
                Timestamp = DateTime.UtcNow
            };

            try
            {
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
                var message = $"OMNIVIEW|{timestamp}|{payload}";
                
                var key = DeriveKeyForVariant("omni-view", LickLevel.OmniView);
                using var hmac = new HMACSHA256(key);
                var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(message));

                auth.Signature = $"OMNIVIEW-LICK-{Convert.ToBase64String(hash)}";
                auth.TimestampHeader = timestamp;
                auth.VisibilityLevel = "FULL_OMNIVERSAL";
                auth.Success = true;
            }
            catch (Exception ex)
            {
                auth.Success = false;
                auth.Error = ex.Message;
            }

            return auth;
        }

        private async Task<PrimevalGrandmasterAuth> GeneratePrimevalGrandmasterAuthAsync(string payload, CancellationToken ct)
        {
            var auth = new PrimevalGrandmasterAuth
            {
                Timestamp = DateTime.UtcNow
            };

            try
            {
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
                var message = $"PRIMEVAL-GRANDMASTER|{timestamp}|{payload}";
                
                var key = DeriveKeyForVariant("primeval-grandmaster", LickLevel.OmegaPrimeInfinityPlusPlus);
                using var hmac = new HMACSHA256(key);
                var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(message));

                auth.Signature = $"PRIMEVAL-GM-{Convert.ToBase64String(hash)}";
                auth.TimestampHeader = timestamp;
                auth.AuthorityLevel = "GRANDMASTER";
                auth.Success = true;
            }
            catch (Exception ex)
            {
                auth.Success = false;
                auth.Error = ex.Message;
            }

            return auth;
        }

        private async Task<CelestialSovereignQuantumAuth> GenerateCelestialSovereignQuantumAuthAsync(string payload, CancellationToken ct)
        {
            var auth = new CelestialSovereignQuantumAuth
            {
                Timestamp = DateTime.UtcNow
            };

            try
            {
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
                var message = $"CELESTIAL-SOVEREIGN-QUANTUM|{timestamp}|{payload}";
                
                var key = DeriveKeyForVariant("celestial-sovereign-quantum", LickLevel.OmegaUltra);
                using var hmac = new HMACSHA256(key);
                var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(message));

                auth.Signature = $"CSQ-{Convert.ToBase64String(hash)}";
                auth.TimestampHeader = timestamp;
                auth.QuantumLevel = "SOVEREIGN";
                auth.Success = true;
            }
            catch (Exception ex)
            {
                auth.Success = false;
                auth.Error = ex.Message;
            }

            return auth;
        }

        private async Task<TotalityImaxGlobalAuditAuth> GenerateTotalityImaxGlobalAuditAuthAsync(string payload, CancellationToken ct)
        {
            var auth = new TotalityImaxGlobalAuditAuth
            {
                Timestamp = DateTime.UtcNow
            };

            try
            {
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
                var message = $"TOTALITY-IMAX-GLOBAL-AUDIT-KORENATION-KOREISO|{timestamp}|{payload}";
                
                var key = DeriveKeyForVariant("totality-imax-global-audit", LickLevel.OmegaPrimeInfinityPlusPlus);
                using var hmac = new HMACSHA256(key);
                var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(message));

                auth.Signature = $"TOTALITY-IMAX-{Convert.ToBase64String(hash)}";
                auth.TimestampHeader = timestamp;
                auth.AuditScope = "GLOBAL_KORENATION_KOREISO";
                auth.Success = true;
            }
            catch (Exception ex)
            {
                auth.Success = false;
                auth.Error = ex.Message;
            }

            return auth;
        }

        private byte[] DeriveKeyForVariant(string variant, LickLevel level)
        {
            if (string.IsNullOrEmpty(_lickHmacKey))
                throw new InvalidOperationException($"LICK HMAC key not configured for variant '{variant}'. Set KORE_LICK_HMAC_KEY environment variable.");
            var baseKey = Convert.FromBase64String(_lickHmacKey);

            var levelBytes = BitConverter.GetBytes((int)level);
            var variantBytes = Encoding.UTF8.GetBytes(variant);
            
            var combined = new byte[baseKey.Length + levelBytes.Length + variantBytes.Length];
            Buffer.BlockCopy(baseKey, 0, combined, 0, baseKey.Length);
            Buffer.BlockCopy(levelBytes, 0, combined, baseKey.Length, levelBytes.Length);
            Buffer.BlockCopy(variantBytes, 0, combined, baseKey.Length + levelBytes.Length, variantBytes.Length);

            return SHA256.HashData(combined);
        }

        private LickLevel DetermineLickLevel(decimal amount, string currency)
        {
            var usdAmount = ConvertToUsd(amount, currency);

            if (usdAmount >= 1_000_000_000m) return LickLevel.OmegaPrimeInfinityPlusPlus;
            if (usdAmount >= 500_000_000m) return LickLevel.OmegaUltra;
            if (usdAmount >= 250_000_000m) return LickLevel.OmegaOmega;
            if (usdAmount >= 100_000_000m) return LickLevel.OmegaInfinity;
            if (usdAmount >= 50_000_000m) return LickLevel.Omega;
            if (usdAmount >= 10_000_000m) return LickLevel.Infinity;
            if (usdAmount >= 5_000_000m) return LickLevel.Symbolic;
            if (usdAmount >= 1_000_000m) return LickLevel.Passport;
            if (usdAmount >= 500_000m) return LickLevel.Omniversal;
            if (usdAmount >= 100_000m) return LickLevel.Universal;
            if (usdAmount >= 10_000m) return LickLevel.Sovereign;
            return LickLevel.Standard;
        }

        private static decimal ConvertToUsd(decimal amount, string currency)
        {
            return currency?.ToUpperInvariant() switch
            {
                "USD" => amount,
                "EUR" => amount * 1.10m,
                "GBP" => amount * 1.27m,
                "ZAR" => amount * 0.055m,
                "AED" => amount * 0.27m,
                "CHF" => amount * 1.13m,
                _ => amount
            };
        }

        private static string GetLevelPrefix(LickLevel level)
        {
            return level switch
            {
                LickLevel.Standard => "STD",
                LickLevel.Sovereign => "SOV",
                LickLevel.Universal => "UNI",
                LickLevel.Omniversal => "OMV",
                LickLevel.Passport => "PSP",
                LickLevel.Symbolic => "SYM",
                LickLevel.Infinity => "INF",
                LickLevel.Omega => "OMG",
                LickLevel.OmegaInfinity => "OIF",
                LickLevel.OmegaOmega => "OOO",
                LickLevel.OmegaUltra => "OUL",
                LickLevel.OmegaPrimeInfinityPlusPlus => "OPI",
                LickLevel.OmniView => "OVW",
                _ => "UNK"
            };
        }

        private static string GetLickLevelDisplayName(LickLevel level)
        {
            return level switch
            {
                LickLevel.Standard => "Standard LICK",
                LickLevel.Sovereign => "Sovereign LICK",
                LickLevel.Universal => "Universal LICK",
                LickLevel.Omniversal => "Omniversal LICK",
                LickLevel.Passport => "Passport LICK",
                LickLevel.Symbolic => "Symbolic LICK",
                LickLevel.Infinity => "Infinity LICK",
                LickLevel.Omega => "Omega LICK",
                LickLevel.OmegaInfinity => "Omega Infinity LICK",
                LickLevel.OmegaOmega => "Omega Omega LICK",
                LickLevel.OmegaUltra => "Omega Ultra LICK",
                LickLevel.OmegaPrimeInfinityPlusPlus => "Omega Prime Infinity++ LICK",
                LickLevel.OmniView => "OmniView LICK",
                _ => $"Unknown LICK Level ({level})"
            };
        }

        private static TimeSpan GetExpirationForLevel(LickLevel level)
        {
            return level switch
            {
                LickLevel.Standard => TimeSpan.FromHours(24),
                LickLevel.Sovereign => TimeSpan.FromHours(12),
                LickLevel.Universal => TimeSpan.FromHours(8),
                LickLevel.Omniversal => TimeSpan.FromHours(6),
                LickLevel.Passport => TimeSpan.FromHours(4),
                LickLevel.Symbolic => TimeSpan.FromHours(3),
                LickLevel.Infinity => TimeSpan.FromHours(2),
                LickLevel.Omega => TimeSpan.FromHours(1),
                LickLevel.OmegaInfinity => TimeSpan.FromMinutes(45),
                LickLevel.OmegaOmega => TimeSpan.FromMinutes(30),
                LickLevel.OmegaUltra => TimeSpan.FromMinutes(15),
                LickLevel.OmegaPrimeInfinityPlusPlus => TimeSpan.FromMinutes(10),
                LickLevel.OmniView => TimeSpan.FromHours(24),
                _ => TimeSpan.FromHours(1)
            };
        }

        private string GetCorrespondentBank(string beneficiaryBic)
        {
            if (CorrespondentBanks.TryGetValue(beneficiaryBic, out var correspondent))
                return correspondent;
            
            return "DEUTDEFF";
        }

        private string BuildMT103Message(
            SwiftCorrespondentTransferRequest request,
            string koreId,
            string uetr,
            string correspondentBic)
        {
            var valueDate = DateTime.UtcNow.ToString("yyMMdd");
            var amount = request.Amount.ToString("F2").Replace(".", ",");
            var trn = $"PAY-{DateTime.UtcNow:yyyyMMdd}-{koreId.Substring(0, 12)}";
            var beneficiaryField59 = string.IsNullOrWhiteSpace(request.BeneficiaryAccount)
                ? $":59:{request.BeneficiaryName}"
                : $":59:/{request.BeneficiaryAccount}\n{request.BeneficiaryName}";

            return $@"{{1:F01{request.OrderingBic}XXXX0000000000}}
{{2:O1030000{valueDate}{correspondentBic}XXXX00000000000000000000N}}
{{3:{{108:{uetr}}}}}
{{4:
:20:{trn}
:23B:CRED
:32A:{valueDate}{request.Currency}{amount}
:50K:/{request.OrderingAccount}
{request.OrderingName}
KoreNet Primary Settlement Node
:52A:{request.OrderingBic}
:53A:{correspondentBic}
:57A:{request.BeneficiaryBic}
{beneficiaryField59}
:70:{request.RemittanceInfo}
KoreID: {koreId}
:71A:OUR
:72:/ACK/REQUEST ACKNOWLEDGMENT
-}}
{{5:{{MAC:00000000}}{{CHK:000000000000}}}}";
        }

        private string BuildPacs008Message(
            SwiftCorrespondentTransferRequest request,
            string koreId,
            string uetr,
            string correspondentBic)
        {
            var msgId = $"PAY-{DateTime.UtcNow:yyyyMMdd}-{koreId.Substring(0, 12)}";
            var creationDateTime = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ");
                        var creditorAccountBlock = string.IsNullOrWhiteSpace(request.BeneficiaryAccount)
                                ? string.Empty
                                : $@"
            <CdtrAcct>
                <Id>
                    <IBAN>{request.BeneficiaryAccount}</IBAN>
                </Id>
            </CdtrAcct>";

            return $@"<?xml version=""1.0"" encoding=""UTF-8""?>
<Document xmlns=""urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08"">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{msgId}</MsgId>
      <CreDtTm>{creationDateTime}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf>
        <SttlmMtd>INDA</SttlmMtd>
      </SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{msgId}</InstrId>
        <EndToEndId>{msgId}</EndToEndId>
        <TxId>{msgId}</TxId>
        <UETR>{uetr}</UETR>
      </PmtId>
      <IntrBkSttlmAmt Ccy=""{request.Currency}"">{request.Amount:F2}</IntrBkSttlmAmt>
      <IntrBkSttlmDt>{DateTime.UtcNow:yyyy-MM-dd}</IntrBkSttlmDt>
      <SttlmTmIndctn>
        <DbtDtTm>{creationDateTime}</DbtDtTm>
      </SttlmTmIndctn>
      <InstgAgt>
        <FinInstnId>
          <BICFI>{request.OrderingBic}</BICFI>
        </FinInstnId>
      </InstgAgt>
      <InstdAgt>
        <FinInstnId>
          <BICFI>{correspondentBic}</BICFI>
        </FinInstnId>
      </InstdAgt>
      <IntrmyAgt1>
        <FinInstnId>
          <BICFI>{correspondentBic}</BICFI>
        </FinInstnId>
      </IntrmyAgt1>
      <Dbtr>
        <Nm>{request.OrderingName}</Nm>
      </Dbtr>
      <DbtrAcct>
        <Id>
          <Othr>
            <Id>{request.OrderingAccount}</Id>
          </Othr>
        </Id>
      </DbtrAcct>
      <DbtrAgt>
        <FinInstnId>
          <BICFI>{request.OrderingBic}</BICFI>
        </FinInstnId>
      </DbtrAgt>
      <CdtrAgt>
        <FinInstnId>
          <BICFI>{request.BeneficiaryBic}</BICFI>
        </FinInstnId>
      </CdtrAgt>
      <Cdtr>
        <Nm>{request.BeneficiaryName}</Nm>
      </Cdtr>
{creditorAccountBlock}
      <RmtInf>
        <Ustrd>{request.RemittanceInfo} | KoreID: {koreId}</Ustrd>
      </RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>";
        }

        private async Task<SwiftAllianceSubmissionResult> SendToSwiftAllianceAsync(
            string mt103,
            string pacs008,
            string uetr,
            CancellationToken ct)
        {
            var result = new SwiftAllianceSubmissionResult
            {
                Timestamp = DateTime.UtcNow
            };

            try
            {
                var payload = new
                {
                    uetr,
                    mt103Message = mt103,
                    pacs008Message = pacs008,
                    priority = "HIGH",
                    settlementType = "T0"
                };

                var json = JsonSerializer.Serialize(payload);
                var content = new StringContent(json, Encoding.UTF8, "application/json");

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
                var key = DeriveKeyForVariant("swift-alliance", LickLevel.OmegaOmega);
                using var hmac = new HMACSHA256(key);
                var sig = Convert.ToBase64String(hmac.ComputeHash(Encoding.UTF8.GetBytes(json + timestamp)));

                _httpClient.DefaultRequestHeaders.Clear();
                _httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp);
                _httpClient.DefaultRequestHeaders.Add("x-lick-sig", sig);
                _httpClient.DefaultRequestHeaders.Add("x-swift-uetr", uetr);
                _httpClient.DefaultRequestHeaders.Add("x-korenet-priority", "HIGH");

                var response = await _httpClient.PostAsync($"{_swiftAllianceEndpoint}/messages/submit", content, ct);
                var responseContent = await response.Content.ReadAsStringAsync(ct);

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError("SWIFT Alliance submission returned {StatusCode}: {Content}",
                        response.StatusCode, responseContent);

                    result.Success = false;
                    result.Status = "SUBMISSION_FAILED";
                    result.Error = $"SWIFT Alliance submission returned HTTP {(int)response.StatusCode}: {responseContent}";
                    return result;
                }

                // FAIL-CLOSED: only treat as accepted when the alliance returned a real, parseable
                // network ack / submission id. Never synthesize an ack from the UETR.
                string? networkAck = null;
                string? submissionId = null;
                try
                {
                    using var doc = JsonDocument.Parse(responseContent);
                    var root = doc.RootElement;
                    if (root.ValueKind == JsonValueKind.Object)
                    {
                        foreach (var ackProp in new[] { "networkAck", "network_ack", "ack", "messageId", "message_id" })
                        {
                            if (root.TryGetProperty(ackProp, out var ackEl) && ackEl.ValueKind == JsonValueKind.String)
                            {
                                networkAck = ackEl.GetString();
                                break;
                            }
                        }
                        foreach (var idProp in new[] { "submissionId", "submission_id", "id" })
                        {
                            if (root.TryGetProperty(idProp, out var idEl) && idEl.ValueKind == JsonValueKind.String)
                            {
                                submissionId = idEl.GetString();
                                break;
                            }
                        }
                    }
                }
                catch (JsonException jex)
                {
                    _logger.LogError(jex, "SWIFT Alliance returned 2xx with unparseable body: {Content}", responseContent);
                    result.Success = false;
                    result.Status = "SUBMISSION_FAILED";
                    result.Error = "SWIFT Alliance returned 2xx but response body was not valid JSON; cannot confirm acceptance.";
                    return result;
                }

                if (string.IsNullOrWhiteSpace(networkAck))
                {
                    _logger.LogError("SWIFT Alliance returned 2xx but no network ack present in body: {Content}", responseContent);
                    result.Success = false;
                    result.Status = "SUBMISSION_FAILED";
                    result.Error = "SWIFT Alliance returned 2xx but no network acknowledgment was present; cannot confirm acceptance.";
                    return result;
                }

                result.Success = true;
                result.NetworkAck = networkAck;
                result.SubmissionId = string.IsNullOrWhiteSpace(submissionId) ? networkAck : submissionId;
                result.Status = "ACCEPTED";
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error submitting to SWIFT Alliance");
                result.Success = false;
                result.Status = "SUBMISSION_ERROR";
                result.Error = $"SWIFT Alliance connectivity error: {ex.Message}";
            }

            return result;
        }

        public async Task<SwiftGpiTrackingResult> TrackPaymentAsync(string uetr, CancellationToken ct = default)
        {
            var result = new SwiftGpiTrackingResult
            {
                Uetr = uetr,
                Timestamp = DateTime.UtcNow,
                IsSimulated = false,
            };

            try
            {
                GpiTrackingInfo? tracking;
                try
                {
                    tracking = await _gpiTrackerService.TrackPaymentAsync(uetr);
                }
                catch (InvalidOperationException ex)
                {
                    _logger.LogWarning(ex, "SWIFT GPI not configured for UETR {Uetr}", uetr);
                    result.Success = false;
                    result.Status = "NOT_CONFIGURED";
                    result.StatusDescription = ex.Message;
                    return result;
                }

                if (tracking == null)
                {
                    result.Success = false;
                    result.Status = "GPI_QUERY_FAILED";
                    result.StatusDescription =
                        "SWIFT GPI tracker returned no data for UETR (HTTP error or empty body)";
                    return result;
                }

                result.Success = true;
                result.Status = tracking.Status;
                result.StatusDescription = tracking.Status.GetStatusDescription();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error tracking SWIFT GPI payment for UETR {Uetr}", uetr);
                result.Success = false;
                result.Status = "GPI_QUERY_ERROR";
                result.StatusDescription = ex.Message;
            }

            return result;
        }

        public async Task<SwiftAllianceStatus> GetAllianceStatusAsync(CancellationToken ct = default)
        {
            // FAIL-CLOSED: actually probe the SWIFT Alliance gateway. Report disconnected on any failure
            // rather than always claiming connectivity.
            var status = new SwiftAllianceStatus
            {
                IsConnected = false,
                GpiEnabled = false,
                LastHeartbeat = DateTime.UtcNow,
                SupportedMessageTypes = new[] { "MT103", "MT199", "MT202", "MT910", "pacs.008", "pacs.002", "camt.053" }
            };

            try
            {
                using var request = new HttpRequestMessage(HttpMethod.Get, $"{_swiftAllianceEndpoint}/status");
                var response = await _httpClient.SendAsync(request, ct);
                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError("SWIFT Alliance status probe returned HTTP {StatusCode}", response.StatusCode);
                    return status;
                }

                var body = await response.Content.ReadAsStringAsync(ct);
                status.IsConnected = true;
                try
                {
                    using var doc = JsonDocument.Parse(body);
                    var root = doc.RootElement;
                    if (root.ValueKind == JsonValueKind.Object)
                    {
                        if (root.TryGetProperty("version", out var verEl) && verEl.ValueKind == JsonValueKind.String)
                            status.AllianceVersion = verEl.GetString() ?? string.Empty;
                        if (root.TryGetProperty("gpiEnabled", out var gpiEl) &&
                            (gpiEl.ValueKind == JsonValueKind.True || gpiEl.ValueKind == JsonValueKind.False))
                            status.GpiEnabled = gpiEl.GetBoolean();
                    }
                }
                catch (JsonException jex)
                {
                    _logger.LogWarning(jex, "SWIFT Alliance status probe returned non-JSON body");
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SWIFT Alliance status probe failed");
                status.IsConnected = false;
                status.GpiEnabled = false;
            }

            return status;
        }
    }

    public enum LickLevel
    {
        Standard = 0,
        Sovereign = 1,
        Universal = 2,
        Omniversal = 3,
        Passport = 4,
        Symbolic = 5,
        Infinity = 6,
        Omega = 7,
        OmegaInfinity = 8,
        OmegaOmega = 9,
        OmegaUltra = 10,
        OmegaPrimeInfinityPlusPlus = 11,
        OmniView = 12
    }

    public class SwiftCorrespondentTransferRequest
    {
        public string OrderingBic { get; set; } = string.Empty;
        public string OrderingAccount { get; set; } = string.Empty;
        public string OrderingName { get; set; } = string.Empty;
        public string BeneficiaryBic { get; set; } = string.Empty;
        public string? BeneficiaryAccount { get; set; }
        public string BeneficiaryName { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "EUR";
        public string RemittanceInfo { get; set; } = string.Empty;
        public string SettlementType { get; set; } = "T0";
    }

    public class SwiftCorrespondentTransferResult
    {
        public bool Success { get; set; }
        public string RequestId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string CorrespondentBic { get; set; } = string.Empty;
        public string TransactionReference { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string SwiftNetworkAck { get; set; } = string.Empty;
        public string Mt103Message { get; set; } = string.Empty;
        public string Pacs008Message { get; set; } = string.Empty;
        public string? Error { get; set; }
        public DateTime Timestamp { get; set; }
        public AllLickAuthResult? LickAuthentication { get; set; }
        public SwiftAllianceSubmissionResult? AllianceSubmissionResult { get; set; }
    }

    public class AllLickAuthResult
    {
        public bool Success { get; set; }
        public bool AllVariantsAuthenticated { get; set; }
        public LickLevel DeterminedLevel { get; set; }
        public string LevelDisplayName { get; set; } = string.Empty;
        public List<LickVariantAuth> AuthenticatedVariants { get; set; } = new();
        public UniversalVisibilityAuth? UniversalVisibilityAuth { get; set; }
        public OmniViewAuth? OmniViewAuth { get; set; }
        public PrimevalGrandmasterAuth? PrimevalGrandmasterAuth { get; set; }
        public CelestialSovereignQuantumAuth? CelestialSovereignQuantumAuth { get; set; }
        public TotalityImaxGlobalAuditAuth? TotalityImaxGlobalAuditAuth { get; set; }
        public string? Error { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class LickVariantAuth
    {
        public string Variant { get; set; } = string.Empty;
        public LickLevel Level { get; set; }
        public string Signature { get; set; } = string.Empty;
        public string TimestampHeader { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string? Error { get; set; }
        public DateTime Timestamp { get; set; }
        public DateTime ExpiresAt { get; set; }
    }

    public class UniversalVisibilityAuth
    {
        public bool Success { get; set; }
        public string Signature { get; set; } = string.Empty;
        public string TimestampHeader { get; set; } = string.Empty;
        public string[] Domains { get; set; } = Array.Empty<string>();
        public string? Error { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class OmniViewAuth
    {
        public bool Success { get; set; }
        public string Signature { get; set; } = string.Empty;
        public string TimestampHeader { get; set; } = string.Empty;
        public string VisibilityLevel { get; set; } = string.Empty;
        public string? Error { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class PrimevalGrandmasterAuth
    {
        public bool Success { get; set; }
        public string Signature { get; set; } = string.Empty;
        public string TimestampHeader { get; set; } = string.Empty;
        public string AuthorityLevel { get; set; } = string.Empty;
        public string? Error { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class CelestialSovereignQuantumAuth
    {
        public bool Success { get; set; }
        public string Signature { get; set; } = string.Empty;
        public string TimestampHeader { get; set; } = string.Empty;
        public string QuantumLevel { get; set; } = string.Empty;
        public string? Error { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class TotalityImaxGlobalAuditAuth
    {
        public bool Success { get; set; }
        public string Signature { get; set; } = string.Empty;
        public string TimestampHeader { get; set; } = string.Empty;
        public string AuditScope { get; set; } = string.Empty;
        public string? Error { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class SwiftAllianceSubmissionResult
    {
        public bool Success { get; set; }
        public string SubmissionId { get; set; } = string.Empty;
        public string NetworkAck { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string? Note { get; set; }
        public string? Error { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class SwiftGpiTrackingResult
    {
        public bool Success { get; set; }
        public string Uetr { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string StatusDescription { get; set; } = string.Empty;
        public bool IsSimulated { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class SwiftAllianceStatus
    {
        public bool IsConnected { get; set; }
        public string AllianceVersion { get; set; } = string.Empty;
        public bool GpiEnabled { get; set; }
        public DateTime LastHeartbeat { get; set; }
        public string[] SupportedMessageTypes { get; set; } = Array.Empty<string>();
    }
}
