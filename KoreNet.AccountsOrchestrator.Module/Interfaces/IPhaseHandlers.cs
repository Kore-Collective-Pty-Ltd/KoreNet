using KoreNet.AccountsOrchestrator.Module.Models;

namespace KoreNet.AccountsOrchestrator.Module.Interfaces;

public interface IPhaseHandler
{
    BankCasePhase Phase { get; }
    Task<BankCase> ExecuteAsync(BankCase bankCase, CancellationToken cancellationToken = default);
    Task<bool> CanExecuteAsync(BankCase bankCase, CancellationToken cancellationToken = default);
}

public interface IPhase0CapabilityProofHandler : IPhaseHandler { }
public interface IPhase1ProfileLinkHandler : IPhaseHandler { }
public interface IPhase2AccountPlanHandler : IPhaseHandler { }
public interface IPhase3PackGenerationHandler : IPhaseHandler { }
public interface IPhase4LickHumanAckHandler : IPhaseHandler { }
public interface IPhase5SubmissionHandler : IPhaseHandler { }
public interface IPhase6BankConfirmationIngestHandler : IPhaseHandler { }
public interface IPhase7CustomerFacingVerificationHandler : IPhaseHandler { }
public interface IPhase8CourtesyDepositCommitmentsHandler : IPhaseHandler { }
public interface IPhase9CreditFacilitiesHandler : IPhaseHandler { }
public interface IPhase10LiquidityPoolsHandler : IPhaseHandler { }
public interface IPhase11LedgerSyncHandler : IPhaseHandler { }
public interface IPhase12KoreChainAnchoringHandler : IPhaseHandler { }

public interface IPhaseHandlerFactory
{
    IPhaseHandler GetHandler(BankCasePhase phase);
    IEnumerable<IPhaseHandler> GetAllHandlers();
}
