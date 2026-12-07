<?php

declare(strict_types=1);

/*
 * Loaded by every example. Uses Composer's autoloader after `composer install`. Without it, it loads the classes of
 * src/ directly, so the examples that need no package (client credentials, device flow, RADIUS, SCIM, Authorization)
 * also run on a bare PHP 8.3.
 */

$vendor = __DIR__ . '/vendor/autoload.php';
if (is_file($vendor)) {
    require $vendor;
} else {
    spl_autoload_register(static function (string $class): void {
        $prefix = 'Nexid\\Examples\\';
        if (str_starts_with($class, $prefix)) {
            $file = __DIR__ . '/src/' . str_replace('\\', '/', substr($class, strlen($prefix))) . '.php';
            if (is_file($file)) {
                require $file;
            }
        }
    });
}

set_exception_handler(static function (Throwable $error): void {
    if (PHP_SAPI === 'cli') {
        fwrite(STDERR, $error->getMessage() . PHP_EOL);
        exit(1);
    }
    http_response_code(500);
    header('Content-Type: text/plain; charset=utf-8');
    echo $error->getMessage(), PHP_EOL;
});
