namespace OmegaOmega.KoreNet.Core.Options;

public sealed class OmegaOmegaPortalOptions
{
    public string EnvironmentName { get; set; } = "LocalDev";
    public bool EnableCinematicMode { get; set; } = true;
    public bool InfinityModeEnabled { get; set; } = true;
    public string DefaultRole { get; set; } = "Admin";
}
