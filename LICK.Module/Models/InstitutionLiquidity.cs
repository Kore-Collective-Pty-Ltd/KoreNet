using System.Collections.Generic;

namespace LICK.Module.Models
{
    public sealed record InstitutionLiquidity(string InstitutionId, IReadOnlyDictionary<string, double> AssetLiquidity);
}
