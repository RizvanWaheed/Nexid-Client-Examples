namespace Nexid.Biometrics.Client;

/// <summary>Section <c>NexidBiometrics</c>.</summary>
public sealed class NexidBiometricsOptions
{
    public const string SectionName = "NexidBiometrics";

    /// <summary>Gateway root, e.g. http://localhost:8080.</summary>
    public Uri BaseAddress { get; set; } = new("http://localhost:8080");

    /// <summary>Multi-frame matching can take several seconds.</summary>
    public TimeSpan Timeout { get; set; } = TimeSpan.FromSeconds(60);

    /// <summary>OAuth 2.0 client credentials for server-to-server use. Leave null to supply tokens another way.</summary>
    public string? TokenEndpoint { get; set; }

    public string? ClientId { get; set; }

    public string? ClientSecret { get; set; }

    public string[] Scopes { get; set; } = ["biometrics.read", "biometrics.enroll", "biometrics.verify", "biometrics.identify"];
}
