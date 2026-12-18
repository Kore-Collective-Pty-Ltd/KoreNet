namespace KoreNet.Sentinel.Enums;

/// <summary>
/// Sentinel operational modes.
/// Phase 4-5: Autonomous anomaly detection and evidence capture.
/// </summary>
public enum SentinelMode
{
    /// <summary>
    /// Observer mode - Monitor only, no actions taken.
    /// Passive monitoring of transaction states.
    /// Logs anomalies without intervention.
    /// </summary>
    Observer = 0,

    /// <summary>
    /// Active mode - Generate ops packs.
    /// Creates operational packages for detected issues.
    /// Generates technical inquiry packs.
    /// Prepares escalation documentation.
    /// </summary>
    Active = 1,

    /// <summary>
    /// Forensic mode - Auto-capture evidence.
    /// Automatically captures evidence on anomaly detection.
    /// Generates forensics-report.pdf, event-timeline.json, hash-proof.txt.
    /// </summary>
    Forensic = 2,

    /// <summary>
    /// Autonomous mode - Policy-bounded execution.
    /// Executes within defined policy boundaries.
    /// Respects human gates for Tier 5 escalations.
    /// Auto-escalates through tiers 0-4.
    /// </summary>
    Autonomous = 3
}

/// <summary>
/// Types of anomalies detected by Sentinel.
/// </summary>
public enum AnomalyType
{
    /// <summary>
    /// Funds arrived but not posted to ledger.
    /// </summary>
    NonPosting = 0,

    /// <summary>
    /// Funds locked without clear reason or authorization.
    /// </summary>
    SoftLock = 1,

    /// <summary>
    /// Funds visible but not available for use.
    /// </summary>
    AvailabilitySuppression = 2,

    /// <summary>
    /// Posting delay exceeds threshold.
    /// </summary>
    PostingDelay = 3,

    /// <summary>
    /// Balance mismatch between systems.
    /// </summary>
    BalanceMismatch = 4,

    /// <summary>
    /// Transaction sequence anomaly.
    /// </summary>
    SequenceAnomaly = 5,

    /// <summary>
    /// Visibility state inconsistency.
    /// </summary>
    VisibilityInconsistency = 6,

    /// <summary>
    /// Authorization anomaly detected.
    /// </summary>
    AuthorizationAnomaly = 7,

    /// <summary>
    /// Compliance hold without proper documentation.
    /// </summary>
    UndocumentedHold = 8,

    /// <summary>
    /// System timing anomaly.
    /// </summary>
    TimingAnomaly = 9
}

/// <summary>
/// Severity levels for detected anomalies.
/// </summary>
public enum AnomalySeverity
{
    /// <summary>Informational - no action required</summary>
    Info = 0,

    /// <summary>Low severity - monitor</summary>
    Low = 1,

    /// <summary>Medium severity - attention needed</summary>
    Medium = 2,

    /// <summary>High severity - action required</summary>
    High = 3,

    /// <summary>Critical severity - immediate action required</summary>
    Critical = 4
}

/// <summary>
/// Status of anomaly detection and resolution.
/// </summary>
public enum AnomalyStatus
{
    /// <summary>Anomaly detected, awaiting analysis</summary>
    Detected = 0,

    /// <summary>Anomaly under investigation</summary>
    Investigating = 1,

    /// <summary>Evidence being captured</summary>
    CapturingEvidence = 2,

    /// <summary>Ops pack generated</summary>
    OpsPackGenerated = 3,

    /// <summary>Escalated to higher tier</summary>
    Escalated = 4,

    /// <summary>Awaiting human acknowledgment</summary>
    AwaitingHumanAck = 5,

    /// <summary>Anomaly resolved</summary>
    Resolved = 6,

    /// <summary>Anomaly dismissed as false positive</summary>
    Dismissed = 7,

    /// <summary>Anomaly closed with no action</summary>
    Closed = 8
}

/// <summary>
/// Types of ops packs that can be generated.
/// </summary>
public enum OpsPackType
{
    /// <summary>Technical inquiry pack for initial investigation</summary>
    TechnicalInquiry = 0,

    /// <summary>Operations evidence pack for escalation</summary>
    OpsEvidence = 1,

    /// <summary>Compliance notice pack</summary>
    ComplianceNotice = 2,

    /// <summary>Executive brief pack</summary>
    ExecutiveBrief = 3,

    /// <summary>Regulatory readiness pack</summary>
    RegulatoryReadiness = 4,

    /// <summary>Forensic evidence bundle</summary>
    ForensicBundle = 5
}

/// <summary>
/// Policy execution boundaries for autonomous mode.
/// </summary>
public enum PolicyBoundary
{
    /// <summary>No autonomous actions allowed</summary>
    None = 0,

    /// <summary>Only observation and logging allowed</summary>
    ObserveOnly = 1,

    /// <summary>Can generate packs but not escalate</summary>
    GeneratePacksOnly = 2,

    /// <summary>Can auto-escalate through tiers 0-2</summary>
    AutoEscalateLow = 3,

    /// <summary>Can auto-escalate through tiers 0-4</summary>
    AutoEscalateMedium = 4,

    /// <summary>Full autonomous execution with human gate at tier 5</summary>
    FullWithHumanGate = 5,

    /// <summary>Full autonomous execution — no human gates, all tiers auto-escalate</summary>
    FullAutonomous = 6
}
