<?php

declare(strict_types=1);

namespace Nexid\Examples;

/** Status, headers (lower-case names) and body of an HTTP response. */
final readonly class HttpResponse
{
    /** @param array<string, string> $headers */
    public function __construct(public int $status, public array $headers, public string $body)
    {
    }

    public function ok(): bool
    {
        return $this->status >= 200 && $this->status < 300;
    }

    /** @return array<string, mixed> */
    public function json(): array
    {
        if ($this->body === '') {
            return [];
        }
        $data = json_decode($this->body, true);
        return is_array($data) ? $data : [];
    }
}
