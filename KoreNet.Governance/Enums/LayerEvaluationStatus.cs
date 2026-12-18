namespace KoreNet.Governance.Enums;

/// <summary>
/// Status of an individual layer evaluation within the governance pipeline.
/// </summary>
public enum LayerEvaluationStatus
{
    /// <summary>Layer evaluation passed with no issues.</summary>
    Pass = 0,

    /// <summary>Layer evaluation passed but with advisory warnings.</summary>
    PassWithWarnings = 1,

    /// <summary>Layer evaluation resulted in a conditional pass requiring action.</summary>
    ConditionalPass = 2,

    /// <summary>Layer evaluation failed — transaction should be held.</summary>
    Fail = 3,

    /// <summary>Layer evaluation triggered a hard rejection.</summary>
    HardReject = 4,

    /// <summary>Layer evaluation was skipped due to degraded data availability.</summary>
    Degraded = 5,

    /// <summary>Layer evaluation encountered an error during processing.</summary>
    Error = 6
}
