using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.AccountsOrchestrator.Module.Handlers;

public class Phase10LiquidityPoolsHandler : IPhase10LiquidityPoolsHandler
{
    private readonly ILogger<Phase10LiquidityPoolsHandler> _logger;
    private readonly IBankCaseRepository _bankCaseRepository;
    private readonly IUVEventService _uvEventService;
    private readonly ILiquidityPoolService _liquidityPoolService;
    private readonly LiquidityPoolsPolicy _poolsPolicy;

    public BankCasePhase Phase => BankCasePhase.Phase10_LiquidityPools;

    public Phase10LiquidityPoolsHandler(
        ILogger<Phase10LiquidityPoolsHandler> logger,
        IBankCaseRepository bankCaseRepository,
        IUVEventService uvEventService,
        ILiquidityPoolService liquidityPoolService,
        IOptions<LiquidityPoolsPolicy> poolsPolicy)
    {
        _logger = logger;
        _bankCaseRepository = bankCaseRepository;
        _uvEventService = uvEventService;
        _liquidityPoolService = liquidityPoolService;
        _poolsPolicy = poolsPolicy.Value;
    }

    public Task<bool> CanExecuteAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var canExecute = bankCase.State == BankCaseState.FACILITY_REQUEST_COMPLETE ||
                         bankCase.State == BankCaseState.LIQUIDITY_POOL_SETUP_IN_PROGRESS;
        return Task.FromResult(canExecute); // Production: sync result wrapped
    }

    public async Task<BankCase> ExecuteAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Phase 10: Starting liquidity pools setup for bank {BankName}", bankCase.BankName);

        bankCase.State = BankCaseState.LIQUIDITY_POOL_SETUP_IN_PROGRESS;
        bankCase.CurrentPhase = BankCasePhase.Phase10_LiquidityPools;
        await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);

        try
        {
            var activeAccounts = bankCase.VerifiedAccounts
                .Where(a => a.State == AccountState.ACTIVE_CUSTOMER_FACING)
                .ToList();

            var verifiedFacilities = bankCase.CreditFacilities
                .Where(f => f.State == FacilityState.FACILITY_VERIFIED)
                .ToList();

            if (activeAccounts.Count == 0)
            {
                _logger.LogWarning("Phase 10: No active customer-facing accounts for bank {BankName}, cannot create pools", 
                    bankCase.BankName);
                
                bankCase.State = BankCaseState.HOLD;
                bankCase.HoldReason = "No active customer-facing accounts available for liquidity pool setup";
                await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
                return bankCase;
            }

            // Configuration binder appends configured entries after pre-populated defaults
            // instead of replacing them; deduplicate by pool type preferring the LAST entry
            // per type, since appended entries are the ones carrying configuration.
            var poolDefinitions = _poolsPolicy.Pools
                .GroupBy(p => p.Type)
                .Select(g => g.Last())
                .ToList();

            foreach (var poolDef in poolDefinitions)
            {
                var existingPool = bankCase.LiquidityPools.FirstOrDefault(p => p.PoolType == poolDef.Type);

                if (existingPool == null)
                {
                    var pool = await _liquidityPoolService.CreatePoolAsync(
                        poolDef.Type, 
                        poolDef.Name, 
                        cancellationToken);

                    var accountsForPool = GetAccountsForPoolType(activeAccounts, poolDef.Type);
                    foreach (var account in accountsForPool)
                    {
                        pool = await _liquidityPoolService.LinkAccountToPoolAsync(pool, account.Id, cancellationToken);
                    }

                    var facilitiesForPool = GetFacilitiesForPoolType(verifiedFacilities, poolDef.Type);
                    foreach (var facility in facilitiesForPool)
                    {
                        pool = await _liquidityPoolService.LinkFacilityToPoolAsync(pool, facility.Id, cancellationToken);
                    }

                    bankCase.LiquidityPools.Add(pool);

                    _logger.LogInformation("Phase 10: Created {PoolType} pool with {AccountCount} accounts and {FacilityCount} facilities", 
                        poolDef.Type, accountsForPool.Count, facilitiesForPool.Count);
                }
            }

            foreach (var pool in bankCase.LiquidityPools)
            {
                var isValid = await _liquidityPoolService.ValidatePoolLinksAsync(pool, cancellationToken);
                if (!isValid)
                {
                    _logger.LogWarning("Phase 10: Pool {PoolName} validation failed - contains non-verified references", 
                        pool.Name);
                }
            }

            bankCase.State = BankCaseState.LIQUIDITY_POOL_SETUP_COMPLETE;
            bankCase.CurrentPhase = BankCasePhase.Phase11_LedgerSyncMergeReconcileBroadcast;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);

            _logger.LogInformation("Phase 10: Liquidity pools setup complete for bank {BankName}. Pools: {Count}", 
                bankCase.BankName, bankCase.LiquidityPools.Count);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Phase 10: Error during liquidity pools setup for bank {BankName}", bankCase.BankName);
            bankCase.State = BankCaseState.ERROR;
            bankCase.ErrorMessage = ex.Message;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
            await _uvEventService.EmitErrorAsync(bankCase, ex.Message, cancellationToken);
        }

        return bankCase;
    }

    private List<VerifiedAccount> GetAccountsForPoolType(List<VerifiedAccount> accounts, LiquidityPoolType poolType)
    {
        return poolType switch
        {
            LiquidityPoolType.Treasury => accounts.Where(a => a.Type == AccountType.Treasury).ToList(),
            LiquidityPoolType.Vault => accounts.Where(a => a.Type == AccountType.Custodial || a.Type == AccountType.Omnibus).ToList(),
            LiquidityPoolType.Infinity => accounts.Where(a => a.Type == AccountType.Settlement || a.Type == AccountType.Clearing).ToList(),
            LiquidityPoolType.Omega => accounts.Where(a => a.Type == AccountType.Correspondent || a.Type == AccountType.Nostro).ToList(),
            _ => new List<VerifiedAccount>()
        };
    }

    private List<CreditFacilityRequest> GetFacilitiesForPoolType(List<CreditFacilityRequest> facilities, LiquidityPoolType poolType)
    {
        return poolType switch
        {
            LiquidityPoolType.Treasury => facilities.Where(f => f.FacilityType.Contains("Treasury", StringComparison.OrdinalIgnoreCase)).ToList(),
            LiquidityPoolType.Infinity => facilities.Where(f => f.FacilityType.Contains("Overdraft", StringComparison.OrdinalIgnoreCase) || 
                                                                f.FacilityType.Contains("Credit", StringComparison.OrdinalIgnoreCase)).ToList(),
            _ => new List<CreditFacilityRequest>()
        };
    }
}
