using KoreNet.API.Models;
using KoreNet.API.Models.ISO20022;

namespace KoreNet.API.Services;

public class StandardBankIso20022OrchestrationService : IStandardBankIso20022OrchestrationService
{
    private readonly IStandardBankApiService _standardBankApi;
    private readonly IStandardBankIso20022AckStore _ackStore;
    private readonly IISO20022OrchestratorService _isoOrchestrator;
    private readonly StandardBank.IStandardBankBankAckPersister _ackPersister;
    private readonly ILogger<StandardBankIso20022OrchestrationService> _logger;

    public StandardBankIso20022OrchestrationService(
        IStandardBankApiService standardBankApi,
        IStandardBankIso20022AckStore ackStore,
        IISO20022OrchestratorService isoOrchestrator,
        StandardBank.IStandardBankBankAckPersister ackPersister,
        ILogger<StandardBankIso20022OrchestrationService> logger)
    {
        _standardBankApi = standardBankApi;
        _ackStore = ackStore;
        _isoOrchestrator = isoOrchestrator;
        _ackPersister = ackPersister;
        _logger = logger;
    }

    public async Task<StandardBankIso20022InitiationResult> SubmitPain001Async(
        StandardBankIso20022InitiationRequest request,
        CancellationToken ct = default)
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

        var result = await _standardBankApi.SubmitH2HPain001Async(request, StandardBankRail.H2H, ct);
        if (result.Success)
        {
            _ackStore.RegisterInitiation(request.Uetr, request.RunbookId, result.StandardBankPaymentId);
        }
        return result;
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
            IdempotencyKey = $"4ONE7-SB-{request.RunbookId}"
        }, ct);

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
                BeneficiaryAccount = leg.AccountNumber,
                BeneficiaryName = leg.BeneficiaryName,
                BeneficiaryBic = "SBZAZAJJ",
                Amount = amount,
                Currency = leg.Currency,
                Channel = "HOST_TO_HOST",
                PaymentType = "INTRA",
            }, ct);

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
                    return state;
                }
            }

            await Task.Delay(pollInterval, ct);
        }

        _ackStore.TryGet(uetr, out var finalState);
        return finalState;
    }
}
