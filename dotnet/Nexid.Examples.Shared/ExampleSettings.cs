using Microsoft.Extensions.Configuration;

namespace Nexid.Examples.Shared;

/// <summary>Typed access to the variables of <c>examples/.env</c>, with a clear error when one is missing.</summary>
public sealed class ExampleSettings(IConfiguration configuration)
{
    /// <summary>Public origin of Nexid (<c>NEXID_ISSUER</c>): OIDC issuer and gateway of every API.</summary>
    public string Issuer => Required("NEXID_ISSUER").TrimEnd('/');

    public string Tenant => configuration["NEXID_TENANT"] ?? "acme";

    /// <summary>Plain HTTP is only accepted for loopback hosts (the local development stack).</summary>
    public bool IssuerIsLocal => Uri.TryCreate(Issuer, UriKind.Absolute, out var uri) && uri.IsLoopback;

    public string TokenEndpoint => $"{Issuer}/connect/token";

    public string Required(string key) =>
        configuration[key] is { Length: > 0 } value
            ? value
            : throw new InvalidOperationException($"{key} is not set. Run `python3 examples/seed/seed.py` against the running stack, or set it in the environment.");

    public string? Optional(string key) => configuration[key] is { Length: > 0 } value ? value : null;

    /// <summary>Comma-separated list (e.g. <c>ORDERS_API_ALLOWED_CLIENTS</c>).</summary>
    public IReadOnlyList<string> List(string key) =>
        Required(key).Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
}
