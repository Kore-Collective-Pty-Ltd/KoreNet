using KoreNet.Shared.Teams.DTOs;

namespace KoreNet.Shared.Teams.Interfaces;

/// <summary>
/// Interface for case state machine.
/// Computes state transitions based on events and posts updates to Teams.
/// </summary>
public interface ICaseStateMachine
{
    /// <summary>
    /// Processes an event and computes the next state.
    /// </summary>
    /// <param name="caseDto">Current case data</param>
    /// <param name="eventDto">Event to process</param>
    /// <returns>State transition result</returns>
    StateTransitionResult ProcessEvent(TeamsCaseDto caseDto, KoreNetEventDto eventDto);

    /// <summary>
    /// Gets the valid transitions from a given state.
    /// </summary>
    /// <param name="currentState">Current state</param>
    /// <returns>List of valid next states</returns>
    IReadOnlyList<int> GetValidTransitions(int currentState);

    /// <summary>
    /// Checks if a transition is valid.
    /// </summary>
    /// <param name="fromState">Current state</param>
    /// <param name="toState">Target state</param>
    /// <returns>True if transition is valid</returns>
    bool IsValidTransition(int fromState, int toState);

    /// <summary>
    /// Gets the state name for display.
    /// </summary>
    /// <param name="state">State value</param>
    /// <returns>State name</returns>
    string GetStateName(int state);

    /// <summary>
    /// Determines if a case should be auto-resolved based on milestone.
    /// </summary>
    /// <param name="milestone">Current milestone</param>
    /// <returns>True if case should be resolved</returns>
    bool ShouldAutoResolve(string milestone);

    /// <summary>
    /// Determines if limbo is detected based on milestones.
    /// </summary>
    /// <param name="presentMilestones">Milestones that are present</param>
    /// <param name="missingMilestones">Milestones that are missing</param>
    /// <returns>True if limbo is detected</returns>
    bool IsLimboDetected(
        IEnumerable<string> presentMilestones,
        IEnumerable<string> missingMilestones);

    /// <summary>
    /// Gets the recommended next action for a state.
    /// </summary>
    /// <param name="state">Current state</param>
    /// <param name="eventType">Event type that caused the state</param>
    /// <returns>Recommended next action</returns>
    string GetRecommendedNextAction(int state, string? eventType = null);

    /// <summary>
    /// Computes the next state based on current state and event type.
    /// </summary>
    /// <param name="currentState">Current state</param>
    /// <param name="eventType">Event type</param>
    /// <returns>Next state</returns>
    int ComputeNextState(int currentState, string eventType);
}

/// <summary>
/// Result of a state transition.
/// </summary>
public sealed class StateTransitionResult
{
    /// <summary>
    /// Whether a transition occurred.
    /// </summary>
    public bool TransitionOccurred { get; set; }

    /// <summary>
    /// Previous state.
    /// </summary>
    public int PreviousState { get; set; }

    /// <summary>
    /// New state.
    /// </summary>
    public int NewState { get; set; }

    /// <summary>
    /// Previous state name.
    /// </summary>
    public string PreviousStateName { get; set; } = string.Empty;

    /// <summary>
    /// New state name.
    /// </summary>
    public string NewStateName { get; set; } = string.Empty;

    /// <summary>
    /// Summary of the transition.
    /// </summary>
    public string TransitionSummary { get; set; } = string.Empty;

    /// <summary>
    /// Recommended next action.
    /// </summary>
    public string NextAction { get; set; } = string.Empty;

    /// <summary>
    /// Whether the case should be resolved.
    /// </summary>
    public bool ShouldResolve { get; set; }

    /// <summary>
    /// Whether Teams should be notified.
    /// </summary>
    public bool ShouldNotifyTeams { get; set; }

    /// <summary>
    /// Creates a no-transition result.
    /// </summary>
    public static StateTransitionResult NoTransition(int currentState, string stateName) => new()
    {
        TransitionOccurred = false,
        PreviousState = currentState,
        NewState = currentState,
        PreviousStateName = stateName,
        NewStateName = stateName,
        ShouldNotifyTeams = false
    };

    /// <summary>
    /// Creates a transition result.
    /// </summary>
    public static StateTransitionResult Transition(
        int previousState,
        int newState,
        string previousStateName,
        string newStateName,
        string summary,
        string nextAction,
        bool shouldResolve = false) => new()
    {
        TransitionOccurred = true,
        PreviousState = previousState,
        NewState = newState,
        PreviousStateName = previousStateName,
        NewStateName = newStateName,
        TransitionSummary = summary,
        NextAction = nextAction,
        ShouldResolve = shouldResolve,
        ShouldNotifyTeams = true
    };
}
