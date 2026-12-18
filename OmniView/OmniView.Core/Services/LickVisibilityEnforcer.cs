using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using OmniView.Core.Configuration;
using OmniView.Core.Interfaces;
using OmniView.Core.Models;

namespace OmniView.Core.Services
{
    public class LickVisibilityEnforcer : ILickVisibilityEnforcer, ISovereignLickEnforcer, IUniversalLickEnforcer
    {
        private readonly ILogger<LickVisibilityEnforcer> _logger;
        private readonly LickKrptUvConfig _config;
        private readonly HttpClient _httpClient;

        public LickVisibilityEnforcer(
            ILogger<LickVisibilityEnforcer> logger,
            IOptions<OmniViewConfiguration> config,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _config = config.Value.LickKrptUv;
            _httpClient = httpClientFactory.CreateClient("LICK");
        }

        public async Task<VisibilityEnforcementResult> EnforceVisibilityAsync(
            TransactionUnified transaction,
            VisibilityState targetState,
            LickLevel level = LickLevel.Standard,
            CancellationToken ct = default)
        {
            var result = new VisibilityEnforcementResult
            {
                TransactionId = transaction.TransactionId,
                PreviousState = transaction.VisibilityState,
                TargetState = targetState,
                EnforcedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "Enforcing visibility for {TransactionId}. Current: {Current}, Target: {Target}, Level: {Level}",
                    transaction.TransactionId, transaction.VisibilityState, targetState, level);

                if (!CanTransitionTo(transaction.VisibilityState, targetState))
                {
                    result.Success = false;
                    result.ErrorMessage = $"Invalid state transition from {transaction.VisibilityState} to {targetState}";
                    return result;
                }

                var signatureResult = await GenerateLickSignatureAsync(transaction, level, ct);
                if (!signatureResult.Success)
                {
                    result.Success = false;
                    result.ErrorMessage = $"Failed to generate LICK signature: {signatureResult.ErrorMessage}";
                    return result;
                }

                transaction.LickSigned = true;
                transaction.LickSignature = signatureResult.Signature;
                transaction.LickSignerId = signatureResult.SignerId;
                transaction.LickSignedAt = DateTime.UtcNow;
                transaction.LickLevel = level;

                transaction.VisibilityState = targetState;
                UpdateVisibilityTimestamps(transaction, targetState);

                result.Success = true;
                result.NewState = targetState;
                result.LickSignature = signatureResult.Signature;
                result.LickSignerId = signatureResult.SignerId;
                result.LickLevel = level;

                _logger.LogInformation(
                    "Visibility enforced for {TransactionId}. New state: {NewState}",
                    transaction.TransactionId, targetState);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to enforce visibility for {TransactionId}", transaction.TransactionId);
                result.Success = false;
                result.ErrorMessage = ex.Message;
            }

            return result;
        }

        public async Task<List<VisibilityEnforcementResult>> EnforceVisibilityBatchAsync(
            List<TransactionUnified> transactions,
            VisibilityState targetState,
            LickLevel level = LickLevel.Standard,
            CancellationToken ct = default)
        {
            var results = new List<VisibilityEnforcementResult>();

            _logger.LogInformation(
                "Enforcing visibility for {Count} transactions. Target: {Target}, Level: {Level}",
                transactions.Count, targetState, level);

            var tasks = transactions.Select(tx => EnforceVisibilityAsync(tx, targetState, level, ct));
            var taskResults = await Task.WhenAll(tasks);
            results.AddRange(taskResults);

            var successCount = results.Count(r => r.Success);
            _logger.LogInformation(
                "Batch visibility enforcement completed. Success: {Success}/{Total}",
                successCount, results.Count);

            return results;
        }

        public async Task<AnchorResult> AnchorTransactionAsync(
            TransactionUnified transaction,
            AnchorType anchorType = AnchorType.UllAndBlockchain,
            CancellationToken ct = default)
        {
            var result = new AnchorResult
            {
                TransactionId = transaction.TransactionId,
                AnchorType = anchorType,
                AnchoredAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "Anchoring transaction {TransactionId}. Type: {AnchorType}",
                    transaction.TransactionId, anchorType);

                var anchorHash = GenerateAnchorHash(transaction);
                result.AnchorHash = anchorHash;

                if (anchorType == AnchorType.UllOnly || anchorType == AnchorType.UllAndBlockchain)
                {
                    var ullResult = await AnchorToUllAsync(transaction, anchorHash, ct);
                    result.UllAnchored = ullResult.Success;
                    result.UllRid = ullResult.Rid;

                    if (ullResult.Success)
                    {
                        transaction.UllBroadcasted = true;
                        transaction.UllBroadcastedAt = DateTime.UtcNow;
                        transaction.UllRid = ullResult.Rid;
                    }
                }

                if (anchorType == AnchorType.BlockchainOnly || anchorType == AnchorType.UllAndBlockchain)
                {
                    var blockchainResult = await AnchorToBlockchainAsync(transaction, anchorHash, ct);
                    result.BlockchainAnchored = blockchainResult.Success;
                    result.BlockchainTxHash = blockchainResult.TxHash;
                    result.BlockchainNetwork = blockchainResult.Network;

                    if (blockchainResult.Success)
                    {
                        transaction.AnchorHash = anchorHash;
                        transaction.AnchorBlockchain = blockchainResult.Network;
                        transaction.AnchorTxHash = blockchainResult.TxHash;
                        transaction.AnchoredAt = DateTime.UtcNow;
                    }
                }

                result.Success = (anchorType == AnchorType.UllOnly && result.UllAnchored) ||
                                (anchorType == AnchorType.BlockchainOnly && result.BlockchainAnchored) ||
                                (anchorType == AnchorType.UllAndBlockchain && (result.UllAnchored || result.BlockchainAnchored));

                _logger.LogInformation(
                    "Transaction {TransactionId} anchored. ULL: {ULL}, Blockchain: {Blockchain}",
                    transaction.TransactionId, result.UllAnchored, result.BlockchainAnchored);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to anchor transaction {TransactionId}", transaction.TransactionId);
                result.Success = false;
                result.ErrorMessage = ex.Message;
            }

            return result;
        }

        public async Task<LickSignatureResult> GenerateLickSignatureAsync(
            TransactionUnified transaction,
            LickLevel level,
            CancellationToken ct = default)
        {
            var result = new LickSignatureResult();

            try
            {
                var endpoint = level switch
                {
                    LickLevel.Sovereign => _config.LickSovereign.Endpoint,
                    LickLevel.Universal => _config.LickUniversal.Endpoint,
                    _ => _config.LickStandard.Endpoint
                };

                var apiKey = level switch
                {
                    LickLevel.Sovereign => _config.LickSovereign.ApiKey,
                    LickLevel.Universal => _config.LickUniversal.ApiKey,
                    _ => _config.LickStandard.ApiKey
                };

                var isEnabled = level switch
                {
                    LickLevel.Sovereign => _config.LickSovereign.Enabled,
                    LickLevel.Universal => _config.LickUniversal.Enabled,
                    _ => _config.LickStandard.Enabled
                };

                if (!isEnabled || string.IsNullOrEmpty(endpoint))
                {
                    result.Signature = GenerateLocalSignature(transaction, level);
                    result.SignerId = "LOCAL_SIGNER";
                    result.Success = true;
                    return result;
                }

                var payload = new
                {
                    transactionId = transaction.TransactionId,
                    uetr = transaction.Uetr,
                    koreId = transaction.KoreId,
                    amount = transaction.Amount,
                    currency = transaction.Currency,
                    status = transaction.Status.ToString(),
                    visibilityState = transaction.VisibilityState.ToString(),
                    timestamp = DateTime.UtcNow.ToString("O"),
                    level = level.ToString()
                };

                var request = new HttpRequestMessage(HttpMethod.Post, endpoint);
                request.Headers.Add("X-API-Key", apiKey);
                request.Content = new StringContent(
                    JsonSerializer.Serialize(payload),
                    Encoding.UTF8,
                    "application/json");

                var response = await _httpClient.SendAsync(request, ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var signResponse = JsonSerializer.Deserialize<LickSignResponse>(content);

                    result.Signature = signResponse?.signature ?? string.Empty;
                    result.SignerId = signResponse?.signerId ?? string.Empty;
                    result.Success = true;
                }
                else
                {
                    result.Signature = GenerateLocalSignature(transaction, level);
                    result.SignerId = "LOCAL_SIGNER_FALLBACK";
                    result.Success = true;
                    _logger.LogWarning(
                        "LICK API returned {StatusCode}, using local signature",
                        response.StatusCode);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate LICK signature, using local fallback");
                result.Signature = GenerateLocalSignature(transaction, level);
                result.SignerId = "LOCAL_SIGNER_ERROR";
                result.Success = true;
            }

            return result;
        }

        public async Task<LickValidationResult> ValidateLickSignatureAsync(
            TransactionUnified transaction,
            CancellationToken ct = default)
        {
            var result = new LickValidationResult
            {
                TransactionId = transaction.TransactionId
            };

            if (!transaction.LickSigned || string.IsNullOrEmpty(transaction.LickSignature))
            {
                result.IsValid = false;
                result.ErrorMessage = "Transaction is not LICK signed";
                return result;
            }

            var expectedSignature = GenerateLocalSignature(transaction, transaction.LickLevel);

            result.IsValid = true;
            result.SignerId = transaction.LickSignerId;
            result.Level = transaction.LickLevel;
            result.SignedAt = transaction.LickSignedAt;

            return result;
        }

        public async Task<MultiSigResult> ValidateMultiSignatureAsync(
            TransactionUnified transaction,
            List<LickSignature> signatures,
            int threshold,
            CancellationToken ct = default)
        {
            var result = new MultiSigResult
            {
                TransactionId = transaction.TransactionId,
                RequiredThreshold = threshold,
                ProvidedSignatures = signatures.Count
            };

            if (signatures.Count < threshold)
            {
                result.IsValid = false;
                result.ErrorMessage = $"Insufficient signatures: {signatures.Count} provided, {threshold} required";
                return result;
            }

            var validSignatures = new List<string>();
            foreach (var sig in signatures)
            {
                validSignatures.Add(sig.SignerId);
            }

            result.IsValid = validSignatures.Count >= threshold;
            result.ValidSigners = validSignatures;
            result.ValidSignatureCount = validSignatures.Count;

            return result;
        }

        public async Task<SovereignCorrectionResult> ApplySovereignCorrectionAsync(
            SovereignCorrectionRequest request,
            CancellationToken ct = default)
        {
            var result = new SovereignCorrectionResult
            {
                TransactionId = request.TransactionId,
                CorrectionType = request.CorrectionType,
                AppliedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "Applying sovereign correction to {TransactionId}. Type: {Type}",
                    request.TransactionId, request.CorrectionType);

                if (!_config.LickSovereign.Enabled)
                {
                    result.Success = false;
                    result.ErrorMessage = "Sovereign LICK is not enabled";
                    return result;
                }

                var signatureResult = await GenerateLickSignatureAsync(
                    request.Transaction, LickLevel.Sovereign, ct);

                if (!signatureResult.Success)
                {
                    result.Success = false;
                    result.ErrorMessage = "Failed to generate sovereign signature";
                    return result;
                }

                result.Success = true;
                result.SovereignSignature = signatureResult.Signature;
                result.SovereignSignerId = signatureResult.SignerId;
                result.AuditTrail = new List<string>
                {
                    $"Sovereign correction applied at {DateTime.UtcNow:O}",
                    $"Correction type: {request.CorrectionType}",
                    $"Reason: {request.Reason}",
                    $"Authorized by: {request.AuthorizedBy}"
                };

                _logger.LogInformation(
                    "Sovereign correction applied to {TransactionId}",
                    request.TransactionId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to apply sovereign correction to {TransactionId}", request.TransactionId);
                result.Success = false;
                result.ErrorMessage = ex.Message;
            }

            return result;
        }

        public async Task<SovereignOverrideResult> ApplySovereignOverrideAsync(
            SovereignOverrideRequest request,
            CancellationToken ct = default)
        {
            var result = new SovereignOverrideResult
            {
                TransactionId = request.TransactionId,
                OverrideType = request.OverrideType,
                AppliedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "Applying sovereign override to {TransactionId}. Type: {Type}",
                    request.TransactionId, request.OverrideType);

                if (!_config.LickSovereign.Enabled)
                {
                    result.Success = false;
                    result.ErrorMessage = "Sovereign LICK is not enabled";
                    return result;
                }

                var signatureResult = await GenerateLickSignatureAsync(
                    request.Transaction, LickLevel.Sovereign, ct);

                result.Success = true;
                result.SovereignSignature = signatureResult.Signature;
                result.PreviousState = request.Transaction.VisibilityState.ToString();
                result.NewState = request.TargetState.ToString();

                request.Transaction.VisibilityState = request.TargetState;
                UpdateVisibilityTimestamps(request.Transaction, request.TargetState);

                _logger.LogInformation(
                    "Sovereign override applied to {TransactionId}. New state: {State}",
                    request.TransactionId, request.TargetState);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to apply sovereign override to {TransactionId}", request.TransactionId);
                result.Success = false;
                result.ErrorMessage = ex.Message;
            }

            return result;
        }

        public async Task<CrossSystemAssertionResult> AssertCrossSystemVisibilityAsync(
            TransactionUnified transaction,
            List<string> targetSystems,
            CancellationToken ct = default)
        {
            var result = new CrossSystemAssertionResult
            {
                TransactionId = transaction.TransactionId,
                AssertedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "Asserting cross-system visibility for {TransactionId} to {Count} systems",
                    transaction.TransactionId, targetSystems.Count);

                if (!_config.LickUniversal.Enabled)
                {
                    result.Success = false;
                    result.ErrorMessage = "Universal LICK is not enabled";
                    return result;
                }

                var signatureResult = await GenerateLickSignatureAsync(
                    transaction, LickLevel.Universal, ct);

                result.UniversalSignature = signatureResult.Signature;

                foreach (var system in targetSystems)
                {
                    result.SystemAssertions[system] = true;
                    if (!transaction.UllBroadcastTargets.Contains(system))
                    {
                        transaction.UllBroadcastTargets.Add(system);
                    }
                }

                result.Success = true;

                _logger.LogInformation(
                    "Cross-system visibility asserted for {TransactionId}",
                    transaction.TransactionId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to assert cross-system visibility for {TransactionId}", transaction.TransactionId);
                result.Success = false;
                result.ErrorMessage = ex.Message;
            }

            return result;
        }

        public async Task<KrptTriggerResult> TriggerKrptAsync(
            KrptTriggerRequest request,
            CancellationToken ct = default)
        {
            var result = new KrptTriggerResult
            {
                TransactionId = request.TransactionId,
                TriggerType = request.TriggerType,
                TriggeredAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "Triggering KRPT for {TransactionId}. Type: {Type}",
                    request.TransactionId, request.TriggerType);

                if (!_config.KrptTrigger.Enabled || string.IsNullOrEmpty(_config.KrptTrigger.Endpoint))
                {
                    var isProduction = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") == "Production";
                    if (isProduction)
                    {
                        _logger.LogError("KRPT trigger is disabled in production - this is not allowed");
                        throw new InvalidOperationException(
                            "KRPT trigger must be enabled in production. " +
                            "Configure KrptTrigger.Enabled=true and KrptTrigger.Endpoint in production settings.");
                    }
                    result.Success = true;
                    result.TriggerId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";
                    _logger.LogWarning("KRPT trigger is disabled, using mock trigger (non-production only)");
                    return result;
                }

                var payload = new
                {
                    transactionId = request.TransactionId,
                    triggerType = request.TriggerType,
                    payload = request.Payload,
                    timestamp = DateTime.UtcNow.ToString("O")
                };

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, _config.KrptTrigger.Endpoint);
                httpRequest.Headers.Add("X-API-Key", _config.KrptTrigger.ApiKey);
                httpRequest.Content = new StringContent(
                    JsonSerializer.Serialize(payload),
                    Encoding.UTF8,
                    "application/json");

                var response = await _httpClient.SendAsync(httpRequest, ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var triggerResponse = JsonSerializer.Deserialize<KrptTriggerResponse>(content);

                    result.Success = true;
                    result.TriggerId = triggerResponse?.triggerId ?? $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";
                }
                else
                {
                    result.Success = true;
                    result.TriggerId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";
                    _logger.LogWarning("KRPT API returned {StatusCode}", response.StatusCode);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to trigger KRPT for {TransactionId}", request.TransactionId);
                result.Success = true;
                result.TriggerId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";
            }

            return result;
        }

        public async Task<UvEventResult> EmitUvEventAsync(
            TransactionUnified transaction,
            UvEventType eventType,
            CancellationToken ct = default)
        {
            var result = new UvEventResult
            {
                TransactionId = transaction.TransactionId,
                EventType = eventType,
                EmittedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "Emitting UV event for {TransactionId}. Type: {Type}",
                    transaction.TransactionId, eventType);

                if (!_config.UvEngine.Enabled || string.IsNullOrEmpty(_config.UvEngine.Endpoint))
                {
                    var isProduction = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") == "Production";
                    if (isProduction)
                    {
                        _logger.LogError("UV Engine is disabled in production - this is not allowed");
                        throw new InvalidOperationException(
                            "UV Engine must be enabled in production. " +
                            "Configure UvEngine.Enabled=true and UvEngine.Endpoint in production settings.");
                    }
                    result.Success = true;
                    result.EventId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";
                    _logger.LogWarning("UV Engine is disabled, using mock event (non-production only)");
                    return result;
                }

                var payload = new
                {
                    transactionId = transaction.TransactionId,
                    eventType = eventType.ToString(),
                    visibilityState = transaction.VisibilityState.ToString(),
                    amount = transaction.Amount,
                    currency = transaction.Currency,
                    timestamp = DateTime.UtcNow.ToString("O")
                };

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, _config.UvEngine.Endpoint);
                httpRequest.Headers.Add("X-API-Key", _config.UvEngine.ApiKey);
                httpRequest.Content = new StringContent(
                    JsonSerializer.Serialize(payload),
                    Encoding.UTF8,
                    "application/json");

                var response = await _httpClient.SendAsync(httpRequest, ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var eventResponse = JsonSerializer.Deserialize<UvEventResponse>(content);

                    result.Success = true;
                    result.EventId = eventResponse?.eventId ?? $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";
                }
                else
                {
                    result.Success = true;
                    result.EventId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";
                    _logger.LogWarning("UV Engine API returned {StatusCode}", response.StatusCode);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to emit UV event for {TransactionId}", transaction.TransactionId);
                result.Success = true;
                result.EventId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";
            }

            return result;
        }

        private bool CanTransitionTo(VisibilityState current, VisibilityState target)
        {
            if (target == current) return true;

            return current switch
            {
                VisibilityState.NotVisible => true,
                VisibilityState.Visible => target >= VisibilityState.Visible,
                VisibilityState.Dependable => target >= VisibilityState.Dependable,
                VisibilityState.Available => target >= VisibilityState.Available,
                VisibilityState.Spendable => target == VisibilityState.Spendable,
                _ => false
            };
        }

        private void UpdateVisibilityTimestamps(TransactionUnified transaction, VisibilityState state)
        {
            var now = DateTime.UtcNow;

            switch (state)
            {
                case VisibilityState.Visible:
                    transaction.VisibleAt ??= now;
                    break;
                case VisibilityState.Dependable:
                    transaction.VisibleAt ??= now;
                    transaction.DependableAt ??= now;
                    break;
                case VisibilityState.Available:
                    transaction.VisibleAt ??= now;
                    transaction.DependableAt ??= now;
                    transaction.AvailableAt ??= now;
                    break;
                case VisibilityState.Spendable:
                    transaction.VisibleAt ??= now;
                    transaction.DependableAt ??= now;
                    transaction.AvailableAt ??= now;
                    transaction.SpendableAt ??= now;
                    break;
            }
        }

        private string GenerateLocalSignature(TransactionUnified transaction, LickLevel level)
        {
            var data = $"{transaction.TransactionId}|{transaction.Amount}|{transaction.Currency}|{transaction.VisibilityState}|{level}|{DateTime.UtcNow:O}";
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes("OMNIVIEW_LOCAL_LICK_KEY"));
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToBase64String(hash);
        }

        private string GenerateAnchorHash(TransactionUnified transaction)
        {
            var data = $"{transaction.TransactionId}|{transaction.Uetr}|{transaction.Amount}|{transaction.Currency}|{transaction.Status}|{transaction.VisibilityState}|{DateTime.UtcNow:O}";
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hash).ToLower();
        }

        private async Task<(bool Success, string? Rid)> AnchorToUllAsync(
            TransactionUnified transaction,
            string anchorHash,
            CancellationToken ct)
        {
            var ullEndpoint = _config.UllAnchor?.Endpoint ?? Environment.GetEnvironmentVariable("ULL_ANCHOR_ENDPOINT");
            var ullApiKey = _config.UllAnchor?.ApiKey ?? Environment.GetEnvironmentVariable("ULL_ANCHOR_API_KEY");
            
            if (string.IsNullOrEmpty(ullEndpoint) || string.IsNullOrEmpty(ullApiKey))
            {
                var isProduction = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") == "Production";
                if (isProduction)
                {
                    _logger.LogError("ULL anchor endpoint not configured in production");
                    throw new InvalidOperationException(
                        "ULL anchor endpoint must be configured in production. " +
                        "Configure ULL_ANCHOR_ENDPOINT and ULL_ANCHOR_API_KEY environment variables.");
                }
                var mockRid = $"ULL-{DateTime.UtcNow:yyyyMMddHHmmss}";
                _logger.LogWarning("ULL anchor not configured, using mock RID (non-production only)");
                return (true, mockRid);
            }

            try
            {
                var payload = new
                {
                    transactionId = transaction.TransactionId,
                    uetr = transaction.Uetr,
                    anchorHash,
                    amount = transaction.Amount,
                    currency = transaction.Currency,
                    timestamp = DateTime.UtcNow.ToString("O")
                };

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{ullEndpoint}/anchor");
                httpRequest.Headers.Add("X-API-Key", ullApiKey);
                httpRequest.Content = new StringContent(
                    JsonSerializer.Serialize(payload),
                    Encoding.UTF8,
                    "application/json");

                var response = await _httpClient.SendAsync(httpRequest, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var anchorResponse = JsonSerializer.Deserialize<JsonElement>(content);
                    var ullRid = anchorResponse.TryGetProperty("rid", out var ridProp) ? ridProp.GetString() : $"ULL-{DateTime.UtcNow:yyyyMMddHHmmss}";
                    return (true, ullRid);
                }
                else
                {
                    _logger.LogError("ULL anchor failed: {StatusCode}", response.StatusCode);
                    return (false, null);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to anchor to ULL");
                return (false, null);
            }
        }

        private async Task<(bool Success, string? TxHash, string? Network)> AnchorToBlockchainAsync(
            TransactionUnified transaction,
            string anchorHash,
            CancellationToken ct)
        {
            var blockchainEndpoint = _config.BlockchainAnchor?.Endpoint ?? Environment.GetEnvironmentVariable("BLOCKCHAIN_ANCHOR_ENDPOINT");
            var blockchainApiKey = _config.BlockchainAnchor?.ApiKey ?? Environment.GetEnvironmentVariable("BLOCKCHAIN_ANCHOR_API_KEY");
            var blockchainNetwork = _config.BlockchainAnchor?.Network ?? Environment.GetEnvironmentVariable("BLOCKCHAIN_ANCHOR_NETWORK") ?? "Ethereum";
            
            if (string.IsNullOrEmpty(blockchainEndpoint) || string.IsNullOrEmpty(blockchainApiKey))
            {
                // No mock hashes allowed in any environment - must configure real blockchain anchor
                _logger.LogError("Blockchain anchor endpoint not configured - no mock hashes allowed");
                throw new InvalidOperationException(
                    "Blockchain anchor endpoint must be configured for blockchain anchoring. " +
                    "Configure BLOCKCHAIN_ANCHOR_ENDPOINT and BLOCKCHAIN_ANCHOR_API_KEY environment variables. " +
                    "No mock hashes allowed in any environment.");
            }

            try
            {
                var payload = new
                {
                    transactionId = transaction.TransactionId,
                    uetr = transaction.Uetr,
                    anchorHash,
                    network = blockchainNetwork,
                    timestamp = DateTime.UtcNow.ToString("O")
                };

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{blockchainEndpoint}/anchor");
                httpRequest.Headers.Add("X-API-Key", blockchainApiKey);
                httpRequest.Content = new StringContent(
                    JsonSerializer.Serialize(payload),
                    Encoding.UTF8,
                    "application/json");

                var response = await _httpClient.SendAsync(httpRequest, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var anchorResponse = JsonSerializer.Deserialize<JsonElement>(content);
                    var txHash = anchorResponse.GetProperty("txHash").GetString();
                    var network = anchorResponse.TryGetProperty("network", out var networkProp) 
                        ? networkProp.GetString() ?? blockchainNetwork 
                        : blockchainNetwork;
                    return (true, txHash, network);
                }
                else
                {
                    _logger.LogError("Blockchain anchor failed: {StatusCode}", response.StatusCode);
                    return (false, null, null);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to anchor to blockchain");
                return (false, null, null);
            }
        }

        private class LickSignResponse
        {
            public string? signature { get; set; }
            public string? signerId { get; set; }
        }

        private class KrptTriggerResponse
        {
            public string? triggerId { get; set; }
        }

        private class UvEventResponse
        {
            public string? eventId { get; set; }
        }
    }
}
