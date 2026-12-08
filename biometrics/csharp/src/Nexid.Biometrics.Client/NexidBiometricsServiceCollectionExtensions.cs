using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using Microsoft.Extensions.Options;

namespace Nexid.Biometrics.Client;

public static class NexidBiometricsServiceCollectionExtensions
{
    /// <summary>
    /// Registers <see cref="NexidBiometricsClient"/> as a typed HttpClient bound to section <c>NexidBiometrics</c>.
    /// When <c>TokenEndpoint</c> is set, a client-credentials handler adds and caches bearer tokens; otherwise add your
    /// own handler with the returned builder (e.g. one that forwards the signed-in user's token).
    /// </summary>
    public static IHttpClientBuilder AddNexidBiometricsClient(this IServiceCollection services, IConfiguration configuration)
    {
        services.AddOptions<NexidBiometricsOptions>().Bind(configuration.GetSection(NexidBiometricsOptions.SectionName));
        services.AddHttpClient(ClientCredentialsTokenCache.TokenClientName);
        services.TryAddSingleton(TimeProvider.System);
        services.TryAddSingleton<ClientCredentialsTokenCache>();
        services.TryAddTransient<ClientCredentialsHandler>();

        var builder = services.AddHttpClient<NexidBiometricsClient>((sp, http) =>
        {
            var o = sp.GetRequiredService<IOptions<NexidBiometricsOptions>>().Value;
            http.BaseAddress = new Uri(o.BaseAddress.ToString().TrimEnd('/') + "/");
            http.Timeout = o.Timeout;
        });

        if (!string.IsNullOrWhiteSpace(configuration[$"{NexidBiometricsOptions.SectionName}:TokenEndpoint"]))
        {
            builder.AddHttpMessageHandler<ClientCredentialsHandler>();
        }

        return builder;
    }
}
