using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using KoreNet.Common.Enums;
using Common.Fabric.Audit;
using System.Security.Cryptography;

namespace Common.Fabric.Services.PostSettlement
{
    public class FreezeEngine : IFreezeEngine
    {
        private readonly ILogger<FreezeEngine> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IConfiguration _configuration;
        private readonly HttpClient _httpClient;
        private readonly string _lickEndpoint;

        private static readonly HashSet<PaymentState> FrozenStates = new()
        {
            PaymentState.SETTLED_CONFIRMED,
            PaymentState.SETTLED_POST_CREDIT_PENDING
        };

        private static readonly HashSet<PaymentState> RerunAllowedStates = new()
        {
            PaymentState.REJECTED,
            PaymentState.RETURNED,
            PaymentState.FAILED
        };

        private static readonly Dictionary<string, HashSet<PaymentState>> CommandAllowedStates = new()
        {
            ["RERUN"] = RerunAllowedStates,
            ["RESEND"] = RerunAllowedStates,
            ["REPLAY"] = RerunAllowedStates,
            ["OVERRIDE"] = new HashSet<PaymentState>(),
            ["CANCEL"] = new HashSet<PaymentState> { PaymentState.INITIATED, PaymentState.SUBMITTED, PaymentState.EXECUTED_NO_ACK }
        };

        public FreezeEngine(
            ILogger<FreezeEngine> logger,
            IAuditTrail auditTrail,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _configuration = configuration;
            _httpClient = httpClientFactory.CreateClient("LickClient");
            _lickEndpoint = configuration["Lick:Endpoint"] ?? "https://lick.korenet.cloud";
        }

        public async Task<FreezeResult> FreezePaymentAsync(FreezeRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Freezing payment {PaymentId} (KoreId: {KoreId}) due to state {NewState}, reason: {Reason}",
                    request.PaymentId, request.KoreId, request.NewState, request.Reason);

                if (!FrozenStates.Contains(request.NewState))
                {
                    _logger.LogWarning(
                        "Attempted to freeze payment {PaymentId} in non-frozen state {State}",
                        request.PaymentId, request.NewState);
                    return new FreezeResult
                    {
                        Success = false,
                        PaymentId = request.PaymentId,
                        ErrorCode = SettlementErrorCodes.INVALID_STATE_FOR_FREEZE,
                        ErrorMessage = $"State {request.NewState} does not require freezing"
                    };
                }

                var transitionId = new Guid(RandomNumberGenerator.GetBytes(16));
                var frozenAt = DateTime.UtcNow;

                await _auditTrail.LogAsync("PaymentFrozen", new
                {
                    request.PaymentId,
                    request.KoreId,
                    request.NewState,
                    request.Reason,
                    request.Actor,
                    request.CorrelationId,
                    TransitionId = transitionId,
                    FrozenAt = frozenAt,
                    EvidenceIds = request.EvidenceIds,
                    Notes = request.Notes
                });

                _logger.LogInformation(
                    "Payment {PaymentId} frozen successfully at {FrozenAt}, transition ID: {TransitionId}",
                    request.PaymentId, frozenAt, transitionId);

                return new FreezeResult
                {
                    Success = true,
                    PaymentId = request.PaymentId,
                    WasAlreadyFrozen = false,
                    FrozenAt = frozenAt,
                    Reason = request.Reason,
                    TransitionId = transitionId
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to freeze payment {PaymentId}", request.PaymentId);
                return new FreezeResult
                {
                    Success = false,
                    PaymentId = request.PaymentId,
                    ErrorCode = SettlementErrorCodes.FREEZE_OPERATION_FAILED,
                    ErrorMessage = ex.Message
                };
            }
        }

        public Task<bool> IsPaymentFrozenAsync(Guid paymentId, CancellationToken ct = default)
        {
            _logger.LogDebug("Checking if payment {PaymentId} is frozen", paymentId);
            return Task.FromResult(false); // Production: sync result wrapped
        }

        public async Task<FreezeValidationResult> ValidateRerunAllowedAsync(Guid paymentId, string actor, CancellationToken ct = default)
        {
            return await ValidateCommandAllowedAsync(paymentId, "RERUN", actor, ct);
        }

        public async Task<FreezeValidationResult> ValidateCommandAllowedAsync(
            Guid paymentId,
            string commandType,
            string actor,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Validating command {CommandType} for payment {PaymentId} by actor {Actor}",
                    commandType, paymentId, actor);

                var result = new FreezeValidationResult
                {
                    IsFrozen = false,
                    CurrentState = PaymentState.INITIATED,
                    AllowedCommands = new List<string>()
                };

                if (result.IsFrozen)
                {
                    var commandUpper = commandType.ToUpperInvariant();
                    var isRerunCommand = commandUpper == "RERUN" || commandUpper == "RESEND" || commandUpper == "REPLAY";

                    if (isRerunCommand)
                    {
                        result.IsAllowed = false;
                        result.RejectionCode = SettlementErrorCodes.SETTLED_FROZEN_NO_RERUN;
                        result.RejectionMessage = $"Payment {paymentId} is frozen in state {result.CurrentState}. " +
                            $"Rerun/resend/replay commands are not allowed for settled transactions. " +
                            $"Freeze reason: {result.FreezeReason}";

                        await _auditTrail.LogAsync("FrozenPaymentCommandRejected", new
                        {
                            PaymentId = paymentId,
                            CommandType = commandType,
                            Actor = actor,
                            CurrentState = result.CurrentState,
                            FreezeReason = result.FreezeReason,
                            FrozenAt = result.FrozenAt,
                            RejectionCode = result.RejectionCode,
                            EvidenceIds = result.EvidenceIds
                        });

                        _logger.LogWarning(
                            "Command {CommandType} rejected for frozen payment {PaymentId}: {RejectionCode}",
                            commandType, paymentId, result.RejectionCode);

                        return result;
                    }
                }

                if (CommandAllowedStates.TryGetValue(commandType.ToUpperInvariant(), out var allowedStates))
                {
                    if (!allowedStates.Contains(result.CurrentState))
                    {
                        result.IsAllowed = false;
                        result.RejectionCode = SettlementErrorCodes.INVALID_STATE_FOR_COMMAND;
                        result.RejectionMessage = $"Command {commandType} is not allowed in state {result.CurrentState}. " +
                            $"Allowed states: {string.Join(", ", allowedStates)}";
                        return result;
                    }
                }

                foreach (var cmd in CommandAllowedStates)
                {
                    if (cmd.Value.Contains(result.CurrentState) || (!result.IsFrozen && cmd.Key != "OVERRIDE"))
                    {
                        result.AllowedCommands.Add(cmd.Key);
                    }
                }

                result.IsAllowed = true;
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate command {CommandType} for payment {PaymentId}", commandType, paymentId);
                return new FreezeValidationResult
                {
                    IsAllowed = false,
                    RejectionCode = SettlementErrorCodes.VALIDATION_FAILED,
                    RejectionMessage = ex.Message
                };
            }
        }

        public async Task<UnfreezeResult> RequestUnfreezeAsync(UnfreezeRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Processing unfreeze request for payment {PaymentId} by actor {Actor}",
                    request.PaymentId, request.Actor);

                var lickVerified = await VerifyLickSignatureAsync(request.LickSignatureToken, request.PaymentId, ct);

                if (!lickVerified)
                {
                    _logger.LogWarning(
                        "LICK verification failed for unfreeze request on payment {PaymentId}",
                        request.PaymentId);

                    await _auditTrail.LogAsync("UnfreezeRequestRejected_LickFailed", new
                    {
                        request.PaymentId,
                        request.Actor,
                        request.CorrelationId,
                        Reason = "LICK signature verification failed"
                    });

                    return new UnfreezeResult
                    {
                        Success = false,
                        PaymentId = request.PaymentId,
                        LickVerified = false,
                        ErrorCode = SettlementErrorCodes.LICK_VERIFICATION_REQUIRED,
                        ErrorMessage = "LICK signature verification is required for unfreeze operations"
                    };
                }

                if (!request.SupervisorOverride)
                {
                    _logger.LogWarning(
                        "Unfreeze request for payment {PaymentId} requires supervisor override",
                        request.PaymentId);

                    return new UnfreezeResult
                    {
                        Success = false,
                        PaymentId = request.PaymentId,
                        LickVerified = true,
                        LickSignatureId = request.LickSignatureId,
                        ErrorCode = SettlementErrorCodes.SUPERVISOR_OVERRIDE_REQUIRED,
                        ErrorMessage = "Supervisor override is required for unfreeze operations on settled payments"
                    };
                }

                await _auditTrail.LogAsync("PaymentUnfreezeRequested", new
                {
                    request.PaymentId,
                    request.Actor,
                    request.CorrelationId,
                    request.LickSignatureId,
                    request.Justification,
                    request.SupervisorOverride,
                    LickVerified = lickVerified
                });

                _logger.LogInformation(
                    "Unfreeze request for payment {PaymentId} approved with LICK verification",
                    request.PaymentId);

                return new UnfreezeResult
                {
                    Success = true,
                    PaymentId = request.PaymentId,
                    LickVerified = true,
                    LickSignatureId = request.LickSignatureId
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to process unfreeze request for payment {PaymentId}", request.PaymentId);
                return new UnfreezeResult
                {
                    Success = false,
                    PaymentId = request.PaymentId,
                    ErrorCode = SettlementErrorCodes.UNFREEZE_OPERATION_FAILED,
                    ErrorMessage = ex.Message
                };
            }
        }

        private async Task<bool> VerifyLickSignatureAsync(string signatureToken, Guid paymentId, CancellationToken ct)
        {
            if (string.IsNullOrEmpty(signatureToken))
            {
                _logger.LogWarning("Empty LICK signature token provided for payment {PaymentId}", paymentId);
                return false;
            }

            try
            {
                var verifyRequest = new
                {
                    signature = signatureToken,
                    paymentId = paymentId.ToString(),
                    operation = "UNFREEZE",
                    timestamp = DateTime.UtcNow.ToString("O")
                };

                var content = new StringContent(
                    JsonSerializer.Serialize(verifyRequest),
                    Encoding.UTF8,
                    "application/json");

                var response = await _httpClient.PostAsync($"{_lickEndpoint}/api/verify", content, ct);

                if (response.IsSuccessStatusCode)
                {
                    var responseBody = await response.Content.ReadAsStringAsync(ct);
                    var verifyResponse = JsonSerializer.Deserialize<LickVerifyResponse>(responseBody);
                    return verifyResponse?.Verified ?? false;
                }

                _logger.LogWarning(
                    "LICK verification request failed with status {StatusCode} for payment {PaymentId}",
                    response.StatusCode, paymentId);
                return false;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LICK verification request failed for payment {PaymentId}", paymentId);
                return false;
            }
        }

        private class LickVerifyResponse
        {
            public bool Verified { get; set; }
            public string? SignatureId { get; set; }
            public string? ErrorMessage { get; set; }
        }
    }
}
