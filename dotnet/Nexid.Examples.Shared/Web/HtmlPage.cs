using System.Security.Claims;
using System.Text;
using System.Text.Encodings.Web;
using Microsoft.AspNetCore.Http;

namespace Nexid.Examples.Shared.Web;

/// <summary>Minimal HTML shell; every value is HTML-encoded with <see cref="E"/>.</summary>
public static class HtmlPage
{
    public static string E(string? value) => HtmlEncoder.Default.Encode(value ?? "");

    public static IResult Page(string title, string body) => Results.Content($$"""
        <!doctype html>
        <html lang="en">
        <head>
          <meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
          <title>{{E(title)}}</title>
          <style>
            body { font: 15px/1.5 system-ui, sans-serif; margin: 2rem auto; max-width: 980px; padding: 0 1rem; color: #151515; }
            h1 { font-size: 1.4rem; } h2 { font-size: 1.1rem; margin-top: 2rem; }
            pre { background: #f4f4f4; padding: .8rem; overflow: auto; border-radius: 6px; font-size: 13px; }
            table { border-collapse: collapse; width: 100%; } td, th { border-bottom: 1px solid #ddd; padding: .3rem .5rem; text-align: left; vertical-align: top; }
            form { display: inline-block; margin: .2rem .4rem .2rem 0; } button { padding: .35rem .8rem; cursor: pointer; }
            .ok { color: #2e7d32; } .err { color: #c62828; } .muted { color: #6a6e73; }
          </style>
        </head>
        <body>{{body}}</body>
        </html>
        """, "text/html; charset=utf-8");

    /// <summary>A table of the claims of a principal, one row per claim type.</summary>
    public static string Claims(ClaimsPrincipal user)
    {
        var rows = new StringBuilder();
        foreach (var group in user.Claims.GroupBy(c => c.Type))
            rows.Append($"<tr><td>{E(group.Key)}</td><td>{E(string.Join(", ", group.Select(c => c.Value)))}</td></tr>");
        return $"<table>{rows}</table>";
    }
}
