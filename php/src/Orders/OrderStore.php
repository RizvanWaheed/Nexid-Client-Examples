<?php

declare(strict_types=1);

namespace Nexid\Examples\Orders;

/**
 * The three demo orders. PHP keeps nothing between requests, so approvals are saved in a JSON file in the temporary
 * directory (the other Orders APIs keep them in memory; restarting any of them resets the data).
 */
final class OrderStore
{
    private const SEED = [
        'o-1001' => ['id' => 'o-1001', 'customer' => 'Contoso', 'department' => 'finance', 'amount' => 2500, 'status' => 'open'],
        'o-1002' => ['id' => 'o-1002', 'customer' => 'Fabrikam', 'department' => 'finance', 'amount' => 25000, 'status' => 'open'],
        'o-1003' => ['id' => 'o-1003', 'customer' => 'Northwind', 'department' => 'sales', 'amount' => 800, 'status' => 'open'],
    ];

    /** @return list<array<string, mixed>> */
    public static function all(): array
    {
        return array_values(self::load());
    }

    /** @return array<string, mixed>|null */
    public static function find(string $id): ?array
    {
        return self::load()[$id] ?? null;
    }

    /** @return array<string, mixed> */
    public static function approve(string $id): array
    {
        $orders = self::load();
        $orders[$id]['status'] = 'approved';
        file_put_contents(self::file(), json_encode($orders, JSON_THROW_ON_ERROR), LOCK_EX);
        return $orders[$id];
    }

    /** @return array<string, array<string, mixed>> */
    private static function load(): array
    {
        $raw = @file_get_contents(self::file());
        $orders = $raw ? json_decode($raw, true) : null;
        return is_array($orders) ? $orders : self::SEED;
    }

    private static function file(): string
    {
        return sys_get_temp_dir() . '/nexid-examples-php-orders.json';
    }
}
