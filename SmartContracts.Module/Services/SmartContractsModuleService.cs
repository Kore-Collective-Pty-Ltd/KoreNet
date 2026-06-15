using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace SmartContracts.Module.Services;

public class SmartContractsModuleService : ISmartContractsModuleService
{
    private readonly ILogger<SmartContractsModuleService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;

    private static string KoreChainEndpoint =>
        Environment.GetEnvironmentVariable("KORECHAIN_API_ENDPOINT")
        ?? "https://api.korenet.cloud/api/v1/korechain";

    public SmartContractsModuleService(
        ILogger<SmartContractsModuleService> logger,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
    }

    private async Task<JsonElement> PostAsync(string path, object payload, CancellationToken ct)
    {
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{KoreChainEndpoint}{path}", payload, ct);
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
    }

    private async Task<JsonElement> GetAsync(string path, CancellationToken ct)
    {
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{KoreChainEndpoint}{path}", ct);
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
    }

    private static string Str(JsonElement el, string prop, string fallback = "")
    {
        return el.TryGetProperty(prop, out var v) ? v.GetString() ?? fallback : fallback;
    }

    private static int Int(JsonElement el, string prop, int fallback = 0)
    {
        return el.TryGetProperty(prop, out var v) ? v.GetInt32() : fallback;
    }

    private static decimal Dec(JsonElement el, string prop, decimal fallback = 0)
    {
        return el.TryGetProperty(prop, out var v) ? v.GetDecimal() : fallback;
    }

    private static bool Bool(JsonElement el, string prop)
    {
        return el.TryGetProperty(prop, out var v) && v.GetBoolean();
    }

    private static DateTime Dt(JsonElement el, string prop)
    {
        return el.TryGetProperty(prop, out var v) ? v.GetDateTime() : DateTime.UtcNow;
    }

    public async Task<EscrowCreationResult> CreateEscrowAsync(EscrowCreationRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Creating escrow on {Chain} for {Depositor}", request.Chain, request.Depositor);
        var body = await PostAsync("/escrow/create", new
        {
            request.Chain, request.Depositor, request.Beneficiary, request.Agent,
            request.Amount, request.Currency, request.TokenAddress, request.Conditions,
            request.Purpose, request.IsRegulatory, request.AuthorizedSigners, request.RequiredSignatures
        }, ct);
        return new EscrowCreationResult
        {
            Success = true,
            EscrowId = body.GetProperty("escrowId").GetString() ?? "",
            ContractAddress = Str(body, "contractAddress"),
            TransactionHash = body.GetProperty("transactionHash").GetString() ?? "",
            AnchorHash = Str(body, "anchorHash"),
            ConditionHashes = new List<string>(),
            CreatedAt = DateTime.UtcNow
        };
    }

    public async Task<EscrowFundingResult> FundEscrowAsync(string escrowId, decimal amount, string currency, string funderAddress, CancellationToken ct = default)
    {
        var body = await PostAsync($"/escrow/{escrowId}/fund", new { amount, currency, funderAddress }, ct);
        return new EscrowFundingResult
        {
            Success = true, EscrowId = escrowId,
            TransactionHash = body.GetProperty("transactionHash").GetString() ?? "",
            FundedAt = DateTime.UtcNow,
            NewState = Str(body, "state", "FUNDED")
        };
    }

    public async Task<EscrowReleaseResult> ReleaseEscrowAsync(string escrowId, List<string> signerIds, List<string> signatures, CancellationToken ct = default)
    {
        var body = await PostAsync($"/escrow/{escrowId}/release", new { signerIds, signatures }, ct);
        return new EscrowReleaseResult
        {
            Success = true, EscrowId = escrowId,
            TransactionHash = body.GetProperty("transactionHash").GetString() ?? "",
            SettlementId = Str(body, "settlementId"),
            ReleasedAt = DateTime.UtcNow, NewState = "RELEASED"
        };
    }

    public async Task<EscrowDetailsResult> GetEscrowDetailsAsync(string escrowId, CancellationToken ct = default)
    {
        var body = await GetAsync($"/escrow/{escrowId}", ct);
        return new EscrowDetailsResult
        {
            Success = true, EscrowId = escrowId,
            Depositor = Str(body, "depositor"), Beneficiary = Str(body, "beneficiary"),
            Agent = Str(body, "agent"), Amount = Dec(body, "amount"),
            Currency = Str(body, "currency"), TokenAddress = Str(body, "tokenAddress"),
            State = Str(body, "state"), CreatedAt = Dt(body, "createdAt"),
            Purpose = Str(body, "purpose"), IsRegulatory = Bool(body, "isRegulatory"),
            ConditionsMet = Int(body, "conditionsMet"), TotalConditions = Int(body, "totalConditions"),
            ContractAddress = Str(body, "contractAddress"), Chain = Str(body, "chain")
        };
    }

    public async Task<MultiSigWalletResult> CreateMultiSigWalletAsync(string chain, List<string> owners, int requiredSignatures, string name, CancellationToken ct = default)
    {
        var body = await PostAsync("/multisig/create", new { chain, owners, requiredSignatures, name }, ct);
        return new MultiSigWalletResult
        {
            Success = true,
            WalletId = body.GetProperty("walletId").GetString() ?? "",
            ContractAddress = Str(body, "contractAddress"),
            TransactionHash = body.GetProperty("transactionHash").GetString() ?? "",
            CreatedAt = DateTime.UtcNow
        };
    }

    public async Task<MultiSigTransactionResult> SubmitMultiSigTransactionAsync(string walletId, string toAddress, decimal amount, string currency, string data, string submitterId, CancellationToken ct = default)
    {
        var body = await PostAsync($"/multisig/{walletId}/submit", new { toAddress, amount, currency, data, submitterId }, ct);
        return new MultiSigTransactionResult
        {
            Success = true,
            TransactionId = body.GetProperty("transactionId").GetString() ?? "",
            WalletId = walletId,
            ApprovalsNeeded = Int(body, "approvalsNeeded", 2),
            SubmittedAt = DateTime.UtcNow
        };
    }

    public async Task<MultiSigApprovalResult> ApproveMultiSigTransactionAsync(string walletId, string transactionId, string approverId, string signature, CancellationToken ct = default)
    {
        var body = await PostAsync($"/multisig/{walletId}/approve", new { transactionId, approverId, signature }, ct);
        return new MultiSigApprovalResult
        {
            Success = true, TransactionId = transactionId,
            CurrentApprovals = Int(body, "currentApprovals", 1),
            RequiredApprovals = Int(body, "requiredApprovals", 2),
            CanExecute = Bool(body, "canExecute"),
            ApprovedAt = DateTime.UtcNow
        };
    }

    public async Task<MultiSigExecutionResult> ExecuteMultiSigTransactionAsync(string walletId, string transactionId, string executorId, CancellationToken ct = default)
    {
        var body = await PostAsync($"/multisig/{walletId}/execute", new { transactionId, executorId }, ct);
        return new MultiSigExecutionResult
        {
            Success = true, TransactionId = transactionId,
            TransactionHash = body.GetProperty("transactionHash").GetString() ?? "",
            ExecutedAt = DateTime.UtcNow, NewState = "EXECUTED"
        };
    }

    public async Task<TimeLockCreationResult> CreateTimeLockAsync(string chain, string beneficiary, decimal amount, string currency, string tokenAddress, DateTime unlockTime, string depositor, CancellationToken ct = default)
    {
        var body = await PostAsync("/timelock/create", new { chain, beneficiary, amount, currency, tokenAddress, unlockTime, depositor }, ct);
        return new TimeLockCreationResult
        {
            Success = true,
            TimelockId = body.GetProperty("timelockId").GetString() ?? "",
            ContractAddress = Str(body, "contractAddress"),
            TransactionHash = body.GetProperty("transactionHash").GetString() ?? "",
            UnlockTime = unlockTime, CreatedAt = DateTime.UtcNow
        };
    }

    public async Task<TimeLockReleaseResult> ReleaseTimeLockAsync(string timelockId, string claimerAddress, CancellationToken ct = default)
    {
        var body = await PostAsync($"/timelock/{timelockId}/release", new { claimerAddress }, ct);
        return new TimeLockReleaseResult
        {
            Success = true, TimelockId = timelockId,
            TransactionHash = body.GetProperty("transactionHash").GetString() ?? "",
            AmountReleased = Dec(body, "amountReleased"),
            ReleasedAt = DateTime.UtcNow
        };
    }

    public async Task<TimeLockStatusResult> GetTimeLockStatusAsync(string timelockId, CancellationToken ct = default)
    {
        var body = await GetAsync($"/timelock/{timelockId}", ct);
        return new TimeLockStatusResult
        {
            Success = true, TimelockId = timelockId,
            State = Str(body, "state"), Amount = Dec(body, "amount"),
            Currency = Str(body, "currency"), Beneficiary = Str(body, "beneficiary"),
            UnlockTime = Dt(body, "unlockTime"), IsUnlocked = Bool(body, "isUnlocked"),
            CreatedAt = Dt(body, "createdAt")
        };
    }

    public async Task<VestingCreationResult> CreateVestingScheduleAsync(VestingScheduleRequest request, CancellationToken ct = default)
    {
        var body = await PostAsync("/vesting/create", new
        {
            request.Chain, request.Beneficiary, request.TotalAmount, request.Currency,
            request.TokenAddress, request.StartTime,
            cliffDurationSeconds = (long)request.CliffDuration.TotalSeconds,
            vestingDurationSeconds = (long)request.VestingDuration.TotalSeconds,
            request.Revocable, request.Grantor
        }, ct);
        return new VestingCreationResult
        {
            Success = true,
            VestingId = body.GetProperty("vestingId").GetString() ?? "",
            ContractAddress = Str(body, "contractAddress"),
            TransactionHash = body.GetProperty("transactionHash").GetString() ?? "",
            CliffEndTime = request.StartTime.Add(request.CliffDuration),
            VestingEndTime = request.StartTime.Add(request.VestingDuration),
            CreatedAt = DateTime.UtcNow
        };
    }

    public async Task<VestingClaimResult> ClaimVestedTokensAsync(string vestingId, string claimerAddress, CancellationToken ct = default)
    {
        var body = await PostAsync($"/vesting/{vestingId}/claim", new { claimerAddress }, ct);
        return new VestingClaimResult
        {
            Success = true, VestingId = vestingId,
            TransactionHash = body.GetProperty("transactionHash").GetString() ?? "",
            AmountClaimed = Dec(body, "amountClaimed"),
            RemainingVested = Dec(body, "remainingVested"),
            ClaimedAt = DateTime.UtcNow
        };
    }

    public async Task<VestingStatusResult> GetVestingStatusAsync(string vestingId, CancellationToken ct = default)
    {
        var body = await GetAsync($"/vesting/{vestingId}", ct);
        return new VestingStatusResult
        {
            Success = true, VestingId = vestingId,
            Beneficiary = Str(body, "beneficiary"), TotalAmount = Dec(body, "totalAmount"),
            VestedAmount = Dec(body, "vestedAmount"), ClaimedAmount = Dec(body, "claimedAmount"),
            ClaimableAmount = Dec(body, "claimableAmount"), Currency = Str(body, "currency"),
            StartTime = Dt(body, "startTime"), CliffEndTime = Dt(body, "cliffEndTime"),
            VestingEndTime = Dt(body, "vestingEndTime"), IsRevoked = Bool(body, "isRevoked")
        };
    }

    public async Task<AtomicSwapInitiationResult> InitiateAtomicSwapAsync(AtomicSwapRequest request, CancellationToken ct = default)
    {
        var body = await PostAsync("/atomicswap/initiate", new
        {
            request.SourceChain, request.TargetChain, request.InitiatorAddress,
            request.ParticipantAddress, request.SourceAmount, request.SourceCurrency,
            request.TargetAmount, request.TargetCurrency,
            timelockSeconds = (long)request.TimelockDuration.TotalSeconds
        }, ct);
        return new AtomicSwapInitiationResult
        {
            Success = true,
            SwapId = body.GetProperty("swapId").GetString() ?? "",
            SecretHash = Str(body, "secretHash"),
            SourceContractAddress = Str(body, "sourceContractAddress"),
            SourceTransactionHash = body.GetProperty("sourceTransactionHash").GetString() ?? "",
            TimelockExpiry = DateTime.UtcNow.Add(request.TimelockDuration),
            InitiatedAt = DateTime.UtcNow
        };
    }

    public async Task<AtomicSwapCompletionResult> CompleteAtomicSwapAsync(string swapId, string secret, string claimerAddress, CancellationToken ct = default)
    {
        var body = await PostAsync($"/atomicswap/{swapId}/complete", new { secret, claimerAddress }, ct);
        return new AtomicSwapCompletionResult
        {
            Success = true, SwapId = swapId,
            SourceTransactionHash = Str(body, "sourceTransactionHash"),
            TargetTransactionHash = Str(body, "targetTransactionHash"),
            CompletedAt = DateTime.UtcNow
        };
    }

    public async Task<AtomicSwapRefundResult> RefundAtomicSwapAsync(string swapId, string refundAddress, CancellationToken ct = default)
    {
        var body = await PostAsync($"/atomicswap/{swapId}/refund", new { refundAddress }, ct);
        return new AtomicSwapRefundResult
        {
            Success = true, SwapId = swapId,
            TransactionHash = body.GetProperty("transactionHash").GetString() ?? "",
            RefundedAmount = Dec(body, "refundedAmount"),
            RefundedAt = DateTime.UtcNow
        };
    }

    public async Task<AtomicSwapStatusResult> GetAtomicSwapStatusAsync(string swapId, CancellationToken ct = default)
    {
        var body = await GetAsync($"/atomicswap/{swapId}", ct);
        return new AtomicSwapStatusResult
        {
            Success = true, SwapId = swapId,
            State = Str(body, "state"), SourceChain = Str(body, "sourceChain"),
            TargetChain = Str(body, "targetChain"), SourceAmount = Dec(body, "sourceAmount"),
            SourceCurrency = Str(body, "sourceCurrency"), TargetAmount = Dec(body, "targetAmount"),
            TargetCurrency = Str(body, "targetCurrency"), Initiator = Str(body, "initiator"),
            Participant = Str(body, "participant"), TimelockExpiry = Dt(body, "timelockExpiry"),
            IsExpired = Bool(body, "isExpired")
        };
    }

    public async Task<ContractDeploymentResult> DeployContractAsync(ContractDeploymentRequest request, CancellationToken ct = default)
    {
        var body = await PostAsync("/contracts/deploy", new
        {
            request.Chain, request.ContractType, request.Bytecode, request.Abi,
            request.ConstructorArgs, request.DeployerAddress
        }, ct);
        return new ContractDeploymentResult
        {
            Success = true,
            ContractId = body.GetProperty("contractId").GetString() ?? "",
            ContractAddress = Str(body, "contractAddress"),
            TransactionHash = body.GetProperty("transactionHash").GetString() ?? "",
            DeployedAt = DateTime.UtcNow
        };
    }

    public async Task<ContractInfoResult> GetContractInfoAsync(string contractId, CancellationToken ct = default)
    {
        var body = await GetAsync($"/contracts/{contractId}", ct);
        return new ContractInfoResult
        {
            Success = true, ContractId = contractId,
            ContractAddress = Str(body, "contractAddress"),
            ContractType = Str(body, "contractType"), Chain = Str(body, "chain"),
            Deployer = Str(body, "deployer"), DeployedAt = Dt(body, "deployedAt"),
            IsVerified = Bool(body, "isVerified"), Abi = Str(body, "abi")
        };
    }

    public async Task<SystemStatisticsResult> GetSystemStatisticsAsync(CancellationToken ct = default)
    {
        var body = await GetAsync("/statistics", ct);
        return new SystemStatisticsResult
        {
            Success = true,
            TotalEscrows = Int(body, "totalEscrows"), ActiveEscrows = Int(body, "activeEscrows"),
            CompletedEscrows = Int(body, "completedEscrows"), TotalEscrowValue = Dec(body, "totalEscrowValue"),
            TotalMultiSigWallets = Int(body, "totalMultiSigWallets"),
            TotalTimeLocks = Int(body, "totalTimeLocks"),
            TotalVestingSchedules = Int(body, "totalVestingSchedules"),
            TotalAtomicSwaps = Int(body, "totalAtomicSwaps"),
            TotalContractsDeployed = Int(body, "totalContractsDeployed"),
            LastUpdated = DateTime.UtcNow
        };
    }
}
