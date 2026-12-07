namespace Nexid.Examples.Shared.Web;

/// <summary>Outcome of a call to the Orders API, for display (status 0: not reachable).</summary>
public sealed record ApiCallResult(string Method, string Path, int Status, string Body)
{
    public bool Succeeded => Status is >= 200 and < 300;
}
