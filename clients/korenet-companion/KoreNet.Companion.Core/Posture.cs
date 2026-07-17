namespace KoreNet.Companion.Core;

/// <summary>Overall operational posture served by the Command Centre (#4).</summary>
public enum Posture
{
    Unknown,
    Green,
    Amber,
    Red,
}

public static class PostureMap
{
    public static Posture Parse(string? value) => value?.ToUpperInvariant() switch
    {
        "GREEN" => Posture.Green,
        "AMBER" => Posture.Amber,
        "RED" => Posture.Red,
        _ => Posture.Unknown,
    };

    /// <summary>Hex color for the posture (matches the web mission-control palette).</summary>
    public static string Color(Posture posture) => posture switch
    {
        Posture.Green => "#1A7F37",
        Posture.Amber => "#BF8700",
        Posture.Red => "#CF222E",
        _ => "#57606A",
    };

    public static string Label(Posture posture) => posture switch
    {
        Posture.Green => "All systems nominal",
        Posture.Amber => "Degraded — attention required",
        Posture.Red => "Critical — immediate action",
        _ => "Unknown",
    };
}
