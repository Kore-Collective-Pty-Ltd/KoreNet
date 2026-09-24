namespace KoreNet.Ops.Domain.Interfaces;

using KoreNet.Ops.Domain.Models;

public interface IPostingEvidenceEvaluator
{
    PostingEvidence Evaluate(PostingEvidence evidence);
}
