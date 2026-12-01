namespace OmegaOmega.KoreNet.Core.Options;

public sealed class OmegaOmegaPortalOptions
{
    public string EnvironmentName { get; set; } = "LocalDev";
    public bool EnableCinematicMode { get; set; } = true;
    public bool InfinityModeEnabled { get; set; } = true;
    public string DefaultRole { get; set; } = "Admin";
    /// <summary>The portal's public host — used for absolute links and evidence references.</summary>
    public string PublicBaseUrl { get; set; } = "https://omega-portal.korenet.cloud";
}
