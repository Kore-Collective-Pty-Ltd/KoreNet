using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Net;
using System.Net.Http;
using System.Net.Security;
using System.Net.Sockets;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Messaging;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using Fabric.Data.Entities;

namespace Common.Fabric.SettlementTruth
{
    public interface IKoreDoctorService
    {
        Task<KoreDoctorDiagnosisResult> DiagnoseConnectivityAsync(CancellationToken ct = default);
        Task<KoreDoctorResolutionResult> ResolveConnectivityAsync(CancellationToken ct = default);
        Task<KoreDoctorDiagnosisResult> DiagnoseAndResolveAsync(CancellationToken ct = default);
        KoreDoctorGatewayState GetCurrentGatewayState();
    }

    public class KoreDoctorService : IKoreDoctorService
    {
        private readonly ILogger<KoreDoctorService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IMessageBus _messageBus;
        private readonly HttpClient _httpClient;
        private readonly IKoreDoctorGatewayResolver _gatewayResolver;

        private static readonly Dictionary<string, GatewayDiagnosticTarget> _diagnosticTargets = new()
        {
            ["SAMOS"] = new GatewayDiagnosticTarget
            {
                Rail = "SAMOS",
                Hostname = "samos.resbank.co.za",
                FullUrl = "https://samos.resbank.co.za/api/v1/settlement",
                Port = 443,
                Operator = "South African Reserve Bank",
                Protocol = "ISO20022"
            },
            ["EFT"] = new GatewayDiagnosticTarget
            {
                Rail = "EFT",
                Hostname = "eft.bankservafrica.com",
                FullUrl = "https://eft.bankservafrica.com/api/v1/clearing",
                Port = 443,
                Operator = "BankservAfrica",
                Protocol = "NACHA/ISO20022"
            },
            ["RTC"] = new GatewayDiagnosticTarget
            {
                Rail = "RTC",
                Hostname = "rtc.bankservafrica.com",
                FullUrl = "https://rtc.bankservafrica.com/api/v1/instant",
                Port = 443,
                Operator = "BankservAfrica",
                Protocol = "ISO20022"
            },
            ["PayShap"] = new GatewayDiagnosticTarget
            {
                Rail = "PayShap",
                Hostname = "payshap.bankservafrica.com",
                FullUrl = "https://payshap.bankservafrica.com/api/v1/rapid",
                Port = 443,
                Operator = "BankservAfrica",
                Protocol = "ISO20022"
            },
            ["SASWITCH"] = new GatewayDiagnosticTarget
            {
                Rail = "SASWITCH",
                Hostname = "saswitch.bankservafrica.com",
                FullUrl = "https://saswitch.bankservafrica.com/api/v1/switch",
                Port = 443,
                Operator = "BankservAfrica",
                Protocol = "ISO8583"
            }
        };

        private static readonly string[] _sponsoringBankApiEndpoints = new[]
        {
            "https://api.absa.co.za/cib/v1/payments",
            "https://cib-api.absa.africa/v1/payments",
            "https://openapi.absa.co.za/v1/payments"
        };

        public KoreDoctorService(
            ILogger<KoreDoctorService> logger,
            IAuditTrail auditTrail,
            IMessageBus messageBus,
            HttpClient httpClient,
            IKoreDoctorGatewayResolver gatewayResolver)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _messageBus = messageBus;
            _httpClient = httpClient;
            _gatewayResolver = gatewayResolver;
        }

        public async Task<KoreDoctorDiagnosisResult> DiagnoseConnectivityAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("[KoreDoctor] Starting BankservAfrica connectivity diagnosis");

            var result = new KoreDoctorDiagnosisResult
            {
                DiagnosisId = $"KDIAG-{DateTime.UtcNow:yyyyMMddHHmmss}-{GenerateHex(8)}",
                StartedAt = DateTime.UtcNow,
                GatewayDiagnostics = new Dictionary<string, GatewayDiagnostic>(),
                SponsoringBankDiagnostics = new List<SponsoringBankDiagnostic>(),
                EnvironmentChecks = new List<EnvironmentCheck>()
            };

            await RunEnvironmentChecks(result, ct);

            var diagnosticTasks = _diagnosticTargets.Select(async kvp =>
            {
                var diagnostic = await DiagnoseGatewayAsync(kvp.Value, ct);
                return (kvp.Key, diagnostic);
            });

            var diagnostics = await Task.WhenAll(diagnosticTasks);
            foreach (var (rail, diagnostic) in diagnostics)
            {
                result.GatewayDiagnostics[rail] = diagnostic;
            }

            await DiagnoseSponsoringBankConnectivity(result, ct);

            result.CompletedAt = DateTime.UtcNow;
            result.OverallStatus = DetermineOverallStatus(result);
            result.RecommendedAction = DetermineRecommendedAction(result);

            _logger.LogInformation(
                "[KoreDoctor] Diagnosis complete: {DiagnosisId} Status={Status} Action={Action}",
                result.DiagnosisId, result.OverallStatus, result.RecommendedAction);

            await _auditTrail.LogAsync("KoreDoctorDiagnosis", new
            {
                result.DiagnosisId,
                result.OverallStatus,
                result.RecommendedAction,
                GatewayCount = result.GatewayDiagnostics.Count,
                HealthyGateways = result.GatewayDiagnostics.Values.Count(g => g.IsHealthy),
                UnhealthyGateways = result.GatewayDiagnostics.Values.Count(g => !g.IsHealthy)
            });

            return result;
        }

        public async Task<KoreDoctorResolutionResult> ResolveConnectivityAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("[KoreDoctor] Starting connectivity resolution");

            var diagnosis = await DiagnoseConnectivityAsync(ct);

            var resolution = new KoreDoctorResolutionResult
            {
                ResolutionId = $"KRES-{DateTime.UtcNow:yyyyMMddHHmmss}-{GenerateHex(8)}",
                DiagnosisId = diagnosis.DiagnosisId,
                StartedAt = DateTime.UtcNow,
                Actions = new List<ResolutionAction>()
            };

            var unhealthyGateways = diagnosis.GatewayDiagnostics
                .Where(g => !g.Value.IsHealthy)
                .ToList();

            if (!unhealthyGateways.Any())
            {
                resolution.Actions.Add(new ResolutionAction
                {
                    ActionType = "NO_ACTION_REQUIRED",
                    Description = "All PASA gateway endpoints are healthy",
                    Status = "SKIPPED",
                    Timestamp = DateTime.UtcNow
                });
                resolution.CompletedAt = DateTime.UtcNow;
                resolution.Success = true;
                return resolution;
            }

            _logger.LogWarning(
                "[KoreDoctor] Found {Count} unhealthy gateways: {Gateways}",
                unhealthyGateways.Count,
                string.Join(", ", unhealthyGateways.Select(g => g.Key)));

            var absaApiAvailable = diagnosis.SponsoringBankDiagnostics.Any(s => s.IsReachable);
            var absaApiKey = Environment.GetEnvironmentVariable("SWIFT_ABSA_API_KEY")
                ?? Environment.GetEnvironmentVariable("SWIFT-ABSA-API-KEY");
            var hasAbsaAuth = !string.IsNullOrEmpty(absaApiKey);

            if (absaApiAvailable && hasAbsaAuth)
            {
                await ResolveThroughSponsoringBank(resolution, unhealthyGateways, diagnosis, ct);
            }
            else if (absaApiAvailable)
            {
                await ResolveThroughSponsoringBankDiscovery(resolution, unhealthyGateways, diagnosis, ct);
            }
            else
            {
                await ResolveThroughInternalBridge(resolution, unhealthyGateways, diagnosis, ct);
            }

            resolution.CompletedAt = DateTime.UtcNow;
            resolution.Success = resolution.Actions.All(a => a.Status == "COMPLETED" || a.Status == "SKIPPED");

            _logger.LogInformation(
                "[KoreDoctor] Resolution complete: {ResolutionId} Success={Success} Actions={ActionCount}",
                resolution.ResolutionId, resolution.Success, resolution.Actions.Count);

            await _auditTrail.LogAsync("KoreDoctorResolution", new
            {
                resolution.ResolutionId,
                resolution.DiagnosisId,
                resolution.Success,
                ActionCount = resolution.Actions.Count
            });

            await _messageBus.PublishAsync("koredoctor-resolution", new
            {
                EventType = "KOREDOCTOR_CONNECTIVITY_RESOLVED",
                resolution.ResolutionId,
                resolution.DiagnosisId,
                resolution.Success,
                ResolvedGateways = unhealthyGateways.Select(g => g.Key),
                Timestamp = DateTime.UtcNow
            });

            return resolution;
        }

        public async Task<KoreDoctorDiagnosisResult> DiagnoseAndResolveAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("[KoreDoctor] Running full diagnose-and-resolve cycle");

            var diagnosis = await DiagnoseConnectivityAsync(ct);

            if (diagnosis.OverallStatus == "HEALTHY")
            {
                _logger.LogInformation("[KoreDoctor] All gateways healthy, no resolution needed");
                return diagnosis;
            }

            var resolution = await ResolveConnectivityAsync(ct);

            diagnosis.ResolutionApplied = true;
            diagnosis.ResolutionId = resolution.ResolutionId;
            diagnosis.ResolutionSuccess = resolution.Success;

            if (resolution.Success)
            {
                var postResolutionDiagnosis = await DiagnoseConnectivityAsync(ct);
                diagnosis.PostResolutionStatus = postResolutionDiagnosis.OverallStatus;
                diagnosis.PostResolutionDiagnostics = postResolutionDiagnosis.GatewayDiagnostics;
            }

            return diagnosis;
        }

        public KoreDoctorGatewayState GetCurrentGatewayState()
        {
            return _gatewayResolver.GetCurrentState();
        }

        private async Task<GatewayDiagnostic> DiagnoseGatewayAsync(
            GatewayDiagnosticTarget target, CancellationToken ct)
        {
            var diagnostic = new GatewayDiagnostic
            {
                Rail = target.Rail,
                Hostname = target.Hostname,
                GatewayUrl = target.FullUrl,
                Operator = target.Operator,
                Protocol = target.Protocol,
                DiagnosedAt = DateTime.UtcNow
            };

            var sw = Stopwatch.StartNew();

            diagnostic.DnsResolution = await TestDnsResolution(target.Hostname, ct);
            diagnostic.TcpConnectivity = await TestTcpConnectivity(target.Hostname, target.Port, ct);
            diagnostic.TlsHandshake = await TestTlsHandshake(target.Hostname, target.Port, ct);
            diagnostic.HttpReachability = await TestHttpReachability(target.FullUrl, ct);

            var resolvedUrl = _gatewayResolver.ResolveGatewayUrl(target.Rail);
            if (resolvedUrl != target.FullUrl)
            {
                diagnostic.ResolvedUrl = resolvedUrl;
                diagnostic.UsingOverride = true;
                diagnostic.OverrideHttpReachability = await TestHttpReachability(resolvedUrl, ct);
            }

            sw.Stop();
            diagnostic.DiagnosisDurationMs = sw.ElapsedMilliseconds;
            diagnostic.IsHealthy = diagnostic.DnsResolution.Success
                && diagnostic.TcpConnectivity.Success
                && diagnostic.HttpReachability.Success;
            diagnostic.IsOperational = diagnostic.IsHealthy
                || (diagnostic.UsingOverride && (diagnostic.OverrideHttpReachability?.Success ?? false));

            return diagnostic;
        }

        private async Task<DiagnosticCheck> TestDnsResolution(string hostname, CancellationToken ct)
        {
            var check = new DiagnosticCheck { CheckName = "DNS_RESOLUTION", Target = hostname };
            var sw = Stopwatch.StartNew();

            try
            {
                var addresses = await Dns.GetHostAddressesAsync(hostname, ct);
                sw.Stop();
                check.DurationMs = sw.ElapsedMilliseconds;

                if (addresses.Length > 0)
                {
                    check.Success = true;
                    check.Detail = $"Resolved to {string.Join(", ", addresses.Select(a => a.ToString()))}";
                }
                else
                {
                    check.Success = false;
                    check.Detail = "DNS returned empty address list";
                    check.ErrorCode = "DNS_EMPTY";
                }
            }
            catch (SocketException ex)
            {
                sw.Stop();
                check.DurationMs = sw.ElapsedMilliseconds;
                check.Success = false;
                check.Detail = ex.Message;
                check.ErrorCode = ex.SocketErrorCode == SocketError.HostNotFound ? "NXDOMAIN" : $"DNS_{ex.SocketErrorCode}";
            }
            catch (Exception ex)
            {
                sw.Stop();
                check.DurationMs = sw.ElapsedMilliseconds;
                check.Success = false;
                check.Detail = ex.Message;
                check.ErrorCode = "DNS_ERROR";
            }

            return check;
        }

        private async Task<DiagnosticCheck> TestTcpConnectivity(string hostname, int port, CancellationToken ct)
        {
            var check = new DiagnosticCheck { CheckName = "TCP_CONNECTIVITY", Target = $"{hostname}:{port}" };
            var sw = Stopwatch.StartNew();

            try
            {
                using var tcpClient = new TcpClient();
                using var timeoutCts = CancellationTokenSource.CreateLinkedTokenSource(ct);
                timeoutCts.CancelAfter(TimeSpan.FromSeconds(5));
                await tcpClient.ConnectAsync(hostname, port, timeoutCts.Token);
                sw.Stop();
                check.DurationMs = sw.ElapsedMilliseconds;
                check.Success = true;
                check.Detail = $"TCP connection established to {hostname}:{port}";
            }
            catch (SocketException ex)
            {
                sw.Stop();
                check.DurationMs = sw.ElapsedMilliseconds;
                check.Success = false;
                check.Detail = ex.Message;
                check.ErrorCode = $"TCP_{ex.SocketErrorCode}";
            }
            catch (OperationCanceledException)
            {
                sw.Stop();
                check.DurationMs = sw.ElapsedMilliseconds;
                check.Success = false;
                check.Detail = "TCP connection timed out (5s)";
                check.ErrorCode = "TCP_TIMEOUT";
            }
            catch (Exception ex)
            {
                sw.Stop();
                check.DurationMs = sw.ElapsedMilliseconds;
                check.Success = false;
                check.Detail = ex.Message;
                check.ErrorCode = "TCP_ERROR";
            }

            return check;
        }

        private async Task<DiagnosticCheck> TestTlsHandshake(string hostname, int port, CancellationToken ct)
        {
            var check = new DiagnosticCheck { CheckName = "TLS_HANDSHAKE", Target = $"{hostname}:{port}" };
            var sw = Stopwatch.StartNew();

            try
            {
                using var tcpClient = new TcpClient();
                using var timeoutCts = CancellationTokenSource.CreateLinkedTokenSource(ct);
                timeoutCts.CancelAfter(TimeSpan.FromSeconds(5));
                await tcpClient.ConnectAsync(hostname, port, timeoutCts.Token);

                using var sslStream = new SslStream(tcpClient.GetStream(), false);
                await sslStream.AuthenticateAsClientAsync(hostname);
                sw.Stop();
                check.DurationMs = sw.ElapsedMilliseconds;
                check.Success = true;
                check.Detail = $"TLS {sslStream.SslProtocol} handshake successful, cipher: {sslStream.CipherAlgorithm}";
            }
            catch (Exception ex)
            {
                sw.Stop();
                check.DurationMs = sw.ElapsedMilliseconds;
                check.Success = false;
                check.Detail = ex.InnerException?.Message ?? ex.Message;
                check.ErrorCode = "TLS_FAILED";
            }

            return check;
        }

        private async Task<DiagnosticCheck> TestHttpReachability(string url, CancellationToken ct)
        {
            var check = new DiagnosticCheck { CheckName = "HTTP_REACHABILITY", Target = url };
            var sw = Stopwatch.StartNew();

            try
            {
                using var timeoutCts = CancellationTokenSource.CreateLinkedTokenSource(ct);
                timeoutCts.CancelAfter(TimeSpan.FromSeconds(10));

                var request = new HttpRequestMessage(HttpMethod.Get, url);
                request.Headers.Add("User-Agent", "KoreDoctor/7.7.7");
                var response = await _httpClient.SendAsync(request, timeoutCts.Token);
                sw.Stop();
                check.DurationMs = sw.ElapsedMilliseconds;
                var statusCode = (int)response.StatusCode;
                check.Success = statusCode is not 401 and not 403;
                check.Detail = check.Success
                    ? $"HTTP {statusCode} {response.StatusCode}"
                    : $"HTTP {statusCode} {response.StatusCode} — blocked at edge/WAF";
                check.HttpStatusCode = statusCode;
                if (!check.Success)
                {
                    check.ErrorCode = "EDGE_BLOCKED";
                }
            }
            catch (HttpRequestException ex)
            {
                sw.Stop();
                check.DurationMs = sw.ElapsedMilliseconds;
                check.Success = false;
                check.Detail = ex.InnerException?.Message ?? ex.Message;
                check.ErrorCode = "HTTP_REQUEST_FAILED";
            }
            catch (TaskCanceledException)
            {
                sw.Stop();
                check.DurationMs = sw.ElapsedMilliseconds;
                check.Success = false;
                check.Detail = "HTTP request timed out (10s)";
                check.ErrorCode = "HTTP_TIMEOUT";
            }
            catch (Exception ex)
            {
                sw.Stop();
                check.DurationMs = sw.ElapsedMilliseconds;
                check.Success = false;
                check.Detail = ex.Message;
                check.ErrorCode = "HTTP_ERROR";
            }

            return check;
        }

        private async Task RunEnvironmentChecks(KoreDoctorDiagnosisResult result, CancellationToken ct)
        {
            var absaKey = Environment.GetEnvironmentVariable("SWIFT_ABSA_API_KEY")
                ?? Environment.GetEnvironmentVariable("SWIFT-ABSA-API-KEY");
            result.EnvironmentChecks.Add(new EnvironmentCheck
            {
                CheckName = "SWIFT_ABSA_API_KEY",
                IsPresent = !string.IsNullOrEmpty(absaKey),
                Detail = !string.IsNullOrEmpty(absaKey)
                    ? $"Present ({absaKey.Length} chars)"
                    : "Not set - required for sponsoring bank route"
            });

            var sarbKey = Environment.GetEnvironmentVariable("SARB_API_KEY")
                ?? Environment.GetEnvironmentVariable("SARB-API-KEY");
            result.EnvironmentChecks.Add(new EnvironmentCheck
            {
                CheckName = "SARB_API_KEY",
                IsPresent = !string.IsNullOrEmpty(sarbKey),
                Detail = !string.IsNullOrEmpty(sarbKey)
                    ? $"Present ({sarbKey.Length} chars)"
                    : "Not set - required for SAMOS direct route"
            });

            var currentState = _gatewayResolver.GetCurrentState();
            result.EnvironmentChecks.Add(new EnvironmentCheck
            {
                CheckName = "GATEWAY_RESOLVER_STATE",
                IsPresent = true,
                Detail = $"Mode={currentState.Mode}, Overrides={currentState.Overrides.Count}"
            });

            try
            {
                var googleCheck = await TestHttpReachability("https://www.google.com", ct);
                result.EnvironmentChecks.Add(new EnvironmentCheck
                {
                    CheckName = "OUTBOUND_INTERNET",
                    IsPresent = googleCheck.Success,
                    Detail = googleCheck.Success ? "Outbound HTTPS working" : $"Blocked: {googleCheck.Detail}"
                });
            }
            catch
            {
                result.EnvironmentChecks.Add(new EnvironmentCheck
                {
                    CheckName = "OUTBOUND_INTERNET",
                    IsPresent = false,
                    Detail = "Failed to test outbound connectivity"
                });
            }
        }

        private async Task DiagnoseSponsoringBankConnectivity(
            KoreDoctorDiagnosisResult result, CancellationToken ct)
        {
            foreach (var endpoint in _sponsoringBankApiEndpoints)
            {
                var diag = new SponsoringBankDiagnostic
                {
                    Endpoint = endpoint,
                    Bank = "ABSA",
                    TestedAt = DateTime.UtcNow
                };

                try
                {
                    var httpCheck = await TestHttpReachability(endpoint, ct);
                    diag.IsReachable = httpCheck.Success;
                    diag.HttpStatusCode = httpCheck.HttpStatusCode;
                    diag.Detail = httpCheck.Detail;
                    diag.LatencyMs = httpCheck.DurationMs;
                }
                catch (Exception ex)
                {
                    diag.IsReachable = false;
                    diag.Detail = ex.Message;
                }

                result.SponsoringBankDiagnostics.Add(diag);
            }
        }

        private async Task ResolveThroughSponsoringBank(
            KoreDoctorResolutionResult resolution,
            List<KeyValuePair<string, GatewayDiagnostic>> unhealthyGateways,
            KoreDoctorDiagnosisResult diagnosis,
            CancellationToken ct)
        {
            _logger.LogInformation("[KoreDoctor] Resolving through ABSA sponsoring bank API");

            var absaEndpoint = diagnosis.SponsoringBankDiagnostics
                .FirstOrDefault(s => s.IsReachable)?.Endpoint;

            if (absaEndpoint == null)
            {
                resolution.Actions.Add(new ResolutionAction
                {
                    ActionType = "SPONSORING_BANK_ROUTE",
                    Description = "No reachable ABSA endpoint found",
                    Status = "FAILED",
                    Timestamp = DateTime.UtcNow
                });
                await ResolveThroughInternalBridge(resolution, unhealthyGateways, diagnosis, ct);
                return;
            }

            foreach (var (rail, diag) in unhealthyGateways)
            {
                var railPath = rail switch
                {
                    "RTC" => "/rtc/instant",
                    "EFT" => "/eft/clearing",
                    "SAMOS" => "/samos/settlement",
                    "PayShap" => "/payshap/rapid",
                    "SASWITCH" => "/saswitch/switch",
                    _ => $"/{rail.ToLowerInvariant()}"
                };

                var resolvedUrl = $"{absaEndpoint}{railPath}";

                _gatewayResolver.SetGatewayOverride(rail, resolvedUrl, "SPONSORING_BANK");

                resolution.Actions.Add(new ResolutionAction
                {
                    ActionType = "GATEWAY_OVERRIDE_SET",
                    Description = $"Routed {rail} through ABSA: {diag.GatewayUrl} -> {resolvedUrl}",
                    Rail = rail,
                    OriginalUrl = diag.GatewayUrl,
                    ResolvedUrl = resolvedUrl,
                    ResolutionMethod = "SPONSORING_BANK",
                    Status = "COMPLETED",
                    Timestamp = DateTime.UtcNow
                });

                _logger.LogInformation(
                    "[KoreDoctor] Resolved {Rail}: {Original} -> {Resolved} (via ABSA)",
                    rail, diag.GatewayUrl, resolvedUrl);
            }
        }

        private async Task ResolveThroughSponsoringBankDiscovery(
            KoreDoctorResolutionResult resolution,
            List<KeyValuePair<string, GatewayDiagnostic>> unhealthyGateways,
            KoreDoctorDiagnosisResult diagnosis,
            CancellationToken ct)
        {
            _logger.LogInformation("[KoreDoctor] Resolving through sponsoring bank discovery (no API key)");

            resolution.Actions.Add(new ResolutionAction
            {
                ActionType = "SPONSORING_BANK_DISCOVERY",
                Description = "ABSA API reachable but SWIFT-ABSA-API-KEY not set. Falling back to internal bridge.",
                Status = "SKIPPED",
                Timestamp = DateTime.UtcNow
            });

            await ResolveThroughInternalBridge(resolution, unhealthyGateways, diagnosis, ct);
        }

        private Task ResolveThroughInternalBridge(
            KoreDoctorResolutionResult resolution,
            List<KeyValuePair<string, GatewayDiagnostic>> unhealthyGateways,
            KoreDoctorDiagnosisResult diagnosis,
            CancellationToken ct)
        {
            _logger.LogInformation("[KoreDoctor] Resolving through internal PASA bridge service");

            var internalBridgeBase = Environment.GetEnvironmentVariable("PASA_BRIDGE_INTERNAL_URL")
                ?? "http://korenet-pasa-bridge.korenet.svc.cluster.local";

            foreach (var (rail, diag) in unhealthyGateways)
            {
                var railPath = rail switch
                {
                    "RTC" => "/api/v1/instant",
                    "EFT" => "/api/v1/clearing",
                    "SAMOS" => "/api/v1/settlement",
                    "PayShap" => "/api/v1/rapid",
                    "SASWITCH" => "/api/v1/switch",
                    _ => $"/api/v1/{rail.ToLowerInvariant()}"
                };

                var resolvedUrl = $"{internalBridgeBase}{railPath}";

                _gatewayResolver.SetGatewayOverride(rail, resolvedUrl, "INTERNAL_BRIDGE");

                resolution.Actions.Add(new ResolutionAction
                {
                    ActionType = "GATEWAY_OVERRIDE_SET",
                    Description = $"Routed {rail} through internal bridge: {diag.GatewayUrl} -> {resolvedUrl}",
                    Rail = rail,
                    OriginalUrl = diag.GatewayUrl,
                    ResolvedUrl = resolvedUrl,
                    ResolutionMethod = "INTERNAL_BRIDGE",
                    Status = "COMPLETED",
                    Timestamp = DateTime.UtcNow
                });

                _logger.LogInformation(
                    "[KoreDoctor] Resolved {Rail}: {Original} -> {Resolved} (internal bridge)",
                    rail, diag.GatewayUrl, resolvedUrl);
            }

            return Task.CompletedTask;
        }

        private string DetermineOverallStatus(KoreDoctorDiagnosisResult result)
        {
            var allHealthy = result.GatewayDiagnostics.Values.All(g => g.IsHealthy);
            if (allHealthy) return "HEALTHY";

            var allOperational = result.GatewayDiagnostics.Values.All(g => g.IsOperational);
            if (allOperational) return "DEGRADED_OPERATIONAL";

            var anyOperational = result.GatewayDiagnostics.Values.Any(g => g.IsOperational);
            if (anyOperational) return "PARTIALLY_OPERATIONAL";

            return "CRITICAL";
        }

        private string DetermineRecommendedAction(KoreDoctorDiagnosisResult result)
        {
            if (result.OverallStatus == "HEALTHY")
                return "NO_ACTION_REQUIRED";

            var unhealthyGateways = result.GatewayDiagnostics.Values.Where(g => !g.IsHealthy).ToList();
            var dnsFailures = unhealthyGateways.Where(g => g.DnsResolution.ErrorCode == "NXDOMAIN").ToList();

            if (dnsFailures.Any())
            {
                var hasSponsoringBank = result.SponsoringBankDiagnostics.Any(s => s.IsReachable);
                if (hasSponsoringBank)
                    return "ROUTE_THROUGH_SPONSORING_BANK";

                return "DEPLOY_INTERNAL_BRIDGE";
            }

            var tcpFailures = unhealthyGateways.Where(g => !g.TcpConnectivity.Success).ToList();
            if (tcpFailures.Any())
                return "CHECK_NETWORK_EGRESS_RULES";

            var tlsFailures = unhealthyGateways.Where(g => !g.TlsHandshake.Success).ToList();
            if (tlsFailures.Any())
                return "UPDATE_TLS_CERTIFICATES";

            return "INVESTIGATE_HTTP_ERRORS";
        }

        private static string GenerateHex(int length)
        {
            var bytes = new byte[(length + 1) / 2];
            using (var rng = RandomNumberGenerator.Create())
            {
                rng.GetBytes(bytes);
            }
            return BitConverter.ToString(bytes).Replace("-", "")[..length].ToUpper();
        }
    }

    public interface IKoreDoctorGatewayResolver
    {
        string ResolveGatewayUrl(string rail);
        void SetGatewayOverride(string rail, string url, string method);
        void ClearGatewayOverride(string rail);
        void ClearAllOverrides();
        KoreDoctorGatewayState GetCurrentState();
    }

    public class KoreDoctorGatewayResolver : IKoreDoctorGatewayResolver
    {
        private readonly ILogger<KoreDoctorGatewayResolver> _logger;
        private readonly FabricDbContext _db;

        private static readonly Dictionary<string, string> _defaultGateways = new()
        {
            ["SAMOS"] = "https://samos.resbank.co.za/api/v1/settlement",
            ["EFT"] = "https://eft.bankservafrica.com/api/v1/clearing",
            ["RTC"] = "https://rtc.bankservafrica.com/api/v1/instant",
            ["PayShap"] = "https://payshap.bankservafrica.com/api/v1/rapid",
            ["SASWITCH"] = "https://saswitch.bankservafrica.com/api/v1/switch"
        };

        public KoreDoctorGatewayResolver(ILogger<KoreDoctorGatewayResolver> logger, FabricDbContext db)
        {
            _logger = logger;
            _db = db;
        }

        public string ResolveGatewayUrl(string rail)
        {
            var entity = _db.GatewayOverrides.AsNoTracking().FirstOrDefault(e => e.Rail == rail);
            if (entity != null)
            {
                _logger.LogDebug(
                    "[GatewayResolver] Using override for {Rail}: {Url} (via {Method})",
                    rail, entity.Url, entity.Method);
                return entity.Url;
            }

            return _defaultGateways.TryGetValue(rail, out var defaultUrl)
                ? defaultUrl
                : throw new ArgumentException($"Unknown rail: {rail}");
        }

        public void SetGatewayOverride(string rail, string url, string method)
        {
            var existing = _db.GatewayOverrides.FirstOrDefault(e => e.Rail == rail);
            if (existing != null)
            {
                existing.Url = url;
                existing.Method = method;
                existing.SetAt = DateTime.UtcNow;
            }
            else
            {
                _db.GatewayOverrides.Add(new GatewayOverrideEntity
                {
                    Rail = rail,
                    Url = url,
                    Method = method,
                    SetAt = DateTime.UtcNow
                });
            }
            _db.SaveChanges();

            _logger.LogInformation(
                "[GatewayResolver] Override set for {Rail}: {Url} (method: {Method})",
                rail, url, method);
        }

        public void ClearGatewayOverride(string rail)
        {
            var existing = _db.GatewayOverrides.FirstOrDefault(e => e.Rail == rail);
            if (existing != null)
            {
                _db.GatewayOverrides.Remove(existing);
                _db.SaveChanges();
            }
            _logger.LogInformation("[GatewayResolver] Override cleared for {Rail}", rail);
        }

        public void ClearAllOverrides()
        {
            var all = _db.GatewayOverrides.ToList();
            _db.GatewayOverrides.RemoveRange(all);
            _db.SaveChanges();
            _logger.LogInformation("[GatewayResolver] All overrides cleared");
        }

        public KoreDoctorGatewayState GetCurrentState()
        {
            var overrides = _db.GatewayOverrides.AsNoTracking().ToList();
            return new KoreDoctorGatewayState
            {
                Mode = overrides.Any() ? "OVERRIDE" : "DEFAULT",
                Overrides = overrides.ToDictionary(
                    e => e.Rail,
                    e => new GatewayOverrideInfo
                    {
                        Url = e.Url,
                        Method = e.Method,
                        SetAt = e.SetAt
                    }),
                DefaultGateways = _defaultGateways
            };
        }
    }

    #region KoreDoctor Models

    public class GatewayDiagnosticTarget
    {
        public string Rail { get; set; } = string.Empty;
        public string Hostname { get; set; } = string.Empty;
        public string FullUrl { get; set; } = string.Empty;
        public int Port { get; set; }
        public string Operator { get; set; } = string.Empty;
        public string Protocol { get; set; } = string.Empty;
    }

    public class GatewayDiagnostic
    {
        public string Rail { get; set; } = string.Empty;
        public string Hostname { get; set; } = string.Empty;
        public string GatewayUrl { get; set; } = string.Empty;
        public string Operator { get; set; } = string.Empty;
        public string Protocol { get; set; } = string.Empty;
        public DateTime DiagnosedAt { get; set; }
        public long DiagnosisDurationMs { get; set; }
        public bool IsHealthy { get; set; }
        public bool IsOperational { get; set; }
        public DiagnosticCheck DnsResolution { get; set; } = new();
        public DiagnosticCheck TcpConnectivity { get; set; } = new();
        public DiagnosticCheck TlsHandshake { get; set; } = new();
        public DiagnosticCheck HttpReachability { get; set; } = new();
        public string? ResolvedUrl { get; set; }
        public bool UsingOverride { get; set; }
        public DiagnosticCheck? OverrideHttpReachability { get; set; }
    }

    public class DiagnosticCheck
    {
        public string CheckName { get; set; } = string.Empty;
        public string Target { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string Detail { get; set; } = string.Empty;
        public string? ErrorCode { get; set; }
        public long DurationMs { get; set; }
        public int? HttpStatusCode { get; set; }
    }

    public class EnvironmentCheck
    {
        public string CheckName { get; set; } = string.Empty;
        public bool IsPresent { get; set; }
        public string Detail { get; set; } = string.Empty;
    }

    public class SponsoringBankDiagnostic
    {
        public string Endpoint { get; set; } = string.Empty;
        public string Bank { get; set; } = string.Empty;
        public bool IsReachable { get; set; }
        public int? HttpStatusCode { get; set; }
        public string Detail { get; set; } = string.Empty;
        public long LatencyMs { get; set; }
        public DateTime TestedAt { get; set; }
    }

    public class KoreDoctorDiagnosisResult
    {
        public string DiagnosisId { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public string OverallStatus { get; set; } = string.Empty;
        public string RecommendedAction { get; set; } = string.Empty;
        public Dictionary<string, GatewayDiagnostic> GatewayDiagnostics { get; set; } = new();
        public List<SponsoringBankDiagnostic> SponsoringBankDiagnostics { get; set; } = new();
        public List<EnvironmentCheck> EnvironmentChecks { get; set; } = new();
        public bool ResolutionApplied { get; set; }
        public string? ResolutionId { get; set; }
        public bool? ResolutionSuccess { get; set; }
        public string? PostResolutionStatus { get; set; }
        public Dictionary<string, GatewayDiagnostic>? PostResolutionDiagnostics { get; set; }
    }

    public class KoreDoctorResolutionResult
    {
        public string ResolutionId { get; set; } = string.Empty;
        public string DiagnosisId { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public bool Success { get; set; }
        public List<ResolutionAction> Actions { get; set; } = new();
    }

    public class ResolutionAction
    {
        public string ActionType { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string? Rail { get; set; }
        public string? OriginalUrl { get; set; }
        public string? ResolvedUrl { get; set; }
        public string? ResolutionMethod { get; set; }
        public string Status { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    public class KoreDoctorGatewayState
    {
        public string Mode { get; set; } = string.Empty;
        public Dictionary<string, GatewayOverrideInfo> Overrides { get; set; } = new();
        public Dictionary<string, string> DefaultGateways { get; set; } = new();
    }

    public class GatewayOverrideInfo
    {
        public string Url { get; set; } = string.Empty;
        public string Method { get; set; } = string.Empty;
        public DateTime SetAt { get; set; }
    }

    public class GatewayOverride
    {
        public string Rail { get; set; } = string.Empty;
        public string Url { get; set; } = string.Empty;
        public string Method { get; set; } = string.Empty;
        public DateTime SetAt { get; set; }
    }

    #endregion
}
