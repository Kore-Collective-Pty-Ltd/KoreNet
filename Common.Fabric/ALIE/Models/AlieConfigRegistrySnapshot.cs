using System.Collections.Generic;

namespace Common.Fabric.ALIE.Models;

internal sealed class AlieConfigRegistrySnapshot
{
    public Dictionary<string, List<AlieConfigVersion>> ConfigStore { get; set; } = new();
}