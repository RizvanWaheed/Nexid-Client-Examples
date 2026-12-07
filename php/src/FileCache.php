<?php

declare(strict_types=1);

namespace Nexid\Examples;

/**
 * A tiny cache in the system temporary directory. PHP starts fresh for every request, so values that should outlive one
 * request (discovery, JWKS, a client-credentials token) are kept here. Use APCu, Redis or the PSR-6/16 cache of your
 * framework in production.
 */
final class FileCache
{
    /**
     * @template T
     * @param callable(): T $produce
     * @return T
     */
    public static function remember(string $key, int $ttlSeconds, callable $produce): mixed
    {
        $file = self::path($key);
        $handle = fopen($file, 'c+');
        if ($handle === false) {
            return $produce();
        }
        try {
            flock($handle, LOCK_EX); // one producer at a time: concurrent requests wait and reuse the value
            $raw = stream_get_contents($handle);
            $entry = $raw ? json_decode($raw, true) : null;
            if (is_array($entry) && ($entry['expires'] ?? 0) > time()) {
                return $entry['value'];
            }
            $value = $produce();
            self::write($handle, $value, time() + $ttlSeconds);
            return $value;
        } finally {
            flock($handle, LOCK_UN);
            fclose($handle);
        }
    }

    /** Stores a value whose lifetime is only known after it was produced (an access token's expires_in). */
    public static function put(string $key, mixed $value, int $expires): void
    {
        $handle = fopen(self::path($key), 'c+');
        if ($handle !== false) {
            flock($handle, LOCK_EX);
            self::write($handle, $value, $expires);
            flock($handle, LOCK_UN);
            fclose($handle);
        }
    }

    public static function get(string $key): mixed
    {
        $raw = @file_get_contents(self::path($key));
        $entry = $raw ? json_decode($raw, true) : null;
        return is_array($entry) && ($entry['expires'] ?? 0) > time() ? $entry['value'] : null;
    }

    public static function forget(string $key): void
    {
        @unlink(self::path($key));
    }

    private static function path(string $key): string
    {
        $dir = sys_get_temp_dir() . '/nexid-examples-php';
        if (!is_dir($dir)) {
            mkdir($dir, 0700, true);
        }
        return $dir . '/' . preg_replace('/[^A-Za-z0-9._-]/', '_', $key) . '.json';
    }

    /** @param resource $handle */
    private static function write($handle, mixed $value, int $expires): void
    {
        ftruncate($handle, 0);
        rewind($handle);
        fwrite($handle, json_encode(['expires' => $expires, 'value' => $value], JSON_THROW_ON_ERROR | JSON_UNESCAPED_SLASHES));
        fflush($handle);
    }
}
