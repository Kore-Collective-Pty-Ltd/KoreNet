using KoreNet.API.Models;
using KoreNet.API.Models.ISO20022;
using KoreNet.API.Services.Omega777;
using KoreNet.OmegaEngine.Omega777;
using System.Security.Cryptography;
using System.Text;

namespace KoreNet.API.Services;

public class FnbIso20022OrchestrationService : IFnbIso20022OrchestrationService
{
    private const string ReservationPurpose = "FNB_ISO20022_PAYMENT";

    private readonly IFnbApiService _fnbApi;
    private readonly IFnbIso20022AckStore _ackStore;
    private readonly IISO20022OrchestratorService _isoOrchestrator;
    private readonly ITreasuryReservationService _reservations;
    private readonly Omega777BankBoundary _boundary;
    private readonly IConfiguration _configuration;
    private readonly ILogger<FnbIso20022OrchestrationService> _logger;

    public FnbIso20022OrchestrationService(
        IFnbApiService fnbApi,
        IFnbIso20022AckStore ackStore,
        IISO20022OrchestratorService isoOrchestrator,
        ITreasuryReservationService reservations,
        Omega777BankBoundary boundary,
        IConfiguration configuration,
        ILogger<FnbIso20022OrchestrationService> logger)
    {
        _fnbApi = fnbApi;
        _ackStore = ackStore;
        _isoOrchestrator = isoOrchestrator;
        _reservations = reservations;
        _boundary = boundary;
        _configuration = configuration;
        _logger = logger;
    }

    private bool ReservationRequired =>
        !string.Equals(
            Environment.GetEnvironmentVariable("FNB_RESERVATION_REQUIRED")
                ?? _configuration["FnbApi:RequireReservation"],
            "false",
            StringComparison.OrdinalIgnoreCase);

    /// <summary>
    /// The reservation service default is 15 minutes, which would expire while a bank
    /// acknowledgement is still outstanding and silently return the funds to available.
    /// </summary>
    private TimeSpan ReservationTtl
    {
        get
        {
            var raw = Environment.GetEnvironmentVariable("FNB_RESERVATION_TTL_HOURS")
                ?? _configuration["FnbApi:ReservationTtlHours"];
            return double.TryParse(raw, out var hours) && hours > 0
                ? TimeSpan.FromHours(hours)
                : TimeSpan.FromHours(72);
        }
    }

    public Task<FnbIso20022InitiationResult> SubmitPain001Async(
        FnbIso20022InitiationRequest request,
        CancellationToken ct = default) =>
        SubmitPain001Async(request, ExecutionPath.Api, ct);

    private async Task<FnbIso20022InitiationResult> SubmitPain001Async(
        FnbIso20022InitiationRequest request,
        ExecutionPath path,
        CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(request.Pain001Xml)
            && request.Amount.GetValueOrDefault() > 0
            && !string.IsNullOrWhiteSpace(request.Uetr))
        {
            var painReq = new ISO20022PaymentRequest
            {
                EndToEndId = request.KoreId ?? request.Uetr,
                InstructionId = request.TransactionId ?? request.Uetr,
                UETR = request.Uetr,
                Amount = request.Amount!.Value,
                Currency = request.Currency ?? "ZAR",
                Debtor = new PartyDetails
                {
                    Name = "Kore Collective Pty Ltd",
                    AccountNumber = request.SenderAccount ?? "",
                    BIC = "FIRNZAJJ",
                    Country = "ZA",
                },
                Creditor = new PartyDetails
                {
                    Name = request.BeneficiaryName ?? "",
                    AccountNumber = request.BeneficiaryAccount ?? "",
                    BIC = request.BeneficiaryBic ?? "FIRNZAJJ",
                    Country = "ZA",
                },
                RemittanceInformation = request.RunbookId,
            };
            request.Pain001Xml = await _isoOrchestrator.GeneratePain001XmlAsync(painReq);
            _logger.LogInformation(
                "Generated pain.001 for UETR {Uetr} (Pacs008MessageId={Pacs008MessageId}, {Length} bytes)",
                request.Uetr,
                request.Pacs008MessageId,
                request.Pain001Xml.Length);
        }

        var (reserved, reservationId, reservationError) = await ReserveAsync(request, ct);
        if (!reserved)
        {
            return new FnbIso20022InitiationResult
            {
                Success = false,
                Transmitted = false,
                Uetr = request.Uetr,
                KoreId = request.KoreId,
                Error = reservationError,
            };
        }

        FnbIso20022InitiationResult? bankResult = null;
        var transportInvoked = false;
        DispatchResult dispatch;
        try
        {
            dispatch = await _boundary.DispatchAsync(
                _boundary.Build(Omega777BankBoundary.FnbRoute, request.Uetr, request.CorrelationId,
                    request.Amount, request.Currency, request.BeneficiaryAccount, path),
                async token =>
                {
                    transportInvoked = true;
                    bankResult = await _fnbApi.SubmitCrossBorderPain001Async(request, token);
                    return bankResult.Success
                        ? BankTransmissionResult.Accept(bankResult.FnbPaymentId)
                        : bankResult.Transmitted == false
                            ? BankTransmissionResult.Reject(bankResult.Error ?? "FNB refused the instruction")
                            : BankTransmissionResult.Unknown(bankResult.Error ?? "FNB failure after transmission");
                },
                ct);
        }
        catch
        {
            if (!transportInvoked)
            {
                await ReleaseAsync(reservationId, request.Uetr, ct);
            }
            else
            {
                // The bank may hold the instruction: keep the reservation until reconciliation decides.
                _logger.LogError(
                    "HIGH FNB transport outcome unknown for UETR {Uetr}; reservation {ReservationId} held pending "
                    + "reconciliation errorTopic={ErrorTopic}",
                    request.Uetr, reservationId, "korenet-payment-errors");
            }
            throw;
        }

        if (Omega777BankBoundary.MayReleaseReservation(dispatch))
        {
            await ReleaseAsync(reservationId, request.Uetr, ct);
        }

        if (dispatch.Outcome != DispatchOutcome.Transmitted || bankResult is null)
        {
            return bankResult ?? NotTransmitted(request, dispatch);
        }

        var result = bankResult;
        if (result.Success)
        {
            _ackStore.RegisterInitiation(new FnbIso20022InitiationContext
            {
                Uetr = request.Uetr,
                SourceVaultId = request.SourceVaultId,
                ReservationId = reservationId,
                RunbookId = request.RunbookId,
                FnbPaymentId = result.FnbPaymentId,
                KoreId = request.KoreId,
                Amount = request.Amount,
                Currency = request.Currency,
                SenderAccount = request.SenderAccount,
                BeneficiaryName = request.BeneficiaryName,
                BeneficiaryAccount = request.BeneficiaryAccount,
                BeneficiaryBic = request.BeneficiaryBic,
                InstructionId = request.TransactionId,
                EndToEndId = request.KoreId,
                CorrelationId = request.CorrelationId,
            });
        }
        return result;
    }

    public async Task<FourOne7FnbDispatchResult> DispatchFourOne7Async(
        FourOne7FnbDispatchRequest request,
        CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(request.Pain001Xml) || string.IsNullOrWhiteSpace(request.Uetr))
        {
            return new FourOne7FnbDispatchResult
            {
                Success = false,
                Transmitted = false,
                Error = "pain001Xml and uetr are required"
            };
        }

        // The runbook executor verifies this digest before dispatch, so a mismatch here can
        // only mean the payload changed between the two.
        if (!string.IsNullOrWhiteSpace(request.Pain001Sha256))
        {
            var computed = Convert.ToHexString(
                SHA256.HashData(Encoding.UTF8.GetBytes(request.Pain001Xml))).ToLowerInvariant();

            if (!string.Equals(computed, request.Pain001Sha256.Trim(), StringComparison.OrdinalIgnoreCase))
            {
                _logger.LogError(
                    "4ONE7 dispatch rejected: pain001Sha256 mismatch for runbook {RunbookId} uetr {Uetr}",
                    request.RunbookId,
                    request.Uetr);

                return new FourOne7FnbDispatchResult
                {
                    Success = false,
                    Transmitted = false,
                    RunbookId = request.RunbookId,
                    Uetr = request.Uetr,
                    Error = "pain001Sha256 does not match pain001Xml"
                };
            }
        }

        var initiation = await SubmitPain001Async(new FnbIso20022InitiationRequest
        {
            Pain001Xml = request.Pain001Xml,
            Uetr = request.Uetr,
            RunbookId = request.RunbookId,
            TransactionId = request.TransactionId,
            CorrelationId = request.CorrelationId,
            IdempotencyKey = $"4ONE7-{request.RunbookId}",
            SourceVaultId = request.SourceVaultId,
            Amount = request.Amount,
            Currency = string.IsNullOrWhiteSpace(request.Currency) ? "ZAR" : request.Currency,
        }, ExecutionPath.Operator, ct);

        if (!initiation.Success)
        {
            return new FourOne7FnbDispatchResult
            {
                Success = false,
                Transmitted = false,
                RunbookId = request.RunbookId,
                Uetr = request.Uetr,
                Error = initiation.Error ?? "FNB initiation failed"
            };
        }

        if (!request.WaitForAcks)
        {
            return new FourOne7FnbDispatchResult
            {
                Success = true,
                Transmitted = true,
                RunbookId = request.RunbookId,
                Uetr = request.Uetr,
                FnbPaymentId = initiation.FnbPaymentId,
                AckState = _ackStore.TryGet(request.Uetr, out var pending) ? pending : null
            };
        }

        var deadline = DateTime.UtcNow.AddSeconds(Math.Max(30, request.AckTimeoutSeconds));
        var pollInterval = TimeSpan.FromSeconds(Math.Max(2, request.PollIntervalSeconds));

        while (DateTime.UtcNow < deadline)
        {
            ct.ThrowIfCancellationRequested();

            var polledAcks = await _fnbApi.PollCrossBorderStatusesAsync(request.Uetr, initiation.FnbPaymentId, ct);
            foreach (var polled in polledAcks)
            {
                polled.RunbookId ??= request.RunbookId;
                _ackStore.UpsertAck(polled);
            }

            if (_ackStore.TryGet(request.Uetr, out var state) && state != null)
            {
                if (state.IsComplete || state.IsRejected)
                {
                    await ResolveReservationAsync(request.Uetr, ct);
                }

                if (state.IsComplete)
                {
                    return new FourOne7FnbDispatchResult
                    {
                        Success = true,
                        Transmitted = true,
                        RunbookId = request.RunbookId,
                        Uetr = request.Uetr,
                        FnbPaymentId = initiation.FnbPaymentId,
                        AckState = state
                    };
                }

                if (state.IsRejected)
                {
                    return new FourOne7FnbDispatchResult
                    {
                        Success = false,
                        Transmitted = true,
                        RunbookId = request.RunbookId,
                        Uetr = request.Uetr,
                        FnbPaymentId = initiation.FnbPaymentId,
                        AckState = state,
                        Error = "FNB rejected payment (pain002/pacs002 RJCT)"
                    };
                }
            }

            await Task.Delay(pollInterval, ct);
        }

        _ackStore.TryGet(request.Uetr, out var finalState);
        return new FourOne7FnbDispatchResult
        {
            Success = false,
            Transmitted = true,
            RunbookId = request.RunbookId,
            Uetr = request.Uetr,
            FnbPaymentId = initiation.FnbPaymentId,
            AckState = finalState,
            Error = "ACK timeout waiting for FNB pain.002 ACCP and pacs.002 ACCC"
        };
    }

    public async Task<FnbIso20022AckState?> PollAckStateAsync(string uetr, CancellationToken ct = default)
    {
        var polledAcks = await _fnbApi.PollCrossBorderStatusesAsync(uetr, null, ct);
        foreach (var polled in polledAcks)
        {
            _ackStore.UpsertAck(polled);
        }

        await ResolveReservationAsync(uetr, ct);
        return _ackStore.TryGet(uetr, out var state) ? state : null;
    }

    public async Task ResolveReservationAsync(string uetr, CancellationToken ct = default)
    {
        if (!_ackStore.TryGet(uetr, out var state)
            || state?.ReservationId is not { } reservationId
            || string.IsNullOrWhiteSpace(reservationId))
        {
            return;
        }

        try
        {
            if (state.IsRejected)
            {
                await _reservations.ReleaseReservationAsync(reservationId, uetr, ct);
            }
            else if (state.IsComplete)
            {
                await _reservations.CommitReservationAsync(reservationId, uetr, ct);
            }
        }
        catch (Exception ex)
        {
            // Never fail the acknowledgement path; the TTL sweep is the backstop.
            _logger.LogError(
                ex,
                "HIGH FNB reservation {ReservationId} unresolved for UETR {Uetr} errorTopic={ErrorTopic}",
                reservationId, uetr, "korenet-settlement-errors");
        }
    }

    private async Task<(bool Reserved, string? ReservationId, string? Error)> ReserveAsync(
        FnbIso20022InitiationRequest request,
        CancellationToken ct)
    {
        var vaultId = request.SourceVaultId?.Trim();
        var amount = request.Amount.GetValueOrDefault();

        if (string.IsNullOrWhiteSpace(vaultId) || amount <= 0m)
        {
            if (!ReservationRequired)
            {
                _logger.LogWarning(
                    "FNB dispatch for UETR {Uetr} is not reserving funds: sourceVaultId or amount absent",
                    request.Uetr);
                return (true, null, null);
            }

            _logger.LogError(
                "HIGH FNB dispatch rejected for UETR {Uetr}: sourceVaultId and amount are required to "
                + "reserve funds before transmission errorTopic={ErrorTopic}",
                request.Uetr, "korenet-settlement-errors");
            return (false, null,
                "sourceVaultId and a positive amount are required to reserve funds before dispatch");
        }

        try
        {
            var prepared = await _reservations.PrepareReservationAsync(
                new PrepareReservationCommand(
                    VaultId: vaultId!,
                    Currency: string.IsNullOrWhiteSpace(request.Currency) ? "ZAR" : request.Currency,
                    Amount: amount,
                    IdempotencyKey: $"fnb-iso20022:{request.Uetr}",
                    Ttl: ReservationTtl,
                    CorrelationId: request.CorrelationId,
                    Purpose: ReservationPurpose,
                    InitiatedBy: request.RunbookId),
                ct);

            return (true, prepared.Reservation.ReservationId, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(
                ex,
                "HIGH FNB dispatch rejected for UETR {Uetr}: could not reserve {Amount} from vault "
                + "errorTopic={ErrorTopic}",
                request.Uetr, amount, "korenet-settlement-errors");
            return (false, null, $"Funds could not be reserved: {ex.Message}");
        }
    }

    private static FnbIso20022InitiationResult NotTransmitted(FnbIso20022InitiationRequest request, DispatchResult dispatch)
    {
        var alreadyAtBank = dispatch.Entry.State is InstructionState.Transmitted or InstructionState.Reconciled;
        return new FnbIso20022InitiationResult
        {
            Success = dispatch.Outcome == DispatchOutcome.AlreadyHandled && alreadyAtBank,
            Transmitted = alreadyAtBank || dispatch.Entry.State is InstructionState.Dispatching
                or InstructionState.PendingReconciliation,
            Uetr = request.Uetr,
            KoreId = request.KoreId,
            FnbPaymentId = dispatch.Entry.BankReference,
            Error = dispatch.Outcome == DispatchOutcome.AlreadyHandled && alreadyAtBank
                ? null
                : Omega777BankBoundary.Describe(dispatch),
        };
    }

    private async Task ReleaseAsync(string? reservationId, string uetr, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(reservationId)) return;

        try
        {
            await _reservations.ReleaseReservationAsync(reservationId, uetr, ct);
        }
        catch (Exception ex)
        {
            _logger.LogError(
                ex,
                "HIGH FNB reservation {ReservationId} not released after failed dispatch for UETR {Uetr} "
                + "errorTopic={ErrorTopic}",
                reservationId, uetr, "korenet-settlement-errors");
        }
    }
}
