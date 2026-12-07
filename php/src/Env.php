<?php

declare(strict_types=1);

namespace Nexid\Examples;

/**
 * Settings from examples/.env (written by examples/seed/seed.py) under the process environment: a variable set in the
 * environment wins over the file.
 */
final class Env
{
    private static ?array $values = null;

    public static function required(string $key): string
    {
        $value = self::optional($key);
        if ($value === null) {
            throw new \RuntimeException("{$key} is not set. Run `python3 examples/seed/seed.py` against the running stack, or set it in the environment.");
        }
        return $value;
    }

    public static function optional(string $key, ?string $default = null): ?string
    {
        $value = getenv($key);
        if ($value !== false && $value !== '') {
            return $value;
        }
        $value = self::file()[$key] ?? '';
        return $value !== '' ? $value : $default;
    }

    /** @return array<string, string> */
    private static function file(): array
    {
        if (self::$values !== null) {
            return self::$values;
        }
        self::$values = [];
        foreach ([getcwd() ?: '.', __DIR__] as $start) {
            for ($dir = $start; ; $dir = dirname($dir)) {
                foreach (["{$dir}/.env", "{$dir}/examples/.env"] as $candidate) {
                    if (is_file($candidate) && str_contains(file_get_contents($candidate) ?: '', 'NEXID_ISSUER')) {
                        return self::$values = self::parse($candidate);
                    }
                }
                if (dirname($dir) === $dir) {
                    break;
                }
            }
        }
        return self::$values;
    }

    /** @return array<string, string> KEY=value lines; # comments; optional single or double quotes. */
    private static function parse(string $file): array
    {
        $values = [];
        foreach (file($file, FILE_IGNORE_NEW_LINES) ?: [] as $line) {
            $line = trim($line);
            if ($line === '' || $line[0] === '#' || !str_contains($line, '=')) {
                continue;
            }
            [$key, $value] = array_map('trim', explode('=', $line, 2));
            $values[$key] = preg_replace('/^([\'"])(.*)\1$/', '$2', $value) ?? $value;
        }
        return $values;
    }
}
