using KoreNet.API.Models;
using KoreNet.API.Models.ISO20022;

namespace KoreNet.API.Services;

public class FnbIso20022OrchestrationService : IFnbIso20022OrchestrationService
{
    private readonly IFnbApiService _fnbApi;
    private readonly IFnbIso20022AckStore _ackStore;
    private readonly IISO20022OrchestratorService _isoOrchestrator;
    private readonly ILogger<FnbIso20022OrchestrationService> _logger;

    public FnbIso20022OrchestrationService(
        IFnbApiService fnbApi,
        IFnbIso20022AckStore ackStore,
        IISO20022OrchestratorService isoOrchestrator,
        ILogger<FnbIso20022OrchestrationService> logger)
    {
        _fnbApi = fnbApi;
        _ackStore = ackStore;
        _isoOrchestrator = isoOrchestrator;
        _logger = logger;
    }

    public async Task<FnbIso20022InitiationResult> SubmitPain001Async(
        FnbIso20022InitiationRequest request,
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

        var result = await _fnbApi.SubmitCrossBorderPain001Async(request, ct);
        if (result.Success)
        {
            _ackStore.RegisterInitiation(new FnbIso20022InitiationContext
            {
                Uetr = request.Uetr,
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

        var initiation = await SubmitPain001Async(new FnbIso20022InitiationRequest
        {
            Pain001Xml = request.Pain001Xml,
            Uetr = request.Uetr,
            RunbookId = request.RunbookId,
            TransactionId = request.TransactionId,
            CorrelationId = request.CorrelationId,
            IdempotencyKey = $"4ONE7-{request.RunbookId}"
        }, ct);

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

        return _ackStore.TryGet(uetr, out var state) ? state : null;
    }
}
