namespace Nexid.Biometrics.Client;

/// <summary>Route slugs: <c>/v1/biometrics/{slug}/…</c>.</summary>
public static class ModalitySlugs
{
    public const string Face = "face";
    public const string Fingerprint = "fingerprint";
    public const string PalmPrint = "palm-print";
    public const string Iris = "iris";
    public const string Retina = "retina";
    public const string FingerVein = "finger-vein";
    public const string PalmVein = "palm-vein";
    public const string HandGeometry = "hand-geometry";
    public const string Ear = "ear";
    public const string Gait = "gait";
}
