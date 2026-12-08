namespace Nexid.Biometrics.Client.Models;

/// <summary>One frame: JPEG, PNG, BMP or WebP, at most 10 MB.</summary>
public sealed record CaptureImage(ReadOnlyMemory<byte> Data, string ContentType = "image/jpeg", string? FileName = null)
{
    public static async Task<CaptureImage> FromFileAsync(string path, CancellationToken cancellationToken = default)
    {
        var type = Path.GetExtension(path).ToLowerInvariant() switch
        {
            ".png" => "image/png",
            ".bmp" => "image/bmp",
            ".webp" => "image/webp",
            _ => "image/jpeg"
        };
        return new CaptureImage(await File.ReadAllBytesAsync(path, cancellationToken), type, Path.GetFileName(path));
    }
}
