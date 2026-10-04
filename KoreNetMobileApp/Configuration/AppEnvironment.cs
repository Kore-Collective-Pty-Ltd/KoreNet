namespace KoreNetMobileApp.Configuration;

/// <summary>
/// Deployment environment the build is pointed at.
/// Selected at compile time via the AppEnvironment build property; never guessed at runtime.
/// </summary>
public enum AppEnvironment
{
    Local,
    Development,
    Integration,
    Uat,
    Staging,
    Production
}

/// <summary>
/// Per-environment endpoint and behaviour configuration for the mobile app.
///
/// On-device code must NOT read Environment.GetEnvironmentVariable for service
/// configuration: process-level env vars do not exist on Android/iOS, so they
/// silently resolve to defaults or empty strings. Configuration is compiled in
/// per environment and secrets are provisioned through device enrolment into
/// platform secure storage — never into this file.
/// </summary>
public sealed class MobileEnvironmentConfig
{
    public required AppEnvironment Environment { get; init; }
    public required string ApiBaseUrl { get; init; }

    /// <summary>Identity service base URL (id.* host) — verified live 2026-10-03.</summary>
    public required string IdentityBaseUrl { get; init; }

    /// <summary>
    /// Sentinel / tenant-portal host (sentinelapi.*) — serves /health and
    /// /api/sentinel/events. Verified live 2026-10-03 (KoreNet Tenant Portal
    /// 7.7.12). The /api/krpt/* trigger surface is NOT hosted here (404).
    /// </summary>
    public required string SentinelBaseUrl { get; init; }

    /// <summary>
    /// Whether LICK request signing is mandatory for calls that declare they
    /// need it. Fail-closed: in non-development environments a missing key
    /// means the call must not be sent rather than sent unsigned.
    /// </summary>
    public bool RequireLickSignature { get; init; } = true;

    public TimeSpan HttpTimeout { get; init; } = TimeSpan.FromSeconds(30);

    /// <summary>Remote feature-flag / remote-config endpoint. Null disables it.</summary>
    public string? RemoteConfigUrl { get; init; }

    public static MobileEnvironmentConfig For(AppEnvironment environment) => environment switch
    {
        AppEnvironment.Local => new MobileEnvironmentConfig
        {
            Environment = environment,
            ApiBaseUrl = "https://localhost:7001/api/v1",
            IdentityBaseUrl = "https://localhost:7001/api/v1",
            SentinelBaseUrl = "https://localhost:7001",
            RequireLickSignature = false,
            RemoteConfigUrl = null
        },
        AppEnvironment.Development => new MobileEnvironmentConfig
        {
            Environment = environment,
            ApiBaseUrl = "https://api.dev.korenet.cloud/api/v1",
            IdentityBaseUrl = "https://id.dev.korenet.cloud/api/v1",
            SentinelBaseUrl = "https://sentinelapi.dev.korenet.cloud",
            RequireLickSignature = true,
            RemoteConfigUrl = "https://api.dev.korenet.cloud/api/v1/mobile/config"
        },
        AppEnvironment.Integration => new MobileEnvironmentConfig
        {
            Environment = environment,
            ApiBaseUrl = "https://api.int.korenet.cloud/api/v1",
            IdentityBaseUrl = "https://id.int.korenet.cloud/api/v1",
            SentinelBaseUrl = "https://sentinelapi.int.korenet.cloud",
            RequireLickSignature = true,
            RemoteConfigUrl = "https://api.int.korenet.cloud/api/v1/mobile/config"
        },
        AppEnvironment.Uat => new MobileEnvironmentConfig
        {
            Environment = environment,
            ApiBaseUrl = "https://api.uat.korenet.cloud/api/v1",
            IdentityBaseUrl = "https://id.uat.korenet.cloud/api/v1",
            SentinelBaseUrl = "https://sentinelapi.uat.korenet.cloud",
            RequireLickSignature = true,
            RemoteConfigUrl = "https://api.uat.korenet.cloud/api/v1/mobile/config"
        },
        AppEnvironment.Staging => new MobileEnvironmentConfig
        {
            Environment = environment,
            ApiBaseUrl = "https://api.staging.korenet.cloud/api/v1",
            IdentityBaseUrl = "https://id.staging.korenet.cloud/api/v1",
            SentinelBaseUrl = "https://sentinelapi.staging.korenet.cloud",
            RequireLickSignature = true,
            RemoteConfigUrl = "https://api.staging.korenet.cloud/api/v1/mobile/config"
        },
        AppEnvironment.Production => new MobileEnvironmentConfig
        {
            Environment = environment,
            ApiBaseUrl = "https://api.korenet.cloud/api/v1",
            IdentityBaseUrl = "https://id.korenet.cloud/api/v1",
            SentinelBaseUrl = "https://sentinelapi.korenet.cloud",
            RequireLickSignature = true,
            RemoteConfigUrl = "https://api.korenet.cloud/api/v1/mobile/config"
        },
        _ => throw new ArgumentOutOfRangeException(nameof(environment), environment, "Unknown app environment")
    };

    /// <summary>
    /// The environment this binary was built for. Controlled by the
    /// AppEnvironment msbuild property; Release defaults to Production,
    /// Debug to Development. An unrecognised value fails closed at startup.
    /// </summary>
#if KORENET_ENV_LOCAL
    public static readonly AppEnvironment Current = AppEnvironment.Local;
#elif KORENET_ENV_DEVELOPMENT
    public static readonly AppEnvironment Current = AppEnvironment.Development;
#elif KORENET_ENV_INTEGRATION
    public static readonly AppEnvironment Current = AppEnvironment.Integration;
#elif KORENET_ENV_UAT
    public static readonly AppEnvironment Current = AppEnvironment.Uat;
#elif KORENET_ENV_STAGING
    public static readonly AppEnvironment Current = AppEnvironment.Staging;
#elif KORENET_ENV_PRODUCTION
    public static readonly AppEnvironment Current = AppEnvironment.Production;
#elif DEBUG
    public static readonly AppEnvironment Current = AppEnvironment.Development;
#else
    public static readonly AppEnvironment Current = AppEnvironment.Production;
#endif

    public static MobileEnvironmentConfig CurrentConfig => For(Current);
}
