<?php

declare(strict_types=1);

namespace Nexid\Examples;

/** A small HTTP client on ext-curl: JSON or form bodies, TLS verification always on, a timeout on every call. */
final class Http
{
    public const TIMEOUT = 10;

    /**
     * @param array<string, string> $headers
     * @param array<string, mixed>|null $json
     * @param array<string, string>|null $form
     */
    public static function request(
        string $method,
        string $url,
        array $headers = [],
        ?array $json = null,
        ?array $form = null,
        int $timeout = self::TIMEOUT,
    ): HttpResponse {
        $curl = curl_init($url);
        $lines = [];
        foreach ($headers + ['Accept' => 'application/json'] as $name => $value) {
            $lines[] = "{$name}: {$value}";
        }
        if ($json !== null) {
            $lines[] = 'Content-Type: ' . ($headers['Content-Type'] ?? 'application/json');
            curl_setopt($curl, CURLOPT_POSTFIELDS, json_encode($json, JSON_THROW_ON_ERROR | JSON_UNESCAPED_SLASHES));
        } elseif ($form !== null) {
            curl_setopt($curl, CURLOPT_POSTFIELDS, http_build_query($form, '', '&', PHP_QUERY_RFC1738));
        }
        $responseHeaders = [];
        curl_setopt_array($curl, [
            CURLOPT_CUSTOMREQUEST => $method,
            CURLOPT_HTTPHEADER => array_values(array_unique($lines)),
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_TIMEOUT => $timeout,
            CURLOPT_CONNECTTIMEOUT => min($timeout, 5),
            CURLOPT_SSL_VERIFYPEER => true,
            CURLOPT_SSL_VERIFYHOST => 2,
            CURLOPT_HEADERFUNCTION => static function ($curl, string $line) use (&$responseHeaders): int {
                $parts = explode(':', $line, 2);
                if (count($parts) === 2) {
                    $responseHeaders[strtolower(trim($parts[0]))] = trim($parts[1]);
                }
                return strlen($line);
            },
        ]);
        $body = curl_exec($curl);
        if ($body === false) {
            $error = curl_error($curl);
            curl_close($curl);
            throw new \RuntimeException("{$method} {$url}: {$error}");
        }
        $status = (int) curl_getinfo($curl, CURLINFO_RESPONSE_CODE);
        curl_close($curl);
        return new HttpResponse($status, $responseHeaders, (string) $body);
    }
}
