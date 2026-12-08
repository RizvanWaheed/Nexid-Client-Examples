namespace Nexid.Biometrics.Client.Models;

public sealed record SubjectTemplates(Guid SubjectId, IReadOnlyList<TemplateSummary> Templates, IReadOnlyList<string> UnavailableModalities);
