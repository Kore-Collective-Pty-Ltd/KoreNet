namespace KoreNet.Common.Krpt;

// One concrete handler per canonical AI trigger. Behaviour lives in the base; these exist
// so each canonical identity is declared and discoverable in the compiled-handler inventory.

public sealed class KrptAiLearningSignalHandler(KrptTriggerRegistry registry, IKrptAiAuditSink sink)
    : KrptAiHandlerBase(registry, sink)
{
    public const string Id = "KRPT.AI.LEARNING_SIGNAL";
    public override string TriggerId => Id;
}

public sealed class KrptAiLearningValidatedHandler(KrptTriggerRegistry registry, IKrptAiAuditSink sink)
    : KrptAiHandlerBase(registry, sink)
{
    public const string Id = "KRPT.AI.LEARNING_VALIDATED";
    public override string TriggerId => Id;
}

public sealed class KrptAiLearningRejectedHandler(KrptTriggerRegistry registry, IKrptAiAuditSink sink)
    : KrptAiHandlerBase(registry, sink)
{
    public const string Id = "KRPT.AI.LEARNING_REJECTED";
    public override string TriggerId => Id;
}

public sealed class KrptAiTrainingGapHandler(KrptTriggerRegistry registry, IKrptAiAuditSink sink)
    : KrptAiHandlerBase(registry, sink)
{
    public const string Id = "KRPT.AI.TRAINING_GAP";
    public override string TriggerId => Id;
}

public sealed class KrptAiTrainingCreatedHandler(KrptTriggerRegistry registry, IKrptAiAuditSink sink)
    : KrptAiHandlerBase(registry, sink)
{
    public const string Id = "KRPT.AI.TRAINING_CREATED";
    public override string TriggerId => Id;
}

public sealed class KrptAiEvaluationFailedHandler(KrptTriggerRegistry registry, IKrptAiAuditSink sink)
    : KrptAiHandlerBase(registry, sink)
{
    public const string Id = "KRPT.AI.EVALUATION_FAILED";
    public override string TriggerId => Id;
}

public sealed class KrptAiEvaluationPassedHandler(KrptTriggerRegistry registry, IKrptAiAuditSink sink)
    : KrptAiHandlerBase(registry, sink)
{
    public const string Id = "KRPT.AI.EVALUATION_PASSED";
    public override string TriggerId => Id;
}

public sealed class KrptAiModelDriftHandler(KrptTriggerRegistry registry, IKrptAiAuditSink sink)
    : KrptAiHandlerBase(registry, sink)
{
    public const string Id = "KRPT.AI.MODEL_DRIFT";
    public override string TriggerId => Id;
}

// HIGH + MAKER_CHECKER + APPROVAL_REQUIRED: the dispatcher refuses it without a signed gate;
// the handler still only records the validated request.
public sealed class KrptAiModelChangedHandler(KrptTriggerRegistry registry, IKrptAiAuditSink sink)
    : KrptAiHandlerBase(registry, sink)
{
    public const string Id = "KRPT.AI.MODEL_CHANGED";
    public override string TriggerId => Id;
}

public sealed class KrptAiPromptChangedHandler(KrptTriggerRegistry registry, IKrptAiAuditSink sink)
    : KrptAiHandlerBase(registry, sink)
{
    public const string Id = "KRPT.AI.PROMPT_CHANGED";
    public override string TriggerId => Id;
}

public sealed class KrptAiKnowledgeChangedHandler(KrptTriggerRegistry registry, IKrptAiAuditSink sink)
    : KrptAiHandlerBase(registry, sink)
{
    public const string Id = "KRPT.AI.KNOWLEDGE_CHANGED";
    public override string TriggerId => Id;
}
