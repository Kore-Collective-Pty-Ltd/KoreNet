namespace KoreNet.Ops.Domain.Services;

using KoreNet.Ops.Domain.Interfaces;
using KoreNet.Ops.Domain.Models;

public sealed class PostingEvidenceEvaluator : IPostingEvidenceEvaluator
{
    public PostingEvidence Evaluate(PostingEvidence evidence)
    {
        return evidence.Evaluate();
    }
}
