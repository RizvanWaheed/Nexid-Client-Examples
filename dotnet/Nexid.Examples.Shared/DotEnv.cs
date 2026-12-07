namespace Nexid.Examples.Shared;

/// <summary>
/// Loads <c>examples/.env</c> (written by <c>examples/seed/seed.py</c>) into the process environment, so the default
/// configuration providers see it. Variables that are already set win, which lets you override any value from the shell.
/// Call it before <c>WebApplication.CreateBuilder</c> or <c>Host.CreateApplicationBuilder</c>.
/// </summary>
public static class DotEnv
{
    public const string FileName = ".env";

    /// <summary>Loads the first <c>.env</c> found in the current directory, its parents, or the parents of the app.</summary>
    /// <returns>The file that was loaded, or null if none was found.</returns>
    public static string? Load()
    {
        var file = Find(Directory.GetCurrentDirectory()) ?? Find(AppContext.BaseDirectory);
        if (file is null) return null;

        foreach (var raw in File.ReadLines(file))
        {
            var line = raw.Trim();
            if (line.Length == 0 || line.StartsWith('#')) continue;
            var equals = line.IndexOf('=');
            if (equals <= 0) continue;
            var key = line[..equals].Trim();
            var value = line[(equals + 1)..].Trim().Trim('"');
            if (Environment.GetEnvironmentVariable(key) is null) Environment.SetEnvironmentVariable(key, value);
        }
        return file;
    }

    private static string? Find(string start)
    {
        for (var dir = new DirectoryInfo(start); dir is not null; dir = dir.Parent)
        {
            var candidate = Path.Combine(dir.FullName, FileName);
            if (File.Exists(candidate)) return candidate;
            var examples = Path.Combine(dir.FullName, "examples", FileName);
            if (File.Exists(examples)) return examples;
        }
        return null;
    }
}
