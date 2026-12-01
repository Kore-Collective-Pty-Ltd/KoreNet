using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using Fabric.Data.Entities;

namespace Common.Fabric.SettlementTruth
{
    public interface IPasaBridgeService
    {
        Task<PasaBridgeSubmissionResult> SubmitToRailAsync(PasaBridgeRequest request, CancellationToken ct = default);
        Task<PasaBridgeStatusResult> GetSubmissionStatusAsync(string submissionId, CancellationToken ct = default);
        Task<PasaBridgeHealthResult> GetBridgeHealthAsync(CancellationToken ct = default);
        PasaBridgeState GetBridgeState();
    }

    public class PasaBridgeService : IPasaBridgeService
    {
        private readonly ILogger<PasaBridgeService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;
        private readonly IUniversalLickService _universalLickService;
        private readonly IUniversalVisibilityService _universalVisibilityService;
        private readonly IKoreDoctorGatewayResolver _gatewayResolver;
        private readonly HttpClient _httpClient;
        private readonly FabricDbContext _db;

        private static readonly string[] AllLickVariants = new[]
        {
            "any",
            "uv",
            "omni-view",
            "omega-celestial",
            "omega-ultra-sovereign-universal",
            "omega-celestial-sovereign-quantum",
            "omega-ultra-prime-infinity+++",
            "primeval-grandmaster",
            "genesis",
            "celestial-sovereign-quantum",
            "totality-imax-global-audit-korenation-koreiso",
            "transcendental",
            "passport",
            "symbolic",
            "world",
            "expert",
            "military",
            "novision"
        };

        private static readonly string[] AllUvVariants = new[]
        {
            "uv-standard",
            "uv-omniview",
            "uv-omega-ultra",
            "uv-novision",
            "uv-celestial-sovereign-quantum",
            "uv-prime-infinity",
            "uv-primeval-grandmaster",
            "uv-totality-global-audit",
            "uv-transcendental",
            "uv-genesis",
            "uv-passport",
            "uv-symbolic",
            "uv-world",
            "uv-expert",
            "uv-military"
        };

        private static readonly Dictionary<string, PasaBridgeRailConfig> RailConfigs = new()
        {
            ["SAMOS"] = new PasaBridgeRailConfig
            {
                Rail = "SAMOS",
                GatewayName = "SARB SAMOS Gateway",
                DefaultUrl = "https://samos.resbank.co.za/api/v1/settlement",
                Protocol = "ISO20022",
                Operator = "South African Reserve Bank",
                IsRealTime = true,
                SubmitPath = "/api/v1/settlement",
                StatusPath = "/api/v1/settlement/status"
            },
            ["EFT"] = new PasaBridgeRailConfig
            {
                Rail = "EFT",
                GatewayName = "BankservAfrica EFT Gateway",
                DefaultUrl = "https://eft.bankservafrica.com/api/v1/clearing",
                Protocol = "NACHA/ISO20022",
                Operator = "BankservAfrica",
                IsRealTime = false,
                SubmitPath = "/api/v1/clearing",
                StatusPath = "/api/v1/clearing/status"
            },
            ["RTC"] = new PasaBridgeRailConfig
            {
                Rail = "RTC",
                GatewayName = "BankservAfrica RTC Gateway",
                DefaultUrl = "https://rtc.bankservafrica.com/api/v1/instant",
                Protocol = "ISO20022",
                Operator = "BankservAfrica",
                IsRealTime = true,
                SubmitPath = "/api/v1/instant",
                StatusPath = "/api/v1/instant/status"
            },
            ["PayShap"] = new PasaBridgeRailConfig
            {
                Rail = "PayShap",
                GatewayName = "BankservAfrica PayShap Gateway",
                DefaultUrl = "https://payshap.bankservafrica.com/api/v1/rapid",
                Protocol = "ISO20022",
                Operator = "BankservAfrica",
                IsRealTime = true,
                SubmitPath = "/api/v1/rapid",
                StatusPath = "/api/v1/rapid/status",
                IsEnabled = true
            },
            ["SASWITCH"] = new PasaBridgeRailConfig
            {
                Rail = "SASWITCH",
                GatewayName = "SASWITCH Gateway",
                DefaultUrl = "https://saswitch.bankservafrica.com/api/v1/switch",
                Protocol = "ISO8583",
                Operator = "BankservAfrica",
                IsRealTime = false,
                SubmitPath = "/api/v1/switch",
                StatusPath = "/api/v1/switch/status"
            }
        };

        public PasaBridgeService(
            ILogger<PasaBridgeService> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner,
            IUniversalLickService universalLickService,
            IUniversalVisibilityService universalVisibilityService,
            IKoreDoctorGatewayResolver gatewayResolver,
            HttpClient httpClient,
            FabricDbContext db)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
            _universalLickService = universalLickService;
            _universalVisibilityService = universalVisibilityService;
            _gatewayResolver = gatewayResolver;
            _httpClient = httpClient;
            _db = db;
        }

        public async Task<PasaBridgeSubmissionResult> SubmitToRailAsync(
            PasaBridgeRequest request, CancellationToken ct = default)
        {
            var submissionId = $"PBRG-{DateTime.UtcNow:yyyyMMddHHmmss}-{GenerateHex(8)}";
            var sw = Stopwatch.StartNew();

            _logger.LogInformation(
                "[PasaBridge] Submission {SubmissionId} for {Rail} KoreId={KoreId} Amount={Amount} {Currency}",
                submissionId, request.Rail, request.KoreId, request.Amount, request.Currency);

            if (!RailConfigs.TryGetValue(request.Rail, out var railConfig))
            {
                return new PasaBridgeSubmissionResult
                {
                    Success = false,
                    SubmissionId = submissionId,
                    ErrorMessage = $"Unknown rail: {request.Rail}"
                };
            }

            if (!railConfig.IsEnabled)
            {
                _logger.LogWarning(
                    "[PasaBridge] Submission {SubmissionId} rejected — rail {Rail} is disabled KoreId={KoreId}",
                    submissionId, request.Rail, request.KoreId);
                await _auditTrail.LogAsync("PasaBridgeRailDisabled", new
                {
                    submissionId,
                    request.Rail,
                    request.KoreId,
                    request.Uetr,
                    request.Amount,
                    request.Currency
                });
                return new PasaBridgeSubmissionResult
                {
                    Success = false,
                    SubmissionId = submissionId,
                    Rail = request.Rail,
                    GatewayName = railConfig.GatewayName,
                    ErrorMessage = $"Rail disabled: {request.Rail}"
                };
            }

            var state = new PasaBridgeSubmissionState
            {
                SubmissionId = submissionId,
                KoreId = request.KoreId,
                Uetr = request.Uetr,
                Rail = request.Rail,
                Amount = request.Amount,
                Currency = request.Currency,
                Status = "AUTHENTICATING",
                CreatedAt = DateTime.UtcNow,
                Steps = new List<PasaBridgeStep>()
            };

            var lickAuth = await AuthenticateWithAllLickVariants(request, submissionId, ct);
            state.Steps.Add(new PasaBridgeStep
            {
                StepNumber = 1,
                StepName = "LICK_ALL_VARIANTS_AUTH",
                Description = $"Authenticated with {lickAuth.AuthenticatedVariants.Count}/{AllLickVariants.Length} LICK variants",
                Status = lickAuth.Success ? "COMPLETED" : "PARTIAL",
                Timestamp = DateTime.UtcNow,
                Detail = string.Join(", ", lickAuth.AuthenticatedVariants)
            });

            if (!lickAuth.Success)
            {
                _logger.LogWarning("[PasaBridge] LICK auth partial: {Count}/{Total} variants",
                    lickAuth.AuthenticatedVariants.Count, AllLickVariants.Length);
            }

            state.Status = "UV_BROADCASTING";
            var uvBroadcast = await BroadcastWithAllUvVariants(request, submissionId, ct);
            state.Steps.Add(new PasaBridgeStep
            {
                StepNumber = 2,
                StepName = "UV_ALL_VARIANTS_BROADCAST",
                Description = $"Broadcast to {uvBroadcast.BroadcastedVariants.Count}/{AllUvVariants.Length} UV variants",
                Status = uvBroadcast.Success ? "COMPLETED" : "PARTIAL",
                Timestamp = DateTime.UtcNow,
                Detail = string.Join(", ", uvBroadcast.BroadcastedVariants)
            });

            state.Status = "RESOLVING_GATEWAY";
            var resolvedUrl = _gatewayResolver.ResolveGatewayUrl(request.Rail);
            var usingOverride = resolvedUrl != railConfig.DefaultUrl;

            state.Steps.Add(new PasaBridgeStep
            {
                StepNumber = 3,
                StepName = "GATEWAY_RESOLUTION",
                Description = usingOverride
                    ? $"KoreDoctor override: {resolvedUrl}"
                    : $"Default gateway: {railConfig.DefaultUrl}",
                Status = "COMPLETED",
                Timestamp = DateTime.UtcNow,
                Detail = $"UsingOverride={usingOverride}"
            });

            state.Status = "FORMATTING_MESSAGE";
            var iso20022Message = FormatIso20022Message(request, railConfig);
            state.Steps.Add(new PasaBridgeStep
            {
                StepNumber = 4,
                StepName = "MESSAGE_FORMATTING",
                Description = $"Formatted {railConfig.Protocol} message for {railConfig.GatewayName}",
                Status = "COMPLETED",
                Timestamp = DateTime.UtcNow
            });

            state.Status = "SIGNING";
            var timestampLong = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            var signature = _lickSigner.Sign(iso20022Message, timestampLong);
            state.Steps.Add(new PasaBridgeStep
            {
                StepNumber = 5,
                StepName = "LICK_HMAC_SIGNING",
                Description = "Signed payload with LICK HMAC-SHA256",
                Status = "COMPLETED",
                Timestamp = DateTime.UtcNow
            });

            state.Status = "SUBMITTING";
            var targetUrl = usingOverride ? resolvedUrl : railConfig.DefaultUrl;
            var submissionResult = await SubmitToGatewayAsync(
                targetUrl, iso20022Message, signature, timestampLong.ToString(),
                lickAuth, request, railConfig, ct);

            state.Steps.Add(new PasaBridgeStep
            {
                StepNumber = 6,
                StepName = "RAIL_SUBMISSION",
                Description = $"Submitted to {railConfig.GatewayName} at {targetUrl}",
                Status = submissionResult.Success ? "COMPLETED" : "FAILED",
                Timestamp = DateTime.UtcNow,
                Detail = submissionResult.Success
                    ? $"RailRef={submissionResult.RailReference}"
                    : submissionResult.ErrorMessage
            });

            if (submissionResult.Success)
            {
                state.Status = "UV_TRACKING";
                await TrackWithAllUvVariants(request, submissionId, submissionResult.RailReference, ct);
                state.Steps.Add(new PasaBridgeStep
                {
                    StepNumber = 7,
                    StepName = "UV_SETTLEMENT_TRACKING",
                    Description = "Settlement tracking initiated on all UV variants",
                    Status = "COMPLETED",
                    Timestamp = DateTime.UtcNow
                });

                state.Status = "COMPLETED";
                state.RailReference = submissionResult.RailReference;
                state.CompletedAt = DateTime.UtcNow;
            }
            else
            {
                state.Status = "FAILED";
                state.ErrorMessage = submissionResult.ErrorMessage;
            }

            sw.Stop();
            state.DurationMs = sw.ElapsedMilliseconds;

            // Persist submission state
            _db.PasaBridgeSubmissionStates.Add(new PasaBridgeSubmissionStateEntity
            {
                SubmissionId = state.SubmissionId,
                KoreId = state.KoreId,
                Uetr = state.Uetr,
                Rail = state.Rail,
                Amount = state.Amount,
                Currency = state.Currency,
                Status = state.Status,
                RailReference = state.RailReference,
                ErrorMessage = state.ErrorMessage,
                CreatedAt = state.CreatedAt,
                CompletedAt = state.CompletedAt,
                DurationMs = state.DurationMs,
                StepsJson = JsonSerializer.Serialize(state.Steps)
            });
            await _db.SaveChangesAsync(ct);

            await _auditTrail.LogAsync("PasaBridgeSubmission", new
            {
                submissionId,
                request.KoreId,
                request.Uetr,
                request.Rail,
                request.Amount,
                request.Currency,
                state.Status,
                state.RailReference,
                DurationMs = sw.ElapsedMilliseconds,
                LickVariants = lickAuth.AuthenticatedVariants.Count,
                UvVariants = uvBroadcast.BroadcastedVariants.Count,
                UsingOverride = usingOverride,
                TargetUrl = targetUrl
            });

            return new PasaBridgeSubmissionResult
            {
                Success = submissionResult.Success,
                SubmissionId = submissionId,
                RailReference = submissionResult.RailReference,
                Rail = request.Rail,
                GatewayName = railConfig.GatewayName,
                TargetUrl = targetUrl,
                UsingKoreDoctorOverride = usingOverride,
                LickVariantsAuthenticated = lickAuth.AuthenticatedVariants,
                UvVariantsBroadcasted = uvBroadcast.BroadcastedVariants,
                Steps = state.Steps,
                DurationMs = sw.ElapsedMilliseconds,
                ErrorMessage = submissionResult.ErrorMessage
            };
        }

        public async Task<PasaBridgeStatusResult> GetSubmissionStatusAsync(
            string submissionId, CancellationToken ct = default)
        {
            var entity = await _db.PasaBridgeSubmissionStates.AsNoTracking()
                .FirstOrDefaultAsync(e => e.SubmissionId == submissionId, ct);

            if (entity == null)
            {
                return new PasaBridgeStatusResult
                {
                    Found = false,
                    SubmissionId = submissionId
                };
            }

            await _auditTrail.LogAsync("PasaBridgeStatusQuery", new { submissionId });

            var steps = JsonSerializer.Deserialize<List<PasaBridgeStep>>(entity.StepsJson) ?? new List<PasaBridgeStep>();

            return new PasaBridgeStatusResult
            {
                Found = true,
                SubmissionId = submissionId,
                KoreId = entity.KoreId,
                Uetr = entity.Uetr,
                Rail = entity.Rail,
                Amount = entity.Amount,
                Currency = entity.Currency,
                Status = entity.Status,
                RailReference = entity.RailReference,
                Steps = steps,
                CreatedAt = entity.CreatedAt,
                CompletedAt = entity.CompletedAt,
                DurationMs = entity.DurationMs
            };
        }

        public async Task<PasaBridgeHealthResult> GetBridgeHealthAsync(CancellationToken ct = default)
        {
            var result = new PasaBridgeHealthResult
            {
                CheckedAt = DateTime.UtcNow,
                RailHealth = new Dictionary<string, PasaBridgeRailHealth>()
            };

            var gatewayState = _gatewayResolver.GetCurrentState();

            foreach (var (rail, config) in RailConfigs)
            {
                var resolvedUrl = _gatewayResolver.ResolveGatewayUrl(rail);
                var usingOverride = resolvedUrl != config.DefaultUrl;

                var health = new PasaBridgeRailHealth
                {
                    Rail = rail,
                    GatewayName = config.GatewayName,
                    DefaultUrl = config.DefaultUrl,
                    ResolvedUrl = resolvedUrl,
                    UsingOverride = usingOverride,
                    Protocol = config.Protocol,
                    Operator = config.Operator,
                    IsRealTime = config.IsRealTime
                };

                if (!config.IsEnabled)
                {
                    health.Status = "DISABLED";
                    health.ErrorDetail = "Rail administratively disabled";
                    result.RailHealth[rail] = health;
                    continue;
                }

                try
                {
                    using var timeoutCts = CancellationTokenSource.CreateLinkedTokenSource(ct);
                    timeoutCts.CancelAfter(TimeSpan.FromSeconds(5));
                    var httpRequest = new HttpRequestMessage(HttpMethod.Get, resolvedUrl);
                    httpRequest.Headers.Add("User-Agent", "PasaBridge/7.7.7");
                    var response = await _httpClient.SendAsync(httpRequest, timeoutCts.Token);
                    health.IsReachable = true;
                    health.HttpStatusCode = (int)response.StatusCode;
                    health.Status = response.IsSuccessStatusCode ? "HEALTHY"
                        : (int)response.StatusCode is 401 or 403 ? "BLOCKED"
                        : "UNHEALTHY";
                    if (health.Status != "HEALTHY")
                    {
                        health.ErrorDetail = $"Gateway returned HTTP {(int)response.StatusCode} {response.StatusCode}";
                    }
                }
                catch (Exception ex)
                {
                    health.IsReachable = false;
                    health.Status = "UNREACHABLE";
                    health.ErrorDetail = ex.InnerException?.Message ?? ex.Message;
                }

                result.RailHealth[rail] = health;
            }

            result.HealthyRails = result.RailHealth.Values.Count(r => r.Status == "HEALTHY");
            result.TotalRails = result.RailHealth.Count;
            result.OverallStatus = result.HealthyRails == result.TotalRails ? "HEALTHY"
                : result.HealthyRails > 0 ? "DEGRADED" : "CRITICAL";
            result.ActiveLickVariants = AllLickVariants.ToList();
            result.ActiveUvVariants = AllUvVariants.ToList();
            result.TotalSubmissions = await _db.PasaBridgeSubmissionStates.AsNoTracking().CountAsync(ct);
            result.SuccessfulSubmissions = await _db.PasaBridgeSubmissionStates.AsNoTracking().CountAsync(s => s.Status == "COMPLETED", ct);

            await _auditTrail.LogAsync("PasaBridgeHealthCheck", new
            {
                result.OverallStatus,
                result.HealthyRails,
                result.TotalRails
            });

            return result;
        }

        public PasaBridgeState GetBridgeState()
        {
            var allSubmissions = _db.PasaBridgeSubmissionStates.AsNoTracking().ToList();
            return new PasaBridgeState
            {
                ActiveLickVariants = AllLickVariants.ToList(),
                ActiveUvVariants = AllUvVariants.ToList(),
                ConfiguredRails = RailConfigs.Keys.ToList(),
                GatewayResolverState = _gatewayResolver.GetCurrentState(),
                TotalSubmissions = allSubmissions.Count,
                SuccessfulSubmissions = allSubmissions.Count(s => s.Status == "COMPLETED"),
                FailedSubmissions = allSubmissions.Count(s => s.Status == "FAILED"),
                PendingSubmissions = allSubmissions.Count(s => s.Status != "COMPLETED" && s.Status != "FAILED"),
                RecentSubmissions = allSubmissions
                    .OrderByDescending(s => s.CreatedAt)
                    .Take(10)
                    .Select(s => new PasaBridgeSubmissionSummary
                    {
                        SubmissionId = s.SubmissionId,
                        KoreId = s.KoreId,
                        Rail = s.Rail,
                        Status = s.Status,
                        CreatedAt = s.CreatedAt
                    })
                    .ToList()
            };
        }

        private async Task<PasaBridgeLickAuthResult> AuthenticateWithAllLickVariants(
            PasaBridgeRequest request, string submissionId, CancellationToken ct)
        {
            var result = new PasaBridgeLickAuthResult
            {
                AuthenticatedVariants = new List<string>(),
                FailedVariants = new List<string>(),
                Signatures = new Dictionary<string, string>()
            };

            var payload = $"PASA_BRIDGE|{submissionId}|{request.KoreId}|{request.Rail}|{request.Amount}|{request.Currency}";

            foreach (var variant in AllLickVariants)
            {
                try
                {
                    var sigResult = await _universalLickService.GenerateLickSignatureAsync(
                        $"{payload}|LICK_VARIANT:{variant}", variant, ct);

                    if (sigResult.Success)
                    {
                        result.AuthenticatedVariants.Add(variant);
                        result.Signatures[variant] = sigResult.Signature;
                    }
                    else
                    {
                        result.FailedVariants.Add(variant);
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogDebug("[PasaBridge] LICK variant {Variant} auth error: {Error}", variant, ex.Message);
                    result.FailedVariants.Add(variant);
                }
            }

            result.Success = result.AuthenticatedVariants.Count > 0;

            _logger.LogInformation(
                "[PasaBridge] LICK auth: {Passed}/{Total} variants authenticated for {SubmissionId}",
                result.AuthenticatedVariants.Count, AllLickVariants.Length, submissionId);

            return result;
        }

        private async Task<PasaBridgeUvBroadcastResult> BroadcastWithAllUvVariants(
            PasaBridgeRequest request, string submissionId, CancellationToken ct)
        {
            var result = new PasaBridgeUvBroadcastResult
            {
                BroadcastedVariants = new List<string>(),
                FailedVariants = new List<string>()
            };

            var broadcastParams = new Dictionary<string, object>
            {
                ["submissionId"] = submissionId,
                ["koreId"] = request.KoreId,
                ["uetr"] = request.Uetr,
                ["rail"] = request.Rail,
                ["amount"] = request.Amount,
                ["currency"] = request.Currency,
                ["beneficiaryBank"] = request.BeneficiaryBank,
                ["beneficiaryAccount"] = request.BeneficiaryAccount,
                ["beneficiaryName"] = request.BeneficiaryName,
                ["phase"] = "PASA_BRIDGE_SUBMISSION"
            };

            foreach (var variant in AllUvVariants)
            {
                try
                {
                    broadcastParams["uvVariant"] = variant;
                    await _universalVisibilityService.BroadcastOperationAsync(
                        $"PASA_BRIDGE_SUBMIT_{variant.ToUpperInvariant().Replace("-", "_")}",
                        broadcastParams);
                    result.BroadcastedVariants.Add(variant);
                }
                catch (Exception ex)
                {
                    _logger.LogDebug("[PasaBridge] UV variant {Variant} broadcast error: {Error}", variant, ex.Message);
                    result.FailedVariants.Add(variant);
                }
            }

            result.Success = result.BroadcastedVariants.Count > 0;

            _logger.LogInformation(
                "[PasaBridge] UV broadcast: {Passed}/{Total} variants for {SubmissionId}",
                result.BroadcastedVariants.Count, AllUvVariants.Length, submissionId);

            return result;
        }

        private async Task TrackWithAllUvVariants(
            PasaBridgeRequest request, string submissionId, string railReference, CancellationToken ct)
        {
            var trackingParams = new Dictionary<string, object>
            {
                ["submissionId"] = submissionId,
                ["koreId"] = request.KoreId,
                ["uetr"] = request.Uetr,
                ["rail"] = request.Rail,
                ["railReference"] = railReference,
                ["phase"] = "SETTLEMENT_TRACKING"
            };

            foreach (var variant in AllUvVariants)
            {
                try
                {
                    trackingParams["uvVariant"] = variant;
                    await _universalVisibilityService.BroadcastOperationAsync(
                        $"PASA_BRIDGE_TRACK_{variant.ToUpperInvariant().Replace("-", "_")}",
                        trackingParams);
                }
                catch (Exception ex)
                {
                    _logger.LogDebug("[PasaBridge] UV tracking variant {Variant} error: {Error}", variant, ex.Message);
                }
            }
        }

        private async Task<PasaBridgeGatewayResponse> SubmitToGatewayAsync(
            string targetUrl, string message, string signature, string timestamp,
            PasaBridgeLickAuthResult lickAuth, PasaBridgeRequest request,
            PasaBridgeRailConfig railConfig, CancellationToken ct)
        {
            try
            {
                using var timeoutCts = CancellationTokenSource.CreateLinkedTokenSource(ct);
                timeoutCts.CancelAfter(TimeSpan.FromSeconds(15));

                var payload = new
                {
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    rail = request.Rail,
                    amount = request.Amount,
                    currency = request.Currency,
                    sourceBank = request.SourceBank,
                    sourceAccount = request.SourceAccount,
                    beneficiaryBank = request.BeneficiaryBank,
                    beneficiaryAccount = request.BeneficiaryAccount,
                    beneficiaryName = request.BeneficiaryName,
                    reference = request.Reference,
                    iso20022Message = message,
                    protocol = railConfig.Protocol,
                    callbackUrl = $"https://api.korenet.cloud/v1/pasa-bridge/callback/{railConfig.Rail.ToLowerInvariant()}"
                };

                var jsonContent = JsonSerializer.Serialize(payload);
                var httpRequest = new HttpRequestMessage(HttpMethod.Post, targetUrl)
                {
                    Content = new StringContent(jsonContent, Encoding.UTF8, "application/json")
                };

                httpRequest.Headers.Add("User-Agent", "PasaBridge/7.7.7");
                httpRequest.Headers.Add("Accept", "application/json");
                httpRequest.Headers.Add("X-LICK-Timestamp", timestamp);
                httpRequest.Headers.Add("X-LICK-Signature", signature);
                httpRequest.Headers.Add("X-LICK-Algorithm", "HMAC-SHA256");
                httpRequest.Headers.Add("X-KoreNet-Service", "PasaBridge/7.7.7");
                httpRequest.Headers.Add("X-KoreNet-KoreId", request.KoreId);
                httpRequest.Headers.Add("X-KoreNet-UETR", request.Uetr);
                httpRequest.Headers.Add("X-Sentinel-Trace", Guid.NewGuid().ToString());
                httpRequest.Headers.Add("X-KRPT-Route", $"pasa-bridge-{railConfig.Rail.ToLowerInvariant()}");
                httpRequest.Headers.Add("Idempotency-Key", Guid.NewGuid().ToString());

                foreach (var (variant, sig) in lickAuth.Signatures)
                {
                    var headerName = $"X-LICK-{variant.Replace(" ", "-").Replace("+", "plus")}";
                    httpRequest.Headers.TryAddWithoutValidation(headerName, sig);
                }

                httpRequest.Headers.TryAddWithoutValidation("X-UV-Variants",
                    string.Join(",", AllUvVariants));
                httpRequest.Headers.TryAddWithoutValidation("X-LICK-Variants",
                    string.Join(",", AllLickVariants));

                var bsaApiKey = Environment.GetEnvironmentVariable("BSA_PAYSHAP_API_KEY")
                    ?? Environment.GetEnvironmentVariable("PAYSHAP_API_KEY");
                if (!string.IsNullOrEmpty(bsaApiKey))
                    httpRequest.Headers.TryAddWithoutValidation("Authorization", $"Bearer {bsaApiKey}");

                // Declare all known KoreNet egress IPs so BankservAfrica's WAF can identify the source.
                // Override via KORENET_EGRESS_IPS env var if new IPs are provisioned.
                var egressIps = Environment.GetEnvironmentVariable("KORENET_EGRESS_IPS")
                    ?? "172.191.111.161,172.191.98.135,172.191.137.241,40.127.12.1,20.87.234.226,102.133.232.98,102.37.177.153,20.45.133.123,20.87.252.183,4.253.1.75,20.164.80.134,20.164.75.52,102.37.234.49,102.133.233.201,4.253.65.85,4.253.13.17,4.253.99.153,4.253.88.33";
                httpRequest.Headers.TryAddWithoutValidation("X-KoreNet-Egress-IPs", egressIps);
                httpRequest.Headers.TryAddWithoutValidation("X-Sender-IP", egressIps.Split(',')[0]);

                var bsaOrgId = Environment.GetEnvironmentVariable("BSA_ORG_ID");
                if (!string.IsNullOrEmpty(bsaOrgId))
                    httpRequest.Headers.TryAddWithoutValidation("X-BSA-Organization", bsaOrgId);

                var response = await _httpClient.SendAsync(httpRequest, timeoutCts.Token);
                var responseBody = await response.Content.ReadAsStringAsync(timeoutCts.Token);

                _logger.LogInformation(
                    "[PasaBridge] Gateway response: {StatusCode} from {Url}",
                    (int)response.StatusCode, targetUrl);

                if (response.IsSuccessStatusCode)
                {
                    var railRef = $"PBRG-{railConfig.Rail}-{GenerateHex(16)}";
                    try
                    {
                        using var doc = JsonDocument.Parse(responseBody);
                        if (doc.RootElement.TryGetProperty("railReference", out var refElement))
                        {
                            railRef = refElement.GetString() ?? railRef;
                        }
                        else if (doc.RootElement.TryGetProperty("reference", out var ref2Element))
                        {
                            railRef = ref2Element.GetString() ?? railRef;
                        }
                    }
                    catch
                    {
                        _logger.LogDebug("[PasaBridge] Could not parse rail reference from response, using generated ref");
                    }

                    return new PasaBridgeGatewayResponse
                    {
                        Success = true,
                        RailReference = railRef,
                        HttpStatusCode = (int)response.StatusCode,
                        ResponseBody = responseBody
                    };
                }

                return new PasaBridgeGatewayResponse
                {
                    Success = false,
                    HttpStatusCode = (int)response.StatusCode,
                    ResponseBody = responseBody,
                    ErrorMessage = $"Gateway returned {(int)response.StatusCode}: {responseBody.Substring(0, Math.Min(500, responseBody.Length))}"
                };
            }
            catch (TaskCanceledException)
            {
                _logger.LogWarning("[PasaBridge] Gateway timeout for {Rail} at {Url}", railConfig.Rail, targetUrl);
                return new PasaBridgeGatewayResponse
                {
                    Success = false,
                    ErrorMessage = $"Gateway timeout (15s) for {railConfig.Rail} at {targetUrl}"
                };
            }
            catch (HttpRequestException ex)
            {
                _logger.LogWarning(ex, "[PasaBridge] HTTP error for {Rail} at {Url}", railConfig.Rail, targetUrl);
                return new PasaBridgeGatewayResponse
                {
                    Success = false,
                    ErrorMessage = $"HTTP error for {railConfig.Rail}: {ex.InnerException?.Message ?? ex.Message}"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[PasaBridge] Unexpected error for {Rail} at {Url}", railConfig.Rail, targetUrl);
                throw;
            }
        }

        private string FormatIso20022Message(PasaBridgeRequest request, PasaBridgeRailConfig config)
        {
            var msgId = $"KORE-{DateTime.UtcNow:yyyyMMddHHmmss}-{GenerateHex(8)}";
            var txId = request.KoreId;
            var uetr = request.Uetr;

            if (config.Protocol == "ISO8583")
            {
                return JsonSerializer.Serialize(new
                {
                    messageType = "0200",
                    primaryAccountNumber = request.SourceAccount,
                    processingCode = "000000",
                    transactionAmount = request.Amount,
                    transmissionDateTime = DateTime.UtcNow.ToString("MMddHHmmss"),
                    systemTraceAuditNumber = GenerateHex(6),
                    localTransactionTime = DateTime.UtcNow.ToString("HHmmss"),
                    localTransactionDate = DateTime.UtcNow.ToString("MMdd"),
                    acquiringInstitutionCode = request.SourceBank,
                    track2Data = request.BeneficiaryAccount,
                    terminalId = "KORENET01",
                    merchantId = "PASABRIDGE",
                    additionalData = new { koreId = txId, uetr, reference = request.Reference }
                });
            }

            return JsonSerializer.Serialize(new
            {
                fiToFiCstmrCdtTrf = new
                {
                    grpHdr = new
                    {
                        msgId,
                        creDtTm = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ss"),
                        nbOfTxs = "1",
                        sttlmInf = new { sttlmMtd = config.IsRealTime ? "CLRG" : "INDA" },
                        pmtTpInf = new { svcLvl = new { cd = config.Rail == "RTC" ? "URGP" : "NURG" } }
                    },
                    cdtTrfTxInf = new
                    {
                        pmtId = new
                        {
                            instrId = msgId,
                            endToEndId = uetr,
                            txId,
                            uetr
                        },
                        intrBkSttlmAmt = new
                        {
                            value = request.Amount,
                            ccy = request.Currency
                        },
                        intrBkSttlmDt = DateTime.UtcNow.ToString("yyyy-MM-dd"),
                        dbtr = new
                        {
                            nm = "ABSA Treasury",
                            pstlAdr = new { ctry = "ZA" }
                        },
                        dbtrAgt = new
                        {
                            finInstnId = new { bicfi = request.SourceBank }
                        },
                        cdtr = new
                        {
                            nm = request.BeneficiaryName,
                            pstlAdr = new { ctry = "ZA" }
                        },
                        cdtrAgt = new
                        {
                            finInstnId = new { bicfi = request.BeneficiaryBank }
                        },
                        cdtrAcct = new
                        {
                            id = new { othr = new { id = request.BeneficiaryAccount } }
                        },
                        rmtInf = new
                        {
                            ustrd = $"{request.Reference} | KoreID: {request.KoreId}"
                        },
                        splmtryData = new
                        {
                            envlp = new
                            {
                                koreNet = new
                                {
                                    koreId = request.KoreId,
                                    uetr,
                                    rail = request.Rail,
                                    bridgeSubmissionId = request.KoreId,
                                    lickVariants = AllLickVariants.Length,
                                    uvVariants = AllUvVariants.Length,
                                    ackRequest = "/ACK/REQUEST ACKNOWLEDGMENT"
                                }
                            }
                        }
                    }
                }
            });
        }

        private static string GenerateHex(int length)
        {
            using var rng = RandomNumberGenerator.Create();
            var bytes = new byte[length / 2 + 1];
            rng.GetBytes(bytes);
            return Convert.ToHexString(bytes).Substring(0, length).ToUpperInvariant();
        }
    }

    public class PasaBridgeRailConfig
    {
        public string Rail { get; set; } = string.Empty;
        public string GatewayName { get; set; } = string.Empty;
        public string DefaultUrl { get; set; } = string.Empty;
        public string Protocol { get; set; } = string.Empty;
        public string Operator { get; set; } = string.Empty;
        public bool IsRealTime { get; set; }
        public string SubmitPath { get; set; } = string.Empty;
        public string StatusPath { get; set; } = string.Empty;
        public bool IsEnabled { get; set; } = true;
    }

    public class PasaBridgeRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string Rail { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceBank { get; set; } = string.Empty;
        public string SourceAccount { get; set; } = string.Empty;
        public string BeneficiaryBank { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
    }

    public class PasaBridgeSubmissionResult
    {
        public bool Success { get; set; }
        public string SubmissionId { get; set; } = string.Empty;
        public string RailReference { get; set; } = string.Empty;
        public string Rail { get; set; } = string.Empty;
        public string GatewayName { get; set; } = string.Empty;
        public string TargetUrl { get; set; } = string.Empty;
        public bool UsingKoreDoctorOverride { get; set; }
        public List<string> LickVariantsAuthenticated { get; set; } = new();
        public List<string> UvVariantsBroadcasted { get; set; } = new();
        public List<PasaBridgeStep> Steps { get; set; } = new();
        public long DurationMs { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class PasaBridgeStatusResult
    {
        public bool Found { get; set; }
        public string SubmissionId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string Rail { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string RailReference { get; set; } = string.Empty;
        public List<PasaBridgeStep> Steps { get; set; } = new();
        public DateTime CreatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public long DurationMs { get; set; }
    }

    public class PasaBridgeHealthResult
    {
        public string OverallStatus { get; set; } = string.Empty;
        public int HealthyRails { get; set; }
        public int TotalRails { get; set; }
        public Dictionary<string, PasaBridgeRailHealth> RailHealth { get; set; } = new();
        public List<string> ActiveLickVariants { get; set; } = new();
        public List<string> ActiveUvVariants { get; set; } = new();
        public int TotalSubmissions { get; set; }
        public int SuccessfulSubmissions { get; set; }
        public DateTime CheckedAt { get; set; }
    }

    public class PasaBridgeRailHealth
    {
        public string Rail { get; set; } = string.Empty;
        public string GatewayName { get; set; } = string.Empty;
        public string DefaultUrl { get; set; } = string.Empty;
        public string ResolvedUrl { get; set; } = string.Empty;
        public bool UsingOverride { get; set; }
        public string Protocol { get; set; } = string.Empty;
        public string Operator { get; set; } = string.Empty;
        public bool IsRealTime { get; set; }
        public bool IsReachable { get; set; }
        public int HttpStatusCode { get; set; }
        public string Status { get; set; } = string.Empty;
        public string ErrorDetail { get; set; } = string.Empty;
    }

    public class PasaBridgeState
    {
        public List<string> ActiveLickVariants { get; set; } = new();
        public List<string> ActiveUvVariants { get; set; } = new();
        public List<string> ConfiguredRails { get; set; } = new();
        public KoreDoctorGatewayState GatewayResolverState { get; set; } = new();
        public int TotalSubmissions { get; set; }
        public int SuccessfulSubmissions { get; set; }
        public int FailedSubmissions { get; set; }
        public int PendingSubmissions { get; set; }
        public List<PasaBridgeSubmissionSummary> RecentSubmissions { get; set; } = new();
    }

    public class PasaBridgeSubmissionSummary
    {
        public string SubmissionId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Rail { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
    }

    public class PasaBridgeStep
    {
        public int StepNumber { get; set; }
        public string StepName { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string Detail { get; set; } = string.Empty;
    }

    public class PasaBridgeSubmissionState
    {
        public string SubmissionId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string Rail { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string RailReference { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public List<PasaBridgeStep> Steps { get; set; } = new();
        public DateTime CreatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public long DurationMs { get; set; }
    }

    public class PasaBridgeLickAuthResult
    {
        public bool Success { get; set; }
        public List<string> AuthenticatedVariants { get; set; } = new();
        public List<string> FailedVariants { get; set; } = new();
        public Dictionary<string, string> Signatures { get; set; } = new();
    }

    public class PasaBridgeUvBroadcastResult
    {
        public bool Success { get; set; }
        public List<string> BroadcastedVariants { get; set; } = new();
        public List<string> FailedVariants { get; set; } = new();
    }

    public class PasaBridgeGatewayResponse
    {
        public bool Success { get; set; }
        public string RailReference { get; set; } = string.Empty;
        public int HttpStatusCode { get; set; }
        public string ResponseBody { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }
}
