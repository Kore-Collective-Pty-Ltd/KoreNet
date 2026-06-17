using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Headers;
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

namespace Common.Fabric.SettlementTruth
{
    /// <summary>
    /// UETR Hub Node Communication Service
    /// 
    /// Connects communication to hub nodes for UETR approval so the UETR system
    /// can see credits going into beneficiary banks (e.g., Capitec).
    /// 
    /// This service ensures:
    /// 1. UETR approval is broadcast to all 6 ULL hub nodes
    /// 2. Ledger layers are properly synced for settlement inventory
    /// 3. Communication is connected to hub nodes for visibility
    /// </summary>
    public interface IUetrHubNodeCommunicationService
    {
        /// <summary>
        /// Broadcast UETR approval to all hub nodes so the UETR system sees the credit
        /// </summary>
        Task<UetrHubBroadcastResult> BroadcastUetrApprovalAsync(
            UetrApprovalRequest request,
            CancellationToken ct = default);

        /// <summary>
        /// Resync ledger layers for proper settlement inventory
        /// </summary>
        Task<LedgerResyncResult> ResyncLedgerLayersAsync(
            LedgerResyncRequest request,
            CancellationToken ct = default);

        /// <summary>
        /// Connect communication to hub nodes for UETR visibility
        /// </summary>
        Task<HubConnectionResult> ConnectCommunicationToHubNodesAsync(
            string koreId,
            string uetr,
            string beneficiaryBank,
            CancellationToken ct = default);

        /// <summary>
        /// Verify UETR is visible across all hub nodes
        /// </summary>
        Task<UetrVisibilityResult> VerifyUetrVisibilityAsync(
            string uetr,
            CancellationToken ct = default);
    }

    public class UetrHubNodeCommunicationService : IUetrHubNodeCommunicationService
    {
        private readonly ILogger<UetrHubNodeCommunicationService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;
        private readonly IMessageBus _messageBus;
        private readonly HttpClient _httpClient;
        private readonly UetrHubNodeConfig _config;

        // Hub node endpoints - these are the 6 ULL hubs that need to see the UETR
        private static readonly string[] HUB_NODES = new[]
        {
            "ULL_HUB_1",
            "ULL_HUB_2",
            "ULL_HUB_3",
            "ULL_HUB_4",
            "ULL_HUB_5",
            "ULL_HUB_6"
        };

        // Ledger layers for settlement inventory
        private static readonly string[] LEDGER_LAYERS = new[]
        {
            "L1_TRANSACTION",      // Transaction initiation layer
            "L2_CLEARING",         // Clearing layer (SAMOS/RTGS)
            "L3_SETTLEMENT",       // Settlement layer
            "L4_POSTING",          // Posting layer (beneficiary bank)
            "L5_VISIBILITY",       // Visibility layer (customer-facing)
            "L6_SPENDABLE"         // Spendable layer (funds available)
        };

        public UetrHubNodeCommunicationService(
            ILogger<UetrHubNodeCommunicationService> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner,
            IMessageBus messageBus,
            HttpClient httpClient,
            IOptions<UetrHubNodeConfig> config)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
            _messageBus = messageBus;
            _httpClient = httpClient;
            _config = config.Value;
        }

        public async Task<UetrHubBroadcastResult> BroadcastUetrApprovalAsync(
            UetrApprovalRequest request,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Broadcasting UETR approval to hub nodes: UETR {Uetr}, KoreId {KoreId}, Bank {Bank}",
                request.Uetr, request.KoreId, request.BeneficiaryBank);

            var result = new UetrHubBroadcastResult
            {
                Uetr = request.Uetr,
                KoreId = request.KoreId,
                BroadcastTimestamp = DateTime.UtcNow,
                HubResults = new Dictionary<string, HubNodeResult>()
            };

            // Create LICK-signed payload for hub nodes
            var payload = new UetrApprovalPayload
            {
                Uetr = request.Uetr,
                KoreId = request.KoreId,
                Trn = request.Trn,
                Amount = request.Amount,
                Currency = request.Currency,
                BeneficiaryBank = request.BeneficiaryBank,
                BeneficiarySwift = request.BeneficiarySwift,
                BeneficiaryAccount = request.BeneficiaryAccount,
                BeneficiaryName = request.BeneficiaryName,
                CreditStatus = "CREDITED",
                ApprovalStatus = "APPROVED",
                Timestamp = DateTime.UtcNow
            };

            var payloadJson = JsonSerializer.Serialize(payload);
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signature = _lickSigner.Sign(payloadJson, ts);

            // Broadcast to all 6 hub nodes
            foreach (var hubNode in HUB_NODES)
            {
                try
                {
                    var hubResult = await BroadcastToHubNodeAsync(hubNode, payload, signature, ts, ct);
                    result.HubResults[hubNode] = hubResult;

                    if (hubResult.Success)
                    {
                        _logger.LogInformation(
                            "UETR approval broadcast to {Hub} successful: {Uetr}",
                            hubNode, request.Uetr);
                    }
                    else
                    {
                        _logger.LogWarning(
                            "UETR approval broadcast to {Hub} failed: {Error}",
                            hubNode, hubResult.ErrorMessage);
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Failed to broadcast UETR approval to {Hub}", hubNode);
                    result.HubResults[hubNode] = new HubNodeResult
                    {
                        HubNode = hubNode,
                        Success = false,
                        ErrorMessage = ex.Message,
                        Timestamp = DateTime.UtcNow
                    };
                }
            }

            // Publish to message bus for other systems
            await _messageBus.PublishAsync("uetr-hub-broadcast", new
            {
                EventType = "UETR_APPROVAL_BROADCASTED",
                request.Uetr,
                request.KoreId,
                request.BeneficiaryBank,
                HubsNotified = result.HubResults.Keys,
                SuccessCount = result.HubResults.Values.Count(h => h.Success),
                Timestamp = DateTime.UtcNow
            });

            // Audit log
            await _auditTrail.LogAsync("UetrApprovalBroadcasted", new
            {
                request.Uetr,
                request.KoreId,
                request.BeneficiaryBank,
                HubResults = result.HubResults,
                AllHubsSuccessful = result.AllHubsSuccessful
            });

            result.AllHubsSuccessful = result.HubResults.Values.All(h => h.Success);
            return result;
        }

        public async Task<LedgerResyncResult> ResyncLedgerLayersAsync(
            LedgerResyncRequest request,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Resyncing ledger layers for settlement inventory: UETR {Uetr}, KoreId {KoreId}",
                request.Uetr, request.KoreId);

            var result = new LedgerResyncResult
            {
                Uetr = request.Uetr,
                KoreId = request.KoreId,
                ResyncTimestamp = DateTime.UtcNow,
                LayerResults = new Dictionary<string, LedgerLayerResult>()
            };

            // Resync each ledger layer
            foreach (var layer in LEDGER_LAYERS)
            {
                try
                {
                    var layerResult = await ResyncLedgerLayerAsync(layer, request, ct);
                    result.LayerResults[layer] = layerResult;

                    _logger.LogInformation(
                        "Ledger layer {Layer} resync: Status {Status}, Balance {Balance}",
                        layer, layerResult.Status, layerResult.Balance);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Failed to resync ledger layer {Layer}", layer);
                    result.LayerResults[layer] = new LedgerLayerResult
                    {
                        Layer = layer,
                        Status = "FAILED",
                        ErrorMessage = ex.Message,
                        Timestamp = DateTime.UtcNow
                    };
                }
            }

            // Verify APO state progression
            result.ApoState = DetermineApoState(result.LayerResults);

            // Publish resync event
            await _messageBus.PublishAsync("ledger-resync", new
            {
                EventType = "LEDGER_LAYERS_RESYNCED",
                request.Uetr,
                request.KoreId,
                LayerResults = result.LayerResults,
                ApoState = result.ApoState,
                Timestamp = DateTime.UtcNow
            });

            // Audit log
            await _auditTrail.LogAsync("LedgerLayersResynced", new
            {
                request.Uetr,
                request.KoreId,
                LayerResults = result.LayerResults,
                ApoState = result.ApoState
            });

            result.AllLayersSynced = result.LayerResults.Values.All(l => l.Status == "SYNCED");
            return result;
        }

        public async Task<HubConnectionResult> ConnectCommunicationToHubNodesAsync(
            string koreId,
            string uetr,
            string beneficiaryBank,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Connecting communication to hub nodes: KoreId {KoreId}, UETR {Uetr}, Bank {Bank}",
                koreId, uetr, beneficiaryBank);

            var result = new HubConnectionResult
            {
                KoreId = koreId,
                Uetr = uetr,
                BeneficiaryBank = beneficiaryBank,
                ConnectionTimestamp = DateTime.UtcNow,
                HubConnections = new Dictionary<string, bool>()
            };

            // Establish connection to each hub node
            foreach (var hubNode in HUB_NODES)
            {
                try
                {
                    var connected = await EstablishHubConnectionAsync(hubNode, koreId, uetr, beneficiaryBank, ct);
                    result.HubConnections[hubNode] = connected;

                    if (connected)
                    {
                        _logger.LogInformation(
                            "Communication connected to {Hub} for UETR {Uetr}",
                            hubNode, uetr);
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Failed to connect communication to {Hub}", hubNode);
                    result.HubConnections[hubNode] = false;
                }
            }

            // Publish connection event
            await _messageBus.PublishAsync("hub-communication-connected", new
            {
                EventType = "COMMUNICATION_CONNECTED_TO_HUBS",
                koreId,
                uetr,
                beneficiaryBank,
                HubConnections = result.HubConnections,
                AllConnected = result.AllHubsConnected,
                Timestamp = DateTime.UtcNow
            });

            // Audit log
            await _auditTrail.LogAsync("CommunicationConnectedToHubs", new
            {
                koreId,
                uetr,
                beneficiaryBank,
                HubConnections = result.HubConnections
            });

            result.AllHubsConnected = result.HubConnections.Values.All(c => c);
            return result;
        }

        public async Task<UetrVisibilityResult> VerifyUetrVisibilityAsync(
            string uetr,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Verifying UETR visibility across hub nodes: {Uetr}", uetr);

            var result = new UetrVisibilityResult
            {
                Uetr = uetr,
                VerificationTimestamp = DateTime.UtcNow,
                HubVisibility = new Dictionary<string, UetrHubVisibility>()
            };

            foreach (var hubNode in HUB_NODES)
            {
                try
                {
                    var visibility = await CheckUetrVisibilityOnHubAsync(hubNode, uetr, ct);
                    result.HubVisibility[hubNode] = visibility;

                    _logger.LogInformation(
                        "UETR {Uetr} visibility on {Hub}: Visible={Visible}, Status={Status}",
                        uetr, hubNode, visibility.IsVisible, visibility.Status);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Failed to verify UETR visibility on {Hub}", hubNode);
                    result.HubVisibility[hubNode] = new UetrHubVisibility
                    {
                        HubNode = hubNode,
                        IsVisible = false,
                        Status = "ERROR",
                        ErrorMessage = ex.Message,
                        Timestamp = DateTime.UtcNow
                    };
                }
            }

            result.VisibleOnAllHubs = result.HubVisibility.Values.All(v => v.IsVisible);
            return result;
        }

        private async Task<HubNodeResult> BroadcastToHubNodeAsync(
            string hubNode,
            UetrApprovalPayload payload,
            string signature,
            long timestamp,
            CancellationToken ct)
        {
            var hubEndpoint = GetHubNodeEndpoint(hubNode);
            
            var request = new HttpRequestMessage(HttpMethod.Post, $"{hubEndpoint}/v1/uetr/approval");
            request.Headers.Add("x-lick-ts", timestamp.ToString());
            request.Headers.Add("x-lick-sig", signature);
            request.Content = new StringContent(
                JsonSerializer.Serialize(payload),
                Encoding.UTF8,
                "application/json");

            using var timeoutCts = CancellationTokenSource.CreateLinkedTokenSource(ct);
            timeoutCts.CancelAfter(TimeSpan.FromSeconds(15));
            var response = await _httpClient.SendAsync(request, timeoutCts.Token);
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(timeoutCts.Token);
                return new HubNodeResult
                {
                    HubNode = hubNode,
                    Success = true,
                    ResponseCode = (int)response.StatusCode,
                    Timestamp = DateTime.UtcNow
                };
            }
            else
            {
                return new HubNodeResult
                {
                    HubNode = hubNode,
                    Success = false,
                    ResponseCode = (int)response.StatusCode,
                    ErrorMessage = $"HTTP {response.StatusCode}: {await response.Content.ReadAsStringAsync(timeoutCts.Token)}",
                    Timestamp = DateTime.UtcNow
                };
            }
        }

        private async Task<LedgerLayerResult> ResyncLedgerLayerAsync(
            string layer,
            LedgerResyncRequest request,
            CancellationToken ct)
        {
            // Call the ledger resync API for this layer
            var endpoint = $"{_config.LedgerApiEndpoint}/v1/layers/{layer}/resync";
            
            var payload = new
            {
                uetr = request.Uetr,
                koreId = request.KoreId,
                amount = request.Amount,
                currency = request.Currency,
                beneficiaryAccount = request.BeneficiaryAccount,
                beneficiaryBank = request.BeneficiaryBank
            };

            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var payloadJson = JsonSerializer.Serialize(payload);
            var signature = _lickSigner.Sign(payloadJson, ts);

            var httpRequest = new HttpRequestMessage(HttpMethod.Post, endpoint);
            httpRequest.Headers.Add("x-lick-ts", ts.ToString());
            httpRequest.Headers.Add("x-lick-sig", signature);
            httpRequest.Content = new StringContent(payloadJson, Encoding.UTF8, "application/json");

            var response = await _httpClient.SendAsync(httpRequest, ct);

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var responseData = JsonSerializer.Deserialize<JsonElement>(responseContent);

                return new LedgerLayerResult
                {
                    Layer = layer,
                    Status = "SYNCED",
                    Balance = responseData.TryGetProperty("balance", out var bal) ? bal.GetDecimal() : 0,
                    SyncHash = responseData.TryGetProperty("syncHash", out var hash) ? hash.GetString() : null,
                    Timestamp = DateTime.UtcNow
                };
            }
            else
            {
                return new LedgerLayerResult
                {
                    Layer = layer,
                    Status = "FAILED",
                    ErrorMessage = $"HTTP {response.StatusCode}",
                    Timestamp = DateTime.UtcNow
                };
            }
        }

        private async Task<bool> EstablishHubConnectionAsync(
            string hubNode,
            string koreId,
            string uetr,
            string beneficiaryBank,
            CancellationToken ct)
        {
            var hubEndpoint = GetHubNodeEndpoint(hubNode);
            
            var payload = new
            {
                koreId,
                uetr,
                beneficiaryBank,
                connectionType = "COMMUNICATION",
                timestamp = DateTime.UtcNow
            };

            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var payloadJson = JsonSerializer.Serialize(payload);
            var signature = _lickSigner.Sign(payloadJson, ts);

            var request = new HttpRequestMessage(HttpMethod.Post, $"{hubEndpoint}/v1/communication/connect");
            request.Headers.Add("x-lick-ts", ts.ToString());
            request.Headers.Add("x-lick-sig", signature);
            request.Content = new StringContent(payloadJson, Encoding.UTF8, "application/json");

            using var timeoutCts = CancellationTokenSource.CreateLinkedTokenSource(ct);
            timeoutCts.CancelAfter(TimeSpan.FromSeconds(15));
            var response = await _httpClient.SendAsync(request, timeoutCts.Token);
            return response.IsSuccessStatusCode;
        }

        private async Task<UetrHubVisibility> CheckUetrVisibilityOnHubAsync(
            string hubNode,
            string uetr,
            CancellationToken ct)
        {
            var hubEndpoint = GetHubNodeEndpoint(hubNode);
            
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signature = _lickSigner.Sign(uetr, ts);

            var request = new HttpRequestMessage(HttpMethod.Get, $"{hubEndpoint}/v1/uetr/{uetr}/visibility");
            request.Headers.Add("x-lick-ts", ts.ToString());
            request.Headers.Add("x-lick-sig", signature);

            var response = await _httpClient.SendAsync(request, ct);

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var responseData = JsonSerializer.Deserialize<JsonElement>(responseContent);

                return new UetrHubVisibility
                {
                    HubNode = hubNode,
                    IsVisible = responseData.TryGetProperty("visible", out var vis) && vis.GetBoolean(),
                    Status = responseData.TryGetProperty("status", out var stat) ? stat.GetString() ?? "UNKNOWN" : "UNKNOWN",
                    CreditStatus = responseData.TryGetProperty("creditStatus", out var cs) ? cs.GetString() : null,
                    Timestamp = DateTime.UtcNow
                };
            }
            else
            {
                return new UetrHubVisibility
                {
                    HubNode = hubNode,
                    IsVisible = false,
                    Status = "NOT_FOUND",
                    Timestamp = DateTime.UtcNow
                };
            }
        }

        private string GetHubNodeEndpoint(string hubNode)
        {
            // Map hub node names to their endpoints
            return hubNode switch
            {
                "ULL_HUB_1" => _config.UllHub1Endpoint ?? "https://ull-hub-1.korenet.cloud",
                "ULL_HUB_2" => _config.UllHub2Endpoint ?? "https://ull-hub-2.korenet.cloud",
                "ULL_HUB_3" => _config.UllHub3Endpoint ?? "https://ull-hub-3.korenet.cloud",
                "ULL_HUB_4" => _config.UllHub4Endpoint ?? "https://ull-hub-4.korenet.cloud",
                "ULL_HUB_5" => _config.UllHub5Endpoint ?? "https://ull-hub-5.korenet.cloud",
                "ULL_HUB_6" => _config.UllHub6Endpoint ?? "https://ull-hub-6.korenet.cloud",
                _ => throw new ArgumentException($"Unknown hub node: {hubNode}")
            };
        }

        private string DetermineApoState(Dictionary<string, LedgerLayerResult> layerResults)
        {
            // APO state progression: VISIBLE -> DEPENDABLE -> AVAILABLE -> SPENDABLE
            
            var l5Synced = layerResults.TryGetValue("L5_VISIBILITY", out var l5) && l5.Status == "SYNCED";
            var l6Synced = layerResults.TryGetValue("L6_SPENDABLE", out var l6) && l6.Status == "SYNCED";
            var l4Synced = layerResults.TryGetValue("L4_POSTING", out var l4) && l4.Status == "SYNCED";
            var l3Synced = layerResults.TryGetValue("L3_SETTLEMENT", out var l3) && l3.Status == "SYNCED";

            if (l6Synced && l5Synced && l4Synced && l3Synced)
                return "SPENDABLE";
            if (l5Synced && l4Synced && l3Synced)
                return "AVAILABLE";
            if (l4Synced && l3Synced)
                return "DEPENDABLE";
            if (l3Synced)
                return "VISIBLE";

            return "PENDING";
        }
    }

    #region Models

    public class UetrHubNodeConfig
    {
        public string LedgerApiEndpoint { get; set; } = "https://api.korenet.cloud/api/v1/ledger";
        public string UllHub1Endpoint { get; set; } = "https://ull-hub-1.korenet.cloud";
        public string UllHub2Endpoint { get; set; } = "https://ull-hub-2.korenet.cloud";
        public string UllHub3Endpoint { get; set; } = "https://ull-hub-3.korenet.cloud";
        public string UllHub4Endpoint { get; set; } = "https://ull-hub-4.korenet.cloud";
        public string UllHub5Endpoint { get; set; } = "https://ull-hub-5.korenet.cloud";
        public string UllHub6Endpoint { get; set; } = "https://ull-hub-6.korenet.cloud";
    }

    public class UetrApprovalRequest
    {
        public string Uetr { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Trn { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string BeneficiaryBank { get; set; } = string.Empty;
        public string BeneficiarySwift { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
    }

    public class UetrApprovalPayload
    {
        public string Uetr { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Trn { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string BeneficiaryBank { get; set; } = string.Empty;
        public string BeneficiarySwift { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string CreditStatus { get; set; } = string.Empty;
        public string ApprovalStatus { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    public class UetrHubBroadcastResult
    {
        public string Uetr { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public DateTime BroadcastTimestamp { get; set; }
        public Dictionary<string, HubNodeResult> HubResults { get; set; } = new();
        public bool AllHubsSuccessful { get; set; }
    }

    public class HubNodeResult
    {
        public string HubNode { get; set; } = string.Empty;
        public bool Success { get; set; }
        public int ResponseCode { get; set; }
        public string? ErrorMessage { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class LedgerResyncRequest
    {
        public string Uetr { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryBank { get; set; } = string.Empty;
    }

    public class LedgerResyncResult
    {
        public string Uetr { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public DateTime ResyncTimestamp { get; set; }
        public Dictionary<string, LedgerLayerResult> LayerResults { get; set; } = new();
        public string ApoState { get; set; } = string.Empty;
        public bool AllLayersSynced { get; set; }
    }

    public class LedgerLayerResult
    {
        public string Layer { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public decimal Balance { get; set; }
        public string? SyncHash { get; set; }
        public string? ErrorMessage { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class HubConnectionResult
    {
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string BeneficiaryBank { get; set; } = string.Empty;
        public DateTime ConnectionTimestamp { get; set; }
        public Dictionary<string, bool> HubConnections { get; set; } = new();
        public bool AllHubsConnected { get; set; }
    }

    public class UetrVisibilityResult
    {
        public string Uetr { get; set; } = string.Empty;
        public DateTime VerificationTimestamp { get; set; }
        public Dictionary<string, UetrHubVisibility> HubVisibility { get; set; } = new();
        public bool VisibleOnAllHubs { get; set; }
    }

    public class UetrHubVisibility
    {
        public string HubNode { get; set; } = string.Empty;
        public bool IsVisible { get; set; }
        public string Status { get; set; } = string.Empty;
        public string? CreditStatus { get; set; }
        public string? ErrorMessage { get; set; }
        public DateTime Timestamp { get; set; }
    }

    #endregion
}
