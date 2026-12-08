namespace Nexid.Biometrics.Client.Models;

/// <summary>Multipart capture for enroll, verify and identify.</summary>
/// <param name="Position">Required for finger, eye, hand and ear modalities; null = Unspecified (face, gait).</param>
/// <param name="Source">null = Upload.</param>
public sealed record Capture(IReadOnlyList<CaptureImage> Images, BiometricPosition? Position = null, CaptureSource? Source = null)
{
    public static Capture Of(CaptureImage image, BiometricPosition? position = null, CaptureSource? source = null) =>
        new([image], position, source);
}
