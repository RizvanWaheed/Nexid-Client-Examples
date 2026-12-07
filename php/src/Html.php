<?php

declare(strict_types=1);

namespace Nexid\Examples;

/** HTML helpers of the browser examples: every dynamic value goes through e(). */
final class Html
{
    public static function e(mixed $value): string
    {
        return htmlspecialchars(is_string($value) ? $value : json_encode($value, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE), ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8');
    }

    public static function page(string $title, string $body): never
    {
        header('Content-Type: text/html; charset=utf-8');
        header("Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; form-action 'self' " . Nexid::issuer() . "; frame-ancestors 'none'");
        echo '<!doctype html><html lang="en"><head><meta charset="utf-8"><title>', self::e($title), '</title>',
            '<style>body{font:15px/1.5 system-ui,sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem}',
            'th{text-align:left;padding-right:1rem;vertical-align:top}pre{background:#f4f6f8;padding:.8rem;overflow:auto;white-space:pre-wrap}',
            'button{margin:0 .3rem .3rem 0}.note{padding:.6rem 1rem;border:1px solid #b35900;background:#fff7ed;border-radius:6px}</style>',
            '</head><body>', $body, '</body></html>';
        exit;
    }

    /** @param array<string, mixed> $claims */
    public static function claims(array $claims): string
    {
        ksort($claims);
        $rows = '';
        foreach ($claims as $name => $value) {
            $rows .= '<tr><th>' . self::e((string) $name) . '</th><td>' . self::e($value) . '</td></tr>';
        }
        return "<table>{$rows}</table>";
    }

    public static function redirect(string $url, int $status = 302): never
    {
        header("Location: {$url}", true, $status);
        exit;
    }
}
