using KoreNet.API.Models;
using KoreNet.API.Models.ISO20022;
using KoreNet.API.Services.Omega777;
using KoreNet.OmegaEngine.Omega777;

namespace KoreNet.API.Services;

public class StandardBankIso20022OrchestrationService : IStandardBankIso20022OrchestrationService
{
    private const string ReservationPurpose = "STANDARD_BANK_ISO20022_PAYMENT";

    private readonly IStandardBankApiService _standardBankApi;
    private readonly IStandardBankIso20022AckStore _ackStore;
    private readonly IISO20022OrchestratorService _isoOrchestrator;
    private readonly StandardBank.IStandardBankBankAckPersister _ackPersister;
    private readonly ITreasuryReservationService _reservations;
    private readonly Omega777BankBoundary _boundary;
    private readonly IConfiguration _configuration;
    private readonly ILogger<StandardBankIso20022OrchestrationService> _logger;

    public StandardBankIso20022OrchestrationService(
        IStandardBankApiService standardBankApi,
        IStandardBankIso20022AckStore ackStore,
        IISO20022OrchestratorService isoOrchestrator,
        StandardBank.IStandardBankBankAckPersister ackPersister,
        ITreasuryReservationService reservations,
        Omega777BankBoundary boundary,
        IConfiguration configuration,
        ILogger<StandardBankIso20022OrchestrationService> logger)
    {
        _standardBankApi = standardBankApi;
        _ackStore = ackStore;
        _isoOrchestrator = isoOrchestrator;
        _ackPersister = ackPersister;
        _reservations = reservations;
        _configuration = configuration;
        _boundary = boundary;
        _logger = logger;
    }

    private bool ReservationRequired =>
        !string.Equals(
            Environment.GetEnvironmentVariable("STANDARD_BANK_RESERVATION_REQUIRED")
                ?? _configuration["StandardBankApi:RequireReservation"],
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
            var raw = Environment.GetEnvironmentVariable("STANDARD_BANK_RESERVATION_TTL_HOURS")
                ?? _configuration["StandardBankApi:ReservationTtlHours"];
            return double.TryParse(raw, out var hours) && hours > 0
                ? TimeSpan.FromHours(hours)
                : TimeSpan.FromHours(72);
        }
    }

    public Task<StandardBankIso20022InitiationResult> SubmitPain001Async(
        StandardBankIso20022InitiationRequest request,
        CancellationToken ct = default) =>
        SubmitPain001Async(request, ExecutionPath.Api, ct);

    private async Task<StandardBankIso20022InitiationResult> SubmitPain001Async(
        StandardBankIso20022InitiationRequest request,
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
                    AccountNumber = request.SenderAccount ?? request.OrderingAccountId,
                    BIC = "SBZAZAJJ",
                    Country = "ZA",
                },
                Creditor = new PartyDetails
                {
                    Name = request.BeneficiaryName ?? "",
                    AccountNumber = request.BeneficiaryAccount ?? "",
                    BIC = request.BeneficiaryBic ?? "SBZAZAJJ",
                    Country = "ZA",
                },
                RemittanceInformation = request.RunbookId,
            };
            request.Pain001Xml = await _isoOrchestrator.GeneratePain001XmlAsync(painReq);
            _logger.LogInformation(
                "Generated Standard Bank H2H pain.001 for UETR {Uetr} ({Length} bytes)",
                request.Uetr,
                request.Pain001Xml.Length);
        }

        var (reserved, reservationId, reservationError) = await ReserveAsync(request, ct);
        if (!reserved)
        {
            return new StandardBankIso20022InitiationResult
            {
                Success = false,
                Uetr = request.Uetr,
                KoreId = request.KoreId,
                Error = reservationError,
            };
        }

        StandardBankIso20022InitiationResult? bankResult = null;
        var transportInvoked = false;
        DispatchResult dispatch;
        try
        {
            dispatch = await _boundary.DispatchAsync(
                _boundary.Build(Omega777BankBoundary.StandardBankRoute, request.Uetr, request.CorrelationId,
                    request.Amount, request.Currency, request.BeneficiaryAccount, path),
                async token =>
                {
                    transportInvoked = true;
                    bankResult = await _standardBankApi.SubmitH2HPain001Async(request, StandardBankRail.H2H, token);
                    return bankResult.Success
                        ? BankTransmissionResult.Accept(bankResult.StandardBankPaymentId)
                        : bankResult.Transmitted == false
                            ? BankTransmissionResult.Reject(bankResult.Error ?? "Standard Bank refused the instruction")
                            : BankTransmissionResult.Unknown(bankResult.Error ?? "Standard Bank outcome unknown after transmission");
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
                    "HIGH Standard Bank transport outcome unknown for UETR {Uetr}; reservation {ReservationId} held pending "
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

        _ackStore.RegisterInitiation(request.Uetr, request.RunbookId, bankResult.StandardBankPaymentId, reservationId);
        return bankResult;
    }

    private static StandardBankIso20022InitiationResult NotTransmitted(StandardBankIso20022InitiationRequest request, DispatchResult dispatch)
    {
        var alreadyAtBank = dispatch.Outcome == DispatchOutcome.AlreadyHandled
            && dispatch.Entry.State is InstructionState.Transmitted or InstructionState.Reconciled;
        return new StandardBankIso20022InitiationResult
        {
            Success = alreadyAtBank,
            Uetr = request.Uetr,
            KoreId = request.KoreId,
            StandardBankPaymentId = dispatch.Entry.BankReference,
            Error = alreadyAtBank ? null : Omega777BankBoundary.Describe(dispatch),
        };
    }

    public async Task<FourOne7StandardBankDispatchResult> DispatchFourOne7Async(
        FourOne7StandardBankDispatchRequest request,
        CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(request.Pain001Xml) || string.IsNullOrWhiteSpace(request.Uetr))
        {
            return new FourOne7StandardBankDispatchResult
            {
                Success = false,
                Transmitted = false,
                Error = "pain001Xml and uetr are required"
            };
        }

        var initiation = await SubmitPain001Async(new StandardBankIso20022InitiationRequest
        {
            Pain001Xml = request.Pain001Xml,
            Uetr = request.Uetr,
            RunbookId = request.RunbookId,
            TransactionId = request.TransactionId,
            CorrelationId = request.CorrelationId,
            IdempotencyKey = $"4ONE7-SB-{request.RunbookId}",
            SourceVaultId = request.SourceVaultId,
            Amount = request.Amount,
            Currency = string.IsNullOrWhiteSpace(request.Currency) ? "ZAR" : request.Currency,
        }, ExecutionPath.Operator, ct);

        if (!initiation.Success)
        {
            return new FourOne7StandardBankDispatchResult
            {
                Success = false,
                Transmitted = false,
                RunbookId = request.RunbookId,
                Uetr = request.Uetr,
                Error = initiation.Error ?? "Standard Bank H2H initiation failed"
            };
        }

        if (!request.WaitForAcks)
        {
            return new FourOne7StandardBankDispatchResult
            {
                Success = true,
                Transmitted = true,
                RunbookId = request.RunbookId,
                Uetr = request.Uetr,
                StandardBankPaymentId = initiation.StandardBankPaymentId,
                AckState = _ackStore.TryGet(request.Uetr, out var pending) ? pending : null
            };
        }

        var ackState = await WaitForAcksAsync(
            request.Uetr,
            request.RunbookId,
            initiation.StandardBankPaymentId,
            request.AckTimeoutSeconds,
            request.PollIntervalSeconds,
            ct);

        if (ackState?.IsComplete == true)
        {
            return new FourOne7StandardBankDispatchResult
            {
                Success = true,
                Transmitted = true,
                RunbookId = request.RunbookId,
                Uetr = request.Uetr,
                StandardBankPaymentId = initiation.StandardBankPaymentId,
                AckState = ackState
            };
        }

        if (ackState?.IsRejected == true)
        {
            return new FourOne7StandardBankDispatchResult
            {
                Success = false,
                Transmitted = true,
                RunbookId = request.RunbookId,
                Uetr = request.Uetr,
                StandardBankPaymentId = initiation.StandardBankPaymentId,
                AckState = ackState,
                Error = "Standard Bank rejected payment (pain002/pacs002 RJCT)"
            };
        }

        return new FourOne7StandardBankDispatchResult
        {
            Success = false,
            Transmitted = true,
            RunbookId = request.RunbookId,
            Uetr = request.Uetr,
            StandardBankPaymentId = initiation.StandardBankPaymentId,
            AckState = ackState,
            Error = "ACK timeout waiting for Standard Bank pain.002 ACCP and pacs.002 ACCC/ACSC"
        };
    }

    public async Task<StandardBankH2HLiquidityBatchResult> DispatchLiquidityBatchAsync(
        StandardBankH2HLiquidityBatchRequest request,
        CancellationToken ct = default)
    {
        var result = new StandardBankH2HLiquidityBatchResult
        {
            RunbookId = request.RunbookId,
            CorrelationId = request.CorrelationId,
            TotalLegs = request.Transfers.Count
        };

        if (string.IsNullOrWhiteSpace(request.SourceAccount))
        {
            result.Error = "sourceAccount is required";
            return result;
        }

        if (request.Transfers.Count == 0)
        {
            result.Error = "transfers must contain at least one leg";
            return result;
        }

        foreach (var leg in request.Transfers.OrderBy(t => t.Sequence))
        {
            ct.ThrowIfCancellationRequested();
            var uetr = Guid.NewGuid().ToString();
            var koreId = $"SB-H2H-{request.RunbookId}-LEG{leg.Sequence:D2}";
            var legResult = new StandardBankH2HLiquidityLegResult { Sequence = leg.Sequence, Uetr = uetr };

            if (!decimal.TryParse(leg.Amount, out var amount) || amount <= 0)
            {
                legResult.Error = $"Invalid amount for leg {leg.Sequence}";
                result.Legs.Add(legResult);
                result.FailedLegs++;
                continue;
            }

            var initiation = await SubmitPain001Async(new StandardBankIso20022InitiationRequest
            {
                Uetr = uetr,
                KoreId = koreId,
                RunbookId = request.RunbookId,
                TransactionId = koreId,
                CorrelationId = request.CorrelationId,
                IdempotencyKey = $"{request.RunbookId}-LEG{leg.Sequence}",
                OrderingAccountId = request.SourceAccount,
                SenderAccount = request.SourceAccount,
                SourceVaultId = request.SourceVaultId,
                BeneficiaryAccount = leg.AccountNumber,
                BeneficiaryName = leg.BeneficiaryName,
                BeneficiaryBic = "SBZAZAJJ",
                Amount = amount,
                Currency = leg.Currency,
                Channel = "HOST_TO_HOST",
                PaymentType = "INTRA",
            }, ExecutionPath.Operator, ct);

            if (!initiation.Success)
            {
                legResult.Error = initiation.Error ?? "Standard Bank H2H initiation failed";
                result.Legs.Add(legResult);
                result.FailedLegs++;
                continue;
            }

            legResult.StandardBankPaymentId = initiation.StandardBankPaymentId;

            if (request.WaitForAcks)
            {
                var ackState = await WaitForAcksAsync(
                    uetr,
                    request.RunbookId,
                    initiation.StandardBankPaymentId,
                    request.AckTimeoutSeconds,
                    request.PollIntervalSeconds,
                    ct);
                legResult.AckState = ackState;
                legResult.Success = ackState?.IsComplete == true;
                if (!legResult.Success)
                {
                    legResult.Error = ackState?.IsRejected == true
                        ? "Standard Bank rejected leg (RJCT)"
                        : "ACK timeout for leg";
                    result.FailedLegs++;
                }
                else
                {
                    result.CompletedLegs++;
                }
            }
            else
            {
                legResult.Success = true;
                result.CompletedLegs++;
            }

            result.Legs.Add(legResult);
        }

        result.Success = result.FailedLegs == 0 && result.CompletedLegs == result.TotalLegs;
        if (!result.Success && string.IsNullOrWhiteSpace(result.Error))
        {
            result.Error = $"{result.FailedLegs} of {result.TotalLegs} legs failed";
        }

        _logger.LogInformation(
            "Standard Bank H2H liquidity batch {RunbookId}: {Completed}/{Total} legs complete",
            request.RunbookId,
            result.CompletedLegs,
            result.TotalLegs);

        return result;
    }

    public async Task<StandardBankIso20022AckState?> PollAckStateAsync(string uetr, CancellationToken ct = default)
    {
        var polledAcks = await _standardBankApi.PollH2HStatusesAsync(uetr, null, StandardBankRail.H2H, ct);
        foreach (var polled in polledAcks)
        {
            _ackStore.UpsertAck(polled);
            // Durable write-through so a bank-confirmed status survives restarts / replicas.
            await _ackPersister.PersistAsync(polled, ct);
        }

        await ResolveReservationAsync(uetr, ct);
        return _ackStore.TryGet(uetr, out var state) ? state : null;
    }

    public async Task<IReadOnlyDictionary<string, StandardBankIso20022AckState?>> PollAckStatesByKoreIdAsync(
        string koreId,
        CancellationToken ct = default)
    {
        // SB status is keyed by UETR only; resolve KoreID -> UETR(s) from our durable ledger, then poll each.
        var uetrs = await _ackPersister.ResolveUetrsByKoreIdAsync(koreId, ct);
        var results = new Dictionary<string, StandardBankIso20022AckState?>(StringComparer.OrdinalIgnoreCase);
        foreach (var uetr in uetrs)
        {
            var key = uetr.ToString();
            results[key] = await PollAckStateAsync(key, ct);
        }

        return results;
    }

    private async Task<StandardBankIso20022AckState?> WaitForAcksAsync(
        string uetr,
        string? runbookId,
        string? paymentId,
        int ackTimeoutSeconds,
        int pollIntervalSeconds,
        CancellationToken ct)
    {
        var deadline = DateTime.UtcNow.AddSeconds(Math.Max(30, ackTimeoutSeconds));
        var pollInterval = TimeSpan.FromSeconds(Math.Max(2, pollIntervalSeconds));

        while (DateTime.UtcNow < deadline)
        {
            ct.ThrowIfCancellationRequested();

            var polledAcks = await _standardBankApi.PollH2HStatusesAsync(
                uetr,
                paymentId,
                StandardBankRail.H2H,
                ct);
            foreach (var polled in polledAcks)
            {
                polled.RunbookId ??= runbookId;
                _ackStore.UpsertAck(polled);
            }

            if (_ackStore.TryGet(uetr, out var state) && state != null)
            {
                if (state.IsComplete || state.IsRejected)
                {
                    await ResolveReservationAsync(uetr, ct);
                    return state;
                }
            }

            await Task.Delay(pollInterval, ct);
        }

        _ackStore.TryGet(uetr, out var finalState);
        return finalState;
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
                "HIGH Standard Bank reservation {ReservationId} unresolved for UETR {Uetr} errorTopic={ErrorTopic}",
                reservationId, uetr, "korenet-settlement-errors");
        }
    }

    private async Task<(bool Reserved, string? ReservationId, string? Error)> ReserveAsync(
        StandardBankIso20022InitiationRequest request,
        CancellationToken ct)
    {
        var vaultId = request.SourceVaultId?.Trim();
        var amount = request.Amount.GetValueOrDefault();

        if (string.IsNullOrWhiteSpace(vaultId) || amount <= 0m)
        {
            if (!ReservationRequired)
            {
                _logger.LogWarning(
                    "Standard Bank dispatch for UETR {Uetr} is not reserving funds: sourceVaultId or amount absent",
                    request.Uetr);
                return (true, null, null);
            }

            _logger.LogError(
                "HIGH Standard Bank dispatch rejected for UETR {Uetr}: sourceVaultId and amount are required "
                + "to reserve funds before transmission errorTopic={ErrorTopic}",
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
                    IdempotencyKey: $"standardbank-iso20022:{request.Uetr}",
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
                "HIGH Standard Bank dispatch rejected for UETR {Uetr}: could not reserve {Amount} from vault "
                + "errorTopic={ErrorTopic}",
                request.Uetr, amount, "korenet-settlement-errors");
            return (false, null, $"Funds could not be reserved: {ex.Message}");
        }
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
                "HIGH Standard Bank reservation {ReservationId} not released after failed dispatch for UETR "
                + "{Uetr} errorTopic={ErrorTopic}",
                reservationId, uetr, "korenet-settlement-errors");
        }
    }
}
